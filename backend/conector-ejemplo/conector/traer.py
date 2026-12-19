"""Pide una entrega, la traduce y reemplaza el tema de una sola vez. Al software externo solo le hace GET."""
import json
import os

from bunker_shared.cliente import llamar

from .traductor import Rechazada, traducir


def traer(url, obra, fecha, archivo):
    """`archivo` es el contratos.json de la obra. Si algo falla antes del final, queda como estaba."""
    if not archivo.is_file():
        raise Rechazada("La obra no tiene las condiciones del contrato confirmadas: primero se cargan en Bunker")
    entrega = llamar("GET", url + "/exportar", "software simulado", params={"obra": obra, "fecha": fecha})
    nuevo = traducir(entrega, obra, fecha, json.loads(archivo.read_text(encoding="utf-8")))
    borrador = archivo.with_suffix(".nuevo")
    borrador.write_text(json.dumps(nuevo, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(borrador, archivo)  # quien lee ve el tema anterior o el nuevo, nunca una mezcla
    return nuevo
