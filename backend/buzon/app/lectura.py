"""Lee a cuántos días pagarán. Reglas en código, sin IA: acepta solo formas afirmativas conocidas.

El correo lo escribe un tercero. Se quitan la frase del plazo y las de cortesía: si queda cualquier otra cosa, lo revisa una persona.
"""
import re
import unicodedata
from datetime import date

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
CORTESIA = re.compile(r"\b(?:estimad[oa]s?|hola|buen[oa]s (?:dias|tardes)|junto con saludar|(?:les )?(?:aviso|avisamos|informo|informamos|comunico|comunicamos) que"
                      rf"|(?:desde|a partir de) (?:este mes|hoy|ahora)|incluye (?:a )?los (?:que )?(?:ya )?(?:estan )?presentados"
                      r"|si tienen dudas,? escribannos|(?:muchas )?gracias|saludos(?: cordiales)?|atentamente|area de pagos"
                      rf"|(?:aviso de )?(?:cambio (?:en el|del?) |nuevo )?plazo de pago|pagos?|{OBRA})\b")

# Renglones de una carta que no dicen nada del pago. Valen solo si ocupan el renglón completo.
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
CIUDADES = "santiago|concepcion|valparaiso|vina del mar|la serena|antofagasta|iquique|arica|calama|copiapo|rancagua|talca|chillan|temuco|valdivia|osorno|puerto montt|coyhaique|punta arenas"
FECHA = re.compile(rf"(?:(?:{CIUDADES}), )?([0-9]{{1,2}}) de ({'|'.join(MESES)}) (?:de|del) (20[0-9]{{2}})\.?")
MEMBRETE = re.compile(r"(?:documento|carta|ejemplo) inventad[oa](?: para (?:probar|mostrar) bunker)?\.?|pagina [0-9]{1,2}(?: de [0-9]{1,2})?|(?:senores|presente|carta)[:.]?"
                      r"|(?:inmobiliaria|constructora)(?: [a-z0-9]+){1,4} (?:spa|s\.?a\.?|ltda\.?)(?: \(inventad[oa]\))?")


def normal(texto, obra=""):
    sin_tildes = lambda t: re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))).strip()
    t = sin_tildes(texto)
    if obra:
        t = re.sub(rf"\b{re.escape(sin_tildes(obra))}\b", "OBRA", t)
    return re.sub(r"\b([0-9]+) \(\1\)", r"\1", EN_PALABRAS.sub(lambda m: str(NUMEROS[m[1]]), t))  # «75 (setenta y cinco)»


def _de_hoy(m, hoy):
    """Una carta fechada hace más de 60 días puede ser un aviso viejo: su fecha no se pasa por alto."""
    try:
        return -7 <= (hoy - date(int(m[3]), MESES.index(m[2]) + 1, int(m[1]))).days <= 60
    except ValueError:
        return False


def cuerpo(texto, hoy=None):
    """El texto sin los renglones de membrete: ciudad y fecha, «Señores», la razón social, el número de página."""
    def sobra(renglon):
        r = normal(renglon)
        return MEMBRETE.fullmatch(r) or ((m := FECHA.fullmatch(r)) and _de_hoy(m, hoy or date.today()))
    return "\n".join(r for r in texto.splitlines() if not sobra(r))


def citar(paginas, obra=""):
    """(página, frase) donde está el plazo, tal como está escrita. None si ninguna página la trae entera."""
    for n, p in enumerate(paginas, 1):
        for frase in re.split(r"(?<=[.:!?])\s+|\n\s*\n", cuerpo(p)):
            if AVISO.search(normal(frase, obra)):
                return n, " ".join(frase.split())
    return None


def leer(asunto, texto, obra=""):
    """(días, motivo). Días es None si no hay un solo plazo, claro y sin nada más alrededor."""
    t = normal(f"{asunto} . {cuerpo(texto)}", obra)
    dias = {int(d) for d in AVISO.findall(t)}
    resto = CORTESIA.sub(";", AVISO.sub(";", t))
    if len(dias) != 1 or not 1 <= min(dias) <= 365 or re.search(r"[^\s.,:;!]", resto):
        return None, NO_CLARO
    return min(dias), f"Pagarán a {min(dias)} días"
