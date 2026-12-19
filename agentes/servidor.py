"""API de los agentes. Documentación interactiva en /docs."""
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, StringConstraints

import vigia  # primero: agrega api/ a la ruta
import cobros
import consejero
import correo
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


# Postgres no guarda el carácter nulo: se rechaza en la entrada.
SIN_NULO = r"^[^\x00]*$"
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=SIN_NULO)]
Proyecto = Annotated[str, Path(max_length=200, pattern=SIN_NULO)]
Filtro = Annotated[str | None, Query(max_length=200, pattern=SIN_NULO)]
Aviso = Annotated[int, Path(ge=1, le=2**63 - 1)]


class Decision(BaseModel):
    estado: Literal["aprobado", "editado", "rechazado"]
    persona: Texto = Field(description="Quién decide. Sin verificar: los permisos son T25")
    motivo: Texto | None = Field(default=None, description="Obligatorio al rechazar un consejo")
    opcion: Texto | None = Field(default=None, description="Consejero, al editar: otra opción de la lista")
    mensaje: Texto | None = Field(default=None, description="Consejero, al editar: mensaje corregido")


class Consulta(BaseModel):
    dias_pago: int = Field(ge=1, le=365, description="Plazo que avisó la inmobiliaria")
    dias_pactados: int | None = Field(default=None, ge=1, le=365, description="Si falta, el vigente o 30")
    contratista: Texto | None = Field(default=None, description="Proyecto del contratista, para ver el efecto en su caja")
    compra_partida: Texto | None = Field(default=None, description="Gasto que se podría comprar por anticipado")
    compra_alza_anual_pct: float = Field(default=7.7, ge=0, le=200)
    compra_meses: int = Field(default=3, ge=1, le=12)
    tasa_linea_mensual_pct: float = Field(default=1.5, ge=0, le=20)


class Respuesta(BaseModel):
    acepta: bool
    persona: Texto = Field(description="Quién anota la respuesta")
    motivo: Texto | None = None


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
def revisar(id: Proyecto):
    """Revisa la obra ahora. Si falta caja, deja un aviso y queda esperando la decisión."""
    return responder(vigia.revisar, app.state.vigia, id)


@app.post("/proyectos/{id}/consejero")
def aconsejar(id: Proyecto, c: Consulta):
    """Compara las opciones ante un pago más tardío y deja una recomendación para decidir."""
    d = c.model_dump()
    fijos = {k: d.pop(k) for k in ("dias_pago", "dias_pactados", "contratista")}
    return responder(consejero.aconsejar, app.state.consejero, id, **fijos, parametros=d)


@app.get("/avisos")
def avisos(proyecto: Filtro = None, estado: Filtro = None):
    with datos.conectar() as con:
        filas = con.execute("select * from bunker.avisos where (%(p)s::text is null or proyecto = %(p)s) "
                           "and (%(e)s::text is null or estado = %(e)s) order by id desc limit 100",
                           {"p": proyecto, "e": estado}).fetchall()
        return [{**a, "vigente": consejero.vigente(con, a)} for a in filas]


@app.post("/avisos/{id}/decidir")
def decidir(id: Aviso, d: Decision):
    """Retoma el grafo donde quedó y registra la decisión. No envía nada."""
    with datos.conectar() as con:
        a = con.execute("select propuesta->>'agente' as agente from bunker.avisos where id = %s", (id,)).fetchone()
    if a and a["agente"] == "consejero":
        return responder(consejero.decidir, app.state.consejero, id, d.estado, d.persona, d.motivo, d.opcion, d.mensaje)
    return responder(vigia.decidir, app.state.vigia, id, d.estado, d.persona, d.motivo)


@app.post("/avisos/{id}/respuesta")
def respuesta(id: Aviso, r: Respuesta):
    """Anota si la contraparte aceptó. Si acepta, cambia la proyección; si no, el Consejero propone otra opción."""
    return responder(consejero.responder, app.state.consejero, id, r.acepta, r.persona, r.motivo)


class Cobro(BaseModel):
    id: Texto = Field(description="Estado de pago, por ejemplo «Estado de pago 10»")
    monto: float = Field(gt=0, le=1e9, description="Millones de pesos")
    presentado: date
    pago_anunciado: date | None = Field(default=None, description="Fecha en que la inmobiliaria dijo que pagará")
    pagado: date | None = None
    contratista: Texto | None = None
    compra_partida: Texto | None = None


@app.get("/proyectos/{id}/cobros")
def ver_cobros(id: Proyecto):
    with datos.conectar() as con:
        return con.execute("select * from bunker.cobros where proyecto = %s order by presentado desc, id", (id,)).fetchall()


@app.post("/proyectos/{id}/cobros")
def anotar_cobro(id: Proyecto, c: Cobro):
    """Anota un estado de pago y revisa si hay atraso. Si lo hay y falta caja, el Consejero trabaja solo."""
    responder(cobros.anotar, id, c.id, **c.model_dump(exclude={"id"}))
    return responder(cobros.revisar, app.state.consejero, id)


class Correo(BaseModel):
    texto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000, pattern=SIN_NULO)]


@app.post("/proyectos/{id}/correos")
def recibir_correo(id: Proyecto, c: Correo):
    """Lee el correo de la inmobiliaria y anota la fecha de pago. Si no está clara, responde 422 y no anota nada."""
    return responder(correo.recibir, app.state.consejero, id, c.texto)


@app.get("/vigia/grafo")
def diagrama():
    """Diagrama del grafo en Mermaid, generado desde el código."""
    return {"mermaid": app.state.vigia.get_graph().draw_mermaid()}


@app.get("/consejero/grafo")
def diagrama_consejero():
    return {"mermaid": app.state.consejero.get_graph().draw_mermaid()}
