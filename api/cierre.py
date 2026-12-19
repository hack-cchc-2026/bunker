"""Cierre de mes e indicadores de caja. Sin IA ni base de datos: solo reglas revisables.

Un proyecto es un dict: mes_actual (último mes cerrado), caja_inicial y partidas.
Cada partida: id, nombre, sentido (ingreso|egreso), tipo y flujo {mes: {proyectado, real}}.
Los montos son siempre positivos; el signo lo da `sentido`.
"""
import copy
from itertools import accumulate

# Mueven la caja, pero no son resultado del proyecto: fuera de TIR y ROI.
FINANCIAMIENTO = {"credito", "aporte"}
# Desde qué desvío el agente pregunta (supuesto del equipo, por validar).
UMBRAL_PCT, UMBRAL_MONTO = 5, 5
REGLAS = {
    "menos": ("redistribuir", "siguiente", "quitar"),
    "mas": ("sumar", "descontar"),
}


def monto(celda):
    return celda["proyectado"] if celda.get("real") is None else celda["real"]


def flujo_mensual(proyecto, operacional=False):
    """Neto por mes, desde el mes 1 y sin huecos."""
    fin = max((m for p in proyecto["partidas"] for m in p["flujo"]), default=0)
    neto = {m: 0.0 for m in range(1, fin + 1)}
    for p in proyecto["partidas"]:
        if operacional and p["tipo"] in FINANCIAMIENTO:
            continue
        signo = 1 if p["sentido"] == "ingreso" else -1
        for m, c in p["flujo"].items():
            neto[m] += signo * monto(c)
    return neto


def tir_anual(flujos, decimales=1):
    """TIR anual en %, o None si no existe o no es única.

    Con más de un cambio de signo (por ejemplo, IVA que se paga al final) vale el criterio de Norstrom:
    si lo acumulado parte negativo, cambia de signo una sola vez y termina positivo, hay una única TIR positiva.
    """
    def signos(serie):
        s = [x > 0 for x in serie if abs(x) > 1e-9]
        return [a for a, b in zip(s, s[1:] + [None]) if a != b]  # sin repetidos seguidos
    bajo, alto = -0.5, 1.0
    if len(signos(flujos)) != 2:
        if signos(accumulate(flujos)) != [False, True]:
            return None
        bajo = 0.0
    van = lambda r: sum(f / (1 + r) ** i for i, f in enumerate(flujos))
    if van(bajo) * van(alto) > 0:
        return None
    for _ in range(100):
        medio = (bajo + alto) / 2
        if van(bajo) * van(medio) <= 0:
            alto = medio
        else:
            bajo = medio
    return round(((1 + medio) ** 12 - 1) * 100, decimales)


def indicadores(proyecto):
    saldo, saldos = proyecto["caja_inicial"], []
    for m, neto in flujo_mensual(proyecto).items():
        saldo += neto
        saldos.append({"mes": m, "neto": round(neto, 1), "saldo": round(saldo, 1),
                       "cerrado": m <= proyecto["mes_actual"]})
    futuro = [s for s in saldos if not s["cerrado"]]
    peor = min(futuro, key=lambda s: s["saldo"], default=None)
    tot = {"ingreso": 0.0, "egreso": 0.0}
    for p in proyecto["partidas"]:
        if p["tipo"] not in FINANCIAMIENTO:
            tot[p["sentido"]] += sum(monto(c) for c in p["flujo"].values())
    return {
        "mes_sin_caja": next((s["mes"] for s in futuro if s["saldo"] < 0), None),
        "mes_peor": peor and peor["mes"], "saldo_peor": peor and peor["saldo"],
        "saldo_final": saldos[-1]["saldo"] if saldos else proyecto["caja_inicial"],
        "ingresos": round(tot["ingreso"], 1), "egresos": round(tot["egreso"], 1),
        "roi_pct": round((tot["ingreso"] / tot["egreso"] - 1) * 100, 1) if tot["egreso"] else None,
        "tir_anual_pct": tir_anual(list(flujo_mensual(proyecto, operacional=True).values())),
        "meses": saldos,
    }


def cerrar_mes(proyecto, reales, decisiones=None):
    """Propone el cierre del mes siguiente. No modifica `proyecto` ni guarda nada.

    reales: {partida: monto}. Debe traer todas las partidas con monto proyectado en el mes:
    un dato que falta es un error, no un cero.
    decisiones: {partida: regla}. Sin decisión se usa la regla por defecto y se pregunta.
    """
    decisiones = decisiones or {}
    nuevo, mes = copy.deepcopy(proyecto), proyecto["mes_actual"] + 1
    por_id = {p["id"]: p for p in nuevo["partidas"]}
    ajenas = (set(reales) | set(decisiones)) - set(por_id)
    if ajenas:
        raise ValueError(f"Partidas desconocidas: {sorted(ajenas)}")
    if any(v < 0 for v in reales.values()):
        raise ValueError("Los montos reales no pueden ser negativos")
    if mes > max(m for p in nuevo["partidas"] for m in p["flujo"]):
        raise ValueError("El proyecto ya no tiene meses por cerrar")
    faltan = [i for i, p in por_id.items()
              if p["flujo"].get(mes, {}).get("proyectado", 0) > 0 and i not in reales]
    if faltan:
        raise ValueError(f"Faltan los montos reales de: {sorted(faltan)}")

    cambios = []
    for pid, real in reales.items():
        p = por_id[pid]
        celda = p["flujo"].setdefault(mes, {"proyectado": 0, "real": None})
        previsto, celda["real"] = celda["proyectado"], real
        dif = previsto - real
        if abs(dif) < 1e-9:
            if pid in decisiones:
                raise ValueError(f"{pid} no tiene desvío: no hay nada que decidir")
            continue
        opciones = REGLAS["menos" if dif > 0 else "mas"]
        # Por defecto, lo prudente: gastar de más sube el total; cobrar de más adelanta lo que venía.
        defecto = opciones[0] if dif > 0 or p["sentido"] == "egreso" else "descontar"
        regla = decisiones.get(pid, defecto)
        if regla not in opciones:
            raise ValueError(f"Regla {regla!r} no sirve para {pid}: usa una de {opciones}")
        futuros = {m: c for m, c in p["flujo"].items() if m > mes and c["proyectado"] > 0}
        if regla == "siguiente" or (regla == "redistribuir" and not futuros):
            regla = "siguiente"
            p["flujo"].setdefault(mes + 1, {"proyectado": 0, "real": None})["proyectado"] += dif
        elif regla in ("redistribuir", "descontar"):
            total = sum(c["proyectado"] for c in futuros.values())
            # Al descontar no se puede bajar de cero: el resto queda como mayor total.
            factor = max(0, 1 + dif / total) if total else 1
            for c in futuros.values():
                c["proyectado"] *= factor
        relevante = abs(dif) >= UMBRAL_MONTO and abs(dif) >= previsto * UMBRAL_PCT / 100
        cambios.append({"partida": pid, "nombre": p["nombre"], "sentido": p["sentido"],
                        "proyectado": round(previsto, 1), "real": real, "diferencia": round(-dif, 1),
                        "regla": regla, "opciones": list(opciones),
                        "preguntar": relevante and pid not in decisiones})
    nuevo["mes_actual"] = mes
    return {"mes": mes, "cambios": cambios, "antes": indicadores(proyecto),
            "despues": indicadores(nuevo), "proyecto": nuevo}


def alertas(proyecto, umbral_supuesto_pct=3):
    """Avisos calculados: falta de caja y supuestos que ya no calzan con el valor de hoy."""
    salida, ind = [], indicadores(proyecto)
    if ind["mes_sin_caja"]:
        salida.append({"tipo": "falta_caja", "mes": ind["mes_sin_caja"],
                       "monto": round(-ind["saldo_peor"], 1),
                       "mensaje": f"En el mes {ind['mes_sin_caja']} la caja queda en rojo. El peor punto es el mes "
                                  f"{ind['mes_peor']}, con {-ind['saldo_peor']:.0f} millones de déficit."})
    for s in proyecto.get("supuestos", []):
        if s.get("valor_hoy") is None or not s["valor"]:
            continue
        cambio = (s["valor_hoy"] / s["valor"] - 1) * 100
        if abs(cambio) >= umbral_supuesto_pct:
            salida.append({"tipo": "supuesto_cambio", "supuesto": s["id"], "cambio_pct": round(cambio, 1),
                           "mensaje": f"{s['nombre']}: lo evaluaste con {s['valor']:g} {s['unidad']} y hoy está en "
                                      f"{s['valor_hoy']:g}. ¿Lo actualizo?"})
    return salida
