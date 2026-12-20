import os
from typing import Literal

from bunker_shared.agente import DATOS_MALOS, comprobar_corrida, crear_agente, pedir_tema
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Entrada
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from .alza import alza, con_alza, por_mes
from .costos import leer_costos
from .dominio import meta, revisar

app = crear_agente("caja", revisar)


class Insumos(BaseModel):
    model_config = {"extra":"forbid", "allow_inf_nan":False}
    brent: float | None = Field(None, ge=20, le=250)
    base: float | None = Field(None, ge=20, le=250)
    acero: float | None = Field(None, ge=-100, le=500)
    fijo: float | None = Field(None, ge=0, le=100)


class Proyeccion(Entrada):
    insumos: Insumos | None = None
    tipo_obra: str | None = None
    costo_clp: int = Field(default=0, ge=0)
    dias_atraso: int = Field(default=0, ge=0, le=7300)
    con_meses: bool = False
    material: Literal["hormigon", "acero", "terminaciones", "todos"] | None = None
    pct: float | None = Field(default=None, gt=0, le=300)
    pago_dias: int | None = Field(default=None, ge=1, le=365)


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
    return proyectar_datos(tema["datos"], pedido)


def proyectar_datos(datos, pedido: Proyeccion):
    """El mismo cálculo para HTTP y el ensayo local de la empresa ficticia."""
    if not datos:
        raise HTTPException(409, "La obra no tiene datos de caja")
    try:
        if pedido.insumos is not None:
            from .sensibilidad import aplicar
            v = pedido.insumos.model_dump(exclude_none=True)
            if pedido.material or ("fijo" in v and "acero" not in v) or ("base" in v and "brent" not in v):
                raise HTTPException(422, "Supuestos incompatibles")
            try:
                datos, sensibilidad = aplicar(datos, pedido.tipo_obra, v)
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from None
        if pedido.pago_dias is not None:
            if pedido.pago_dias < datos["pago"]["dias_pactados"]:
                raise HTTPException(422, "No se modelan anticipos")
            datos = {**datos, "pago": {**datos["pago"], "dias_avisados": pedido.pago_dias}}
        if (pedido.material is None) != (pedido.pct is None):
            raise HTTPException(422, "Indica el material y su alza")
        if pedido.material:
            ajustado = con_alza(datos, pedido.material, pedido.pct)
            if ajustado == datos:
                raise HTTPException(409, "No hay compras pendientes de ese material")
            datos = ajustado
        r = meta(datos, pedido.costo_clp, pedido.dias_atraso)
        if pedido.insumos is not None:
            r["sensibilidad"] = sensibilidad
        return {**r, "por_mes": por_mes(datos, pedido.costo_clp, pedido.dias_atraso)} if pedido.con_meses else r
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
