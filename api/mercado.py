"""Pone al día dólar, cobre y tasa de una obra y recalcula su caja (T77). Sin IA.

Lee la fuente, revisa el dato con riesgo/curar.py, muestra antes y después, y PROPONE. Solo cambia si una persona aprueba.
Un dato dudoso, vencido o que no llegó no mueve nada.
"""
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from psycopg.types.json import Jsonb

import cierre
import datos
from aprobacion import Conflicto, _bloquear, _plano

for carpeta in ("motor", "riesgo"):
    sys.path.append(str(Path(__file__).resolve().parents[1] / carpeta))
import curar  # noqa: E402
import macro  # noqa: E402

# Sin la UF: la proyección ya supone cuánto subirá, y sumarle el alza observada la contaría dos veces.
VARIABLES = ("dolar", "cobre", "tpm")
DIAS_SALTO = 30  # con un dato previo más viejo, un cambio grande ya no es un salto sospechoso
_CACHE = {"hasta": 0, "datos": None}
_TURNO = threading.Lock()


def leer_fuentes():
    """{variable: (lectura, respaldo)}. Cada una es (valor, fecha) o None. Recuerda 10 minutos, o 1 si algo falló."""
    with _TURNO:
        if not _CACHE["datos"] or time.monotonic() >= _CACHE["hasta"]:
            with ThreadPoolExecutor(2 * len(VARIABLES)) as hilos:
                uno = {k: hilos.submit(curar.leer, curar.IND[k]) for k in VARIABLES}
                dos = {k: hilos.submit(curar.leer, curar.IND[k], "respaldo") for k in VARIABLES if curar.IND[k].get("respaldo")}
            leido = {k: (uno[k].result(), dos[k].result() if k in dos else None) for k in VARIABLES}
            _CACHE.update(datos=leido, hasta=time.monotonic() + (600 if all(a or b for a, b in leido.values()) else 60))
        return _CACHE["datos"]


def _propios(p):
    return {macro.ALIAS.get(s["id"], s["id"]): s for s in p["supuestos"]}


def _dias(desde, hoy):
    return (hoy - date.fromisoformat(str(desde))).days


def revisar(p, fuentes=None, hoy=None):
    """Una fila por variable que la obra usa: valor de la planificación, valor nuevo, fuente, fecha y si se puede usar."""
    fuentes, hoy, filas = fuentes or leer_fuentes(), hoy or date.today(), []
    for k, s in _propios(p).items():
        if k not in VARIABLES:
            continue
        i, (uno, dos) = curar.IND[k], fuentes[k]
        valor, fecha = uno or dos or (None, None)
        previo = s["valor_hoy"] if s["valor_hoy"] and s["fecha_hoy"] and _dias(s["fecha_hoy"], hoy) <= DIAS_SALTO else None
        estado, motivos = curar.revisar(i, valor, fecha, hoy, previo, dos[0] if uno and dos else None)
        filas.append({"variable": k, "nombre": s["nombre"], "unidad": s["unidad"], "planificado": s["valor"],
                      "fecha_planificado": str(s["fecha"]), "valor": valor, "fecha": fecha,
                      "fuente": i["fuente"] if uno or not dos else f"respaldo: {i['respaldo']['tipo']}",
                      "estado": estado, "motivos": motivos,
                      "cambia": estado == "valido" and abs(valor - s["valor"]) > 1e-9, "por_que": macro.VARIABLES[k]["por_que"]})
    return filas


def _aplicar(p, filas):
    """Copia de la obra con los valores nuevos. Los pesos de cada variable en cada costo están en motor/macro.json."""
    nuevo = macro.aplicar(p, {f["variable"]: f["valor"] for f in filas}, fechas={f["variable"]: f["fecha"] for f in filas})
    propios = _propios(nuevo)
    for f in filas:
        propios[f["variable"]].update(fuente=f["fuente"], fuente_hoy=f["fuente"])
    return nuevo


def simular(p, variables=None, fuentes=None, hoy=None):
    """Antes y después. `variables`: cuáles aceptar; sin ella, todas las que cambian y tienen un dato válido."""
    macro.exigir_futuro(p)
    filas = revisar(p, fuentes, hoy)
    por_id, sirven = {f["variable"]: f for f in filas}, [f["variable"] for f in filas if f["cambia"]]
    pedidas = sirven if variables is None else list(dict.fromkeys(variables))
    for k in pedidas:
        if k not in por_id:
            raise ValueError(f"Esta obra no se planificó con «{k}» o no se actualiza por aquí")
        if k not in sirven:
            f = por_id[k]
            raise ValueError(f"{f['nombre']}: " + ("ya está al día" if f["estado"] == "valido" else "; ".join(f["motivos"])))
    antes = cierre.indicadores(p)
    for f in filas:
        f["cambio_saldo_peor"] = (round(cierre.indicadores(_aplicar(p, [f]))["saldo_peor"] - antes["saldo_peor"], 1)
                                  if f["cambia"] else 0)
    usadas = [por_id[k] for k in pedidas]
    return {"variables": filas, "usadas": pedidas, "antes": antes, "despues": cierre.indicadores(_aplicar(p, usadas))}


def _mensaje(r):
    nombres = ", ".join(f"{f['nombre']} de {f['planificado']:g} a {f['valor']:g}" for f in r["variables"] if f["variable"] in r["usadas"])
    a, d = r["antes"], r["despues"]
    return (f"Actualizar {nombres}. La peor caja pasa de {a['saldo_peor']:.0f} a {d['saldo_peor']:.0f} millones"
            + (f" y falta desde el mes {d['mes_sin_caja']}." if d["mes_sin_caja"] else ", sin quedar en rojo."))


def proponer(proyecto, variables=None, persona=None):
    """Deja el cambio pendiente, con los valores leídos. Reemplaza al que estuviera pendiente."""
    fuentes = leer_fuentes()  # antes de bloquear la obra: la red puede tardar
    with datos.conectar() as con:
        p = _bloquear(con, proyecto)
        r = simular(p, variables, fuentes)
        if not r["usadas"]:
            raise ValueError("No hay nada que actualizar: los valores no cambiaron o no hay un dato confiable")
        con.execute("update bunker.avisos set estado = 'rechazado', decidido_por = 'sistema', decidido = now(), "
                    "motivo = 'Reemplazado por una propuesta nueva' where proyecto = %s and estado = 'pendiente' "
                    "and propuesta->>'agente' = 'mercado'", (proyecto,))
        return con.execute("insert into bunker.avisos (proyecto, tipo, mensaje, propuesta) "
                           "values (%s, 'supuestos', %s, %s) returning *",
                           (proyecto, _mensaje(r), Jsonb(_plano({"agente": "mercado", "propuesto_por": persona, **r})))).fetchone()


def decidir(aviso, estado, persona, motivo=None):
    """aprobado: guarda los valores propuestos y la caja recalculada. rechazado: no cambia nada."""
    persona, motivo = persona.strip(), (motivo or "").strip() or None
    if estado not in ("aprobado", "rechazado"):
        raise ValueError("Aquí solo se aprueba o se rechaza. Para cambiar las variables, propón de nuevo")
    if not persona:
        raise ValueError("Falta quién decide")
    if estado == "rechazado" and not motivo:
        raise ValueError("Para rechazar hay que decir por qué")
    with datos.conectar() as con:
        a = con.execute("select proyecto from bunker.avisos where id = %s and propuesta->>'agente' = 'mercado'", (aviso,)).fetchone()
        if not a:
            raise LookupError(f"No existe la propuesta {aviso}")
        p = _bloquear(con, a["proyecto"])
        a = con.execute("select * from bunker.avisos where id = %s for update", (aviso,)).fetchone()
        if a["estado"] != "pendiente":
            raise Conflicto(f"La propuesta {aviso} ya fue {a['estado']} por {a['decidido_por']}")
        if estado == "aprobado":
            filas = [f for f in a["propuesta"]["variables"] if f["variable"] in a["propuesta"]["usadas"]]
            propios = _propios(p)
            if (_plano(cierre.indicadores(p)) != a["propuesta"]["antes"]
                    or any(f["variable"] not in propios or propios[f["variable"]]["valor"] != f["planificado"] for f in filas)):
                raise Conflicto("La proyección cambió después de esta propuesta. Hay que proponer de nuevo")
            nuevo = _aplicar(p, filas)
            datos.guardar_cierre(con, nuevo)
            for f in filas:
                s = _propios(nuevo)[f["variable"]]
                con.execute("update bunker.supuestos set valor = %(valor)s, fecha = %(fecha)s, fuente = %(fuente)s, "
                            "valor_hoy = %(valor_hoy)s, fecha_hoy = %(fecha_hoy)s, fuente_hoy = %(fuente_hoy)s "
                            "where proyecto = %(proyecto)s and id = %(id)s", {**s, "proyecto": a["proyecto"]})
        return con.execute("update bunker.avisos set estado = %s, decidido_por = %s, decidido = now(), motivo = %s "
                           "where id = %s returning *", (estado, persona, motivo, aviso)).fetchone()
