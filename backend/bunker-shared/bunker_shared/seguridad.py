"""Llaves entre servicios: cada una dice quién llama, y cada servicio acepta solo a quien corresponde.

BUNKER_LLAVES = "orquestador:secreto,otro:secreto". Sin llaves configuradas, el servicio no atiende.
"""
import hmac
import os

from fastapi import Header, HTTPException


def leer_llaves(texto):
    llaves = {}
    for entrada in filter(None, (x.strip() for x in (texto or "").split(","))):
        nombre, _, secreto = entrada.partition(":")
        if not nombre or len(secreto) < 24:
            raise ValueError("Cada llave va como nombre:secreto, con un secreto de 24 caracteres o más")
        llaves[nombre] = secreto
    return llaves


def quien_llama(llave, variable="BUNKER_LLAVES"):
    llaves = leer_llaves(os.environ.get(variable))
    if not llaves:
        raise HTTPException(503, "El servicio no tiene llaves configuradas")
    if not llave:
        raise HTTPException(401, "Falta la llave del servicio")
    dueno = None
    for nombre, secreto in llaves.items():  # recorre todas: el tiempo no revela cuál calzó
        if hmac.compare_digest(llave.encode(), secreto.encode()):
            dueno = nombre
    if dueno is None:
        raise HTTPException(403, "Llave inválida")
    return dueno


def solo(*permitidos):
    """Dependencia de FastAPI: deja pasar solo a los servicios nombrados."""
    def revisar(x_bunker_llave: str | None = Header(default=None)):
        nombre = quien_llama(x_bunker_llave)
        if nombre not in permitidos:
            raise HTTPException(403, "Este servicio no puede usar esta ruta")
        return nombre
    return revisar


def empresa(x_bunker_llave: str | None = Header(default=None)):
    """La empresa sale de la llave, nunca del texto del pedido."""
    return quien_llama(x_bunker_llave, "BUNKER_LLAVES_EMPRESA")


def permiso(authorization: str | None = Header(default=None)):
    """El permiso corto de la corrida. Lo revisa el servicio de datos; aquí solo se lee."""
    tipo, _, valor = (authorization or "").partition(" ")
    if tipo.lower() != "bearer" or not valor:
        raise HTTPException(401, "Falta el permiso de la corrida")
    return valor
