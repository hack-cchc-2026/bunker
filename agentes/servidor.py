"""API de los agentes. Documentación interactiva en /docs."""
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import vigia  # primero: agrega api/ a la ruta
import consejero
import datos
import memoria


@asynccontextmanager
async def vida(app):
    with memoria.abrir() as m:
        app.state.vigia, app.state.consejero = vigia.construir(m), consejero.construir(m)
        yield


app = FastAPI(title="Bunker: agentes", version="0.1", lifespan=vida)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(100\.65\.253\.46|localhost|127\.0\.0\.1):\d+",
                   allow_methods=["GET", "POST"], allow_headers=["content-type"])


class Decision(BaseModel):
    estado: Literal["aprobado", "editado", "rechazado"]
    persona: str = Field(min_length=1, description="Quién decide. Sin verificar: los permisos son T25")
    motivo: str | None = Field(default=None, description="Obligatorio al rechazar un consejo")
    opcion: str | None = Field(default=None, description="Consejero, al editar: otra opción de la lista")
    mensaje: str | None = Field(default=None, max_length=2000, description="Consejero, al editar: mensaje corregido")


class Consulta(BaseModel):
    dias_pago: int = Field(ge=1, le=365, description="Plazo que avisó la inmobiliaria")
    dias_pactados: int | None = Field(default=None, ge=1, le=365, description="Si falta, el vigente o 30")
    contratista: str | None = Field(default=None, description="Proyecto del contratista, para ver el efecto en su caja")
    compra_partida: str | None = Field(default=None, description="Gasto que se podría comprar por anticipado")
    compra_alza_anual_pct: float = Field(default=7.7, ge=0, le=200)
    compra_meses: int = Field(default=3, ge=1, le=12)
    tasa_linea_mensual_pct: float = Field(default=1.5, ge=0, le=20)


class Respuesta(BaseModel):
    acepta: bool
    persona: str = Field(min_length=1, description="Quién anota la respuesta")
    motivo: str | None = None


def responder(f, *args, **kw):
    try:
        return f(*args, **kw)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except (RuntimeError, consejero.Conflicto) as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/proyectos/{id}/vigia")
def revisar(id: str):
    """Revisa la obra ahora. Si falta caja, deja un aviso y queda esperando la decisión."""
    return responder(vigia.revisar, app.state.vigia, id)


@app.post("/proyectos/{id}/consejero")
def aconsejar(id: str, c: Consulta):
    """Compara las opciones ante un pago más tardío y deja una recomendación para decidir."""
    d = c.model_dump()
    fijos = {k: d.pop(k) for k in ("dias_pago", "dias_pactados", "contratista")}
    return responder(consejero.aconsejar, app.state.consejero, id, **fijos, parametros=d)


@app.get("/avisos")
def avisos(proyecto: str | None = None, estado: str | None = None):
    with datos.conectar() as con:
        return con.execute("select * from bunker.avisos where (%(p)s::text is null or proyecto = %(p)s) "
                           "and (%(e)s::text is null or estado = %(e)s) order by id desc limit 100",
                           {"p": proyecto, "e": estado}).fetchall()


@app.post("/avisos/{id}/decidir")
def decidir(id: int, d: Decision):
    """Retoma el grafo donde quedó y registra la decisión. No envía nada."""
    with datos.conectar() as con:
        a = con.execute("select propuesta->>'agente' as agente from bunker.avisos where id = %s", (id,)).fetchone()
    if a and a["agente"] == "consejero":
        return responder(consejero.decidir, app.state.consejero, id, d.estado, d.persona, d.motivo, d.opcion, d.mensaje)
    return responder(vigia.decidir, app.state.vigia, id, d.estado, d.persona, d.motivo)


@app.post("/avisos/{id}/respuesta")
def respuesta(id: int, r: Respuesta):
    """Anota si la contraparte aceptó. Si acepta, cambia la proyección; si no, el Consejero propone otra opción."""
    return responder(consejero.responder, app.state.consejero, id, r.acepta, r.persona, r.motivo)


@app.get("/vigia/grafo")
def diagrama():
    """Diagrama del grafo en Mermaid, generado desde el código."""
    return {"mermaid": app.state.vigia.get_graph().draw_mermaid()}


@app.get("/consejero/grafo")
def diagrama_consejero():
    return {"mermaid": app.state.consejero.get_graph().draw_mermaid()}
