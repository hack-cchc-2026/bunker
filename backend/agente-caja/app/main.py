from bunker_shared.agente import comprobar_corrida, crear_agente, pedir_tema
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Entrada
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException
from pydantic import Field

from .dominio import meta, revisar

app = crear_agente("caja", revisar)


class Proyeccion(Entrada):
    costo_clp: int = Field(default=0, ge=0)
    dias_atraso: int = Field(default=0, ge=0, le=7300)


@app.post("/v1/proyectar")
def proyectar(pedido: Proyeccion, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """La meta de caja con lo que encontraron los otros agentes."""
    try:
        tema = pedir_tema(p)
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
    comprobar_corrida(pedido, tema)
    if not tema["datos"]:
        raise HTTPException(409, "La obra no tiene datos de caja")
    try:
        return meta(tema["datos"], pedido.costo_clp, pedido.dias_atraso)
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Los datos de caja no se pueden proyectar") from None
