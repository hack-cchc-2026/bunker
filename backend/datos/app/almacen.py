"""Dónde se guarda el contenido de los documentos, aparte del registro de versiones.

El registro (SQLite) lleva metadatos, estado y huella, y necesita transacciones. El almacén solo guarda y lee por huella: para pasar a Drive basta
otra clase con estos dos métodos. Se guarda antes de anotar la versión: si algo falla entremedio, queda un contenido sin usar y no una versión sin contenido.
"""
import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

HUELLA = re.compile(r"[0-9a-f]{64}")


class ContenidoMalo(Exception):
    """Falta o cambió por fuera. No se entrega."""


def huella_de(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


class Almacen(Protocol):
    def guardar(self, contenido: bytes) -> str: ...  # devuelve la huella. Repetir no duplica

    def leer(self, huella: str) -> bytes: ...  # comprueba la huella al leer


class AlmacenLocal:
    """Un archivo por huella, en una carpeta de este computador."""

    def __init__(self, carpeta):
        self._carpeta = Path(carpeta)
        self._carpeta.mkdir(parents=True, exist_ok=True)

    def guardar(self, contenido):
        huella = huella_de(contenido)
        if not (self._carpeta / huella).is_file():
            with tempfile.NamedTemporaryFile(dir=self._carpeta, delete=False) as t:
                t.write(contenido)
            os.replace(t.name, self._carpeta / huella)  # aparece entero o no aparece
        return huella

    def leer(self, huella):
        archivo = self._carpeta / huella
        if not HUELLA.fullmatch(huella) or not archivo.is_file() or huella_de(contenido := archivo.read_bytes()) != huella:
            raise ContenidoMalo("El contenido de una versión falta o no calza con su huella")
        return contenido
