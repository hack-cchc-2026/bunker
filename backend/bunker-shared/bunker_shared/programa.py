"""El programa de una obra: lee sus partidas y calcula cuándo termina cada una, con su ruta y su holgura. Sin red, sin reloj y sin IA.

Lo usan el supervisor (el pronóstico de la obra) y la puerta (la carta Gantt que sube el gerente): una sola cuenta para los dos.
"""
import math
import re
from datetime import date, timedelta

AVANCE_CON_RITMO = 10  # supuesto: con menos de 10 % de avance, el ritmo todavía no dice cuándo termina. Igual que agente-planificacion
ID = re.compile(r"[a-z0-9_]{1,60}")


def _numero(v, que, hasta=math.inf):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= hasta or math.isinf(v):
        raise ValueError(f"{que}: no es un número válido")
    return v


def _abajo(x):
    return math.floor(round(x, 6))


def _arriba(x):
    return math.ceil(round(x, 6))


def leer_partidas(gantt):
    """{id: partida}, en orden: cada una después de las que espera. Rechaza dependencias que no existen o que dan la vuelta."""
    medido, partidas = date.fromisoformat(gantt["fecha_avance"]), {}
    for x in gantt["partidas"]:
        id, inicio, termino = x["id"], date.fromisoformat(x["inicio"]), date.fromisoformat(x["termino"])
        if not isinstance(id, str) or not ID.fullmatch(id) or id in partidas or termino < inicio:
            raise ValueError("Una partida viene sin id válido, repetida o termina antes de empezar")
        avance, plazo, corridos = _numero(x["avance_pct"], id, 100), (termino - inicio).days + 1, (medido - inicio).days
        programado, declarado = max(0, corridos) / plazo * 100, x.get("avance_programado_pct")  # siempre desde las fechas: lo declarado se compara, pero no se usa
        if declarado is not None:
            declarado = _numero(declarado, id, 100)
        partidas[id] = {"id": id, "nombre": x["nombre"], "inicio": inicio, "termino": termino, "plazo": plazo, "avance": avance, "programado": programado, "declarado": declarado, "espera": list(x.get("depende_de", [])),
                        "dura": _numero(x.get("dura_dias", plazo), id), "desfase": dict(x.get("desfase", {})),
                        "terminada_el": date.fromisoformat(x["termino_real"]) if x.get("termino_real") and avance == 100 else None}
        if x.get("termino_real") and not inicio <= (real := date.fromisoformat(x["termino_real"])) <= medido:
            raise ValueError(f"{x['nombre']}: su término real es {'antes de empezar' if real < inicio else 'después de la fecha de medición'}")
    if not partidas:
        raise ValueError("La Gantt viene sin partidas")
    if any(d not in partidas for x in partidas.values() for d in x["espera"]):
        raise ValueError("Una partida espera a otra que no está en la Gantt")
    orden, faltan = {}, dict(partidas)
    while faltan:
        listas = [id for id, x in faltan.items() if all(d in orden for d in x["espera"])]
        if not listas:
            raise ValueError("Las dependencias de la Gantt dan la vuelta")
        orden |= {id: faltan.pop(id) for id in listas}
    return orden


def por_hacer(x):
    """Días de trabajo que le quedan. `dura` es su trabajo total; casi siempre, todo su plazo."""
    return _arriba(x["dura"] * (1 - x["avance"] / 100))


def atraso(x, peor):
    """Días que ya se perdieron o, en el peor caso, que se perderán a este ritmo. La misma cuenta que agente-planificacion."""
    minimo = _abajo((x["programado"] - x["avance"]) / 100 * x["plazo"] + (x["dura"] - x["plazo"]) * (1 - x["avance"] / 100))
    if x["avance"] == 100 or minimo < 1:  # un adelanto no se cuenta como ganancia
        return 0
    return max(minimo, _arriba((x["programado"] / max(x["avance"], AVANCE_CON_RITMO) - 1) * x["plazo"])) if peor else minimo


def desfase(partidas, x, d):
    """Días que `x` espera después de que termina `d`; negativo si se traslapan. Si nadie lo declaró, vale el traslape que ya traía el programa."""
    return x["desfase"][d] if d in x["desfase"] else min(0, (x["inicio"] - partidas[d]["termino"]).days - 1)


def cronograma(partidas, peor, piso=None):
    """{id: (término, holgura)}. Lo que falta de una partida no parte antes de que terminen las que espera.

    Si el programa ya traslapaba dos partidas, se respeta ese traslape: una obra al día da cero días de desvío.
    `piso`: lo antes que puede terminar cada partida. Sin él, es su fecha del programa más lo que ya se atrasó.
    """
    fin, queda = {}, {}
    for id, x in partidas.items():
        if x["avance"] == 100:
            fin[id] = x["terminada_el"] or x["termino"]
            continue
        queda[id] = por_hacer(x)
        empuje = [fin[d] + timedelta(days=desfase(partidas, x, d) + queda[id]) for d in x["espera"]]
        fin[id] = max([piso[id] if piso else x["termino"] + timedelta(days=atraso(x, peor)), *empuje])
    ultimo = max(fin.values())
    limite = dict.fromkeys(partidas, ultimo)
    for id, x in reversed(partidas.items()):
        for d in x["espera"] if id in queda else ():
            limite[d] = min(limite[d], limite[id] - timedelta(days=desfase(partidas, x, d) + queda[id]))
    return {id: (fin[id], (limite[id] - fin[id]).days) for id in partidas}
