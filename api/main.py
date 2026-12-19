"""API de Bunker. Documentación interactiva en /docs."""
import json
import logging
import os
import sys
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, FiniteFloat

import aprobacion
import cierre
import datos

sys.path.append(str(Path(__file__).resolve().parents[1] / "motor"))
import falta_caja  # noqa: E402

# Con otra base (BUNKER_DB) no se llama por defecto al Vigía del equipo: revisaría la base real.
AGENTES = os.environ.get("BUNKER_AGENTES_URL", "" if "BUNKER_DB" in os.environ else "http://100.65.253.46:19007")
ESPERA_VIGIA = 20  # segundos; el modelo local puede tardar más y quien aprueba no debe quedar esperando

app = FastAPI(title="Bunker: caja de proyectos", version="0.2")
# Solo se ve por Tailscale; las pantallas del equipo corren en otros puertos del mismo servidor.
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(100\.65\.253\.46|localhost|127\.0\.0\.1):\d+",
                   allow_methods=["GET", "POST"], allow_headers=["content-type"])


@app.exception_handler(RequestValidationError)
def datos_invalidos(_, e):
    """El 422 de siempre. El error repite lo recibido, y un NaN no se puede escribir en JSON: va como texto."""
    detalle = json.loads(json.dumps(jsonable_encoder(e.errors())), parse_constant=str)
    return JSONResponse({"detail": detalle}, 422)


class Cierre(BaseModel):
    reales: dict[str, FiniteFloat] = Field(description="Monto real del mes por partida, en millones")
    decisiones: dict[str, str] = Field(default={}, description="Regla elegida por la persona, por partida")


class Variable(BaseModel):
    supuesto: float = Field(ge=0, le=100_000, description="Con qué valor se evaluó")
    actual: float = Field(ge=0, le=100_000, description="Cómo está hoy")


class Variables(BaseModel):
    variables: dict[str, Variable] = Field(description="Por id de riesgo de motor/riesgos.json",
                                           examples=[{"pago_atrasado": {"supuesto": 28, "actual": 56}}])


class Decision(BaseModel):
    estado: Literal["aprobado", "editado", "rechazado"]
    persona: str = Field(min_length=1, description="Quién decide. Sin verificar: los permisos son T25")
    motivo: str | None = Field(default=None, description="Obligatorio al rechazar")
    decisiones: dict[str, str] = Field(default={}, description="Solo al editar: regla por partida")


def responder(f, *args):
    try:
        return f(*args)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except aprobacion.Conflicto as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


def proyecto(id):
    with datos.conectar() as con:
        p = datos.leer(con, id)
    if not p:
        raise HTTPException(404, f"No existe el proyecto {id}")
    return p


def revisar_vigia(id):
    """Pide al Vigía que mire la obra de nuevo. El cierre ya está guardado: ninguna falla aquí puede botarlo."""
    try:
        with urlopen(Request(f"{AGENTES}/proyectos/{quote(id, safe='')}/vigia", method="POST"), timeout=ESPERA_VIGIA) as r:
            return {"revision": "hecha", **json.load(r)}
    except Exception as e:
        logging.warning("Revisión del Vigía pendiente en %s: %s", id, e)
        return {"revision": "pendiente", "mensaje": "El cierre quedó guardado, pero el Vigía no confirmó la revisión: "
                "sus avisos pueden tener cifras anteriores. Se revisa solo a las 7:00, o antes con "
                f"POST /proyectos/{id}/vigia "
                "en el servicio de agentes."}


@app.get("/proyectos")
def listar():
    with datos.conectar() as con:
        return con.execute("select id, nombre, rol, mes_actual from bunker.proyectos order by id").fetchall()


@app.get("/proyectos/{id}")
def obra(id: str):
    """Datos, supuestos y partidas mes a mes."""
    return proyecto(id)


@app.get("/proyectos/{id}/caja")
def caja(id: str):
    """Saldo por mes, primer mes sin caja, TIR y ROI."""
    return cierre.indicadores(proyecto(id))


@app.get("/proyectos/{id}/alertas")
def alertas(id: str):
    return cierre.alertas(proyecto(id))


@app.post("/proyectos/{id}/diagnostico")
def diagnosticar(id: str, d: Variables):
    """Cuándo falta caja, cuánto y por qué, según cómo están hoy los riesgos. NO guarda nada."""
    p = proyecto(id)
    if "atraso_obra" in d.variables:
        # Se mide contra las semanas de obra ya corridas. Sin ellas, el motor diría que no hay atraso.
        o = responder(falta_caja._a_obra, p)
        if o["semana_actual"] <= o["semana_inicio"]:
            raise HTTPException(422, "La obra aún no parte: no se puede medir su atraso")
    return responder(falta_caja.diagnostico, p, d.model_dump()["variables"])


@app.get("/proyectos/{id}/escenarios")
def escenarios(id: str):
    """Caja normal, mala y muy mala. Los tamaños de cada riesgo son supuestos por validar."""
    p = proyecto(id)
    if p["mes_actual"] >= max((m for x in p["partidas"] for m in x["flujo"]), default=0):
        raise HTTPException(422, "El proyecto ya no tiene meses por proyectar")
    return responder(falta_caja.escenarios, p)


@app.post("/proyectos/{id}/cierre/simular")
def simular_cierre(id: str, datos_mes: Cierre):
    """Propone el cierre del mes siguiente y muestra antes y después. NO guarda nada."""
    return responder(cierre.cerrar_mes, proyecto(id), datos_mes.reales, datos_mes.decisiones)


@app.post("/proyectos/{id}/cierre", status_code=201)
def proponer_cierre(id: str, datos_mes: Cierre):
    """Deja el cierre pendiente. La proyección no cambia hasta que una persona decide."""
    return responder(aprobacion.proponer, id, datos_mes.reales, datos_mes.decisiones)


@app.get("/proyectos/{id}/cierres")
def cierres(id: str):
    """Historial: qué se propuso, quién decidió, cuándo y por qué."""
    return aprobacion.historial(id)


@app.post("/cierres/{aviso}/decidir")
def decidir_cierre(aviso: int, d: Decision):
    """Aprueba, edita o rechaza. Solo al aprobar o editar se guarda el mes y cambia la proyección.

    `vigia` dice si el Vigía alcanzó a revisar la obra con la proyección nueva (null al rechazar).
    """
    r = responder(aprobacion.decidir, aviso, d.estado, d.persona, d.motivo, d.decisiones)
    return {**r, "vigia": None if d.estado == "rechazado" else revisar_vigia(r["proyecto"])}
