"""Adaptador al motor de caja de Bunker, para los agentes que calculan caja. Único lugar donde los millones del motor pasan a pesos.

El motor redondea a un decimal de millón: los montos quedan con una precisión de $100.000.
"""
import copy
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
for carpeta in ("api", "motor", "agentes"):
    sys.path.insert(0, str(RAIZ / carpeta))

import acciones  # noqa: E402
import falta_caja  # noqa: E402

MILLON = 1_000_000
SEMANAS_MES = 4  # la convención del motor
DIAS_SEMANA = 7


def a_pesos(millones):
    return round(millones * MILLON)


def preparar(proyecto):
    """JSON trae los meses como lista; el motor los pide por número."""
    p = copy.deepcopy(proyecto)
    for x in p["partidas"]:
        x["flujo"] = {c["mes"]: c for c in x["flujo"]}
    return p


def fecha_de(p, mes):
    total = int(p["mes_inicio"][:4]) * 12 + int(p["mes_inicio"][5:7]) - 1 + mes - 1
    return date(total // 12, total % 12 + 1, 1)


def saldos(p):
    return [{"mes": m["mes"], "saldo_clp": a_pesos(m["saldo"])} for m in falta_caja.indicadores(p)["meses"] if not m["cerrado"]]


def atrasar(p, dias):
    """Los cobros por venir llegan `dias` más tarde."""
    falta_caja.exigir_futuro(p)
    return falta_caja.con_choques(p, {"pago_atrasado": dias / 30 * SEMANAS_MES} if dias else {})


def repartir(por_mes, mes, monto):
    """Suma `monto` en un mes con decimales: se reparte entre los dos meses vecinos, igual que los cobros del motor."""
    entero, resto = int(mes), mes - int(mes)
    for m, parte in ((entero, 1 - resto), (entero + 1, resto)):
        if parte:
            por_mes[m] = por_mes.get(m, 0) + monto * parte


def agregar(p, id, tipo, sentido, montos):
    """Una partida nueva, en millones por mes."""
    if montos:
        p["partidas"].append({"id": id, "nombre": id.replace("_", " ").capitalize(), "tipo": tipo, "sentido": sentido,
                              "flujo": {m: {"proyectado": v, "real": None} for m, v in montos.items()}})


def meses_de_cobro(p, horizonte):
    """Los meses del horizonte en que se espera cobrar un estado de pago."""
    hoy = p["mes_actual"]
    return sorted({m for x in p["partidas"] if x["tipo"] == "estado_pago" and x["sentido"] == "ingreso" for m in x["flujo"] if hoy < m <= hoy + horizonte})


def con_linea(p, tasa_pct, linea_roja_clp, horizonte):
    """(proyecto, deuda más alta, intereses, deuda al final) en pesos, dentro del horizonte. Gira lo justo para no cruzar la línea roja."""
    piso = linea_roja_clp / MILLON
    bajo = {**copy.deepcopy(p), "caja_inicial": p["caja_inicial"] - piso}  # el motor cuida el cero: se corre el piso
    nuevo = acciones.con_linea(bajo, tasa_pct)[0]
    nuevo["caja_inicial"] = p["caja_inicial"]
    flujo = lambda id, m: sum(x["flujo"].get(m, {"proyectado": 0})["proyectado"] for x in nuevo["partidas"] if x["id"].startswith(id))
    deuda = mayor = interes = 0
    for m in range(p["mes_actual"] + 1, p["mes_actual"] + horizonte + 1):
        deuda += flujo("linea_giro_", m) - flujo("linea_pago_", m)
        mayor, interes = max(mayor, deuda), interes + flujo("linea_interes_", m)
    return nuevo, a_pesos(mayor), a_pesos(interes), a_pesos(deuda)


def exceso_de_tasa(p, tasa_pct, deuda_clp):
    """Por qué esa tasa no se puede usar, o None si está dentro del máximo legal."""
    return acciones.exceso_de_tasa(tasa_pct, deuda_clp / MILLON, acciones._uf(p))


def proyectar(p, dias_de_mas=0, costo_clp=0, dias_atraso=0):
    """Saldo por mes, en pesos, con cobros más tarde, un costo puntual el mes próximo y la obra atrasada."""
    falta_caja.exigir_futuro(p)
    choques = {"pago_atrasado": dias_de_mas / 30 * SEMANAS_MES, "atraso_obra": dias_atraso / DIAS_SEMANA}
    nuevo = falta_caja.con_choques(p, {k: v for k, v in choques.items() if v})
    if costo_clp:
        nuevo["partidas"].append({"id": "costo_puntual", "nombre": "Costo puntual", "tipo": "materiales", "sentido": "egreso",
                                  "flujo": {p["mes_actual"] + 1: {"proyectado": costo_clp / MILLON, "real": None}}})
    return saldos(nuevo)


def recomendar(p, contratista, pactados, avisados):
    """La salida la elige el comparador del Consejero, sin IA. None si ninguna alcanza."""
    r = acciones.comparar(p, {"dias_pactados": pactados, "dias_pago": avisados}, contratista)
    return next((o for o in r["opciones"] if o["id"] == r["recomendada"]), None)
