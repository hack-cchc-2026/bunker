"""Si la obra se detiene unos días: qué partidas se corren, cuáles todavía no comprometer y en qué orden retomar. Sin IA.

Supuesto: todo lo que falta se corre los mismos días, y nadie trabaja más rápido ni con más gente. No dice si es seguro volver: eso lo autoriza un profesional.
"""
from datetime import date, timedelta


def si_para(datos, dias):
    hoy, corre = date.fromisoformat(datos["fecha"]), timedelta(days=dias)
    faltan = []
    for x in datos["partidas"]:
        if x["avance_pct"] >= 100:
            continue
        inicio, termino = date.fromisoformat(x["inicio"]), date.fromisoformat(x["termino"])
        partio = inicio <= hoy or x["avance_pct"] > 0
        atras = max(0, x["avance_programado_pct"] - x["avance_pct"]) if x.get("avance_programado_pct") is not None else None
        faltan.append({"id": x["id"], "nombre": x["nombre"], "critica": x["critica"], "partio": partio, "puntos_atras": atras,
                       "inicio": inicio.isoformat(), "termino": termino.isoformat(),
                       "nuevo_inicio": inicio.isoformat() if partio else (inicio + corre).isoformat(), "nuevo_termino": (max(termino, hoy) + corre).isoformat()})
    if not faltan:
        raise ValueError("No quedan partidas por terminar")
    # Para retomar: primero lo que ya partió y es crítico, y entre esas la que va más atrás.
    orden = sorted((x for x in faltan if x["partio"]), key=lambda x: (not x["critica"], -(x["puntos_atras"] or 0), x["termino"]))
    return {"dias": dias, "termino": max(x["termino"] for x in faltan), "nuevo_termino": max(x["nuevo_termino"] for x in faltan),
            "retomar": orden, "sin_partir": sorted((x for x in faltan if not x["partio"]), key=lambda x: x["inicio"])}
