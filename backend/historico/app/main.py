"""Lee todas las versiones y escribe solo en su tabla de eventos. No publica, no aprueba y no corrige."""
import os
from datetime import datetime, timezone

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException

from . import dominio

app = crear("historico")


def datos(metodo, ruta, p, **mas):
    try:
        return llamar(metodo, os.environ["BUNKER_DATOS_URL"] + ruta, "datos", permiso=p, llave=os.environ["BUNKER_DATOS_LLAVE"], **mas)
    except FallaVecino as e:
        raise HTTPException(409 if e.codigo == 409 else 502, e.detalle if e.codigo == 409 and e.detalle else str(e)) from None  # 409: esa obra no guarda versiones


@app.post("/v1/registrar")
def registrar(_=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """Anota los cambios y las inconsistencias nuevas. Repetirlo no duplica."""
    todo, anotados = datos("GET", "/v1/versiones", p), datos("GET", "/v1/historico", p)
    encontradas = dominio.inconsistencias(todo["versiones"])
    eventos = dominio.cambios(todo["versiones"], todo["cambios"]) + dominio.eventos_de_alertas(encontradas, anotados, datetime.now(timezone.utc).isoformat())
    nuevos = datos("POST", "/v1/historico", p, cuerpo=eventos)["nuevos"] if eventos else []
    return {"nuevos": nuevos, "alertas": list(encontradas.values())}


@app.get("/v1/linea")
def linea(_=Depends(solo("orquestador")), p: str = Depends(permiso)):
    todo = datos("GET", "/v1/versiones", p)
    motivo = {e["version_id"]: e["motivo"] for e in todo["cambios"]}  # el del último cambio
    return {"al_dia": dominio.al_dia(todo["versiones"]), "danadas": dominio.danadas(todo["versiones"]), "pronosticos": dominio.linea(todo["versiones"], todo["cambios"]), "eventos": datos("GET", "/v1/historico", p), "alertas": list(dominio.inconsistencias(todo["versiones"]).values()),
            "documentos": [{k: v[k] for k in ("id", "tipo", "nombre", "version", "estado", "hash_contenido", "original", "reemplaza_a", "confianza", "fuente", "fecha", "autor")} | {"motivo": motivo.get(v["id"]) if v["estado"] == "a_revisar" else None} for v in todo["versiones"] if v["tipo"] != "pronostico"]}


@app.get("/v1/traza")
def traza(version_id: int, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    try:
        return dominio.traza(datos("GET", "/v1/versiones", p)["versiones"], version_id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from None


@app.get("/v1/exposicion")
def exposicion(_=Depends(solo("orquestador")), p: str = Depends(permiso)):
    todo = datos("GET", "/v1/versiones", p, params={"empresa": True})
    return {"rut_empresa": todo["rut_empresa"], **dominio.exposicion(todo["versiones"])}
