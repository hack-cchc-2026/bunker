from bunker_shared.agente import comprobar_corrida, crear_agente, pedir_tema
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import EfectoCaja, Entrada
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException

from .dominio import meta, revisar

app = crear_agente("caja", revisar)


class Proyeccion(Entrada):
    efecto: EfectoCaja = EfectoCaja()


@app.post("/v1/proyectar")
def proyectar(pedido: Proyeccion, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """La meta de caja con lo que encontraron los otros agentes. Usa el peor caso del rango de días."""
    try:
        tema = pedir_tema(p)
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
    comprobar_corrida(pedido, tema)
    if not tema["datos"]:
        raise HTTPException(409, "La obra no tiene datos de caja")
    try:
        return meta(tema["datos"], pedido.efecto.costo_clp, pedido.efecto.dias_atraso_max)
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Los datos de caja no se pueden proyectar") from None
