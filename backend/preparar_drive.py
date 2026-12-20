"""Prepara en Google Drive la carpeta de los documentos de ejemplo. Todo es inventado. Se corre a mano, una vez.

  BUNKER_DRIVE_LLAVE=... BUNKER_DRIVE_UNIDAD=... python backend/preparar_drive.py

Si la carpeta no existe, la crea en la raíz de la unidad. Deja en <empresa>/<obra>/entrada los documentos del caso inventado y un archivo que Bunker no sabe leer.
Repetirlo no duplica. No borra, no sobrescribe, no comparte y no cambia permisos. Muestra el id para BUNKER_DRIVE_CARPETA.
"""
import json
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI / "datos"), str(AQUI)]
import httpx  # noqa: E402
from app.drive import ESPERA, Credenciales, Drive  # noqa: E402
from mostrar_pronostico import EMPRESA, OBRA, llegadas  # noqa: E402

NOMBRE = "Bunker: documentos de ejemplo"


def archivos():
    """{nombre: contenido}: lo que llega al inicio de la obra, como fichas JSON, y uno sin lector."""
    fichas = {d["nombre"].rsplit(".", 1)[0] + ".json": json.dumps(d, ensure_ascii=False, indent=1).encode() for d in llegadas(OBRA)["inicio"]}
    return fichas | {"plano-de-ejemplo.dwg": "Archivo inventado. No es un plano: sirve para probar un formato que Bunker no sabe leer.".encode()}


def base(unidad, credenciales, web):
    """El id de la carpeta base. La busca por su nombre exacto en la raíz de la unidad, y en ninguna otra parte."""
    d = Drive(unidad, unidad, credenciales, web)
    hay = d._buscar(unidad, f" and name = '{NOMBRE}' and mimeType = '{Drive.CARPETA}'")
    return (hay[0] if hay else d._crear({"name": NOMBRE, "parents": [unidad], "mimeType": Drive.CARPETA}))["id"]


def preparar():
    web = httpx.Client(timeout=ESPERA, trust_env=False)
    unidad, credenciales = os.environ["BUNKER_DRIVE_UNIDAD"], Credenciales(os.environ["BUNKER_DRIVE_LLAVE"], web)
    id = base(unidad, credenciales, web)
    d = Drive(unidad, id, credenciales, web)
    entrada, nuevos = d.carpeta(EMPRESA, OBRA, "entrada", crear=True), []
    ya = {f["name"] for f in d.listar(entrada)}
    for nombre, contenido in archivos().items():
        if nombre not in ya:
            nuevos.append((nombre, d.subir(entrada, nombre, contenido)["id"]))
    return id, entrada, nuevos


if __name__ == "__main__":
    id, entrada, nuevos = preparar()
    print(f"Carpeta base: {id}\nCarpeta de entrada: {entrada}\nArchivos nuevos: {len(nuevos)}")
    for nombre, x in nuevos:
        print(f"  {x}  {nombre}")
