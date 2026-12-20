"""Convierte un archivo de la carpeta de entrada en un documento. Hoy solo sabe leer fichas JSON; lo demás espera a una persona, sin inventar su contenido."""
import json
import re
import unicodedata

from .documentos import abrir

ORDEN = ("contrato", "configuracion", "gantt", "presupuesto", "flujo_caja", "anexo", "respaldo")  # un anexo necesita que su contrato ya esté


class NoSeLee(ValueError):
    pass


def nombre_simple(nombre):
    """«Gantt Diciembre.PDF» -> «gantt-diciembre.pdf». Así, el mismo nombre de archivo es el mismo documento."""
    plano = "".join(c for c in unicodedata.normalize("NFKD", nombre.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9_.-]+", "-", plano).strip("-._")[:80] or "archivo"


def leer_archivo(nombre, contenido):
    if not nombre.lower().endswith(".json"):
        raise NoSeLee(f"Bunker todavía no sabe leer archivos {'.' + nombre.rsplit('.', 1)[1].lower()[:10] if '.' in nombre else 'sin extensión'}")
    try:
        ficha = json.loads(contenido.decode("utf-8"), parse_constant=lambda x: 1 / 0)  # NaN e infinito no son JSON
        ficha = {"nombre": nombre_simple(nombre), **ficha}
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        raise NoSeLee("El archivo dice ser una ficha JSON, pero no se puede leer") from None
    try:
        return abrir(ficha)
    except ValueError as e:
        raise NoSeLee(str(e)) from None


def duda_de_carpeta(archivo, d):
    """La carpeta es una pista del tema. Si lo leído es otra cosa, no se elige entre las dos: decide una persona."""
    if archivo.get("tipos") is not None and d.tipo not in archivo["tipos"]:
        return f"Está en {archivo['carpeta']}, pero lo leído es un documento de tipo {d.tipo}. Una persona tiene que moverlo o corregirlo"
    return None


def su_espera(archivo, leido):
    """Las filas donde este mismo archivo ya esperaba, desde otra carpeta."""
    de = lambda nombre, marca: (nombre, marca.rsplit("/", 1)[-1])
    return [v["id"] for v in leido["por_revisar"] if v["tipo"] == "sin_leer" and (c := v.get("contenido")) and c.get("por_carpeta") and de(c["archivo"], c["marca"]) == de(archivo["nombre"], archivo["marca"])]


def sin_leer(archivo, original, motivo, leido, por_carpeta=False):
    """Se guarda que llegó y por qué no se usó. No entra en ningún cálculo. `por_carpeta`: si alguien lo mueve, se vuelve a mirar."""
    carpeta = archivo.get("carpeta")
    nombre = nombre_simple(f"{carpeta}-{archivo['nombre']}" if carpeta else archivo["nombre"])  # con el mismo nombre en dos carpetas, los dos esperan
    mismo = lambda v: (v["tipo"], v["nombre"]) == ("sin_leer", nombre)
    return {"tipo": "sin_leer", "nombre": nombre, "contenido": {"archivo": archivo["nombre"], "marca": archivo["marca"], "motivo": motivo, **({"carpeta": carpeta, "por_carpeta": por_carpeta} if carpeta or por_carpeta else {})}, "estado": "a_revisar", "confianza": 0,
            "sobre": next((v["id"] for v in leido["vigentes"] if mismo(v)), None), "reemplaza_a": sorted({*(v["id"] for v in leido["por_revisar"] if mismo(v)), *su_espera(archivo, leido)}),
            "fuente": "Carpeta de entrada", "fecha": archivo["fecha"], "original": original, "motivo": motivo[:1000]}
