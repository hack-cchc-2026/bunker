"""El correo de la inmobiliaria: lee a cuántos días pagará, guarda el dato y pide la revisión. No contesta ni envía nada."""
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from bunker_shared import conexiones, registro
from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base
from bunker_shared.registro import evento
from bunker_shared.seguridad import empresa, leer_llaves
from fastapi import Depends, Header, HTTPException
from pydantic import Field

from . import casilla
from .lectura import NO_CLARO, citar, leer, normal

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
    medio: Literal["correo", "archivo"] = "correo"  # archivo: lo subió el gerente, no llegó solo


class Documento(Base):
    paginas: list[Annotated[str, Field(max_length=300_000)]] = Field(min_length=1, max_length=60)


def datos(metodo, ruta, **mas):
    return llamar(metodo, os.environ["BUNKER_DATOS_URL"] + ruta, "datos", llave=os.environ["BUNKER_DATOS_LLAVE"], **mas)


def guardar(tenant, obra, dias, ahora, medio="correo"):
    """El documento lo nombra Bunker. Del correo solo pasan los días."""
    inventado = " (inventado)" if os.environ.get("BUNKER_INVENTADO") == "1" else ""
    datos("POST", "/v1/avisos-de-pago", cuerpo={"tenant_id": tenant, "obra_id": obra, "dias_avisados": dias, "fecha_aviso": ahora.date().isoformat(),
                                                "documento": f"{'Carta' if medio == 'archivo' else 'Correo'} de la inmobiliaria del {ahora:%d-%m-%Y}{inventado}"})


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
                guardar(tenant, c.obra_id, dias, ahora, c.medio)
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


@app.post("/v1/lecturas")
def mirar(d: Documento, tenant: str = Depends(empresa)):
    """Qué diría el buzón de este texto, con su página y su frase. No guarda nada ni pide una revisión: eso recién pasa al mandarlo a /v1/correos."""
    texto = "\n".join(d.paginas)
    try:
        obras = [{"obra_id": o["obra_id"], "nombre": o["nombre"]} for o in datos("GET", "/v1/obras", params={"tenant_id": tenant}, reintentos=1)]
        nombradas = [o for o in obras if "OBRA" in normal(texto, o["nombre"])]
        suya = nombradas[0] if len(nombradas) == 1 else None
        dias, motivo = leer("", texto, suya["nombre"] if suya else "") if len(texto) <= 5000 else (None, NO_CLARO)
        cita = citar(d.paginas, suya["nombre"] if suya else "") if dias else None
        if dias and not cita:  # una frase cortada entre dos páginas no se puede mostrar: la mira una persona
            dias, motivo = None, NO_CLARO
        de_hoy = lambda ruta: suya and datos("GET", ruta, params={"tenant_id": tenant, "obra_id": suya["obra_id"]}, reintentos=1) or {}
        vigente, condiciones = de_hoy("/v1/avisos-de-pago").get("dias_avisados"), de_hoy("/v1/condiciones")
    except FallaVecino as e:
        raise HTTPException(502, "No se pudieron leer las obras. Intenta de nuevo") from e
    return {"obras": obras, "obra_id": suya and suya["obra_id"], "nombradas": len(nombradas), "dias": dias, "motivo": motivo, "pagina": cita and cita[0], "frase": cita and cita[1], "vigente": vigente, "condiciones": condiciones}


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


def entregar(tenant, correo):
    """Un correo real de la casilla de la empresa. Si no nombra una sola obra, no se adivina: no cambia nada."""
    obra = mirar(Documento(paginas=[f"{correo['asunto']}\n{correo['texto']}"]), tenant)["obra_id"]
    if obra:
        recibir(Correo(**correo, obra_id=obra), tenant, leer_llaves(os.environ["BUNKER_LLAVES_EMPRESA"])[tenant])


if conexiones.encendido():
    threading.Thread(target=casilla.vigilar, args=(list(leer_llaves(os.environ.get("BUNKER_LLAVES_EMPRESA"))), entregar), daemon=True).start()
