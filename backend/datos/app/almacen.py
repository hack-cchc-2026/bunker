"""Dónde se guardan los archivos, aparte del registro de versiones.

El registro (SQLite) lleva metadatos, estado y huella, y necesita transacciones. Aquí solo se guarda y se lee por huella, y nunca se borra ni se sobrescribe.
Se guarda antes de anotar la versión: si algo falla entremedio, queda un archivo sin usar y no una versión sin archivo.

Dos formas, con los mismos métodos: una carpeta de este computador, o Google Drive si está configurado. El contenido ya leído va siempre en la carpeta local.
"""
import hashlib
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .carpetas import TEMAS

HUELLA = re.compile(r"[0-9a-f]{64}")
CAMBIO = "cambió después de registrarlo"


class ContenidoMalo(Exception):
    """Falta o cambió por fuera. No se entrega ni se calcula con él."""


class AlmacenCaido(Exception):
    """No se pudo llegar al almacén. No dice nada del archivo: se puede repetir."""


class MuyGrande(ValueError):
    pass


def huella_de(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


class Almacen(Protocol):
    def guardar(self, contenido: bytes, nombre: str = "") -> str: ...  # devuelve la huella. Repetir no duplica

    def leer(self, huella: str, donde: str | None = None) -> bytes: ...  # comprueba la huella al leer

    def donde(self, huella: str) -> str: ...  # lo que se anota en la fila para volver a encontrarlo

    def comprobar(self, huella: str, donde: str | None = None) -> None: ...  # falla si el archivo ya no es el que se registró


class AlmacenLocal:
    """Un archivo por huella, en una carpeta de este computador."""

    def __init__(self, carpeta):
        self._carpeta = Path(carpeta)
        self._carpeta.mkdir(parents=True, exist_ok=True)

    def guardar(self, contenido, nombre=""):
        huella = huella_de(contenido)
        try:
            self.leer(huella)
        except ContenidoMalo:  # falta, o el que está ya no es el que dice su nombre: se repone el bueno
            with tempfile.NamedTemporaryFile(dir=self._carpeta, delete=False) as t:
                t.write(contenido)
            os.replace(t.name, self._carpeta / huella)  # aparece entero o no aparece
        return huella

    def leer(self, huella, donde=None):
        archivo = self._carpeta / huella
        if not HUELLA.fullmatch(huella) or not archivo.is_file():
            raise ContenidoMalo("ya no está en el almacén")
        if huella_de(contenido := archivo.read_bytes()) != huella:
            raise ContenidoMalo(CAMBIO)
        return contenido

    def donde(self, huella):
        return f"local:{huella}"

    def comprobar(self, huella, donde=None):
        if donde not in (None, self.donde(huella)):
            raise ContenidoMalo("no está en el almacén de esta obra")
        self.leer(huella)


class AlmacenDrive:
    """La carpeta `originales` de una obra en Google Drive. Cada contenido es un archivo nuevo, con su huella anotada."""

    def __init__(self, drive, empresa, obra):
        self._drive, self._ruta, self._ids = drive, (empresa, obra, "originales"), {}

    def _malo(self, f, huella):
        """Por qué no sirve, o None. La huella la calcula Google sobre el contenido actual; si no la da, se baja y se calcula aquí."""
        if f is None or f.get("trashed"):
            return "ya no está en Google Drive"
        if not self._drive.es_de(f, self._drive.carpeta(*self._ruta)):
            return "no está en la carpeta de esta obra"
        return None if (f.get("sha256Checksum") or huella_de(self._drive.bajar(f["id"]))) == huella else f"{CAMBIO} en Google Drive"

    def guardar(self, contenido, nombre=""):
        huella = huella_de(contenido)
        carpeta = self._drive.carpeta(*self._ruta, crear=True)
        bueno = next((f for f in self._drive.con_huella(carpeta, huella) if self._malo(f, huella) is None), None)  # la marca no basta: el contenido pudo cambiar
        f = bueno or self._drive.subir(carpeta, nombre or huella, contenido, {"huella": huella})
        if motivo := self._malo(f, huella):
            raise AlmacenCaido(f"Google Drive no guardó bien el archivo: {motivo}")
        self._ids[huella] = f["id"]
        return huella

    def donde(self, huella):
        return f"drive:{self._ids[huella]}"

    def _buscar(self, huella, donde):
        if donde is None:
            return next(iter(self._drive.con_huella(self._drive.carpeta(*self._ruta), huella)), None)
        sitio, _, id = donde.partition(":")
        return self._drive.archivo(id) if sitio == "drive" else None

    def comprobar(self, huella, donde=None):
        if motivo := self._malo(self._buscar(huella, donde), huella):
            raise ContenidoMalo(motivo)

    def leer(self, huella, donde=None):
        f = self._buscar(huella, donde)
        if motivo := self._malo(f, huella):
            raise ContenidoMalo(motivo)
        if huella_de(contenido := self._drive.bajar(f["id"])) != huella:
            raise ContenidoMalo(f"{CAMBIO} en Google Drive")
        return contenido


# --- La carpeta de entrada de una obra: alguien deja un archivo y Bunker lo toma. Aquí solo se mira; no se mueve ni se borra nada.

MAXIMO = 10 * 1024 * 1024


class EntradaLocal:
    def __init__(self, carpeta, maximo=MAXIMO):
        self._carpeta, self._maximo = Path(carpeta), maximo

    def listar(self):
        return self.mirar()[0]

    def mirar(self):
        """(archivos, carpetas ignoradas). `marca` cambia si cambia el archivo: con ella se sabe si ya se procesó. `problema`: por qué no se puede traer. `carpeta`: su tema, o None si está suelto."""
        if not self._carpeta.is_dir():
            return [], []
        visibles = lambda carpeta: [a for a in sorted(carpeta.iterdir()) if not a.name.startswith(".")]
        sueltos = visibles(self._carpeta)
        temas = [a for a in sueltos if a.name in TEMAS and a.is_dir() and not a.is_symlink()]
        archivos, ignoradas = [], [a.name for a in sueltos if a.is_dir() and a not in temas]
        for carpeta, a in [(None, a) for a in sueltos] + [(t.name, a) for t in temas for a in visibles(t)]:
            if a.is_dir() and carpeta:
                ignoradas.append(f"{carpeta}/{a.name}")
            if a.is_file() and not a.is_symlink():
                e = a.stat()
                grande = e.st_size > self._maximo
                archivos.append({"id": f"{carpeta}/{a.name}" if carpeta else a.name, "carpeta": carpeta, "nombre": a.name, "marca": f"{e.st_size}-{e.st_mtime_ns}" if grande else huella_de(a.read_bytes()),
                                 "fecha": datetime.fromtimestamp(e.st_mtime, timezone.utc).date().isoformat(), "problema": "es demasiado grande" if grande else None})
        return archivos, ignoradas

    def traer(self, id):
        if id not in {a["id"] for a in self.listar()}:
            raise LookupError("Ese archivo no está en la carpeta de entrada")
        contenido = (self._carpeta / id).read_bytes()
        if len(contenido) > self._maximo:
            raise MuyGrande("El archivo es demasiado grande")
        return contenido


class EntradaDrive:
    def __init__(self, drive, empresa, obra):
        self._drive, self._ruta = drive, (empresa, obra, "entrada")

    def listar(self):
        return self.mirar()[0]

    def _sueltos(self):
        """(lo que está directo en `entrada`, {tema: id de su carpeta}). Un acceso directo no es una carpeta, aunque apunte a una: no se sigue."""
        carpeta = self._drive.carpeta(*self._ruta)
        sueltos, temas = self._drive.listar(carpeta) if carpeta else [], {}
        for f in sueltos:
            if f["mimeType"] == self._drive.CARPETA and f["name"] in TEMAS:
                temas.setdefault(f["name"], f["id"])  # Drive permite dos con el mismo nombre: vale la primera y la otra se avisa
        return sueltos, temas

    def mirar(self):
        sueltos, temas = self._sueltos()
        with ThreadPoolExecutor(max_workers=len(TEMAS)) as grupo:
            todos = [(None, sueltos), *zip(temas, grupo.map(self._drive.listar, temas.values()))]
        es_carpeta = lambda f: f["mimeType"] == self._drive.CARPETA
        return ([{"id": f["id"], "carpeta": tema, "nombre": f["name"], "marca": f.get("sha256Checksum") or f"modificado {f['modifiedTime']}", "fecha": f["modifiedTime"][:10], "problema": self._problema(f)}
                 for tema, lista in sorted(todos, key=lambda x: x[0] or "") for f in lista if not es_carpeta(f)],
                [f"{tema}/{f['name']}" if tema else f["name"] for tema, lista in todos for f in lista if es_carpeta(f) and f["id"] not in temas.values()])

    def _problema(self, f):
        if f["mimeType"].startswith("application/vnd.google-apps."):  # documentos de Google y accesos directos: estos últimos podrían apuntar fuera de la carpeta
            return "es un documento de Google o un acceso directo, no un archivo"
        return "es demasiado grande" if int(f.get("size", 0)) > self._drive.maximo else None

    def traer(self, id):
        f = self._drive.archivo(id)
        if not self._drive.es_de(f, self._drive.carpeta(*self._ruta)) and not any(self._drive.es_de(f, tema) for tema in self._sueltos()[1].values()):
            raise LookupError("Ese archivo no está en la carpeta de entrada")
        return self._drive.bajar(id)
