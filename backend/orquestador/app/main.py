from datetime import datetime
from typing import Literal

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Base
from bunker_shared.seguridad import empresa
from fastapi import Depends, HTTPException

from .dominio import revisar_obra
from .vecinos import Vecinos

app = crear("orquestador")


class Pedido(Base):
    """No trae la empresa: sale de la llave de quien llama."""
    obra_id: str
    desde: datetime | None = None
    disparador: Literal["diario", "documento_nuevo"] = "diario"


@app.post("/v1/revisar")
def revisar(pedido: Pedido, tenant: str = Depends(empresa)):
    vecinos = Vecinos(tenant, pedido.obra_id)
    try:
        vecinos.existe()
    except FallaVecino as e:
        raise HTTPException(404 if e.codigo == 404 else 502, "No existe esa obra" if e.codigo == 404 else str(e)) from None
    return revisar_obra(vecinos, pedido.desde and pedido.desde.isoformat(), pedido.disparador)
