"""API de los agentes. Documentación interactiva en /docs."""
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import vigia  # primero: agrega api/ a la ruta
import datos
import memoria


@asynccontextmanager
async def vida(app):
    with memoria.abrir() as m:
        app.state.vigia = vigia.construir(m)
        yield


app = FastAPI(title="Bunker: agentes", version="0.1", lifespan=vida)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(100\.65\.253\.46|localhost|127\.0\.0\.1):\d+",
                   allow_methods=["GET", "POST"], allow_headers=["content-type"])


class Decision(BaseModel):
    estado: Literal["aprobado", "editado", "rechazado"]
    persona: str = Field(min_length=1, description="Quién decide. Sin verificar: los permisos son T25")
    motivo: str | None = None


@app.post("/proyectos/{id}/vigia")
def revisar(id: str):
    """Revisa la obra ahora. Si falta caja, deja un aviso y queda esperando la decisión."""
    try:
        return vigia.revisar(app.state.vigia, id)
    except LookupError as e:
        raise HTTPException(404, str(e))


@app.get("/avisos")
def avisos(proyecto: str | None = None, estado: str | None = None):
    with datos.conectar() as con:
        return con.execute("select * from bunker.avisos where (%(p)s::text is null or proyecto = %(p)s) "
                           "and (%(e)s::text is null or estado = %(e)s) order by id desc limit 100",
                           {"p": proyecto, "e": estado}).fetchall()


@app.post("/avisos/{id}/decidir")
def decidir(id: int, d: Decision):
    """Retoma el grafo donde quedó y registra la decisión. No cambia la proyección ni envía nada."""
    try:
        return vigia.decidir(app.state.vigia, id, d.estado, d.persona, d.motivo)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/vigia/grafo")
def diagrama():
    """Diagrama del grafo en Mermaid, generado desde el código."""
    return {"mermaid": app.state.vigia.get_graph().draw_mermaid()}
