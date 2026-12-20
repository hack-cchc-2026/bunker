"""«¿A cuánto está el dólar?»: el último valor publicado, con su fecha y su fuente. No proyecta ni cambia la caja."""
import re

from bunker_shared import mercado

NOMBRE = {"dolar": "El dólar está en", "cobre": "La libra de cobre está en"}
FUTURO = r"\b(va a|ira|estara|subira|bajara|proyec\w+|pronostic\w+|manana|proxim\w+|futuro|si (sube|baja|llega|se dispara)|suba|baje)\b"


def contestar(t):
    """None si no nombra el dólar ni el cobre, o si todavía no hay un valor leído."""
    cifras = mercado.ver()["cifras"]
    hay = [cifras[id] for id in NOMBRE if re.search(rf"\b{id}\b", t) and id in cifras]
    if not hay:
        return None
    dichas = " ".join(f"{NOMBRE[c['id']]} {c['valor']}, valor del {'-'.join(reversed(c['fecha'].split('-')))} ({c['fuente']})." for c in hay)
    if re.search(FUTURO, t):
        return f"{dichas} No proyecto hacia dónde va ni sé calcular todavía cuánto cambiaría tu caja."
    return f"{dichas} Es información pública: no cambié nada en tu caja."
