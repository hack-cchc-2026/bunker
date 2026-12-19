"""Dos proyectos más para la obra en 3D: un edificio de 6 pisos y un conjunto de 24 casas. Todo es inventado.

Cada uno tiene su contrato, su presupuesto, su programa, su caja y su línea. La caja por mes la calcula modelo/edificio.py, el mismo
modelo del Edificio T3, con estos parámetros. Las dos obras partieron en marzo de 2026, como la del T3.
"""
import importlib.util
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import obras_3d

RAIZ = Path(__file__).resolve().parents[1]
FACTORING = {"anticipo_pct": 90, "descuento_mensual_pct": 1.5, "comision_pct": 0.3, "con_responsabilidad": True}  # la misma cotización inventada del T3
MEDIDO, HOY = "2026-12-18", "2026-12-19"


def _t(id, nombre, partida, pisos, inicio, termino, critica, depende=(), programado=None, real=None):
    """Una tarea. `programado` y `real` son su avance a hoy, en %, solo si está en curso."""
    return {"id": id, "nombre": nombre, "partida": partida, "pisos": pisos, "inicio": inicio, "termino": termino, "critica": critica,
            "depende": list(depende), "avance_programado_pct": programado, "avance_pct": real}


PROYECTOS = {
    "seis-pisos": {
        "nombre": "Edificio de 6 pisos", "tipo": "edificio", "pisos": 6, "meses": 14,
        # 36 departamentos. Menos altura: menos acero por metro y una obra más corta que la del T3.
        "parametros": {"contrato_uf": 62000, "unidades": 36, "anticipo": 10, "retencion": 5, "multa": 0.05, "tope_multa": 5, "caja_constructora_uf": 2500,
                       "p_hormigon": 11, "p_acero": 5, "p_terminaciones": 15, "p_mano_obra": 21, "p_subcontratos": 24, "p_electrico": 6, "p_generales": 10},
        "perfil": {"hormigon": [2, 6, 10, 13, 14, 14, 13, 12, 10, 6, 0, 0, 0, 0], "acero": [4, 8, 12, 15, 15, 14, 13, 10, 7, 2, 0, 0, 0, 0],
                   "terminaciones": [0, 0, 0, 0, 0, 0, 2, 5, 9, 14, 19, 21, 18, 12], "mano_obra": [5, 6, 7, 8, 8, 8, 8, 8, 8, 8, 8, 7, 6, 5],
                   "subcontratos": [5, 6, 5, 5, 5, 6, 7, 8, 9, 10, 11, 10, 8, 5], "electrico": [0, 0, 0, 0, 0, 2, 6, 12, 16, 18, 18, 14, 9, 5]},
        "linea": {"tasa_mensual_pct": 0.9, "cupo_clp": 90_000_000},
        "tareas": [
            _t("obra_gruesa_1_3", "Obra gruesa, pisos 1 al 3", "obra_gruesa", [1, 3], "2026-03-01", "2026-08-15", True),
            _t("obra_gruesa_4_6", "Obra gruesa, pisos 4 al 6", "obra_gruesa", [4, 6], "2026-08-16", "2026-12-31", True, ["obra_gruesa_1_3"], 91, 88),
            _t("instalaciones_1_3", "Instalaciones, pisos 1 al 3", "instalaciones", [1, 3], "2026-09-15", "2027-01-15", False, ["obra_gruesa_1_3"], 77, 74),
            _t("instalaciones_4_6", "Instalaciones, pisos 4 al 6", "instalaciones", [4, 6], "2027-01-16", "2027-03-31", True, ["obra_gruesa_4_6", "instalaciones_1_3"]),
            _t("terminaciones_1_3", "Terminaciones, pisos 1 al 3", "terminaciones", [1, 3], "2026-11-15", "2027-02-28", True, ["obra_gruesa_1_3"], 32, 30),
            _t("terminaciones_4_6", "Terminaciones, pisos 4 al 6", "terminaciones", [4, 6], "2027-03-01", "2027-04-30", True, ["obra_gruesa_4_6", "terminaciones_1_3", "instalaciones_4_6"]),
        ]},
    "casas": {
        "nombre": "Conjunto de 24 casas", "tipo": "casas", "pisos": 24, "meses": 16,
        # Tres etapas de 8 casas. Casi no lleva acero, y pesan más las terminaciones y la mano de obra.
        "parametros": {"contrato_uf": 39000, "unidades": 24, "anticipo": 10, "retencion": 5, "multa": 0.06, "tope_multa": 5, "caja_constructora_uf": 2200,
                       "p_hormigon": 9, "p_acero": 3, "p_terminaciones": 22, "p_mano_obra": 24, "p_subcontratos": 20, "p_electrico": 5, "p_generales": 9},
        "perfil": {"hormigon": [3, 8, 10, 8, 7, 8, 9, 8, 7, 8, 9, 8, 4, 2, 1, 0], "acero": [4, 10, 11, 8, 7, 8, 9, 8, 7, 8, 9, 7, 3, 1, 0, 0],
                   "terminaciones": [0, 0, 0, 1, 3, 5, 7, 8, 9, 9, 9, 10, 11, 12, 10, 6], "mano_obra": [4, 5, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 6, 6, 4],
                   "subcontratos": [5, 7, 7, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 6, 5, 3], "electrico": [0, 0, 0, 2, 5, 8, 8, 8, 9, 9, 9, 10, 11, 10, 7, 4]},
        "linea": {"tasa_mensual_pct": 0.9, "cupo_clp": 60_000_000},
        "tareas": [
            _t("obra_gruesa_e1", "Obra gruesa, casas 1 a 8", "obra_gruesa", [1, 8], "2026-03-01", "2026-07-31", True),
            _t("obra_gruesa_e2", "Obra gruesa, casas 9 a 16", "obra_gruesa", [9, 16], "2026-08-01", "2026-11-30", True, ["obra_gruesa_e1"]),
            _t("obra_gruesa_e3", "Obra gruesa, casas 17 a 24", "obra_gruesa", [17, 24], "2026-12-01", "2027-03-15", True, ["obra_gruesa_e2"], 17, 12),
            _t("instalaciones_e1", "Instalaciones, casas 1 a 8", "instalaciones", [1, 8], "2026-06-15", "2026-10-15", False, ["obra_gruesa_e1"]),
            _t("instalaciones_e2", "Instalaciones, casas 9 a 16", "instalaciones", [9, 16], "2026-10-16", "2027-02-15", False, ["obra_gruesa_e2", "instalaciones_e1"], 52, 50),
            _t("instalaciones_e3", "Instalaciones, casas 17 a 24", "instalaciones", [17, 24], "2027-02-16", "2027-05-31", True, ["obra_gruesa_e3", "instalaciones_e2"]),
            _t("terminaciones_e1", "Terminaciones, casas 1 a 8", "terminaciones", [1, 8], "2026-08-15", "2026-12-12", False, ["instalaciones_e1"]),
            _t("terminaciones_e2", "Terminaciones, casas 9 a 16", "terminaciones", [9, 16], "2026-12-13", "2027-03-31", False, ["instalaciones_e2", "terminaciones_e1"], 5, 4),
            _t("terminaciones_e3", "Terminaciones, casas 17 a 24", "terminaciones", [17, 24], "2027-04-01", "2027-06-30", True, ["instalaciones_e3", "terminaciones_e2"]),
        ]},
}


# La grilla para «Describe tu obra»: otros tamaños, escalados desde los dos proyectos de arriba. Esos dos tamaños no se repiten aquí,
# y el de 14 pisos es el Edificio T3. Con 28 a 32 casas no queda ninguna tarea crítica en curso hoy y la regla del atraso no aplica: no están.
# Fuera por no pasar las pruebas sin ajustar nada: con 16 pisos a 60 días el rescate no conviene, sobre 24 pisos la peor caja cae fuera de lo que mira
# el agente de financiamiento, y sobre 60 casas el atraso no crece con el plazo de pago.
GRILLA = {"edificio": ("seis-pisos", (4, 8, 10, 12, 18, 20, 24)), "casas": ("casas", (6, 12, 18, 36, 48, 60))}
MESES_POR_UNIDAD = {"edificio": 1 / 2, "casas": 1 / 6}  # un mes más de obra cada 2 pisos o cada 6 casas


def _estirar(perfil, meses):
    """El mismo reparto del trabajo en otra cantidad de meses."""
    suma, acumulado = 0, [0]
    for x in perfil:
        suma += x
        acumulado.append(suma)

    def hasta(x):
        i = min(int(x), len(perfil) - 1)
        return acumulado[i] + perfil[i] * (x - i)
    cortes = [hasta(m * len(perfil) / meses) for m in range(meses + 1)]
    return [round(b - a, 3) for a, b in zip(cortes, cortes[1:])]


def escalar(tipo, tamano):
    """Un proyecto de otro tamaño. La regla: contrato, caja inicial y línea crecen en proporción al tamaño; el presupuesto en % no cambia;
    la obra dura un mes más cada 2 pisos o cada 6 casas; el programa se estira lo mismo, y hoy lleva los mismos días de atraso."""
    x = PROYECTOS[GRILLA[tipo][0]]
    k, meses = tamano / x["pisos"], x["meses"] + round((tamano - x["pisos"]) * MESES_POR_UNIDAD[tipo])
    partio, hoy = date(2026, 3, 1), date.fromisoformat(HOY)
    largo = lambda m: (date(2026 + (2 + m) // 12, (2 + m) % 12 + 1, 1) - partio).days  # desde marzo de 2026, en meses completos
    mover = lambda f, dias: partio + timedelta(days=round(((f - partio).days + dias) * largo(meses) / largo(x["meses"])) - dias)  # el término de una tarea sigue siendo el día antes de la que viene
    unidad, corte = ("pisos {} al {}", {3: tamano // 2, 6: tamano}) if tipo == "edificio" else ("casas {} a {}", {n: n * tamano // 24 for n in (8, 16, 24)})
    tareas = []
    for t in x["tareas"]:
        a, b = t["pisos"]
        pisos = [corte.get(a - 1, 0) + 1, corte[b]]
        inicio, termino = mover(date.fromisoformat(t["inicio"]), 0), mover(date.fromisoformat(t["termino"]), 1)
        plazo, programado = (termino - inicio).days + 1, None
        if inicio < date.fromisoformat(MEDIDO) and termino >= hoy:
            programado = round((date.fromisoformat(MEDIDO) - inicio).days / plazo * 100, 1)
        real = None if programado is None else max(0, round(programado - ATRASO_HOY / plazo * 100 - 0.1, 1))
        tareas.append(_t(t["id"], f"{t['nombre'].split(',')[0]}, {unidad.format(*pisos)}", t["partida"], pisos, inicio.isoformat(), termino.isoformat(), t["critica"], t["depende"], programado, real))
    p = {**x["parametros"], **{c: round(x["parametros"][c] * k) for c in ("contrato_uf", "caja_constructora_uf", "unidades")}}
    return {"nombre": f"Edificio de {tamano} pisos" if tipo == "edificio" else f"Conjunto de {tamano} casas", "tipo": tipo, "pisos": tamano, "meses": meses, "parametros": p,
            "perfil": {c: _estirar(v, meses) for c, v in x["perfil"].items()}, "linea": {**x["linea"], "cupo_clp": round(x["linea"]["cupo_clp"] * k)}, "tareas": tareas, "escala": GRILLA[tipo][0]}


ATRASO_HOY = 4  # días que ya traen las obras de la grilla


def proyecto(id):
    """El proyecto por su clave: «seis-pisos», «casas», uno de la grilla, como «edificio-10», o uno de obras_3d, como «puente»."""
    if id in obras_3d.OBRAS:
        return obras_3d.proyecto(id)
    if id in PROYECTOS:
        return PROYECTOS[id]
    tipo, tamano = id.rsplit("-", 1)
    return escalar(tipo, int(tamano))


OTRAS = list(obras_3d.OBRAS)  # con partidas propias
CLAVES = [f"{tipo}-{n}" for tipo, (_, tamanos) in GRILLA.items() for n in tamanos]


def _tipo(concepto, entra):
    """El tipo de cada pago de la constructora, igual que en modelo/exportar.py."""
    if "retención" in concepto:
        return "retencion"
    fijo = {"Sueldos": "mano_obra", "IVA": "iva", "Gastos generales": "gastos_generales", "Multa por atraso": "multa"}
    return fijo.get(concepto) or ("materiales" if concepto.startswith("Materiales") else "estado_pago" if entra else "subcontratos")


def caja(id, nombre, supuestos, parametros=None, perfil=None, meses=18):
    """El proyecto de la constructora, en el formato del motor. Sin cambios entrega el del Edificio T3."""
    spec = importlib.util.spec_from_file_location(f"modelo_{id}", RAIZ / "modelo/edificio.py")
    modelo = importlib.util.module_from_spec(spec)  # una copia propia: no toca el modelo del T3
    spec.loader.exec_module(modelo)
    modelo.OBRA, modelo.PERFIL = meses, perfil or modelo.PERFIL
    sim, actual, por = modelo.simular(base={**modelo.HOY, **(parametros or {})}), modelo.HOY_MES - 1, defaultdict(lambda: defaultdict(float))
    for m, de, a, concepto, x in sim["pagos"]:
        if "constructora" in (de, a):
            por[(concepto, a == "constructora")][m] += x
    return {"id": id, "nombre": nombre, "rol": "constructora", "mes_inicio": "2026-03-01", "mes_actual": actual, "caja_inicial": round(sim["caja_inicial"]["constructora"], 2),
            "supuestos": supuestos,
            "partidas": [{"id": "".join(c if c.isalnum() else "_" for c in k.lower()) + ("_in" if entra else "_out"), "nombre": k, "sentido": "ingreso" if entra else "egreso",
                          "tipo": _tipo(k, entra), "flujo": [{"mes": m, "proyectado": round(x, 2), "real": round(x, 2) if m <= actual else None} for m, x in sorted(v.items())]}
                         for (k, entra), v in por.items()]}


def financiamiento(id, supuestos):
    """Lo que pide el agente de financiamiento para ese proyecto, con el pago pactado a 30 días."""
    x = proyecto(id)
    return {"fecha": HOY, "proyecto": caja(id, x["nombre"], supuestos, x["parametros"], x["perfil"], x["meses"]), "pago": {"dias_pactados": 30, "dias_avisados": 30},
            "linea_roja_clp": 0, "horizonte_meses": 10, "factoring": dict(FACTORING), "linea": dict(x["linea"])}
