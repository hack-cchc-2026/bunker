"""Único dueño de los documentos. Cada agente ve lo de su tema, en su obra, con el permiso de su corrida y su propia llave. Alba lee para el gerente, con una llave aparte."""
import os
from datetime import date, datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base
from bunker_shared.seguridad import permiso, quien_llama
from fastapi import Depends, Header, HTTPException
from pydantic import Field

from .catalogo import AQUI, TEMAS, Ambito, Catalogo, NoExiste

app = crear("biblioteca")
catalogo = Catalogo(os.environ.get("BUNKER_DOCUMENTOS") or Path(AQUI) / "documentos")


class Cita(Base):
    """Sin empresa, obra ni agente: si alguien los manda, se rechaza."""
    documento: str = Field(max_length=64)
    seccion: str = Field(max_length=64)


class CitaExacta(Cita):
    huella: str = Field(min_length=16, max_length=16)


def hoy() -> date:
    return datetime.now(ZoneInfo("America/Santiago")).date()


def corrida(p: str = Depends(permiso), x_bunker_llave: str | None = Header(default=None)) -> Ambito:
    """Dos pruebas: la llave dice quién llama y `datos` dice de quién es el permiso. Tienen que ser el mismo."""
    nombre = quien_llama(x_bunker_llave)
    try:
        c = llamar("GET", os.environ["BUNKER_DATOS_URL"] + "/v1/corrida", "datos", permiso=p, llave=os.environ["BUNKER_DATOS_LLAVE"])
    except FallaVecino as e:
        raise HTTPException(401 if e.codigo == 401 else 503, "El permiso no sirve o no se pudo revisar") from None
    if c["agente"] != nombre:
        raise HTTPException(403, "El permiso es de otro agente")
    return Ambito(c["tenant_id"], c["obra_id"], nombre)


def agente(a: Ambito = Depends(corrida)) -> Ambito:
    if a.agente not in TEMAS:
        raise HTTPException(403, "Solo los agentes usan esta ruta")
    return a


def lectora(x_bunker_llave: str | None = Header(default=None)) -> str:
    """La empresa de la llave de lectura. Esa llave es solo de Alba y solo sirve aquí: no abre avisos, decisiones, `datos` ni las rutas de los agentes."""
    return quien_llama(x_bunker_llave, "BUNKER_LLAVES_LECTURA")


@app.get("/v1/gerente/lectura")
def para_el_gerente(obra_id: str, tema: Literal["caja", "financiamiento", "contratos", "materiales", "planificacion"], empresa: str = Depends(lectora), dia: date = Depends(hoy)):
    """Un tema de una obra, más los contratos completos. Solo lee. La obra de otra empresa responde igual que la que no existe."""
    try:
        return catalogo.para_el_gerente(empresa, obra_id, tema, dia)
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None


@app.get("/v1/secciones")
def listar(a: Ambito = Depends(agente), dia: date = Depends(hoy)):
    return catalogo.listar(a, dia)


@app.get("/v1/lectura-completa")
def lectura_completa(a: Ambito = Depends(agente), dia: date = Depends(hoy)):
    return catalogo.lectura_completa(a, dia)


@app.post("/v1/abrir")
def abrir(cita: Cita, a: Ambito = Depends(agente), dia: date = Depends(hoy)):
    try:
        return catalogo.abrir(a, cita.documento, cita.seccion, dia)
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None


@app.post("/v1/cita")
def cita(pedida: CitaExacta, a: Ambito = Depends(corrida), dia: date = Depends(hoy)):
    """Solo el supervisor, y solo lo que un agente ya citó: sin la huella de la cita no se abre nada."""
    if a.agente != "supervisor":
        raise HTTPException(403, "Solo el supervisor usa esta ruta")
    try:
        return catalogo.citada(a, pedida.documento, pedida.seccion, pedida.huella, dia)
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None
