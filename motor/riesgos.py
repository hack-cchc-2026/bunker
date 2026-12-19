"""Cómo cada riesgo mueve la caja. Sin IA: solo reglas que se pueden revisar.

Un proyecto es un dict:
  rol             constructora (por defecto), contratista o inmobiliaria
  contrato        monto total del contrato de obra
  caja_inicial    saldo al partir
  semana_actual   lo anterior ya ocurrió y ningún riesgo lo cambia
  semana_inicio   partida de la obra (0 si no viene)
  semana_termino  término contractual de la obra
  movimientos     lista de {semana, tipo, monto}; monto > 0 entra, < 0 sale
Qué tipos mueve cada riesgo según el rol está en riesgos.json, en "roles".
Los tipos que no aparecen ahí (por ejemplo, créditos) no se tocan.
"""
import json
import math
from pathlib import Path

CATALOGO = json.loads(Path(__file__).with_name("riesgos.json").read_text(encoding="utf-8"))
SUP = CATALOGO["supuestos_generales"]
ROLES = CATALOGO["roles"]
SEMANAS_MES = 4  # simplificación: 13 meses de 4 semanas al año
IDS = [r["id"] for r in CATALOGO["riesgos"]]
# Los que se muestran. Venta lenta está apagada en riesgos.json ("activo": false).
ACTIVOS = [r for r in CATALOGO["riesgos"] if r.get("activo", True)]


def numero(valor, nombre):
    """Rechaza con un mensaje claro lo que no sea un número normal (texto, vacío, NaN, infinito)."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ValueError(f"{nombre}: se esperaba un número y llegó {valor!r}")
    return valor


def rol_de(p):
    rol = p.get("rol", "constructora")
    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol!r}. Usa uno de {sorted(ROLES)}")
    return rol


def choques_desde(obra, variables):
    """Convierte {id: {supuesto, actual}} en el tamaño de cada riesgo. Si va mejor que lo supuesto, es 0."""
    c = {}
    if not isinstance(variables, dict):
        raise ValueError("Las variables deben venir como {riesgo: {supuesto, actual}}")
    for k, v in variables.items():
        if not isinstance(v, dict) or not {"supuesto", "actual"} <= set(v):
            raise ValueError(f"{k}: faltan los valores supuesto y actual")
        sup, act = numero(v["supuesto"], k), numero(v["actual"], k)
        if k in ("venta_lenta", "alza_costos", "atraso_obra") and sup <= 0:
            raise ValueError(f"{k}: el valor supuesto debe ser mayor que 0")
        if k == "venta_lenta":
            x = (sup - act) / sup * 100
        elif k == "pago_atrasado":
            x = (act - sup) / 30 * SEMANAS_MES  # 30 días son un mes completo
        elif k == "alza_costos":
            x = (act / sup - 1) * 100
        elif k == "atraso_obra":
            corridas = obra["semana_actual"] - obra.get("semana_inicio", 0)
            if corridas <= 0 and act < sup:
                raise ValueError("La obra aún no parte: no se puede medir su atraso")
            # Puntos de avance que faltan, al ritmo semanal programado hasta hoy
            x = math.ceil(round((sup - act) / (sup / corridas), 6)) if corridas > 0 else 0
        elif k == "garantia_cobrada":
            x = act - sup
        else:
            raise ValueError(f"Variable desconocida: {k}")
        c[k] = max(0, round(x, 6))
    return c


def _alargar(movimientos, tipo, semanas, hoy):
    """El gasto sigue corriendo, a su promedio semanal, después del último previsto (o de hoy, si ya pasó)."""
    gasto = {}
    for m in movimientos:
        if m["tipo"] == tipo:
            gasto[m["semana"]] = gasto.get(m["semana"], 0) + m["monto"]
    if not gasto:
        return []
    semanal = sum(gasto.values()) / (max(gasto) - min(gasto) + SEMANAS_MES)
    desde = max(max(gasto), hoy)
    return [{"semana": desde + i, "tipo": tipo, "monto": semanal * min(1, semanas - i + 1)}
            for i in range(1, math.ceil(semanas) + 1)]


def aplicar(obra, choques):
    """Devuelve los movimientos con los riesgos aplicados. choques: {id_riesgo: valor}."""
    malos = set(choques) - set(IDS)
    if malos:
        raise ValueError(f"Riesgo desconocido: {sorted(malos)}")
    if any(numero(v, k) < 0 for k, v in choques.items()):
        raise ValueError("Los valores de riesgo no pueden ser negativos")
    rol = ROLES[rol_de(obra)]
    hoy, contrato, fin = obra["semana_actual"], obra["contrato"], obra["semana_termino"]
    atraso_obra = choques.get("atraso_obra", 0)
    atraso_cobro = choques.get("pago_atrasado", 0)
    brecha = choques.get("venta_lenta", 0) / 100
    if brecha >= 1:
        raise ValueError("Con 100 % de brecha no hay ventas: el caso no se puede proyectar")
    estira = rol["venta_lenta"] == "estira_ventas"
    if not estira:
        # Para quien cobra por avance, venta lenta y pago atrasado golpean lo mismo:
        # se toma el mayor, para no contar dos veces el mismo atraso.
        atraso_cobro = max(atraso_cobro, round(brecha * SUP["semanas_atraso_por_100pct_brecha_venta"]))
    alza = choques.get("alza_costos", 0) / 100
    garantia = choques.get("garantia_cobrada", 0) / 100

    salida = []
    for m in obra["movimientos"]:
        m = dict(m)
        if m["semana"] > hoy:
            # El crédito de construcción se paga con las escrituras: se mueve con ellas (supuesto)
            paga_credito = estira and m["tipo"] == "credito" and m["monto"] < 0
            if estira and (m["tipo"] == "ventas" or paga_credito):
                # Vender más lento estira en el tiempo las ventas que faltan
                m["semana"] = hoy + math.ceil(round((m["semana"] - hoy) / (1 - brecha), 6))
            if m["tipo"] in rol["avance"]:
                m["semana"] += atraso_obra
            if (m["tipo"] in rol["cobros"] and m["monto"] > 0) or paga_credito:
                m["semana"] += atraso_cobro
            if m["tipo"] in rol["precio"]:
                m["monto"] *= 1 + alza
            if m["tipo"] == "retencion" and m["monto"] > 0 and garantia:
                continue
        salida.append(m)

    # Lo que cuesta cada semana extra: gastos generales, y en la inmobiliaria también intereses,
    # que corren hasta la última venta.
    extra = atraso_obra
    if estira:
        ultima = lambda ms: max((m["semana"] for m in ms if m["tipo"] == "ventas"), default=0)
        extra = max(extra, ultima(salida) - ultima(obra["movimientos"]))
    for tipo in rol.get("sigue_a_ventas", ["gastos_generales"]):
        salida += _alargar(obra["movimientos"], tipo, extra, hoy)
    if atraso_obra and rol["multa"]:
        pct = min(atraso_obra * 7 * SUP["multa_por_dia_pct_contrato"], SUP["tope_multa_pct_contrato"])
        salida.append({"semana": max(fin, hoy) + atraso_obra, "tipo": "multa", "monto": rol["multa"] * contrato * pct / 100})
    if garantia:
        salida.append({"semana": max(fin, hoy) + max(atraso_obra, 1 if hoy >= fin else 0), "tipo": "garantia",
                       "monto": rol["garantia"] * contrato * garantia})
    return salida


def por_mes(movimientos):
    meses = {}
    for m in movimientos:
        k = max(1, math.ceil(m["semana"] / SEMANAS_MES))
        meses[k] = meses.get(k, 0) + m["monto"]
    return meses


def evaluar_variables(obra, variables):
    """Por variable: supuesto, actual, tamaño del riesgo, efecto en la caja de cada mes y caja resultante."""
    base, filas = por_mes(obra["movimientos"]), []
    for k, v in variables.items():
        c = choques_desde(obra, {k: v})
        nuevo = por_mes(aplicar(obra, c))
        efecto = {m: round(nuevo.get(m, 0) - base.get(m, 0), 1) for m in sorted(set(base) | set(nuevo))}
        filas.append({"variable": k, "supuesto": v["supuesto"], "actual": v["actual"], "riesgo": c[k],
                      "efecto_por_mes": {m: e for m, e in efecto.items() if e}, **resumen(obra, c)})
    return {"base": resumen(obra), "variables": filas,
            "todas_juntas": resumen(obra, choques_desde(obra, variables))}


def resumen(obra, choques=None):
    """Primera semana futura con caja negativa, peor saldo y saldo final."""
    movs = aplicar(obra, choques or {})
    por_semana = {}
    for m in movs:
        k = math.ceil(m["semana"])  # un atraso puede traer fracciones de semana
        por_semana[k] = por_semana.get(k, 0) + m["monto"]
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


def proyecto_prueba(rol):
    """El mismo edificio INVENTADO visto por cada rol ($ millones, sin IVA)."""
    if rol == "constructora":
        return {"rol": rol, **obra_prueba()}
    movs = []
    if rol == "contratista":  # un subcontrato de 900 (25 % de la obra)
        for mes in range(1, 13):
            s = mes * 4
            movs += [{"semana": s + 4, "tipo": "estado_pago", "monto": 75 * 0.95},
                     {"semana": s, "tipo": "materiales", "monto": -75 * 0.40},
                     {"semana": s, "tipo": "mano_obra", "monto": -75 * 0.42},
                     {"semana": s, "tipo": "gastos_generales", "monto": -75 * 0.08}]
        movs.append({"semana": 60, "tipo": "retencion", "monto": 45})
        return {"rol": rol, "contrato": 900, "caja_inicial": 80, "semana_actual": 16,
                "semana_termino": 48, "movimientos": movs}
    if rol != "inmobiliaria":
        raise ValueError(f"Rol desconocido: {rol}")
    for mes in range(1, 13):
        movs += [{"semana": mes * 4, "tipo": "construccion", "monto": -300},
                 {"semana": mes * 4, "tipo": "costos_directos", "monto": -40},
                 {"semana": mes * 4, "tipo": "gastos_generales", "monto": -20},
                 {"semana": mes * 4, "tipo": "ventas", "monto": 75}]  # pies y cuotas de promesas
    movs += [{"semana": 48 + 4 * i, "tipo": "ventas", "monto": 750} for i in range(1, 7)]  # escrituras
    movs += [{"semana": 4 * i, "tipo": "credito", "monto": 240} for i in range(1, 13)]
    movs.append({"semana": 76, "tipo": "credito", "monto": -240 * 12 * 1.06})
    return {"rol": rol, "contrato": 3600, "caja_inicial": 700, "semana_actual": 16,
            "semana_termino": 48, "movimientos": movs}


if __name__ == "__main__":
    ejemplo = {r["id"]: r["variable_ejemplo"] for r in ACTIVOS}
    print("Edificio inventado, $ millones, sin IVA. Semana sin caja y peor saldo futuro.")
    for rol in ROLES:
        ev = evaluar_variables(proyecto_prueba(rol), ejemplo)
        print(f"\n{rol.upper()}")
        print(f"  {'variable':<18}{'supuesto':>9}{'actual':>8}{'sin caja':>10}{'peor':>10}{'final':>10}")
        filas = [{"variable": "base", "supuesto": "", "actual": "", **ev["base"]}, *ev["variables"],
                 {"variable": "todas juntas", "supuesto": "", "actual": "", **ev["todas_juntas"]}]
        for f in filas:
            print(f"  {f['variable']:<18}{f['supuesto']:>9}{f['actual']:>8}"
                  f"{str(f['semana_sin_caja'] or '—'):>10}{f['saldo_peor']:>10}{f['saldo_final']:>10}")
