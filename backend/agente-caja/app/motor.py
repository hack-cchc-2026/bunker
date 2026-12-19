"""Adaptador al motor de caja de Bunker. Único lugar donde los millones del motor pasan a pesos.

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


def proyectar(p, dias_de_mas=0, costo_clp=0, dias_atraso=0):
    """Saldo por mes, en pesos, con cobros más tarde, un costo puntual el mes próximo y la obra atrasada."""
    falta_caja.exigir_futuro(p)
    choques = {"pago_atrasado": dias_de_mas / 30 * SEMANAS_MES, "atraso_obra": dias_atraso / DIAS_SEMANA}
    nuevo = falta_caja.con_choques(p, {k: v for k, v in choques.items() if v})
    if costo_clp:
        nuevo["partidas"].append({"id": "costo_puntual", "nombre": "Costo puntual", "tipo": "materiales", "sentido": "egreso",
                                  "flujo": {p["mes_actual"] + 1: {"proyectado": costo_clp / MILLON, "real": None}}})
    return [{"mes": m["mes"], "saldo_clp": a_pesos(m["saldo"])} for m in falta_caja.indicadores(nuevo)["meses"] if not m["cerrado"]]


def recomendar(p, contratista, pactados, avisados):
    """La salida la elige el comparador del Consejero, sin IA. None si ninguna alcanza."""
    r = acciones.comparar(p, {"dias_pactados": pactados, "dias_pago": avisados}, contratista)
    return next((o for o in r["opciones"] if o["id"] == r["recomendada"]), None)
