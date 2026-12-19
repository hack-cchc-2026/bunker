"""T9: cuándo falta caja, cuánto y por qué. Une los riesgos (riesgos.py) con el motor de api/cierre.py.

Recibe un proyecto en el formato de api/cierre.py y no lo modifica. Trabaja por mes,
porque así vienen las partidas; un atraso de 3 semanas mueve 3/4 del monto al mes siguiente.
"""
import copy
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
from cierre import indicadores, monto  # noqa: E402
from riesgos import ACTIVOS, CATALOGO, ROLES, SEMANAS_MES, aplicar, choques_desde, rol_de  # noqa: E402

NOMBRES = {r["id"]: r["nombre"] for r in CATALOGO["riesgos"]}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def exigir_futuro(p):
    """Todas las funciones públicas avisan igual si no queda nada por proyectar."""
    if p["mes_actual"] >= max((m for x in p["partidas"] for m in x["flujo"]), default=0):
        raise ValueError("El proyecto no tiene meses por proyectar")


def _a_obra(p):
    """Partidas por mes -> movimientos por semana, como los pide riesgos.py."""
    rol = rol_de(p)
    movs = [{"semana": m * SEMANAS_MES, "tipo": x["tipo"], "partida": x["id"],
             "monto": monto(c) * (1 if x["sentido"] == "ingreso" else -1)}
            for x in p["partidas"] for m, c in x["flujo"].items()]
    contrato = {"construccion"} if rol == "inmobiliaria" else {"estado_pago", "retencion", "anticipo"}
    cobra = rol != "inmobiliaria"  # la inmobiliaria paga el contrato; los demás lo cobran
    obra = {"construccion"} if rol == "inmobiliaria" else {"mano_obra"}
    semanas = [m["semana"] for m in movs if m["tipo"] in obra]
    if not semanas:
        raise ValueError(f"El proyecto no tiene partidas de tipo {sorted(obra)}: no se sabe cuándo es la obra")
    return {"rol": rol, "contrato": sum(abs(m["monto"]) for m in movs if m["tipo"] in contrato and (m["monto"] > 0) == cobra),
            "caja_inicial": p["caja_inicial"], "semana_actual": p["mes_actual"] * SEMANAS_MES,
            "semana_inicio": min(semanas) - SEMANAS_MES, "semana_termino": max(semanas), "movimientos": movs}


def con_riesgos(p, variables):
    """Copia del proyecto con las partidas futuras movidas por los riesgos."""
    return con_choques(p, choques_desde(_a_obra(p), variables))


def con_choques(p, choques):
    """Igual, pero con el tamaño del riesgo ya dado: {"pago_atrasado": 4} son 4 semanas."""
    obra = _a_obra(p)
    nuevo, hoy = copy.deepcopy(p), p["mes_actual"]
    por_id = {x["id"]: x for x in nuevo["partidas"]}
    for x in nuevo["partidas"]:
        x["flujo"] = {m: c for m, c in x["flujo"].items() if m <= hoy}
    for m in aplicar(obra, choques):
        if m["semana"] <= obra["semana_actual"]:  # ya ocurrió: riesgos.py no lo cambia
            continue
        pid = m.get("partida") or f"riesgo_{m['tipo']}"
        if pid not in por_id:
            por_id[pid] = {"id": pid, "nombre": f"{m['tipo'].replace('_', ' ').capitalize()} por riesgo",
                           "tipo": m["tipo"], "sentido": "ingreso" if m["monto"] > 0 else "egreso", "flujo": {}}
            nuevo["partidas"].append(por_id[pid])
        pos = m["semana"] / SEMANAS_MES
        mes, resto = math.floor(pos), pos - math.floor(pos)
        for destino, parte in ((mes, 1 - resto), (mes + 1, resto)):
            destino = max(destino, hoy + 1)  # un mes cerrado no se toca
            if parte:
                c = por_id[pid]["flujo"].setdefault(destino, {"proyectado": 0, "real": None})
                c["proyectado"] += abs(m["monto"]) * parte
    return nuevo


def fecha(p, mes):
    """'diciembre de 2026' para el mes 10 de un proyecto que partió en marzo de 2026."""
    anio, inicio = map(int, str(p["mes_inicio"])[:7].split("-"))
    total = inicio - 1 + mes - 1
    return f"{MESES[total % 12]} de {anio + total // 12}"


def _corto(p, ind):
    falta = ind["mes_sin_caja"]
    return {"mes_sin_caja": falta, "fecha_sin_caja": falta and fecha(p, falta),
            "falta_maxima": round(max(0, -ind["saldo_peor"]), 1), "mes_peor": ind["mes_peor"],
            "saldo_peor": ind["saldo_peor"], "saldo_final": ind["saldo_final"]}


def diagnostico(p, variables):
    """Caja como estaba proyectada, caja con lo que pasa hoy, y cuánto aporta cada causa.

    El aporte de cada causa se mide sola contra lo proyectado. No suman el total:
    los riesgos se potencian o se tapan entre ellos.
    """
    exigir_futuro(p)
    choques_desde(_a_obra(p), variables)  # valida antes de calcular
    base = indicadores(p)
    causas = []
    for k, v in variables.items():
        ind = indicadores(con_riesgos(p, {k: v}))
        causas.append({"riesgo": k, "nombre": NOMBRES[k], "supuesto": v["supuesto"],
                       "actual": v["actual"], **_corto(p, ind),
                       "empeora_en": round(max(0, base["saldo_peor"] - ind["saldo_peor"]), 1)})
    causas.sort(key=lambda c: -c["empeora_en"])
    hoy = _corto(p, indicadores(con_riesgos(p, variables)))
    principal = causas[0] if causas and causas[0]["empeora_en"] > 0 else None
    if hoy["mes_sin_caja"]:
        falta = hoy["falta_maxima"]
        miles = f"{falta:,.0f}".replace(",", ".") if falta >= 10 else f"{falta:.1f}".replace(".", ",")
        msg = (f"En {hoy['fecha_sin_caja']} falta caja. En el peor mes, {fecha(p, hoy['mes_peor'])}, "
               f"faltan ${miles} millones.")
        if principal:
            msg += f" La causa que más pesa: {principal['nombre'].lower()}."
    else:
        msg = "Con los datos de hoy, la caja alcanza en todos los meses que quedan."
    return {"proyectado": _corto(p, base), "hoy": hoy, "causa_principal": principal and principal["riesgo"],
            "causas": causas, "mensaje": msg}


def escenarios(p):
    """T14: caja normal, mala y muy mala. En cada una, qué pesa cada riesgo por separado."""
    exigir_futuro(p)
    # Los cobros de la inmobiliaria son ventas, y ese tema quedó fuera: ahí no se atrasa el cobro.
    omite = {"pago_atrasado"} if "ventas" in ROLES[rol_de(p)]["cobros"] else set()
    base, salida = indicadores(p), []
    for nombre in ("normal", "malo", "muy_malo"):
        choques = {k: v for k, v in CATALOGO["escenarios"][nombre].items() if k not in omite}
        causas = [{"riesgo": k, "nombre": NOMBRES[k], "valor": v,
                   "empeora_en": round(max(0, base["saldo_peor"] - indicadores(con_choques(p, {k: v}))["saldo_peor"]), 1)}
                  for k, v in choques.items()]
        salida.append({"escenario": nombre, **_corto(p, indicadores(con_choques(p, choques))),
                       "causas": sorted(causas, key=lambda c: -c["empeora_en"])})
    return salida


if __name__ == "__main__":
    import json
    crudo = json.loads((Path(__file__).resolve().parents[1] / "api" / "ejemplo.json").read_text(encoding="utf-8"))
    variables = {r["id"]: r["variable_ejemplo"] for r in ACTIVOS}
    print("Datos inventados, $ millones")
    for p in crudo:
        for x in p["partidas"]:
            x["flujo"] = {c["mes"]: c for c in x["flujo"]}
        d = diagnostico(p, variables)
        print(f"\n{p['nombre']} ({p['rol']})\n  Proyectado: {d['proyectado']}\n  {d['mensaje']}")
        for c in d["causas"]:
            print(f"  - {c['nombre']:<17} {c['supuesto']:>4} -> {c['actual']:<4} empeora {c['empeora_en']:>8}"
                  f"   falta desde: {c['fecha_sin_caja'] or 'no falta'}")
        print("  Escenarios:")
        for e in escenarios(p):
            print(f"  - {e['escenario']:<9} falta desde: {e['fecha_sin_caja'] or 'no falta':<19} "
                  f"máximo: {e['falta_maxima']:>7}  final: {e['saldo_final']:>7}  "
                  + ", ".join(f"{c['nombre']} {c['empeora_en']}" for c in e["causas"]))
