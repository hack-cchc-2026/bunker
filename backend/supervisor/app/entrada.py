"""Convierte un archivo de la carpeta de entrada en un documento. Hoy solo sabe leer fichas JSON; lo demás espera a una persona, sin inventar su contenido."""
import json
import re
import unicodedata

from pydantic import ValidationError

from .documentos import Documento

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
        return Documento(**{"nombre": nombre_simple(nombre), **ficha})
    except ValidationError as e:
        raise NoSeLee("La ficha viene incompleta o con datos de más: " + ", ".join(sorted({str(x["loc"][0]) for x in e.errors() if x["loc"]}))) from None
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        raise NoSeLee("El archivo dice ser una ficha JSON, pero no se puede leer") from None


def sin_leer(archivo, original, motivo, leido):
    """Se guarda que llegó y por qué no se usó. No entra en ningún cálculo."""
    nombre = nombre_simple(archivo["nombre"])
    mismo = lambda v: (v["tipo"], v["nombre"]) == ("sin_leer", nombre)
    return {"tipo": "sin_leer", "nombre": nombre, "contenido": {"archivo": archivo["nombre"], "marca": archivo["marca"], "motivo": motivo}, "estado": "a_revisar", "confianza": 0,
            "sobre": next((v["id"] for v in leido["vigentes"] if mismo(v)), None), "reemplaza_a": [v["id"] for v in leido["por_revisar"] if mismo(v)],
            "fuente": "Carpeta de entrada", "fecha": archivo["fecha"], "original": original, "motivo": motivo[:1000]}
