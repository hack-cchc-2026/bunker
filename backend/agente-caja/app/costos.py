"""Presupuesto contra costo real, en UF. Solo suma lo que dice el documento vigente: el valor ganado lo calcula estimar_desvio, que además mira el avance."""


def leer_costos(datos):
    total = lambda k: round(sum(x[k] for x in datos["partidas"]), 2)
    pasadas = [x["nombre"] for x in datos["partidas"] if x["costo_real_uf"] > x["presupuesto_uf"]]
    return {"presupuesto_uf": total("presupuesto_uf"), "costo_real_uf": total("costo_real_uf"), "por_comprar_uf": total("materiales_por_comprar_uf"), "partidas_sobre_presupuesto": pasadas}
