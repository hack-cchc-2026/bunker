"""Deja borradores para una persona. Solo puede salir el correo de un aviso aprobado, a la dirección que escribió quien lo aprobó, y viene apagado. WhatsApp no está conectado."""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

from bunker_shared.agente import crear
from bunker_shared.contratos import Agente, Aviso, Base, Cargo, Direccion
from bunker_shared.seguridad import empresa, solo
from fastapi import Depends, HTTPException
from pydantic import AwareDatetime, Field, TypeAdapter, model_validator

from . import correo
from .bandeja import Bandeja, Cambio, OtroCargo, YaDecidido

app = crear("notificaciones")
bandeja = Bandeja(os.environ.get("BUNKER_BANDEJA", ":memory:"))
CANAL = {"critica": ("WhatsApp", "actuar a la brevedad"), "media": ("correo", "durante el día"), "baja": ("resumen semanal", "durante la semana")}


HORAS = TypeAdapter(dict[Literal["critica", "media", "baja"], Annotated[float, Field(gt=0, le=720)]]).validate_python(
    json.loads((Path(__file__).resolve().parent.parent / "plazos.json").read_text(encoding="utf-8"))["horas"])
if len(HORAS) != 3:
    raise ValueError("plazos.json: falta el plazo de una severidad")


class Decision(Base):
    obra_id: str
    clave: str
    decision: Literal["aprobado", "rechazado"]
    huella: str = Field(min_length=64, max_length=64)  # la que venía con el aviso que la persona leyó
    cargo: Cargo
    motivo: str = Field(default="", max_length=400)
    enviar_a: Direccion | None = None  # la escribe la persona al aprobar. Sin ella no sale ningún correo

    @model_validator(mode="after")
    def _explica(self):
        if self.decision == "rechazado" and not self.motivo.strip():
            raise ValueError("Para rechazar hay que decir por qué: así se corrige la regla")
        return self


@app.post("/v1/avisos")
def guardar(aviso: Aviso, _=Depends(solo("orquestador"))):
    return {"estado": bandeja.guardar(aviso)}


class Obra(Base):
    obra_id: str
    nombre: str = Field(min_length=1, max_length=80)


class Cierre(Base):
    tenant_id: str
    obra_id: str
    vigentes: list[str]
    revisados: list[str]
    falto: list[str]  # obligatorio: si no se sabe qué faltó, no se puede decir que se revisó completa
    datos_al: AwareDatetime | None = None
    datos_por_tema: dict[Agente, AwareDatetime] = {}
    obras: list[Obra] = []  # todas las de la empresa


@app.post("/v1/avisos/cerrar")
def cerrar(c: Cierre, _=Depends(solo("orquestador"))):
    return {"cerrados": bandeja.cerrar(c.tenant_id, c.obra_id, c.vigentes, c.revisados, c.falto, c.datos_al, [o.model_dump() for o in c.obras], c.datos_por_tema)}


class Escalar(Base):
    tenant_id: str
    obra_id: str | None = None  # sin obra, toda la empresa
    ahora: AwareDatetime


@app.post("/v1/avisos/escalar")
def escalar(e: Escalar, _=Depends(solo("orquestador"))):
    """Sube al gerente general lo que nadie decidió a tiempo. No envía nada: cambia quién puede decidir y lo anota."""
    return {"escalados": bandeja.escalar(e.tenant_id, e.ahora, HORAS, e.obra_id), "enviado": False}


def _vence(a):
    return (datetime.fromisoformat(a["pendiente_desde"]) + timedelta(hours=HORAS[a["severidad"]])).isoformat() if a["estado"] == "por_decidir" else None


@app.get("/v1/avisos")
def listar(tenant: str = Depends(empresa)):
    con_correo = correo.encendido(tenant)
    return [{**a, "canal_previsto": CANAL[a["severidad"]][0], "plazo": CANAL[a["severidad"]][1], "decidir_antes_de": _vence(a), "enviado": a.get("correo", {}).get("estado") == "enviado",
             **({"correo_disponible": True} if con_correo else {})} for a in bandeja.listar(tenant)]


@app.get("/v1/semaforo")
def semaforo(tenant: str = Depends(empresa)):
    """Una fila por obra, para el gerente general. La regla está en el README."""
    return bandeja.semaforo(tenant, datetime.now(timezone.utc))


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
    if d.decision != "aprobado" or not d.enviar_a:
        return {"estado": d.decision, "enviado": False}
    salida = _mandar(tenant, d)  # la aprobación ya quedó guardada, pase lo que pase aquí
    return {"estado": d.decision, "enviado": salida["estado"] == "enviado", "correo": salida}


def _mandar(tenant, d):
    if not correo.encendido(tenant):
        return {"estado": "fallido", "para": d.enviar_a, "cuando": None, "id": None, "motivo": "el envío de correos está apagado"}
    donde = (tenant, d.obra_id, d.clave, d.huella)
    aviso, idempotencia = bandeja.apartar_envio(*donde, d.enviar_a)
    if aviso is None:
        return idempotencia  # ya había salido: no se repite
    try:
        return bandeja.anotar_envio(*donde, id_resend=correo.enviar(aviso, d.enviar_a, idempotencia, tenant))
    except correo.NoSalio as e:
        return bandeja.anotar_envio(*donde, motivo=str(e))
    except Exception:  # un error nuestro tampoco puede botar una aprobación que ya está guardada. Sin detalle: podría traer datos
        return bandeja.anotar_envio(*donde, motivo="Bunker no pudo preparar el correo")


class Borrador(Base):
    para: Direccion
    asunto: str = Field(min_length=1, max_length=200, pattern=r"\S")
    cuerpo: str = Field(min_length=1, max_length=5000, pattern=r"\S")
    pedido: str = Field(pattern=r"^[0-9a-f]{16}$")  # uno por borrador: apretar dos veces no lo manda dos veces


TOPE = 20  # borradores por hora
_salidas: list[float] = []


@app.post("/v1/borrador")
def mandar_borrador(b: Borrador, tenant: str = Depends(empresa)):
    if not (permitidos := correo.destinos()):
        return {"enviado": False, "motivo": "el envío de correos está apagado"}
    if "*" not in permitidos and b.para.lower() not in permitidos:  # con «*» sale a la dirección que escriba la persona, siempre con el tope por hora
        return {"enviado": False, "motivo": "en la demo solo salen correos a direcciones autorizadas"}
    ahora = time.monotonic()
    _salidas[:] = [t for t in _salidas if ahora - t < 3600]
    if len(_salidas) >= TOPE:
        return {"enviado": False, "motivo": "ya salieron muchos correos en esta hora"}
    _salidas.append(ahora)
    try:
        correo.enviar_borrador(b.para, b.asunto, b.cuerpo, f"borrador-{b.pedido}", tenant)
    except correo.NoSalio as e:
        return {"enviado": False, "motivo": str(e)}
    return {"enviado": True}
