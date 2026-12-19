"""Lo único que ve el navegador: entrega la pantalla y deja pasar tres pedidos. La llave de la empresa se queda aquí."""
import os
from pathlib import Path

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base
from fastapi import Depends, Header, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

app = crear("puerta")
PANTALLA = Path(__file__).resolve().parents[3] / "pantalla"


def misma_pagina(x_bunker_pantalla: str | None = Header(default=None)):
    """Otra página abierta en el mismo navegador no puede agregar esta cabecera sin permiso, y aquí no se da."""
    if x_bunker_pantalla != "1":
        raise HTTPException(403, "El pedido no viene de la pantalla de Bunker")


def pasar(metodo, vecino, ruta, servicio, **mas):
    try:
        return llamar(metodo, os.environ[f"BUNKER_{vecino}_URL"] + ruta, servicio, llave=os.environ["BUNKER_LLAVE_EMPRESA"], **mas)
    except FallaVecino as e:
        raise HTTPException(502, "No pudimos preguntarle a Bunker. Intenta de nuevo") from e


@app.middleware("http")
async def cabeceras(pedido: Request, seguir):
    r = await seguir(pedido)
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store" if pedido.url.path.startswith("/v1/") else "no-cache"
    return r


class Mensaje(Base):
    texto: str = Field(min_length=1, max_length=1200, pattern=r"\S")


@app.get("/v1/semaforo", dependencies=[Depends(misma_pagina)])
def semaforo():
    return pasar("GET", "NOTIFICACIONES", "/v1/semaforo", "notificaciones", reintentos=1)


@app.get("/v1/conversacion", dependencies=[Depends(misma_pagina)])
def conversacion():
    return pasar("GET", "ASISTENTE", "/v1/conversacion", "asistente", espera=40)


@app.post("/v1/mensajes", dependencies=[Depends(misma_pagina)])
def mensaje(m: Mensaje):
    return pasar("POST", "ASISTENTE", "/v1/mensajes", "asistente", cuerpo={"texto": m.texto}, espera=60)


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/gerente.html")


app.mount("/", StaticFiles(directory=PANTALLA), name="pantalla")
