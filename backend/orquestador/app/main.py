import time
from typing import Literal

from bunker_shared import registro
from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Base
from bunker_shared.registro import evento
from bunker_shared.seguridad import empresa
from fastapi import Depends, HTTPException, Query

from . import pronostico, relato
from .dominio import revisar_obra
from .vecinos import Vecinos

app = crear("orquestador")
registro.activar(app)
app.include_router(pronostico.rutas)  # obras con versiones. No toca el camino del correo al aviso


class Pedido(Base):
    """No trae la empresa: sale de la llave de quien llama."""
    obra_id: str
    disparador: Literal["diario", "documento_nuevo"] = "diario"


def _obra(tenant, obra_id):
    vecinos = Vecinos(tenant, obra_id)
    try:
        vecinos.existe()
    except FallaVecino as e:
        raise HTTPException(404 if e.codigo == 404 else 502, "No existe esa obra" if e.codigo == 404 else str(e)) from None
    return vecinos


@app.post("/v1/revisar")
def revisar(pedido: Pedido, tenant: str = Depends(empresa)):
    inicio, vecinos = time.time(), _obra(tenant, pedido.obra_id)
    registro.anotar(tenant, lambda: [evento("orquestador", "reparte", obra=pedido.obra_id, agentes=vecinos.conectados())])
    r = revisar_obra(vecinos, pedido.disparador)
    registro.anotar(tenant, lambda: relato.de_revision(r, vecinos.tiempos, inicio))
    return r


@app.get("/v1/financiamiento")
def financiamiento(obra_id: str, tenant: str = Depends(empresa), dias_avisados: int | None = Query(None, ge=1, le=365),
                   tasa_linea_pct: float | None = Query(None, ge=0, le=20), descuento_factoring_pct: float | None = Query(None, ge=0, le=20)):
    """Factoring, línea del banco o caja propia, lado a lado. Con otro supuesto si se pide; no guarda nada."""
    inicio, vecinos = time.time(), _obra(tenant, obra_id)
    try:
        r = vecinos.financiamiento(dias_avisados=dias_avisados, tasa_linea_pct=tasa_linea_pct, descuento_factoring_pct=descuento_factoring_pct)
        registro.anotar(tenant, lambda: [relato.de_comparacion(r, obra_id, inicio, tasa_linea_pct)])
        return r
    except FallaVecino as e:
        falla = e
        registro.anotar(tenant, lambda: [relato.de_comparacion(falla, obra_id, inicio)])
        raise HTTPException(e.codigo if e.codigo in (409, 422) else 502, str(e)) from None
