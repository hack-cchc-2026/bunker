"""Casos por actor: qué se espera, qué salió y si pasó.  `python casos/casos.py` escribe docs/casos-ficticios.md"""
import re

from obras import OBRAS, RAIZ, obra, proyecto

import acciones
import cierre
from edificio import ACTORES, FIN, caja, resumen, simular
from otra_obra import proyecto as cuartel

PLAZOS = (30, 45, 60, 90, 120)


def peor(sim, actor):
    return resumen(sim, actor)["peor"]


def plazo_que_aguanta(base):
    """El plazo más largo, en días, con que la constructora no queda sin caja. 0 si ya le falta a 30 días."""
    return max((d for d in range(30, 181) if peor(simular({"dias_pago": d}, base=base), "constructora") >= 0), default=0)


def baja(clave, actor, **cambios):
    antes, despues = peor(obra(clave), actor), peor(obra(clave, **cambios), actor)
    return despues < antes - .01, f"peor mes: {antes:,.0f} a {despues:,.0f}"


def igual(clave, actor, **cambios):
    antes, despues = peor(obra(clave), actor), peor(obra(clave, **cambios), actor)
    return abs(despues - antes) < .01, f"peor mes: {antes:,.0f} a {despues:,.0f}"


def consejo(clave, dias, descartadas=()):
    """Lo que recomienda el Consejero si a esta obra le avisan ese plazo."""
    s = obra(clave)
    return acciones.comparar(proyecto(s, "constructora", clave), {"dias_pactados": 30, "dias_pago": dias}, proyecto(s, "contratista", clave), None, descartadas)


def no_hunde_a_nadie(c):
    """La constructora queda con caja. El contratista no queda sin caja o, si ya lo estaba, no empeora."""
    r = c["recomendada"]
    if not r:
        return True, "no recomienda ninguna sola"
    o = next(o for o in c["opciones"] if o["id"] == r)
    salio, otro, antes = f"{r}, costo {o['costo']:,.0f}", o["contratista"], c["contratista_hoy"]
    if otro:
        salio += f"; contratista en su peor mes: {antes['saldo_peor']:,.0f} a {otro['saldo_peor']:,.0f}"
    hunde = otro and otro["sin_caja"] and (not antes["sin_caja"] or otro["saldo_peor"] < antes["saldo_peor"] - .05)
    return not o["constructora"]["sin_caja"] and not hunde, salio


def _lista(v):
    return ", ".join(f"{x:,.0f}" for x in v)


def casos():
    """(obra, actor, situación, qué se espera, pasó, qué salió)"""
    for k in OBRAS:
        base = OBRAS[k][1]
        # --- inmobiliaria
        yield k, "inmobiliaria", "Vende la mitad y se caen más promesas", "Baja su peor mes", *baja(k, "inmobiliaria", velocidad=base["velocidad"] / 2, desistimiento=28)
        yield k, "inmobiliaria", "Vende la mitad y se caen más promesas", "La caja de la constructora no cambia", *igual(k, "constructora", velocidad=base["velocidad"] / 2, desistimiento=28)
        yield k, "inmobiliaria", "El banco baja su financiamiento de 75 a 60 %", "Baja su peor mes", *baja(k, "inmobiliaria", credito=60)
        a, b = (caja(obra(k, **c), "inmobiliaria")[22] for c in ({}, {"meses_recepcion": 6}))
        yield k, "inmobiliaria", "La recepción se atrasa 4 meses", "Termina 2027 con menos caja", b < a, f"diciembre de 2027: {a:,.0f} a {b:,.0f}"
        # --- constructora
        v = [peor(obra(k, dias_pago=d), "constructora") for d in PLAZOS]
        yield k, "constructora", "Le pagan a 30, 45, 60, 90 y 120 días", "Más atraso nunca mejora su peor mes", all(x >= y - .01 for x, y in zip(v, v[1:])), _lista(v)
        d0, d1 = plazo_que_aguanta(base), plazo_que_aguanta({**base, "anticipo": 0, "retencion": 10})
        yield k, "constructora", "Sin anticipo y con retención de 10 %", "Aguanta menos días, o igual si ya no aguantaba", d1 < d0 or d0 == 0 == d1 or d0 == 180, f"{d0} a {d1} días"
        a, b = (resumen(obra(k, **c), "constructora")["resultado"] for c in ({}, {"atraso_obra": 3}))
        yield k, "constructora", "La obra se atrasa 3 meses, con multa", "Baja su resultado", b < a, f"resultado: {a:,.0f} a {b:,.0f}"
        # --- contratista
        v = [peor(obra(k, g_cables=x), "contratista") for x in (0, 25, 50)]
        yield k, "contratista", "El cable sube 25 % y 50 %", "Cada alza baja su peor mes", v[0] > v[1] > v[2], _lista(v)
        v = [peor(obra(k, dias_pago=d, traspaso=100), "contratista") for d in (30, 45, 60, 75)]
        yield k, "contratista", "Le pagan 2, 4 y 6 semanas tarde", "Cada atraso baja su peor mes", all(x > y for x, y in zip(v, v[1:])), _lista(v)
        # --- todos
        s = obra(k, dias_pago=75, g_dolar=15, atraso_obra=2)
        cuadra = sum(caja(s, a, FIN)[FIN] - s["caja_inicial"][a] for a in ACTORES)
        yield k, "los tres", "Pago a 75 días, dólar +15 % y 2 meses de atraso", "Lo que paga uno lo recibe otro", abs(cuadra) < 1e-6, f"diferencia {abs(cuadra):.6f}"
        # --- modelo y motor, por separado
        for d in (60, 75, 90):
            a = peor(obra(k, dias_pago=d), "constructora")
            p = proyecto(obra(k), "constructora", k)
            b = cierre.indicadores(acciones.a_plazo(p, {"dias_pactados": 30}, d))["saldo_peor"]
            yield k, "constructora", f"Pago a {d} días, con los dos cálculos", "El modelo y el motor difieren menos de 1 % del contrato mensual", \
                abs(a - b) < base["contrato_uf"] * .0416 / 18 * .01 + .06, f"modelo {a:,.1f}, motor {b:,.1f}"
        # --- Consejero
        for d in (60, 75, 120):
            c = consejo(k, d)
            yield k, "Consejero", f"Le avisan pago a {d} días", "No deja sin caja a la constructora ni hunde al contratista", *no_hunde_a_nadie(c)

        # --- agregados después de la primera corrida: al romper el cálculo a propósito, estos errores no se notaban
        a, b = (resumen(obra(k, atraso_obra=3, multa=x), "constructora")["resultado"] for x in (0, .05))
        tope = base["contrato_uf"] * .045
        yield k, "constructora", "La misma obra atrasada 3 meses, con y sin multa", "La multa le quita 4,5 % del contrato", \
            .0397 * tope < a - b < .0450 * tope, f"resultado: {a:,.0f} a {b:,.0f}"
        for d in (75, 120):
            o = next(o for o in consejo(k, d)["opciones"] if o["id"] == "calendario")
            yield k, "Consejero", f"Le avisan pago a {d} días", "El calendario que propone deja caja y es más corto que lo avisado", \
                not o["constructora"]["sin_caja"] and 30 <= o["datos"]["dias_pago"] < d, f"a {o['datos']['dias_pago']} días, peor mes {o['constructora']['saldo_peor']:,.0f}"
            yield k, "Consejero", f"A {d} días, y no aceptan el calendario", "No deja sin caja a la constructora ni hunde al contratista", *no_hunde_a_nadie(consejo(k, d, ["calendario"]))

    # --- lo que se espera de una obra en particular
    yield "demo", "contratista", "El cable sube 50 %", "Queda sin caja", (x := peor(obra("demo", g_cables=50), "contratista")) < 0, f"peor mes {x:,.0f}"
    r = {a: resumen(obra("demo", dias_pago=75, traspaso=100), a)["mes_sin_caja"] for a in ("constructora", "contratista")}
    yield "demo", "contratista", "Pago a 75 días, traspasado completo", "Le falta caja a él y no a la constructora", bool(r["contratista"]) and not r["constructora"], f"mes sin caja: {r}"
    for d in (60, 75):
        c = consejo("sana", d)
        yield "sana", "Consejero", f"Le avisan pago a {d} días", "No avisa sin motivo: la caja alcanza", not c["sin_actuar"]["sin_caja"], f"peor mes {c['sin_actuar']['saldo_peor']:,.0f}"
    d = {k: plazo_que_aguanta(OBRAS[k][1]) for k in OBRAS}
    yield "chica", "constructora", "Con la mitad de caja propia", "Aguanta menos días que la demo", d["chica"] < d["demo"], f"{d['chica']} contra {d['demo']} días"
    yield "grande", "constructora", "Con 5 % de anticipo", "Aguanta menos días que la demo", d["grande"] < d["demo"], f"{d['grande']} contra {d['demo']} días"

    # --- obra pública: un cuartel con montos de dos ofertas reales, sin contratista ni inmobiliaria
    for oferta in ("A", "B"):
        p = cuartel(oferta)
        v = [acciones.comparar(p, {"dias_pactados": 30, "dias_pago": x})["sin_actuar"]["saldo_peor"] for x in PLAZOS[1:]]
        yield f"pública {oferta}", "constructora", "El organismo paga a 45, 60, 90 y 120 días", "Más atraso nunca mejora su peor mes", all(x >= y - .01 for x, y in zip(v, v[1:])), _lista(v)
        for x in (60, 120):
            yield f"pública {oferta}", "Consejero", f"Le avisan pago a {x} días", "No recomienda nada que deje sin caja a la constructora", *no_hunde_a_nadie(acciones.comparar(p, {"dias_pactados": 30, "dias_pago": x}))

    # --- casos límite, con la obra de la demo
    ev = {"dias_pactados": 30, "dias_pago": 75}
    p = proyecto(obra("demo"), "constructora", "demo")
    c = acciones.comparar({**p, "caja_inicial": 0}, ev)
    yield "demo", "límite", "Caja inicial cero", "Calcula y no recomienda algo que deje sin caja", *no_hunde_a_nadie(c)
    for nombre, cambio in (("La obra ya terminó", {"mes_actual": 40}), ("Falta la caja inicial", {"caja_inicial": None})):
        try:
            acciones.comparar({**p, **cambio}, ev)
            yield "demo", "límite", nombre, "Da un error, no una cifra", False, "respondió con una cifra"
        except (ValueError, TypeError) as e:
            yield "demo", "límite", nombre, "Da un error, no una cifra", True, f"{type(e).__name__}"
    mil = {**p, "caja_inicial": p["caja_inicial"] * 1000, "partidas": [
        {**x, "flujo": {m: {"proyectado": c["proyectado"] * 1000, "real": c["real"] and c["real"] * 1000} for m, c in x["flujo"].items()}} for x in p["partidas"]]}
    a, b = (acciones.comparar(q, ev) for q in (p, mil))
    yield "demo", "límite", "Montos mil veces más grandes", "Misma recomendación, montos por mil", \
        a["recomendada"] == b["recomendada"] and abs(b["sin_actuar"]["saldo_peor"] / 1000 - a["sin_actuar"]["saldo_peor"]) < .1, f"{a['recomendada']} y {b['recomendada']}"


def en_chileno(t):
    """1,234.5 -> 1.234,5"""
    return re.sub(r"(?<=\d),(?=\d{3})", ".", re.sub(r"(?<=\d)\.(?=\d)", "¤", t)).replace("¤", ",")


def informe(filas):
    malas = sum(not f[4] for f in filas)
    t = ["# Casos ficticios: otras obras y otros problemas", "",
         f"Lo escribe `python casos/casos.py`. {len(filas)} comprobaciones, {len(filas) - malas} pasan y {malas} no. Montos en millones de pesos.", "",
         "Las expectativas se guardaron en un commit (`a57ebb8`) antes de la primera corrida. Después rompimos el cálculo a propósito de cinco maneras: dos no se notaban, y por eso sumamos las filas de la multa, del plazo propuesto y de cuando no aceptan el calendario. Las obras son inventadas, salvo los montos mensuales de la pública, "
         "que vienen de dos ofertas reales sin nombre (`motor/cuartel.json`). Comprobar que el cálculo es coherente no prueba que acierte en una obra real.", "",
         "«Hundir» es dejar sin caja al contratista o, si ya lo estaba, empeorarlo. En la obra chica parte sin caja: el Consejero no lo arregla, pero lo advierte.", "",
         "## Obras", ""] + [f"- **{k}:** {n}." for k, (n, _) in OBRAS.items()] + ["",
         "| Obra | Actor | Situación | Qué se esperaba | Qué salió | ¿Pasó? |", "|---|---|---|---|---|---|"]
    t += [f"| {k} | {a} | {s} | {e} | {en_chileno(r)} | {'Sí' if ok else '**No**'} |" for k, a, s, e, ok, r in filas]
    return "\n".join(t).replace("-0 ", "0 ") + "\n"


if __name__ == "__main__":
    filas = list(casos())
    (RAIZ / "docs" / "casos-ficticios.md").write_text(informe(filas), encoding="utf-8")
    for f in filas:
        if not f[4]:
            print("NO PASA:", *f, sep=" | ")
    print(len(filas), "comprobaciones,", sum(f[4] for f in filas), "pasan")
