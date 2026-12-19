"""Reajusta la planificación cuando cambia la economía: dólar, cobre, UF y tasa del Banco Central.

Compara el valor con que se planificó con el de hoy, recalcula los meses que faltan y PROPONE.
No guarda nada: una persona decide qué variables actualizar (argumento `aceptadas`).
Usa el formato de proyecto de api/cierre.py.
"""
import copy
import http.client
import json
import math
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
from cierre import indicadores  # noqa: E402
from falta_caja import exigir_futuro, fecha  # noqa: E402
from riesgos import numero, rol_de  # noqa: E402

MACRO = json.loads(Path(__file__).with_name("macro.json").read_text(encoding="utf-8"))
VARIABLES = MACRO["variables"]
ALIAS = {"libra_cobre": "cobre"}


_CACHE = {"hasta": 0, "datos": None}
_TURNO = threading.Lock()  # varias pantallas a la vez consultan la fuente una sola vez


def copia():
    return {k: {"valor": v["valor_hoy"], "fecha": v["fecha_hoy"], "en_vivo": False} for k, v in VARIABLES.items()}


def _creible(v, valor):
    """La fuente a veces trae errores (una UF de $607): un salto enorme no se acepta solo."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        return False
    return 0 < valor <= 20 if v.get("en_puntos") else 0.6 < valor / v["valor_hoy"] < 1.7


def _leer(v, espera):
    try:
        with urllib.request.urlopen(f"https://mindicador.cl/api/{v['indicador']}", timeout=espera) as r:
            ultimo = json.load(r)["serie"][0]
        if _creible(v, ultimo["valor"]):
            return {"valor": ultimo["valor"], "fecha": ultimo["fecha"][:10], "en_vivo": True}
    except (OSError, ValueError, KeyError, IndexError, TypeError, http.client.HTTPException):
        pass
    return None


def leer_hoy(espera=3):
    """Valores del día desde mindicador.cl, con las cuatro consultas a la vez.

    Si una falla, usa la copia con su fecha y lo dice. Recuerda el resultado 10 minutos, o 1 si alguna falló.
    """
    with _TURNO:
        if not _CACHE["datos"] or time.monotonic() >= _CACHE["hasta"]:
            with ThreadPoolExecutor(len(VARIABLES)) as hilos:
                leidos = dict(zip(VARIABLES, hilos.map(lambda v: _leer(v, espera), VARIABLES.values())))
            dura = 600 if all(leidos.values()) else 60
            _CACHE.update(datos={k: leidos[k] or c for k, c in copia().items()}, hasta=time.monotonic() + dura)
        return copy.deepcopy(_CACHE["datos"])


def _validar(hoy, aceptadas=None):
    if not isinstance(hoy, dict):
        raise ValueError("Los valores de hoy deben venir como {variable: {valor, fecha}}")
    ajenas = [k for k in [*hoy, *(aceptadas or ())] if k not in VARIABLES]
    if ajenas:
        raise ValueError(f"Variables desconocidas: {ajenas}")
    for k, d in hoy.items():
        if not isinstance(d, dict) or "valor" not in d:
            raise ValueError(f"{k}: falta el valor de hoy")
        if numero(d["valor"], k) <= 0:
            raise ValueError(f"{k}: el valor debe ser mayor que 0")


def supuestos(p):
    """Valor con que se planificó: el del proyecto y, si no lo trae, el real de marzo de 2026."""
    propios = {ALIAS.get(s["id"], s["id"]): s["valor"] for s in p.get("supuestos") or []}
    return {k: propios.get(k) or v["valor_marzo_2026"] for k, v in VARIABLES.items()}


def _cambio(k, antes, ahora):
    """Cambio relativo del costo. En la tasa: puntos de más sobre lo que cobraba el banco."""
    if numero(antes, k) <= 0 or numero(ahora, k) <= 0:
        raise ValueError(f"{k}: el valor debe ser mayor que 0")
    if VARIABLES[k].get("en_puntos"):
        return (ahora - antes) / (antes + MACRO["margen_credito_puntos"])
    return ahora / antes - 1


def aplicar(p, valores, contrato_en_uf=False, fechas=None):
    """Copia del proyecto con los meses futuros reajustados. valores: {variable: valor nuevo}.

    El valor nuevo queda como supuesto de la copia: si se guarda, la misma alza no se aplica dos veces.
    """
    ajenas = set(valores) - set(VARIABLES)
    if ajenas:
        raise ValueError(f"Variables desconocidas: {sorted(ajenas)}")
    antes, factor = supuestos(p), {}
    for k, ahora in valores.items():
        pesos = dict(VARIABLES[k]["mueve"][rol_de(p)])
        if contrato_en_uf:
            for tipo, peso in VARIABLES[k].get("si_contrato_en_uf", {}).get(rol_de(p), {}).items():
                pesos[tipo] = pesos.get(tipo, 0) + peso
        for tipo, peso in pesos.items():
            factor[tipo] = factor.get(tipo, 1) + peso * _cambio(k, antes[k], ahora)
    nuevo = copy.deepcopy(p)
    for x in nuevo["partidas"]:
        for m, c in x["flujo"].items():
            if m > p["mes_actual"] and c.get("real") is None:
                c["proyectado"] *= max(0, factor.get(x["tipo"], 1))
    propios = {ALIAS.get(x["id"], x["id"]): x for x in nuevo.get("supuestos") or []}
    nuevo["supuestos"] = list(nuevo.get("supuestos") or [])
    for k, ahora in valores.items():
        dia = (fechas or {}).get(k) or VARIABLES[k]["fecha_hoy"]
        if k in propios:
            fuente = VARIABLES[k]["fuente"]
            propios[k].update(valor=ahora, valor_hoy=ahora, fecha=dia, fecha_hoy=dia, fuente=fuente, fuente_hoy=fuente)
        else:
            v = VARIABLES[k]
            nuevo["supuestos"].append({"id": k, "nombre": v["nombre"], "unidad": v["unidad"], "valor": ahora,
                                       "fecha": dia, "fuente": v["fuente"], "valor_hoy": ahora,
                                       "fecha_hoy": dia, "fuente_hoy": v["fuente"]})
    return nuevo


def _resumen(p, ind, base):
    falta = ind["mes_sin_caja"]
    return {"mes_sin_caja": falta, "fecha_sin_caja": falta and fecha(p, falta),
            "falta_maxima": round(max(0, -ind["saldo_peor"]), 1), "mes_peor": ind["mes_peor"],
            "saldo_peor": ind["saldo_peor"], "saldo_final": ind["saldo_final"],
            "cambio_final": round(ind["saldo_final"] - base["saldo_final"], 1)}


def reajuste(p, hoy=None, aceptadas=None, contrato_en_uf=False):
    """Propuesta de reajuste. aceptadas: variables que la persona aprobó (None = todas, para simular)."""
    exigir_futuro(p)
    hoy = copia() if hoy is None else hoy
    _validar(hoy, aceptadas)
    antes, base, filas = supuestos(p), indicadores(p), []
    for k, d in hoy.items():
        v = VARIABLES[k]
        puntos = v.get("en_puntos")
        _cambio(k, antes[k], d["valor"])  # valida los números
        cambio = d["valor"] - antes[k] if puntos else (d["valor"] / antes[k] - 1) * 100
        res = _resumen(p, indicadores(aplicar(p, {k: d["valor"]}, contrato_en_uf)), base)
        filas.append({"variable": k, "nombre": v["nombre"], "planificado": antes[k], "hoy": d["valor"],
                      "fecha": d.get("fecha"), "en_vivo": d.get("en_vivo", False), "cambio": round(cambio, 2),
                      "unidad_cambio": "puntos" if puntos else "%", "por_que": v["por_que"], **res,
                      "pregunta": f"{v['nombre']}: planificaste con {antes[k]:g} y hoy está en {d['valor']:g}. ¿Lo actualizo?"})
    filas.sort(key=lambda f: f["cambio_final"])
    usar = set(hoy) if aceptadas is None else set(aceptadas)
    if usar - set(hoy):
        raise ValueError(f"Falta el valor de hoy de: {sorted(usar - set(hoy))}")
    nuevo = aplicar(p, {k: hoy[k]["valor"] for k in hoy if k in usar}, contrato_en_uf,
                    {k: d.get("fecha") for k, d in hoy.items()})
    return {"antes": _resumen(p, base, base), "despues": _resumen(p, indicadores(nuevo), base),
            "variables": filas, "proyecto": nuevo}


def escenarios(p, contrato_en_uf=False, hoy=None):
    """Si desde hoy se repite un año malo (p90) o el peor (máximo) de 2013-2026.

    Solo cuenta las alzas que empeoran la caja: con contrato en UF, que la UF suba ayuda, así que
    el caso malo la deja quieta. Los peores años no coincidieron el mismo día: juntarlos es el extremo.
    """
    exigir_futuro(p)
    hoy = copia() if hoy is None else hoy
    _validar(hoy)
    ahora = {k: d["valor"] for k, d in hoy.items()}
    base, salida = indicadores(p), []
    final = lambda valores: indicadores(aplicar(p, valores, contrato_en_uf))["saldo_final"]
    for nombre, campo in (("hoy", None), ("malo", "p90"), ("muy_malo", "maximo")):
        valores = dict(ahora)
        for k in ahora if campo else ():
            v = VARIABLES[k]
            c = v["cambio_12m"][campo]
            alza = ahora[k] + c if v.get("en_puntos") else ahora[k] * (1 + c / 100)
            if final({**ahora, k: alza}) < final(ahora):
                valores[k] = alza
        salida.append({"escenario": nombre, "valores": {k: round(x, 2) for k, x in valores.items()},
                       **_resumen(p, indicadores(aplicar(p, valores, contrato_en_uf)), base)})
    return salida


if __name__ == "__main__":
    crudo = json.loads((Path(__file__).resolve().parents[1] / "api" / "ejemplo.json").read_text(encoding="utf-8"))
    hoy = leer_hoy()
    print("Proyectos inventados, $ millones. Valores de la economía: reales.")
    for p in crudo:
        for x in p["partidas"]:
            x["flujo"] = {c["mes"]: c for c in x["flujo"]}
        for en_uf in (False,) if p["rol"] == "inmobiliaria" else (False, True):
            r = reajuste(p, hoy, contrato_en_uf=en_uf)
            print(f"\n{p['rol'].upper()}, contrato en {'UF' if en_uf else 'pesos'}: caja final {r['antes']['saldo_final']}"
                  f" -> {r['despues']['saldo_final']}; falta máxima {r['antes']['falta_maxima']} -> {r['despues']['falta_maxima']}")
            for f in r["variables"]:
                print(f"  {f['nombre']:<24}{f['planificado']:>9g} -> {f['hoy']:<9g}{f['cambio']:>7} {f['unidad_cambio']:<7}"
                      f" caja {f['cambio_final']:>7}  {'en vivo' if f['en_vivo'] else 'copia del ' + f['fecha']}")
            for e in escenarios(p, en_uf, hoy):
                print(f"  {e['escenario']:<9} caja final {e['saldo_final']:>7}  falta máxima {e['falta_maxima']:>6}"
                      f"  desde {e['fecha_sin_caja'] or 'no falta'}")
