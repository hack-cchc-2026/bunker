"""T24: prueba el motor con otra obra, un cuartel de bomberos con montos reales de dos ofertas públicas.

Real: costo directo, gastos generales, utilidad y cobro neto de cada mes, según el plan al ofertar.
Supuesto nuestro: SUPUESTOS. No hay caja real de esta obra, así que NO mide si el motor acierta el
futuro; mide si cuadra con lo declarado, si respeta sus reglas y cuánto depende de los supuestos.
"""
import json
from pathlib import Path

from falta_caja import con_choques, escenarios, indicadores
from macro import VARIABLES, escenarios as escenarios_macro

CUARTEL = json.loads(Path(__file__).with_name("cuartel.json").read_text(encoding="utf-8"))
SUPUESTOS = {"materiales": 0.45, "mano_obra": 0.35, "subcontratos": 0.20,  # reparto del costo directo
             "retencion": 0.05, "meses_de_pago": 1, "caja_inicial": 0.10,  # caja: parte del contrato
             "mes_actual": 2, "mes_inicio": "2027-01-01"}


def proyecto(oferta, **cambios):
    """Una oferta en el formato de api/cierre.py, en millones de pesos."""
    if oferta not in CUARTEL["ofertas"] or set(cambios) - set(SUPUESTOS):
        raise ValueError(f"Oferta o supuesto desconocido: {oferta}, {sorted(cambios)}")
    s = {**SUPUESTOS, **cambios}
    if abs(s["materiales"] + s["mano_obra"] + s["subcontratos"] - 1) > 1e-9:
        raise ValueError("El reparto del costo directo debe sumar 1")
    meses = CUARTEL["ofertas"][oferta]
    contrato, fin = sum(m["neto"] for m in meses) / 1e6, meses[-1]["mes"]
    flujos = {t: {} for t in ("estado_pago", "retencion", "materiales", "mano_obra", "subcontratos", "gastos_generales")}
    for m in meses:
        flujos["estado_pago"][m["mes"] + s["meses_de_pago"]] = m["neto"] / 1e6 * (1 - s["retencion"])
        flujos["gastos_generales"][m["mes"]] = m["gastos_generales"] / 1e6
        for t in ("materiales", "mano_obra", "subcontratos"):
            flujos[t][m["mes"]] = m["costo_directo"] / 1e6 * s[t]
    if s["retencion"]:
        flujos["retencion"][fin + s["meses_de_pago"] + 1] = contrato * s["retencion"]
    return {"id": f"cuartel-{oferta.lower()}", "nombre": f"Cuartel, oferta {oferta}", "rol": "constructora",
            "mes_inicio": s["mes_inicio"], "mes_actual": s["mes_actual"], "caja_inicial": contrato * s["caja_inicial"],
            # No sabemos con qué dólar o UF se ofertó: se parte de los valores de hoy
            "supuestos": [{"id": k, "valor": v["valor_hoy"]} for k, v in VARIABLES.items()], "partidas": [
                {"id": t, "nombre": t.replace("_", " ").capitalize(), "tipo": t,
                 "sentido": "ingreso" if t in ("estado_pago", "retencion") else "egreso",
                 "flujo": {m: {"proyectado": v, "real": None} for m, v in f.items()}}
                for t, f in flujos.items() if f]}


def error_de_cuadratura(oferta):
    """Diferencia en pesos entre lo que cargó el motor y lo que declaró la empresa."""
    p, d = proyecto(oferta), CUARTEL["ofertas"][oferta]
    ind = indicadores(p)
    return {"cobros": round(ind["ingresos"] * 1e6 - sum(m["neto"] for m in d)),
            "costos": round(ind["egresos"] * 1e6 - sum(m["costo_directo"] + m["gastos_generales"] for m in d)),
            "utilidad": round((ind["saldo_final"] - p["caja_inicial"]) * 1e6 - sum(m["utilidad"] for m in d))}


def sensibilidad(oferta):
    """Cuánto cambia el peor saldo del escenario malo si nos equivocamos en cada supuesto."""
    choques = {"pago_atrasado": 4, "alza_costos": 8, "atraso_obra": 6}
    peor = lambda **c: indicadores(con_choques(proyecto(oferta, **c), choques))["saldo_peor"]
    base = peor()
    pruebas = {
        "Pagan en 2 meses, no en 1": {"meses_de_pago": 2},
        "Caja inicial de 5 %, no 10 %": {"caja_inicial": 0.05},
        "Retención de 10 %, no 5 %": {"retencion": 0.10},
        "Más materiales (55/25/20)": {"materiales": 0.55, "mano_obra": 0.25},
    }
    return base, {k: round(peor(**c) - base, 1) for k, c in pruebas.items()}


if __name__ == "__main__":
    print(CUARTEL["fuente"])
    for o in CUARTEL["ofertas"]:
        p = proyecto(o)
        print(f"\nOFERTA {o}: contrato {sum(m['neto'] for m in CUARTEL['ofertas'][o]) / 1e6:.1f}, "
              f"caja inicial {p['caja_inicial']:.1f} (millones)")
        print("  Error contra lo declarado, en pesos:", error_de_cuadratura(o))
        for e in escenarios(p):
            print(f"  Riesgos  {e['escenario']:<9} falta máxima {e['falta_maxima']:>6}  desde {e['fecha_sin_caja'] or 'no falta':<18}"
                  f" final {e['saldo_final']:>7}")
        for e in escenarios_macro(p):
            print(f"  Economía {e['escenario']:<9} falta máxima {e['falta_maxima']:>6}  desde {e['fecha_sin_caja'] or 'no falta':<18}"
                  f" final {e['saldo_final']:>7}")
        base, s = sensibilidad(o)
        print(f"  Peor saldo en el escenario malo: {base}. Si el supuesto fuera otro, cambia en:")
        for k, v in s.items():
            print(f"    {k:<32}{v:>8}")
