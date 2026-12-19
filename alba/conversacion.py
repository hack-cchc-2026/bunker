"""Da permiso para conversar con Alba: revisa la sesión y pide a ElevenLabs una conexión firmada de corta duración.

La llave y el identificador del agente viven fuera del repo. Al navegador solo llega la conexión, que vence a los 15 minutos.
Las cifras no pasan por aquí: las piden las herramientas del navegador, con la cookie de la persona.
El agente se crea con agente_voz.py. `servidor.py` suma esta ruta solo si el archivo existe.
"""
import hashlib
import json
import logging
import os
import re
import time
from collections import deque
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response

from reenvio import con_sesion

ELEVENLABS = "https://api.elevenlabs.io/v1/convai"
LLAVES = Path(os.environ.get("BUNKER_VOZ_ENV", Path.home() / ".config/hack/elevenlabs.env"))
AGENTE = Path(os.environ.get("BUNKER_VOZ_AGENTE", Path.home() / ".config/hack/bunker-voz-agente.json"))
MAXIMO, VENTANA = 20, 600   # conversaciones por persona cada 10 minutos: cuida los minutos de la cuenta
SIN_VOZ = "La conversación por voz no está disponible. Puedes seguir con Alba por texto."

router = APIRouter()
pedidos: dict[str, deque] = {}   # en memoria: alcanza para un solo proceso


def llave_elevenlabs():
    try:
        t = LLAVES.read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"""^\s*(?:export\s+)?ELEVENLABS_API_KEY\s*=\s*["']?([^"'\s]+)""", t, re.M)
    return m and m[1]


def identificadores():
    try:
        return json.loads(AGENTE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


async def exigir_sesion(quien: dict | None = Depends(con_sesion)):
    """La sesión la revisa el reenvío contra la API. Sin login no hay voz, tampoco en modo demostración: gasta minutos."""
    if not isinstance(quien, dict) or not quien.get("persona"):
        raise HTTPException(401, "Entra con tu cuenta para hablar con Alba")
    return quien


def contar(quien):
    """El límite es por persona y empresa: salir y volver a entrar no lo reinicia."""
    empresa = quien.get("empresa")
    empresa = empresa.get("id") if isinstance(empresa, dict) else empresa
    clave, ahora = hashlib.sha256(f"{empresa}|{quien['persona']}".encode()).hexdigest(), time.monotonic()
    for k in [k for k, v in pedidos.items() if not v or ahora - v[-1] > VENTANA]:
        del pedidos[k]
    cola = pedidos.setdefault(clave, deque())
    while cola and ahora - cola[0] > VENTANA:
        cola.popleft()
    if len(cola) >= MAXIMO:
        raise HTTPException(429, "Ya abriste varias conversaciones seguidas. Espera unos minutos o sigue por texto",
                            headers={"Retry-After": str(int(VENTANA - (ahora - cola[0])) + 1)})
    cola.append(ahora)


@router.post("/api/voz/sesion")
async def abrir(respuesta: Response, quien: dict = Depends(exigir_sesion)):
    """Conexión firmada para una conversación. No se guarda ni se anota en el registro."""
    contar(quien)
    llave, agente = llave_elevenlabs(), identificadores().get("agente")
    if not llave or not agente:
        logging.warning("Falta la llave de ElevenLabs o crear el agente con agente_voz.py")
        raise HTTPException(503, SIN_VOZ)
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"{ELEVENLABS}/conversation/get-signed-url", params={"agent_id": agente}, headers={"xi-api-key": llave})
        r.raise_for_status()
        url = r.json()["signed_url"]
        if not isinstance(url, str) or not url.startswith("wss://"):
            raise ValueError
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as e:
        # Solo el tipo de error: el texto completo trae la dirección con el identificador del agente.
        logging.warning("ElevenLabs no entregó la conexión: %s", type(e).__name__)
        raise HTTPException(503, SIN_VOZ)
    respuesta.headers["Cache-Control"] = "no-store"
    return {"conexion": url}
