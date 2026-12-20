"""Único dueño de los datos. Los agentes no entran a la base: piden aquí, con el permiso de su corrida."""
import os
from datetime import date
from pathlib import Path
from typing import Literal

from bunker_shared.agente import crear
from bunker_shared.contratos import Agente, Base
from bunker_shared.seguridad import permiso, quien_llama, solo
from fastapi import Depends, Header, HTTPException
from pydantic import Field

from .corridas import VIGENCIA, Corridas, PermisoInvalido
from .pronostico import SIN_DATOS_DE_OBRA, conectar
from .repositorio import CasosJson, Mejora, NoExiste, SinPago

app = crear("datos")
casos = CasosJson(os.environ.get("BUNKER_CASOS") or Path(__file__).resolve().parent.parent / "ejemplos", os.environ.get("BUNKER_PLAZOS"))
corridas = Corridas()


class Pedido(Base):
    tenant_id: str
    obra_id: str
    agente: Agente | Literal["supervisor"]


class AvisoDePago(Base):
    tenant_id: str
    obra_id: str
    dias_avisados: int = Field(ge=1, le=365, strict=True)
    fecha_aviso: date
    documento: str = Field(min_length=1, max_length=120)


def corrida(p: str = Depends(permiso), x_bunker_llave: str | None = Header(default=None)):
    """El permiso solo le sirve al agente para el que se abrió: un permiso copiado no alcanza."""
    nombre = quien_llama(x_bunker_llave)
    try:
        c = corridas.de(p)
    except PermisoInvalido as e:
        raise HTTPException(401, str(e)) from None
    if nombre != c.agente:
        raise HTTPException(403, "El permiso es de otro agente")
    return c


registro = conectar(app, casos, corrida)


@app.get("/v1/corrida")
def de_quien(_=Depends(solo("biblioteca")), p: str = Depends(permiso)):
    """Para que la biblioteca sepa a quién atiende. Solo dice de quién es el permiso: con su llave, la biblioteca no lee ningún tema."""
    try:
        c = corridas.de(p)
    except PermisoInvalido as e:
        raise HTTPException(401, str(e)) from None
    return {"tenant_id": c.tenant_id, "obra_id": c.obra_id, "run_id": c.run_id, "agente": c.agente}


@app.post("/v1/corridas", status_code=201)
def abrir(pedido: Pedido, _=Depends(solo("orquestador"))):
    if pedido.agente in SIN_DATOS_DE_OBRA:
        raise HTTPException(403, "Ese agente solo trabaja con fuentes públicas")
    try:
        casos.exigir(pedido.tenant_id, pedido.obra_id)
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None
    c, secreto = corridas.abrir(pedido.tenant_id, pedido.obra_id, pedido.agente)
    return {"run_id": c.run_id, "permiso": secreto, "vence_en": VIGENCIA, "tipo_obra": casos.ficha(pedido.tenant_id, pedido.obra_id)["tipo"]}


@app.get("/v1/obras")
def obras(tenant_id: str, _=Depends(solo("orquestador", "buzon"))):
    return casos.obras(tenant_id)


@app.post("/v1/avisos-de-pago", status_code=201)
def aviso_de_pago(a: AvisoDePago, _=Depends(solo("buzon"))):
    try:
        casos.avisar_pago(a.tenant_id, a.obra_id, a.dias_avisados, a.fecha_aviso, a.documento)
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None
    except SinPago as e:
        raise HTTPException(409, str(e)) from None
    except Mejora as e:
        raise HTTPException(422, str(e)) from None
    return {"estado": "guardado"}


@app.get("/v1/avisos-de-pago")
def plazo_vigente(tenant_id: str, obra_id: str, _=Depends(solo("buzon"))):
    try:
        return casos.plazo_vigente(tenant_id, obra_id)
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None


@app.get("/v1/condiciones")
def condiciones(tenant_id: str, obra_id: str, _=Depends(solo("buzon"))):
    """Lo que Bunker tiene hoy del contrato, para compararlo con uno que se suba. Solo se lee."""
    try:
        hoy = (casos.tema(tenant_id, obra_id, "contratos")[1] or {}).get("condiciones", {})
    except NoExiste as e:
        raise HTTPException(404, str(e)) from None
    return {campo: {"valor": c["valor"], "confirmada": bool(c.get("confirmada_por"))} for campo, c in hoy.items()}


@app.delete("/v1/corridas/{run_id}")
def cerrar(run_id: str, _=Depends(solo("orquestador"))):
    corridas.cerrar(run_id)
    return {"estado": "cerrada"}


@app.get("/v1/tema")
def tema(c=Depends(corrida)):
    """Cada agente recibe solo su tema. No puede pedir otro: no hay dónde decirlo."""
    if c.agente == "supervisor":
        raise HTTPException(403, "El supervisor solo ve respaldos")
    if c.agente == "historico":
        raise HTTPException(403, "El histórico lee versiones, no temas")
    actualizado, datos = registro.tema(c) if casos.versionada(c.tenant_id, c.obra_id) else casos.tema(c.tenant_id, c.obra_id, c.agente)
    return {"tenant_id": c.tenant_id, "obra_id": c.obra_id, "run_id": c.run_id, "actualizado": actualizado, "datos": datos}


@app.get("/v1/respaldo")
def respaldo(ref: str, c=Depends(corrida)):
    if c.agente != "supervisor":
        raise HTTPException(403, "Solo el supervisor ve los respaldos")
    r = registro.respaldo(c, ref) if casos.versionada(c.tenant_id, c.obra_id) else casos.respaldo(c.tenant_id, c.obra_id, ref)
    return {"run_id": c.run_id, "ref": ref, "respaldo": r}
