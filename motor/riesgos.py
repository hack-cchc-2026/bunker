"""Cómo cada riesgo mueve la caja de una obra. Sin IA: solo reglas que se pueden revisar.

Una obra es un dict:
  contrato      monto total
  caja_inicial  saldo al partir
  semana_actual lo anterior ya ocurrió y ningún riesgo lo cambia
  semana_termino  término contractual de la obra
  movimientos   lista de {semana, tipo, monto}; monto > 0 entra, < 0 sale
Tipos que los riesgos reconocen: estado_pago, retencion, materiales, subcontratos,
mano_obra, gastos_generales. Los demás (por ejemplo, créditos) no se tocan.
"""
import json
from pathlib import Path

CATALOGO = json.loads(Path(__file__).with_name("riesgos.json").read_text(encoding="utf-8"))
SUP = CATALOGO["supuestos_generales"]
AVANCE = {"estado_pago", "retencion", "materiales", "subcontratos", "mano_obra"}
IDS = [r["id"] for r in CATALOGO["riesgos"]]


def aplicar(obra, choques):
    """Devuelve los movimientos con los riesgos aplicados. choques: {id_riesgo: valor}."""
    malos = set(choques) - set(IDS)
    if malos:
        raise ValueError(f"Riesgo desconocido: {sorted(malos)}")
    if any(v < 0 for v in choques.values()):
        raise ValueError("Los valores de riesgo no pueden ser negativos")
    hoy, contrato = obra["semana_actual"], obra["contrato"]
    atraso_obra = int(choques.get("atraso_obra", 0))
    # Venta lenta y pago atrasado golpean lo mismo (cuándo paga el mandante):
    # se toma el mayor, para no contar dos veces el mismo atraso.
    por_venta = round(choques.get("venta_lenta", 0) / 100 * SUP["semanas_atraso_por_100pct_brecha_venta"])
    atraso_cobro = max(por_venta, int(choques.get("pago_atrasado", 0)))
    alza = choques.get("alza_costos", 0) / 100
    garantia = choques.get("garantia_cobrada", 0) / 100

    salida = []
    for m in obra["movimientos"]:
        m = dict(m)
        if m["semana"] > hoy:
            if m["tipo"] in AVANCE:
                m["semana"] += atraso_obra
            if m["tipo"] in ("estado_pago", "retencion"):
                m["semana"] += atraso_cobro
            if m["tipo"] in ("materiales", "subcontratos"):
                m["monto"] *= 1 + alza
            if m["tipo"] == "retencion" and garantia:
                continue
        salida.append(m)

    fin = obra["semana_termino"]
    if atraso_obra:
        gg = [m["monto"] for m in obra["movimientos"] if m["tipo"] == "gastos_generales"]
        semanal = sum(gg) / fin
        salida += [{"semana": fin + i, "tipo": "gastos_generales", "monto": semanal}
                   for i in range(1, atraso_obra + 1)]
        pct = min(atraso_obra * 7 * SUP["multa_por_dia_pct_contrato"], SUP["tope_multa_pct_contrato"])
        salida.append({"semana": fin + atraso_obra, "tipo": "multa", "monto": -contrato * pct / 100})
    if garantia:
        salida.append({"semana": max(fin + atraso_obra, hoy + 1), "tipo": "garantia",
                       "monto": -contrato * garantia})
    return salida


def resumen(obra, choques=None):
    """Primera semana futura con caja negativa, peor saldo y saldo final."""
    movs = aplicar(obra, choques or {})
    por_semana = {}
    for m in movs:
        por_semana[m["semana"]] = por_semana.get(m["semana"], 0) + m["monto"]
    saldo, saldos = obra["caja_inicial"], {}
    for s in range(min(0, *por_semana), max(por_semana) + 1):
        saldo += por_semana.get(s, 0)
        saldos[s] = saldo
    futuro = {s: v for s, v in saldos.items() if s > obra["semana_actual"]}
    peor = min(futuro, key=futuro.get)
    return {
        "semana_sin_caja": next((s for s, v in futuro.items() if v < -1e-6), None),
        "semana_peor": peor,
        "saldo_peor": round(futuro[peor], 1),
        "saldo_final": round(saldo, 1),
    }


def tabla(obra):
    """Los 5 riesgos por nivel, con su impacto contra el caso base."""
    base = resumen(obra)
    filas = []
    for r in CATALOGO["riesgos"]:
        for nivel, valor in r["niveles"].items():
            res = resumen(obra, {r["id"]: valor})
            filas.append({"riesgo": r["id"], "nivel": nivel, "valor": valor, **res,
                          "impacto_peor": round(res["saldo_peor"] - base["saldo_peor"], 1),
                          "impacto_final": round(res["saldo_final"] - base["saldo_final"], 1)})
    return base, filas


def obra_prueba():
    """Obra mínima INVENTADA para probar el cálculo ($ millones, sin IVA). La oficial es la de T3."""
    contrato, meses = 3600, 12
    movs = [{"semana": 0, "tipo": "anticipo", "monto": contrato * 0.10}]
    for mes in range(1, meses + 1):
        s, ep = mes * 4, contrato / meses
        # Se descuenta 10 % por anticipo y 5 % de retención; paga 4 semanas después.
        movs.append({"semana": s + 4, "tipo": "estado_pago", "monto": ep * 0.85})
        movs += [{"semana": s + 2, "tipo": "materiales", "monto": -ep * 0.35},
                 {"semana": s + 2, "tipo": "subcontratos", "monto": -ep * 0.25},
                 {"semana": s, "tipo": "mano_obra", "monto": -ep * 0.22},
                 {"semana": s, "tipo": "gastos_generales", "monto": -ep * 0.10}]
    movs.append({"semana": 60, "tipo": "retencion", "monto": contrato * 0.05})
    return {"contrato": contrato, "caja_inicial": 100, "semana_actual": 16,
            "semana_termino": meses * 4, "movimientos": movs}


if __name__ == "__main__":
    base, filas = tabla(obra_prueba())
    print("Obra de prueba inventada, $ millones, sin IVA")
    print("Base:", base)
    print(f"{'riesgo':<17}{'nivel':<7}{'valor':>6}{'sin caja':>10}{'peor':>9}{'Δ peor':>9}{'Δ final':>9}")
    for f in filas:
        print(f"{f['riesgo']:<17}{f['nivel']:<7}{f['valor']:>6}{str(f['semana_sin_caja'] or '—'):>10}"
              f"{f['saldo_peor']:>9}{f['impacto_peor']:>9}{f['impacto_final']:>9}")
