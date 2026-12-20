from bunker_shared.agente import DATOS_MALOS, comprobar_corrida, crear_agente, pedir_tema
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Entrada
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException
from pydantic import Field

from .dominio import revisar
from .parada import si_para

app = crear_agente("planificacion", revisar)


class Parada(Entrada):
    dias: int = Field(ge=1, le=365)


@app.post("/v1/parada")
def parada(pedido: Parada, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """El programa si la obra se detiene. Solo para esta respuesta: no guarda nada."""
    try:
        tema = pedir_tema(p)
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
    comprobar_corrida(pedido, tema)
    if not tema["datos"]:
        raise HTTPException(409, "La obra no tiene programa")
    try:
        return si_para(tema["datos"], pedido.dias)
    except DATOS_MALOS:
        raise HTTPException(422, "El programa no se puede usar") from None
