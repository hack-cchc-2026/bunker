"""«Simula un edificio de 10 pisos», «muéstrame 24 casas en 3D»: abre la simulación en 3D con datos inventados. Solo reglas, sin modelo.

Alba no interpreta tamaños ni da cifras: entrega la frase y la lee la página del 3D. Ante la duda no es un pedido de simulación, y sigue la conversación de siempre.
"""
import re

from .entender import NUM, es_orden, normal

LARGO = 160
SIMULAR = r"\b(?:simul(?:a|ar|as|es|ame|anos|arme|arnos|emos)|(?:una|otra) simulacion)\b"
MOSTRAR = r"\b(?:m(?:ue|o)stra(?:r|s|me|nos|rme|rnos)?|muestres|quiero ver)\b"
EN_3D = r"\ben (?:3 ?-?d|tres d)\b"
# Entre el verbo y lo que se simula solo caben estas palabras: en «muéstrame el contrato del edificio de 10 pisos» pide otra cosa.
PASO = (r"(?:,? (?:me|nos|un|una|uno|unos|unas|otro|otra|de|con|como|queda|quedan|quedaria|quedarian|se|ve|ven|veria|verian|seria|serian|conjunto|condominio|barrio|villa|proyecto|obra|nuev[oa]"
        r"|por favor|alba|ahora|tambien|en (?:3 ?-?d|tres d)))*,? ")
TAMANO = (r"(?:(?:edificios?|torres?)(?: (?:de )?(?:departamentos|deptos|viviendas|oficinas|residencial|habitacional|nuev[oa]))? (?:de|con) " + NUM + r" pisos?|" + NUM + r" casas)\b")
OTRO_TIPO = (r"(?:hospital|clinica|puente|tunel|viaducto|carretera|autopista|camino|colegio|escuela|liceo|universidad|hotel|mall|centro comercial|supermercado|galpon|bodega|estadio|aeropuerto|carcel|iglesia"
             r"|planta|embalse|represa|parque|plaza|muelle|puerto)\b")
SUYA = r"(?<!\bel )(?<!\bdel )(?<!\bal )(?<!\bmi )(?<!\bmis )(?<!\besa )(?<!\bese )(?<!\beste )(?<!\besta )(?<!\blos )(?<!\blas )(?<!\bla )(?<!\bnuestro )(?<!\bnuestra )"
OTRA_COSA = r"\bfactoring\b|\bbanco\b|\blinea\b|\bcredito\b|\bcaja propia\b|%|por ciento"
AVISA = "Te abro una simulación con datos inventados. No es una de tus obras."
NO_CUBRE = "Por ahora puedo simular edificios y conjuntos de casas, no otro tipo de obra. Prueba con «simula un edificio de 10 pisos» o «simula 24 casas»."


def pedido(texto):
    """(qué contestar, tarjeta), o None si no pide una simulación en 3D."""
    frase = " ".join(texto.split())
    if len(frase) > LARGO:
        frase = frase[:LARGO + 1].rsplit(" ", 1)[0][:LARGO]  # sin partir un número: «90 días» no puede llegar como «9»
    t = normal(frase)
    if es_orden(texto) or re.search(r"\bno (?:me |nos )?(?:simul|muestr)", t):
        return None
    libre = not re.search(OTRA_COSA, normal(texto))  # «simula factoring al 2 %» prueba una tasa
    pide = lambda que: (re.search(f"(?:{SIMULAR}|{MOSTRAR}){PASO}{que}", t)
                        or (libre and re.search(SUYA + que, t) and re.search(f"{SIMULAR}.*{que}|{EN_3D}", t)))
    if pide(TAMANO):
        return AVISA, {"tipo": "simulacion", "datos": {"frase": frase}}
    if libre and re.search(rf"(?:{SIMULAR}|{MOSTRAR}){PASO}(?:un|una|otro|otra) {OTRO_TIPO}|\b(?:un|una) {OTRO_TIPO}.*{EN_3D}", t):
        return NO_CUBRE, None
    return None


def contestar(alba, texto, visto=None):
    """Se contesta antes que todo lo demás y sin tocar la obra de la que se habla. Lo que esperaba un «sí» sigue esperando, y se dice."""
    if (r := pedido(texto)) is None:
        return None
    alba.paso = {"como": "reglas", "tema": "simulacion"}
    p = alba.e["pendiente"]
    if p and visto is not None and visto != p.get("mensaje"):  # ya no estaba vigente: un «sí» posterior no puede revivirlo
        p = alba.e["pendiente"] = None
    if not p:
        return r
    falta = "si lo confirmas, dime «sí»" if p["decision"] == "aprobado" or p["motivo"] else "falta que me digas por qué lo rechazas"
    return f"{r[0]} Tu decisión anterior sigue pendiente: {falta}.", r[1]
