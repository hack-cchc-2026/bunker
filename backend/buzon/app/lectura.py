"""Lee a cuántos días pagarán. Reglas en código, sin IA: acepta solo formas afirmativas conocidas.

El correo lo escribe un tercero. Se quitan la frase del plazo y las de cortesía: si queda cualquier otra cosa, lo revisa una persona.
"""
import re
import unicodedata

NO_CLARO = "No queda claro: lo revisa una persona"
DECENAS = {d: n * 10 for n, d in enumerate("treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(), 3)}
NUMEROS = DECENAS | {f"{d} y {u}": v + n for d, v in DECENAS.items() for n, u in enumerate("un dos tres cuatro cinco seis siete ocho nueve".split(), 1)}
NUMEROS |= {"cien": 100} | {f"ciento {p}": 100 + n for p, n in {**NUMEROS, "diez": 10, "quince": 15, "veinte": 20}.items()}
EN_PALABRAS = re.compile(r"\b(" + "|".join(sorted(NUMEROS, key=len, reverse=True)) + r")\b")

N = r"(?:los )?[0-9]{1,3}"
OBRA = r"(?:(?:de la|en la|la|del|en el|el|de|en) )?(?:OBRA|obra)"  # OBRA: el nombre de la obra del correo
PAGO = r"(?:(?:(?:todos )?los )?(?:estados de pago|pagos)|el pago)"
PLAZO = rf"(?:(?:el )?(?:nuevo )?plazo de pago(?: de los estados de pago)?|{PAGO})(?: {OBRA})?"
CAMBIA = r"(?:pasan?|pasaran?|cambian?|cambiaran?|suben?|subiran?|aumentan?|aumentaran?|se extienden?|se extenderan?)"
AVISO = re.compile(rf"\b(?:(?:les )?(?:pagaremos|vamos a pagar)(?: {PAGO})?(?: {OBRA})? a|{PAGO}(?: {OBRA})? se (?:pagaran?|haran?) a|{PLAZO} (?:es|seran?) (?:a|de)"
                   rf"|{PLAZO} {CAMBIA}(?: de {N}(?: dias)?)? a) (?:los )?([0-9]{{1,3}}) dias?(?: corridos)?(?: {PAGO})?(?: {OBRA})?(?:,? (?:(?:y )?no a|en vez de(?: a)?) {N}(?: dias)?)?\b")
MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
CORTESIA = re.compile(r"\b(?:estimad[oa]s?|hola|buen[oa]s (?:dias|tardes)|junto con saludar|(?:les )?(?:aviso|avisamos|informo|informamos|comunico|comunicamos) que"
                      rf"|(?:desde|a partir de) (?:este mes|hoy|ahora|{MESES})|incluye (?:a )?los (?:que )?(?:ya )?(?:estan )?presentados"
                      r"|si tienen dudas,? escribannos|(?:muchas )?gracias|saludos(?: cordiales)?|atentamente|area de pagos"
                      rf"|(?:aviso de )?(?:cambio (?:en el|del?) |nuevo )?plazo de pago|pagos?|{OBRA})\b")


def normal(texto, obra=""):
    sin_tildes = lambda t: re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))).strip()
    t = sin_tildes(texto)
    if obra:
        t = re.sub(rf"\b{re.escape(sin_tildes(obra))}\b", "OBRA", t)
    return re.sub(r"\b([0-9]+) \(\1\)", r"\1", EN_PALABRAS.sub(lambda m: str(NUMEROS[m[1]]), t))  # «75 (setenta y cinco)»


def leer(asunto, texto, obra=""):
    """(días, motivo). Días es None si no hay un solo plazo, claro y sin nada más alrededor."""
    t = normal(f"{asunto} . {texto}", obra)
    dias = {int(d) for d in AVISO.findall(t)}
    resto = CORTESIA.sub(";", AVISO.sub(";", t))
    if len(dias) != 1 or not 1 <= min(dias) <= 365 or re.search(r"[^\s.,:;!]", resto):
        return None, NO_CLARO
    return min(dias), f"Pagarán a {min(dias)} días"
