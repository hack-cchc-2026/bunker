"""Lee a cuántos días pagarán. Reglas en código, sin IA: acepta un solo plazo total y claro. Ante la duda no adivina.

El correo lo escribe un tercero: aquí solo se buscan días. Nada de lo que diga se ejecuta ni se repite en el motivo.
"""
import re
import unicodedata

TOPE_DIAS = 365
UNIDADES = "dos tres cuatro cinco seis siete ocho nueve".split()
NUMEROS = {p: i for i, p in enumerate("diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno".split(), 10)}
NUMEROS |= {"veinti" + u: 20 + i for i, u in enumerate(UNIDADES, 2)} | {u: i for i, u in enumerate(UNIDADES, 2)}
for decena, palabra in enumerate("treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(), 3):
    NUMEROS |= {palabra: decena * 10} | {f"{palabra} y {u}": decena * 10 + i for i, u in enumerate(["un", "dos", *UNIDADES[1:]], 1)}
NUMEROS |= {"cien": 100} | {f"{c} {p}": v + n for c, v in (("ciento", 100), ("doscientos", 200), ("trescientos", 300)) for p, n in NUMEROS.items()} | {"doscientos": 200, "trescientos": 300}
EN_PALABRAS = re.compile(r"\b(" + "|".join(sorted(NUMEROS, key=len, reverse=True)) + r")\b")

N = r"(?<![\d.,$])(\d{1,3})(?![.,]?\d)"
DIAS = r"\)? dias?\b"
CAMBIO = re.compile(rf"\b((?:pas|cambi|sub|baj|aument|extend|extiend|ampli)\w*[^\d.;]{{0,80}}?)\bde (?:los )?{N}(?: dias)?(?: corridos)? (a (?:los )?{N}{DIAS})")
SINO = re.compile(rf"\bno ([^\d.;]{{0,60}}?)\ba (?:los )?{N}(?: dias)?(?: corridos)?,? sino (?=a )")
VIEJO = re.compile(rf",? ?\b(?:en vez de|en lugar de|(?:y |ya )?no) (?:a )?(?:los )?{N}(?: dias\b)?(?: corridos)?")
PLAZO = re.compile(rf"\bpag\w*(?:[^\d.;]|(?<=[a-z])\d){{0,120}}?\b(a|de)(?: los)? {N}{DIAS}")
MENCION = re.compile(rf"{N}{DIAS}|\ba (?:los )?{N}|\bdias?(?: corridos)?(?:,| [ouy])+ {N}")
OTRA_UNIDAD = re.compile(r"\b(\d+|un|medio) (mes(es)?|semanas?|quincenas?)\b")
DE_MAS = re.compile(rf"{N}{DIAS}(?: corridos| habiles)?,? (?:o )?(?:mas|adicional\w*|extras?|despues|tarde|de (?:mas|atraso|retraso|demora|desfase))\b"
                   rf"|\b(?:otros|adicional\w*|atraso de|retraso de|demora de|en) (?:los )?{N}{DIAS}")
SUMA = re.compile(r"\b(atras|retras|demor|aument|exten|extiend|ampli|posterg|prorrog|desfas)")
HABILES = re.compile(r"\bdias? habil|\bfin de mes\b")
DUDOSO = re.compile(r"\b(propuest|propon|borrador|evalua|estudia|quizas?\b|tal vez|podri|posible|probable|estima(mos|do)\b|por confirmar|sin confirmar|por definir"
                    r"|no (es|esta|se|hemos|aplica|corre)\b)")
DUDA_AL_LADO = re.compile(r"\b(no|si|antes|era|eran|pagaba\w*|nunca|tampoco|maximo|minimo|mitad|saldo|retencion\w*|anticipo|parte|hasta|unos|aprox\w*|cerca|alrededor|mas|menos|entre|excepto|salvo)\b|%|\?")


def normal(texto):
    t = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    t = re.sub(r"\n\s*\n", ". ", t)
    t = EN_PALABRAS.sub(lambda m: str(NUMEROS[m[1]]), re.sub(r"\s+", " ", t))
    return re.sub(r"\b(\d+) \(\1\)", r"\1", t)  # «75 (setenta y cinco)»


def leer(asunto, texto):
    """(días, motivo). Días es None si no hay un plazo total y único."""
    t = normal(f"{asunto}\n\n{texto}")
    t = CAMBIO.sub(lambda m: m[0] if " a ser" in m[1] else m[1] + m[3], t)  # «pasa de 30 a 75 días»: el nuevo es 75
    t = VIEJO.sub("", SINO.sub(r"\1", t))  # «a 75 días y no a 30», «no a 30 sino a 75»
    dichos = {int(n) for grupo in MENCION.findall(t) for n in grupo if n}
    if OTRA_UNIDAD.search(t):
        return None, "Habla de meses o semanas, no de un plazo en días"
    if not dichos:
        return None, "No dice a cuántos días pagarán"
    if DE_MAS.search(t):
        return None, "Dice días de más o de atraso, no el plazo total"
    if HABILES.search(t):
        return None, "No son días corridos: hay que confirmar el plazo"
    if len(dichos) > 1:
        return None, "Nombra más de un plazo y no está claro cuál vale"
    if DUDOSO.search(t):
        return None, "No queda claro que el plazo esté decidido"
    for frase in re.findall(r"(?:[^.;!?]|\.(?=\d))+[.;!?]?", t):
        if not (m := PLAZO.search(frase)):
            continue
        if re.search(r"\b\d+,? $", frase[:m.start(1)]):  # «de 30 a 75 días» sin decir que cambia: puede ser un rango
            break
        if m[1] == "de" and (SUMA.search(frase) or "plazo" not in frase[:m.start(1)]):
            return None, "Dice días de más o de atraso, no el plazo total"
        if DUDA_AL_LADO.search(frase):
            return None, "No queda claro que el plazo esté decidido"
        dias = int(m[2])
        return (dias, f"Pagarán a {dias} días") if 1 <= dias <= TOPE_DIAS else (None, "El plazo no es creíble: hay que confirmarlo")
    return None, "Nombra días, pero no dice con claridad a cuántos pagarán"
