"""Qué animación acompaña la respuesta de Alba. Solo reglas, sin modelo: la misma pregunta muestra siempre lo mismo.

Alba no da aquí ninguna cifra: dice el caso, y la página del 3D muestra lo que ya está calculado. Si el plazo de pago no tiene simulación, no hay animación."""
import re

from .entender import normal

PLAZOS, BASE, PACTADO = (60, 75, 90), 75, 30   # los que tiene calculados pantalla/obra3d-datos*.json
NOMBRES = (("mirador", r"\bmirador\b"), ("colegio", r"(?<!\bun )\bcolegio\b"), ("t3", r"\bt ?3\b"))
PIDE = (r"\banima(?:cion|da|do)\b|\b3 ?d\b|\btres d\b|\brescat\w+|\b(?:si|que pasa) no (?:decid|hag|hac|act)\w+|\bsin decidir\b"
        r"|\b(?:muestra|muestrame|ver|veamos) (?:la|mi|esa|esta) obra\b")
# Decidir, confirmar y pedir otra obra tienen su propia tarjeta: ahí una animación distrae o contradice.
SIN = ("aprobar", "rechazar", "decision", "esperar", "borradores", "simulacion", "crear_obra", "saludo", "capacidades", "macro", "tpm", "tpm_ventas")


def nombrados(texto):
    t = normal(texto)
    return [caso for caso, como in NOMBRES if re.search(como, t)]


def _dias(alba, tarjeta):
    """El plazo del que habla la respuesta; si no habla de uno, el que avisó la inmobiliaria."""
    datos = (tarjeta or {}).get("datos")
    if isinstance(datos, dict) and datos.get("dias_avisados"):
        return datos["dias_avisados"]
    try:
        dias = (alba.v.plazo("edificio") or {}).get("dias_avisados")
    except Exception:  # sin el buzón no se sabe con qué plazo: mejor ninguna animación que una que contradiga
        return None
    # Antes del correo, la voz de Alba ya cuenta el caso de la demo (pago a 75 días): la animación cuenta el mismo.
    return BASE if not dias or dias <= PACTADO else dias


def para(alba, texto, tarjeta, antes):
    """{caso, momento, dias} o None. `antes`: lo que escribió la persona, del más nuevo al más antiguo."""
    if alba.e["pendiente"] or alba.paso.get("tema") in SIN or re.search(r"\b(?:mall|poniente|norte)\b", normal(texto)):
        return None
    casos, t = nombrados(texto), normal(texto)
    datos = (tarjeta or {}).get("datos")
    if not casos and re.search(PIDE, t):
        casos = next((c for c in map(nombrados, antes) if c), ["t3"])
    if not casos and (tarjeta or {}).get("tipo") == "financiamiento" and isinstance(datos, dict) and datos.get("obra_id") == "edificio":
        casos = ["t3"]
    if len(casos) != 1:
        return None
    if casos[0] != "t3":
        return {"caso": casos[0], "momento": "sin-actuar"}
    dias = int(d[1]) if (d := re.search(r"\b(\d{1,3}) dias\b", t)) else _dias(alba, tarjeta)
    return {"caso": "t3", "momento": "sin-actuar", "dias": dias} if dias in PLAZOS else None


def con(alba, texto, tarjeta, antes):
    """La misma tarjeta con su animación. Sin tarjeta, la animación es la tarjeta."""
    if not (a := para(alba, texto, tarjeta, antes)):
        return tarjeta
    return {**tarjeta, "animacion": a} if tarjeta else {"tipo": "animacion", "datos": a}
