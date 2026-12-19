import os
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base, Cargo, Contraste, Veredicto
from bunker_shared.seguridad import permiso, quien_llama, solo
from fastapi import Depends, HTTPException
from pydantic import SecretStr

from . import pronostico
from .documentos import Documento, preparar
from .dominio import contrastar

app = crear("supervisor")


def datos(metodo, ruta, p, **mas):
    return llamar(metodo, os.environ["BUNKER_DATOS_URL"] + ruta, "datos", permiso=p, llave=os.environ["BUNKER_DATOS_LLAVE"], **mas)


def buscador(p, run_id):
    def buscar(ref):
        r = datos("GET", "/v1/respaldo", p, params={"ref": ref})
        if r["run_id"] != run_id:
            raise HTTPException(403, "El permiso es de otra corrida")
        return r["respaldo"]
    return buscar


@app.post("/v1/contrastar")
def revisar(pedido: Contraste, _=Depends(solo("orquestador")), p: str = Depends(permiso)) -> Veredicto:
    try:
        return contrastar(pedido.hallazgo_id, pedido.evidencia, buscador(p, pedido.run_id))
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None


# --- Obras versionadas. El supervisor es el único que publica versiones; lo pide el orquestador, con un permiso de una sola obra.

def _pasar(hacer):
    """Un choque de versiones pasa como 409: hay que volver a calcular."""
    try:
        return hacer()
    except FallaVecino as e:
        raise HTTPException(e.codigo if e.codigo in (404, 409) else 502, str(e)) from None


@app.post("/v1/documentos")
def recibir(d: Documento, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    leido = _pasar(lambda: datos("GET", "/v1/vigentes", p))
    try:
        cuerpo = preparar(d, leido)
    except ValueError as e:
        return {"resultado": "rechazado", "motivo": str(e), "version": None}
    r = _pasar(lambda: datos("POST", "/v1/versiones", p, cuerpo=cuerpo))
    return {"resultado": r["version"]["estado"] if r["nueva"] else "sin_cambios", "version": r["version"], "motivo": cuerpo["motivo"]}


@app.post("/v1/pronostico")
def pronosticar(_=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """Lee lo vigente, calcula, comprueba con segunda fuente y publica. Si algo falta, no publica y el pronóstico anterior sigue."""
    leido = _pasar(lambda: datos("GET", "/v1/vigentes", p))
    try:
        pronostico.separar(leido["vigentes"])
        try:
            externos = llamar("GET", os.environ["BUNKER_ECONOMIA_URL"] + "/v1/indicadores", "economia", llave=os.environ["BUNKER_ECONOMIA_LLAVE"], reintentos=1)
        except FallaVecino as e:  # sin el dato de afuera, el costo bajaría sin motivo
            raise pronostico.SinPronostico(f"No se pudo leer la fuente externa ({e})") from None
        calculo = pronostico.calcular(leido["vigentes"], externos)
    except pronostico.SinPronostico as e:
        return {"resultado": "sin_version", "motivo": str(e), "version": None}
    veredicto = _pasar(lambda: contrastar("pronostico", pronostico.evidencia(leido["vigentes"]), buscador(p, leido["run_id"])))
    hoy, vigencia = datetime.now(ZoneInfo("America/Santiago")).date(), float(os.environ.get("BUNKER_DATOS_VIGENTES_DIAS", 31))
    cuerpo, igual, motivo = pronostico.armar(leido, calculo, externos, veredicto, hoy, vigencia)
    if cuerpo is None:
        return {"resultado": "sin_cambios", "motivo": motivo, "version": igual}
    r = _pasar(lambda: datos("POST", "/v1/versiones", p, cuerpo=cuerpo))
    return {"resultado": r["version"]["estado"], "motivo": cuerpo["motivo"], "version": r["version"]}


class Resolucion(Base):
    version_id: int
    decision: Literal["aprobar", "rechazar"]
    cargo: Cargo
    motivo: str = ""
    llave_persona: SecretStr  # no se muestra si algo la escribe en un registro


@app.post("/v1/decision")
def decidir(r: Resolucion, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """La llave de la persona solo se comprueba aquí. No se guarda ni se devuelve: en la fila queda el cargo."""
    empresa = quien_llama(r.llave_persona.get_secret_value(), "BUNKER_LLAVES_PERSONA")
    if empresa != _pasar(lambda: datos("GET", "/v1/vigentes", p))["tenant_id"]:
        raise HTTPException(403, "La llave es de otra empresa")
    return _pasar(lambda: datos("POST", f"/v1/versiones/{r.version_id}/decision", p, cuerpo={"decision": r.decision, "cargo": r.cargo, "motivo": r.motivo}))
