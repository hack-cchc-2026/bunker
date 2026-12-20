"""Si sube un material: cuánto más cuesta lo que falta comprar, cómo queda la caja mes a mes y hasta qué alza aguanta. Sin IA.

Supuestos: el alza parte el próximo mes, se aplica entera a lo que falta pagar y el contrato no la compensa.
"""
import copy

from bunker_shared import motor

from .dominio import meta

ESCENARIOS, TOPE = (10, 20, 30, 50), 300


def _suyas(p, material):
    return [x for x in p["partidas"] if x["tipo"] == "materiales" and x["sentido"] == "egreso" and (material == "todos" or material in x["id"])]


def con_alza(datos, material, pct):
    nuevo = copy.deepcopy(datos)
    for x in _suyas(nuevo["proyecto"], material):
        for c in x["flujo"]:
            if c["mes"] > nuevo["proyecto"]["mes_actual"]:
                c["proyectado"] *= 1 + pct / 100
    return nuevo


def por_mes(datos, costo_clp=0, dias_atraso=0):
    p, pago = motor.preparar(datos["proyecto"]), datos["pago"]
    meses = motor.proyectar(p, max(0, pago["dias_avisados"] - pago["dias_pactados"]), costo_clp, dias_atraso)[:datos["horizonte_meses"]]
    return [{"mes": motor.fecha_de(p, m["mes"]).isoformat(), "saldo_clp": m["saldo_clp"]} for m in meses]


def alza(datos, material, pct):
    """None si la obra no tiene compras de ese material por pagar."""
    p = datos["proyecto"]
    compras = {}
    for x in _suyas(p, material):
        for c in x["flujo"]:
            if c["mes"] > p["mes_actual"] and c["proyectado"]:
                compras[c["mes"]] = compras.get(c["mes"], 0) + c["proyectado"]
    if not compras:
        return None
    gasto = motor.a_pesos(sum(compras.values()))
    meta_con = lambda n: meta(con_alza(datos, material, n))
    nuevo = con_alza(datos, material, pct)
    aguanta = None
    if meta(datos)["cumple"]:  # la mayor alza entera con que la caja no cruza la línea roja
        abajo, arriba = 0, TOPE
        while abajo < arriba:
            medio = (abajo + arriba + 1) // 2
            abajo, arriba = (medio, arriba) if meta_con(medio)["cumple"] else (abajo, medio - 1)
        aguanta = abajo
    mayor = max(compras, key=compras.get)
    fila = lambda n: {"pct": n, "extra_clp": round(gasto * n / 100), **{k: (m := meta_con(n))[k] for k in ("cumple", "peor_saldo_clp", "linea_roja_clp")}}
    return {"material": material, "pct": pct, "gasto_clp": gasto, "extra_clp": round(gasto * pct / 100), "meses_de_compra": len(compras),
            "mayor_compra": {"mes": motor.fecha_de(motor.preparar(p), mayor).isoformat(), "clp": motor.a_pesos(compras[mayor])},
            "antes": meta(datos), "despues": meta(nuevo), "por_mes": {"antes": por_mes(datos), "despues": por_mes(nuevo)},
            "escenarios": [fila(n) for n in sorted({*ESCENARIOS, pct})], "aguanta_pct": aguanta, "tope_pct": TOPE}
