from bunker_shared.agente import DATOS_MALOS, comprobar_corrida, crear_agente, pedir_tema
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Entrada
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException

from .dominio import comparar, revisar

app = crear_agente("financiamiento", revisar)


@app.post("/v1/comparar")
def comparacion(pedido: Entrada, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """Las tres salidas lado a lado, para la pantalla del gerente."""
    try:
        tema = pedir_tema(p)
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
    comprobar_corrida(pedido, tema)
    if not tema["datos"]:
        raise HTTPException(409, "La obra no tiene datos de financiamiento")
    try:
        return {"obra_id": pedido.obra_id, **comparar(tema["datos"])}
    except DATOS_MALOS:
        raise HTTPException(422, "Los datos de financiamiento no se pueden usar") from None
