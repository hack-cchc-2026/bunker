"""Fuente externa, solo lectura. No es un agente: no tiene llave de `datos` ni recibe el nombre de una empresa."""
from bunker_shared.agente import crear
from bunker_shared.seguridad import solo
from fastapi import Depends

from .dominio import indicadores

app = crear("economia")


@app.get("/v1/indicadores")
def leer(_=Depends(solo("supervisor"))):
    return indicadores()
