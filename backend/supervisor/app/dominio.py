"""Contrasta cada dato citado con una segunda fuente. No ve lo que concluyó el agente: solo qué citó."""
from bunker_shared.contratos import Veredicto

TOLERANCIA = 0.02  # supuesto: 2 % de diferencia entre dos documentos es redondeo


def _igual(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= TOLERANCIA * max(abs(a), abs(b))
    return str(a).strip().casefold() == str(b).strip().casefold()


def contrastar(hallazgo_id, evidencia, buscar):
    """buscar(ref) -> {valor, documento} o None. Una contradicción pesa más que cualquier confirmación."""
    faltan, calzan = [], []
    for e in evidencia:
        r = buscar(e.ref)
        if r is None:
            faltan.append(e.ref)
        elif not _igual(e.valor, r["valor"]):
            return Veredicto(hallazgo_id=hallazgo_id, resultado="contradicha",
                             detalle=f"El agente leyó {e.valor} y {r['documento']} dice {r['valor']}")
        else:
            calzan.append(r["documento"])
    if faltan:
        return Veredicto(hallazgo_id=hallazgo_id, resultado="sin_contraste", detalle="Sin segunda fuente para: " + ", ".join(faltan))
    return Veredicto(hallazgo_id=hallazgo_id, resultado="confirmada", detalle="Calza con: " + ", ".join(dict.fromkeys(calzan)))
