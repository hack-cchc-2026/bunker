"""Alba, la asistente del gerente: una sola conversación, que habla primero si hay algo nuevo. No calcula, no envía y no paga."""
import json
import os
from pathlib import Path

from bunker_shared.agente import crear
from bunker_shared.cliente import llamar
from bunker_shared.contratos import Base
from bunker_shared.seguridad import empresa
from fastapi import Depends, Header
from pydantic import Field

from .conversar import Asistente
from .dominio import GERENTE
from .memoria import Memoria
from .papeles import Papeles

app = crear("asistente")
memoria = Memoria(os.environ.get("BUNKER_CONVERSACION", ":memory:"))
INFORME = json.loads((Path(__file__).resolve().parents[3] / "datos" / "macro-cchc.json").read_text(encoding="utf-8"))


class Vecinos(Papeles):
    """Pregunta con la misma llave de la empresa que le escribió. Para los documentos usa una llave aparte por empresa, que solo lee y solo sirve en la biblioteca."""

    def __init__(self, llave, tenant):
        self.llave, self.tenant = llave, tenant

    def avisos(self):
        return llamar("GET", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos", "la bandeja de avisos", llave=self.llave, reintentos=1)

    def semaforo(self):
        return llamar("GET", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/semaforo", "el semáforo de obras", llave=self.llave, reintentos=1)

    def financiamiento(self, obra, cambios):
        return llamar("GET", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/financiamiento", "el cálculo de la caja", llave=self.llave, reintentos=1,
                      espera=30, params={"obra_id": obra, **cambios})

    def plazo(self, obra):
        """El plazo de pago que vale ahora. None si no hay buzón: entonces no puede llegar otro."""
        url = os.environ.get("BUNKER_BUZON_URL")
        return url and llamar("GET", url + "/v1/plazo", "el plazo de pago", llave=self.llave, reintentos=1, params={"obra_id": obra})

    def decidir(self, p):
        return llamar("POST", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos/decision", "la bandeja de avisos", llave=self.llave, cuerpo={**p, "cargo": GERENTE})


class Mensaje(Base):
    texto: str = Field(min_length=1, max_length=1200, pattern=r"\S")
    visto: int | None = Field(default=None, ge=1)


@app.get("/v1/conversacion")
def conversacion(tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    with memoria.turno(tenant):
        Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant), INFORME).ponerse_al_dia()
        return {"mensajes": memoria.mensajes(tenant)}


@app.post("/v1/mensajes")
def mensaje(m: Mensaje, tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    with memoria.turno(tenant):
        return Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant), INFORME).responder(m.texto, m.visto)
