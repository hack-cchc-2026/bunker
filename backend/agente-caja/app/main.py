import os
from typing import Literal

from bunker_shared.agente import DATOS_MALOS, comprobar_corrida, crear_agente, pedir_tema
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Entrada
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException
from pydantic import Field

from .alza import alza, por_mes
from .costos import leer_costos
from .dominio import meta, revisar

app = crear_agente("caja", revisar)


class Proyeccion(Entrada):
    costo_clp: int = Field(default=0, ge=0)
    dias_atraso: int = Field(default=0, ge=0, le=7300)
    con_meses: bool = False


class Alza(Entrada):
    material: Literal["hormigon", "acero", "terminaciones", "todos"]
    pct: float = Field(gt=0, le=300)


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
        r = meta(tema["datos"], pedido.costo_clp, pedido.dias_atraso)
        return {**r, "por_mes": por_mes(tema["datos"], pedido.costo_clp, pedido.dias_atraso)} if pedido.con_meses else r
    except DATOS_MALOS:
        raise HTTPException(422, "Los datos de caja no se pueden proyectar") from None


@app.post("/v1/alza")
def subida(pedido: Alza, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """La caja si sube un material que falta comprar. Solo para esta respuesta: no guarda nada."""
    try:
        tema = pedir_tema(p)
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
    comprobar_corrida(pedido, tema)
    try:
        r = tema["datos"] and alza(tema["datos"], pedido.material, pedido.pct)
    except DATOS_MALOS:
        raise HTTPException(422, "Los datos de caja no se pueden proyectar") from None
    if not r:
        raise HTTPException(409, "La obra no tiene compras de ese material por pagar")
    return r


@app.post("/v1/costos")
def costos(pedido: Entrada, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """Presupuesto contra costo real, de una obra versionada. Es una lectura aparte: no entra en /run ni en la proyección."""
    try:
        tema = llamar("GET", os.environ["BUNKER_DATOS_URL"] + "/v1/costos", "datos", permiso=p, llave=os.environ["BUNKER_DATOS_LLAVE"])
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
    comprobar_corrida(pedido, tema)
    if not tema["datos"]:
        raise HTTPException(409, "La obra no tiene presupuesto")
    try:
        return {"datos_al": tema["actualizado"], **leer_costos(tema["datos"])}
    except DATOS_MALOS:
        raise HTTPException(422, "El presupuesto no se puede leer") from None
