"""El correo de la inmobiliaria: lee a cuántos días pagará, guarda el dato y pide la revisión. No contesta ni envía nada."""
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime
from zoneinfo import ZoneInfo

from bunker_shared import registro
from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base
from bunker_shared.registro import evento
from bunker_shared.seguridad import empresa
from fastapi import Depends, Header, HTTPException
from pydantic import Field

from .lectura import leer

app = crear("buzon")
registro.activar(app)
CHILE = ZoneInfo("America/Santiago")
correos = defaultdict(lambda: deque(maxlen=100))  # por empresa, en memoria
turno = threading.Lock()  # de a un correo: el último que llega es el que queda


class Correo(Base):
    obra_id: str = Field(min_length=1, max_length=64)
    de: str = Field(min_length=1, max_length=120)
    asunto: str = Field(max_length=200)
    texto: str = Field(min_length=1, max_length=5000, pattern=r"\S")


def datos(metodo, ruta, **mas):
    return llamar(metodo, os.environ["BUNKER_DATOS_URL"] + ruta, "datos", llave=os.environ["BUNKER_DATOS_LLAVE"], **mas)


def guardar(tenant, obra, dias, ahora):
    """El documento lo nombra Bunker. Del correo solo pasan los días."""
    inventado = " (inventado)" if os.environ.get("BUNKER_INVENTADO") == "1" else ""
    datos("POST", "/v1/avisos-de-pago", cuerpo={"tenant_id": tenant, "obra_id": obra, "dias_avisados": dias, "fecha_aviso": ahora.date().isoformat(),
                                                "documento": f"Correo de la inmobiliaria del {ahora:%d-%m-%Y}{inventado}"})


@app.post("/v1/correos", status_code=201)
def recibir(c: Correo, tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    with turno:
        ahora, por_confirmar, inicio, sin_revisar = datetime.now(CHILE), False, time.time(), False
        registro.anotar(tenant, lambda: [evento("buzon", "recibio")])
        try:
            nombres = {o["obra_id"]: o["nombre"] for o in datos("GET", "/v1/obras", params={"tenant_id": tenant})}
            if c.obra_id not in nombres:
                raise HTTPException(404, "No existe esa obra")
            dias, motivo = leer(c.asunto, c.texto, nombres[c.obra_id])  # si nombra otra obra, queda a revisión
            if dias:
                guardar(tenant, c.obra_id, dias, ahora)
        except FallaVecino as e:
            if e.codigo not in (409, 422):
                registro.anotar(tenant, lambda: [evento("buzon", "fin", "No se pudo guardar el dato del correo", estado="falla", inicio=inicio, obra=c.obra_id)])
                raise HTTPException(502, "No se pudo guardar el correo. Intenta de nuevo") from e
            motivo = "La obra no tiene un plan de caja que actualizar" if e.codigo == 409 else f"Dice que pagarán a {dias} días, antes de lo avisado. Nada cambió: una persona debe confirmarlo"
            dias, por_confirmar = None, e.codigo == 422  # se entendió, pero mejorar el plazo lo decide una persona
        registro.anotar(tenant, lambda: [evento("buzon", "leyo", motivo, estado="ok" if dias else "duda", inicio=inicio, obra=c.obra_id)])
        if dias:
            try:  # con la llave de la empresa que llegó: el buzón no tiene una propia para revisar
                llamar("POST", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/revisar", "orquestador", llave=x_bunker_llave, reintentos=1, espera=60,
                       cuerpo={"obra_id": c.obra_id, "disparador": "documento_nuevo"})
            except FallaVecino:
                sin_revisar = True
                motivo += ". El dato quedó guardado, pero falta revisar la obra"
        lectura = {"id": str(uuid.uuid4()), "leido": dias is not None, "dias_avisados": dias, "por_confirmar": por_confirmar, "motivo": motivo}
        correos[tenant].appendleft({**c.model_dump(), **lectura, "recibido": ahora.isoformat()})
        registro.anotar(tenant, lambda: [evento("buzon", "fin", "El dato quedó guardado, pero falta revisar la obra" if sin_revisar else "", estado="falla" if sin_revisar else "ok", inicio=inicio, obra=c.obra_id)])
        return lectura


@app.get("/v1/correos")
def listar(tenant: str = Depends(empresa)):
    """El más nuevo primero."""
    return list(correos.get(tenant, ()))


@app.get("/v1/plazo")
def plazo(obra_id: str, tenant: str = Depends(empresa)):
    """A cuántos días avisaron que pagarán, directo de `datos`: sirve aunque la revisión esté caída."""
    try:
        return datos("GET", "/v1/avisos-de-pago", params={"tenant_id": tenant, "obra_id": obra_id}, reintentos=1)
    except FallaVecino as e:
        raise HTTPException(404 if e.codigo == 404 else 502, "No se pudo leer el plazo vigente") from None
