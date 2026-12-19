"""Deja borradores para una persona. No hay ninguna salida conectada: ni correo ni WhatsApp. Aprobar tampoco envía."""
import os
from typing import Literal

from bunker_shared.agente import crear
from bunker_shared.contratos import Aviso, Base, Cargo
from bunker_shared.seguridad import empresa, solo
from fastapi import Depends, HTTPException
from pydantic import Field, model_validator

from .bandeja import Bandeja, Cambio, OtroCargo, YaDecidido

app = crear("notificaciones")
bandeja = Bandeja(os.environ.get("BUNKER_BANDEJA", ":memory:"))
CANAL = {"critica": ("WhatsApp", "actuar a la brevedad"), "media": ("correo", "durante el día"), "baja": ("resumen semanal", "durante la semana")}


class Decision(Base):
    obra_id: str
    clave: str
    decision: Literal["aprobado", "rechazado"]
    huella: str = Field(min_length=64, max_length=64)  # la que venía con el aviso que la persona leyó
    cargo: Cargo
    motivo: str = Field(default="", max_length=400)

    @model_validator(mode="after")
    def _explica(self):
        if self.decision == "rechazado" and not self.motivo.strip():
            raise ValueError("Para rechazar hay que decir por qué: así se corrige la regla")
        return self


@app.post("/v1/avisos")
def guardar(aviso: Aviso, _=Depends(solo("orquestador"))):
    return {"estado": bandeja.guardar(aviso)}


class Cierre(Base):
    tenant_id: str
    obra_id: str
    vigentes: list[str]
    revisados: list[str]


@app.post("/v1/avisos/cerrar")
def cerrar(c: Cierre, _=Depends(solo("orquestador"))):
    return {"cerrados": bandeja.cerrar(c.tenant_id, c.obra_id, c.vigentes, c.revisados)}


@app.get("/v1/avisos")
def listar(tenant: str = Depends(empresa)):
    return [{**a, "canal_previsto": CANAL[a["severidad"]][0], "plazo": CANAL[a["severidad"]][1], "enviado": False} for a in bandeja.listar(tenant)]


@app.get("/v1/registro")
def registro(tenant: str = Depends(empresa)):
    """Qué pasó con cada aviso, quién decidió y qué decía en ese momento."""
    return bandeja.registro(tenant)


@app.post("/v1/avisos/decision")
def decidir(d: Decision, tenant: str = Depends(empresa)):
    try:
        bandeja.decidir(tenant, d.obra_id, d.clave, d.huella, d.decision, d.cargo, d.motivo)
    except LookupError as e:
        raise HTTPException(404, str(e)) from None
    except OtroCargo as e:
        raise HTTPException(403, str(e)) from None
    except (YaDecidido, Cambio) as e:
        raise HTTPException(409, str(e)) from None
    return {"estado": d.decision, "enviado": False}
