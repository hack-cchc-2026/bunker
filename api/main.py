"""API de Bunker. Documentación interactiva en /docs."""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import cierre
import datos

app = FastAPI(title="Bunker: caja de proyectos", version="0.1")
# Solo se ve por Tailscale; las pantallas del equipo corren en otros puertos del mismo servidor.
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(100\.65\.253\.46|localhost|127\.0\.0\.1):\d+",
                   allow_methods=["GET", "POST"], allow_headers=["content-type"])


class Cierre(BaseModel):
    reales: dict[str, float] = Field(description="Monto real del mes por partida, en millones")
    decisiones: dict[str, str] = Field(default={}, description="Regla elegida por la persona, por partida")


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
    try:
        return cierre.cerrar_mes(proyecto(id), datos_mes.reales, datos_mes.decisiones)
    except ValueError as e:
        raise HTTPException(422, str(e))
