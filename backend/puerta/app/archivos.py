"""El archivo que sube el gerente: saca el texto, dice qué entendió y espera su «Sí». Recién entonces pasa al buzón, por el mismo camino que un correo.

El archivo es de un tercero: es dato, nunca instrucción. Aquí no hay IA ni sale nada a internet. Vive en memoria y su texto se borra al decidir.
"""
import asyncio
import re
import subprocess
import sys
import tempfile
import threading
import unicodedata
import uuid
from collections import OrderedDict
from pathlib import Path
from urllib.parse import unquote

from bunker_shared.contratos import Base
from fastapi import HTTPException
from pydantic import Field

from . import gantt
from .gantt_leer import NoSeLee

PESO, PAGINAS, LETRAS = 10 * 1024 * 1024, 60, 300_000
SUBIDA, LECTURA = 30, 10  # segundos
TEMAS = {"1-contratos": "Contratos", "2-pagos-y-caja": "Pagos y caja", "3-materiales": "Materiales", "4-programa": "Programa", "5-por-clasificar": "Por clasificar"}
PALABRAS = {"1-contratos": r"contrato|mandante|clausulas?|suma alzada|anexo|retencion(?:es)?|multas?|garantias?",
            "2-pagos-y-caja": r"pag(?:o|os|ar|aremos|ara|aran)|estados? de pago|cobros?|caja|banco|credito|factoring|facturas?",
            "3-materiales": r"acero|fierros?|hormigon|cemento|materiales|proveedor(?:es)?|despachos?|orden de compra|guia de despacho",
            "4-programa": r"programa|carta gantt|gantt|hitos?|avances?|partidas?|ruta critica|plazo de la obra"}
OTROS = ((b"\x89PNG", "una imagen"), (b"\xff\xd8\xff", "una imagen"),
         (b"GIF8", "una imagen"), (b"RIFF", "una imagen o un audio"), (b"II*\x00", "una imagen"), (b"MM\x00*", "una imagen"), (b"{\\rtf", "un documento de texto con formato"))
QUE_LEO = "Por ahora leo cartas Gantt en Excel (.xlsx), PDF con texto, .txt y .md"
AGENTES = str(Path(__file__).resolve().parents[3] / "agentes")
cupo = threading.BoundedSemaphore(2)  # abrir un PDF cuesta: de a dos, y el resto de la pantalla sigue andando
guardados, candado = OrderedDict(), threading.Lock()
# Dónde puede estar cada condición del contrato: qué tiene que decir la frase y en qué orden, qué no, y la forma de la cifra. La comprueba agentes/contrato.py.
DIAS, POR_CIENTO = r"(?<!\d)\d{1,3} (?:\([^)]{1,40}\) )?dias", r"(?<![\d.,])\d{1,3}(?:[.,]\d{1,4})? ?(?:%|por ciento|por mil|‰)(?: \([^)]{1,40}\))?"
CONDICIONES = {"dias_pago": (((r"\bmandante\b", r"\bpag(?:ara|a)\b", r"\bestados? de pago\b"),), r"subcontrat|anticip", DIAS), "retencion": (((r"\bret(?:en|ien)\w+",),), r"anticip|subcontrat", POR_CIENTO),
               "multa": (((r"\bmulta\b", r"\bdia\b"), (r"\bdia\b", r"\bmulta\b")), r"tope|superar|exceder|maximo", POR_CIENTO)}

FRASE = 2000  # letras: más larga no es una cláusula, y así un texto sin puntos no demora la lectura


class Decision(Base):
    usar: bool
    obra_id: str | None = Field(default=None, min_length=1, max_length=64)


def normal(t):
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    return " ".join(t.split())


def limpiar(nombre):
    """El nombre solo se muestra: nunca es una ruta. Sin carpetas, sin signos invisibles y corto."""
    t = "".join(c for c in unicodedata.normalize("NFC", unquote(nombre)) if unicodedata.category(c)[0] != "C")
    t = " ".join(re.split(r"[/\\]", t)[-1].split()).lstrip(". ")
    return (t if len(t) <= 80 else f"{t[:70]}…{t[-9:]}") or "archivo sin nombre"


async def recibir(pedido):
    """El cuerpo, sin pasar el tope: no confía en el largo que declara el navegador."""
    muy_grande = HTTPException(413, "El archivo pasa de 10 MB. Sube uno más liviano")
    if (pedido.headers.get("content-length") or "0").isdigit() and int(pedido.headers.get("content-length") or 0) > PESO:
        raise muy_grande
    datos = bytearray()
    try:
        async with asyncio.timeout(SUBIDA):
            async for trozo in pedido.stream():
                datos += trozo
                if len(datos) > PESO:
                    raise muy_grande
    except TimeoutError:
        raise HTTPException(408, "El archivo tardó mucho en llegar. Intenta de nuevo") from None
    return bytes(datos)


def _poppler(programa, ruta, *mas):
    """Otro proceso, con tope de tiempo, memoria y tamaño de salida: un PDF malo no se lleva a la puerta."""
    orden = ("sh", "-c", 'ulimit -v 1500000; ulimit -f 8192; exec "$@"', "sh", programa, *mas, ruta, *(("-",) if programa == "pdftotext" else ()))
    with tempfile.TemporaryFile() as salida:
        try:
            r = subprocess.run(orden, stdin=subprocess.DEVNULL, stdout=salida, stderr=subprocess.PIPE, timeout=LECTURA, env={"PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
        except subprocess.TimeoutExpired:
            raise NoSeLee("Este PDF tarda demasiado en abrirse") from None
        if b"password" in r.stderr.lower():
            raise NoSeLee("Este PDF tiene clave. Súbelo sin clave")
        if r.returncode == 127:
            raise NoSeLee("Este servidor no tiene instalado el lector de PDF")
        if r.returncode:
            raise NoSeLee("Este PDF está dañado y no se pudo abrir")
        salida.seek(0)
        return salida.read(LETRAS * 4).decode("utf-8", "replace")


def paginas_de(datos):
    """El texto por página. El tipo se mira en el contenido: el nombre puede decir cualquier cosa."""
    if not datos.strip():
        raise NoSeLee("El archivo está vacío")
    if b"%PDF-" in datos[:1024]:
        with tempfile.NamedTemporaryFile(prefix="bunker-archivo-", suffix=".pdf") as f:  # se borra al cerrar
            f.write(datos)
            f.flush()
            cuantas = re.search(r"^Pages:\s+(\d+)", _poppler("pdfinfo", f.name), re.M)
            if not cuantas or int(cuantas[1]) == 0:
                raise NoSeLee("Este PDF está dañado y no se pudo abrir")
            if int(cuantas[1]) > PAGINAS:
                raise NoSeLee(f"Este PDF tiene {cuantas[1]} páginas y leo hasta {PAGINAS}. Sube solo las que importan")
            paginas = _poppler("pdftotext", f.name, "-enc", "UTF-8").split("\f")[:int(cuantas[1])]
        if sum(len(p.split()) for p in paginas) < 5:
            raise NoSeLee("Este PDF parece escaneado: trae la foto de la hoja, no el texto. Todavía no lo leo")
    else:
        if otro := next((que for firma, que in OTROS if datos.startswith(firma)), None):
            raise NoSeLee(f"Este archivo es {otro}. Todavía no lo leo. {QUE_LEO}")
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252", "replace")
        if re.search(r"[\x00-\x08\x0e-\x1f\ufffd]", texto):
            raise NoSeLee(f"No reconozco este tipo de archivo. {QUE_LEO}")
        paginas = [texto.replace("\f", "\n")]
    if sum(map(len, paginas)) > LETRAS:
        raise NoSeLee("Este archivo trae demasiado texto. Sube solo las páginas que importan")
    return [p.replace("ﬁ", "fi").replace("ﬂ", "fl") for p in paginas]


def clasificar(texto):
    """La carpeta donde iría. Necesita dos palabras distintas de un tema y que ningún otro lo empate: si no, la elige una persona."""
    t = normal(texto)
    puntos = {tema: len(set(re.findall(rf"\b(?:{p})\b", t))) for tema, p in PALABRAS.items()}
    tema, mas = max(puntos.items(), key=lambda x: x[1])
    return tema if mas >= 2 and list(puntos.values()).count(mas) == 1 else "5-por-clasificar"


def en_orden(palabras, frase):
    """Si la frase trae las palabras en ese orden. Una pasada por palabra: con «.*» en una sola regla, un texto repetido pegaba la puerta."""
    desde = 0
    for p in palabras:
        if not (m := re.compile(p).search(frase, desde)):
            return False
        desde = m.end()
    return True


def incompleto(paginas):
    """Si falta una página: alguna no trae texto, o dice «Página 1 de 2» y la otra no está."""
    dichas = {(int(n), int(de)) for n, de in re.findall(r"\bpagina (\d{1,3}) de (\d{1,3})\b", normal(" ".join(paginas)))}
    ultima = max((de for _, de in dichas), default=0)
    return any(not p.strip() for p in paginas) or len(paginas) < ultima and len({n for n, _ in dichas}) < ultima


def condiciones(paginas, vigentes):
    """Plazo, retención y multa, con página y frase. Aquí la busca una regla y no la IA; las cifras y las dudas las saca el mismo lector de contratos."""
    if AGENTES not in sys.path:
        sys.path.append(AGENTES)
    import contrato  # pesa: se trae recién con el primer contrato

    def ubicar(texto):
        hallazgos = []
        for frase in re.split(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÑ])", texto):
            if len(frase) > FRASE:
                continue
            f = normal(frase)
            hallazgos += [{"campo": c, "frase": frase, "cifra": m[0]} for c, (si, no, cifra) in CONDICIONES.items() if any(en_orden(x, f) for x in si) and not re.search(no, f) and (m := re.search(cifra, f))]
        return {"hallazgos": hallazgos}
    hojas = [{"texto": " ".join(p.split()), "palabras": [(w.rstrip(".,;:"), 100) for w in normal(p).split()]} for p in paginas]
    filas = [f for f in contrato.resumir(contrato.ubicar(hojas, ubicar)) if f["campo"] in CONDICIONES]
    return [{**{k: f[k] for k in ("nombre", "unidad", "valor", "estado", "dudas")}, "citas": f["citas"][:3], "vigente": vigentes.get(f["campo"])} for f in filas]


def leer(nombre, datos, pasar):
    """La tarjeta que ve la persona. No cambia nada."""
    if datos.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):  # el tipo se mira en el contenido, no en el nombre
        try:
            return tarjeta(nombre, "4-programa", "gantt", "", gantt=gantt.leer(nombre, datos))
        except NoSeLee as e:
            return tarjeta(nombre, "5-por-clasificar", "no_se_lee", str(e))
    if not cupo.acquire(blocking=False):
        raise HTTPException(429, "Estoy leyendo otros archivos. Intenta en un momento")
    try:
        paginas = paginas_de(datos)
    except NoSeLee as e:
        return tarjeta(nombre, "5-por-clasificar", "no_se_lee", str(e))
    finally:
        cupo.release()
    texto = "\n".join(paginas)
    x = pasar("POST", "BUZON", "/v1/lecturas", "buzon", cuerpo={"paginas": paginas}, espera=30)
    obra = next((o for o in x["obras"] if o["obra_id"] == x["obra_id"]), None)
    if not x["dias"]:
        tema = clasificar(texto)
        filas = condiciones(paginas, x["condiciones"]) if tema == "1-contratos" else []
        if any(f["citas"] for f in filas):
            return tarjeta(nombre, tema, "contrato", "Falta una página o una no trae texto: puede haber más condiciones" if incompleto(paginas) else "" if obra else "Nombra más de una obra: no lo comparé" if x["nombradas"] else "No dice de qué obra es: no lo comparé", obra, condiciones=filas)
        return tarjeta(nombre, tema, "revisar", "No encontré en él un aviso claro de cuándo pagarán", obra)
    de_pago = {"obra": obra, "dias": x["dias"], "vigente": x["vigente"], "citas": [{"pagina": x["pagina"], "frase": x["frase"]}]}
    if x["nombradas"] > 1:
        return tarjeta(nombre, "2-pagos-y-caja", "revisar", "Nombra más de una obra. Lo revisa una persona", **de_pago)
    if incompleto(paginas):
        return tarjeta(nombre, "2-pagos-y-caja", "revisar", "Falta una página o una no trae texto. Lo revisa una persona", **de_pago)
    if x["vigente"] and x["dias"] < x["vigente"]:
        return tarjeta(nombre, "2-pagos-y-caja", "revisar", f"Dice que pagarán antes de los {x['vigente']} días avisados. Una mejora la confirma una persona con la inmobiliaria", **de_pago)
    t = tarjeta(nombre, "2-pagos-y-caja", "por_confirmar", "", obras=[] if obra else x["obras"], **de_pago)
    with candado:
        guardados[t["id"]] = {"texto": texto, "obra_id": x["obra_id"], "obras": [o["obra_id"] for o in x["obras"]], "respuesta": None, "turno": threading.Lock(), "nombre": nombre}
        while len(guardados) > 20:
            guardados.popitem(last=False)
    return t


def tarjeta(nombre, tema, estado, motivo, obra=None, **mas):
    return {"id": uuid.uuid4().hex, "nombre": nombre, "tema": tema, "tema_nombre": TEMAS[tema], "estado": estado, "motivo": motivo, "obra": obra, "obras": [], "citas": [], **mas}


def decidir(id, d, pasar):
    """Con «Sí» pasa al buzón. Dos clics dan la misma respuesta: se manda una sola vez."""
    with candado:
        g = guardados.get(id)
    if not g:
        raise HTTPException(404, "Ya no tengo ese archivo. Súbelo de nuevo")
    with g["turno"]:
        if not g["respuesta"]:
            if d.usar:
                obra = g["obra_id"] or d.obra_id  # si el archivo nombra la obra, vale esa
                if obra not in g["obras"]:
                    raise HTTPException(422, "Falta elegir de qué obra es")
                r = pasar("POST", "BUZON", "/v1/correos", "buzon", espera=90, cuerpo={"obra_id": obra, "de": g["nombre"], "asunto": "Cambio en el plazo de pago", "texto": g["texto"], "medio": "archivo"})
                g["respuesta"] = {"usado": r["leido"], "motivo": r["motivo"]}
            else:
                g["respuesta"] = {"usado": False, "motivo": "No lo usé. Nada cambió"}
            g["texto"] = ""
        return g["respuesta"]
