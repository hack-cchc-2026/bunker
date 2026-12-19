"""API de Bunker. Documentación interactiva en /docs."""
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import aprobacion
import cierre
import datos

app = FastAPI(title="Bunker: caja de proyectos", version="0.2")
# Solo se ve por Tailscale; las pantallas del equipo corren en otros puertos del mismo servidor.
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(100\.65\.253\.46|localhost|127\.0\.0\.1):\d+",
                   allow_methods=["GET", "POST"], allow_headers=["content-type"])


class Cierre(BaseModel):
    reales: dict[str, float] = Field(description="Monto real del mes por partida, en millones")
    decisiones: dict[str, str] = Field(default={}, description="Regla elegida por la persona, por partida")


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
    """Aprueba, edita o rechaza. Solo al aprobar o editar se guarda el mes y cambia la proyección."""
    return responder(aprobacion.decidir, aviso, d.estado, d.persona, d.motivo, d.decisiones)
