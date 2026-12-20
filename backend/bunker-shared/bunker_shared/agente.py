"""Borde igual para todos los agentes: POST /run y GET /health. Cada agente solo escribe su función `revisar`."""
import logging
import os
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException

from .cliente import FallaVecino, llamar
from .contratos import VERSION, Entrada, Salida
from .seguridad import permiso, solo

DATOS_MALOS = (ValueError, LookupError, TypeError, AttributeError, ArithmeticError)  # lo que lanza un dato que falta o viene raro
log = logging.getLogger("bunker")


def crear(servicio, **mas):
    app = FastAPI(title=f"Bunker · {servicio}", version=VERSION, **mas)

    @app.get("/health")
    def health():
        return {"estado": "ok", "servicio": servicio, "version": VERSION}

    return app


def pedir_tema(permiso_corrida):
    """El agente pide los datos de su corrida. No dice de qué empresa: eso ya está en el permiso."""
    return llamar("GET", os.environ["BUNKER_DATOS_URL"] + "/v1/tema", "datos", permiso=permiso_corrida, llave=os.environ["BUNKER_DATOS_LLAVE"])


def comprobar_corrida(entrada, tema):
    """La empresa la manda el permiso. Si el cuerpo dice otra, se rechaza."""
    if any(tema[k] != getattr(entrada, k) for k in ("tenant_id", "obra_id", "run_id")):
        raise HTTPException(403, "El permiso es de otra empresa, obra o corrida")


def crear_agente(nombre, revisar, respaldar=None):
    """revisar(datos) -> lista de Hallazgo. Es código puro: no sabe de red, llaves ni empresas.

    respaldar(hallazgos, permiso) -> los mismos, con el documento de cada dato. Opcional: no cambia nada más, y si falla los devuelve igual."""
    app = crear(f"agente-{nombre}")

    @app.post("/run")
    def run(entrada: Entrada, _quien: str = Depends(solo("orquestador")), p: str = Depends(permiso)) -> Salida:
        salida = lambda estado, **mas: Salida(agente=nombre, run_id=entrada.run_id, estado=estado, **mas)
        try:
            tema = pedir_tema(p)
            comprobar_corrida(entrada, tema)
            if not tema["datos"]:
                return salida("sin_datos", mensaje="La obra no tiene datos de este tema")
            al = datetime.fromisoformat(tema["actualizado"])
            if entrada.desde and al <= entrada.desde:
                return salida("sin_cambios", datos_al=al)
            hallazgos = revisar(tema["datos"])
            return salida("ok", datos_al=al, hallazgos=respaldar(hallazgos, p) if respaldar else hallazgos)
        except FallaVecino as e:
            return salida("error", mensaje=str(e))
        except DATOS_MALOS as e:
            log.warning("agente %s: datos que no se pueden usar (%s)", nombre, type(e).__name__)
            return salida("error", mensaje="Los datos de la obra vienen incompletos o no se pueden usar")

    return app
