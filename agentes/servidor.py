"""API de los agentes. Documentación interactiva en /docs."""
import json
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, StringConstraints

import vigia  # primero: agrega api/ a la ruta
import cobros
import consejero
import correo
import datos
import memoria
import permisos
import redactor
from permisos import Quien, quien


@asynccontextmanager
async def vida(app):
    permisos.al_partir()
    with memoria.abrir() as m:
        app.state.vigia, app.state.consejero = vigia.construir(m), consejero.construir(m)
        yield


app = FastAPI(title="Bunker: agentes", version="0.1", lifespan=vida)
app.add_middleware(permisos.MismaMaquina)


@app.exception_handler(RequestValidationError)
def datos_invalidos(_, e):
    """El 422 de siempre. El error repite lo recibido, y un NaN no se puede escribir en JSON: va como texto, igual que en api/main.py."""
    detalle = json.loads(json.dumps(jsonable_encoder(e.errors())), parse_constant=str)
    return Response(json.dumps({"detail": detalle}), 422, media_type="application/json")


# Postgres no guarda el carácter nulo: se rechaza en la entrada.
SIN_NULO = r"^[^\x00]*$"
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=SIN_NULO)]
Proyecto = Annotated[str, Path(max_length=200, pattern=SIN_NULO)]
Filtro = Annotated[str | None, Query(max_length=200, pattern=SIN_NULO)]
Aviso = Annotated[int, Path(ge=1, le=2**63 - 1)]


class Decision(BaseModel):
    estado: Literal["aprobado", "editado", "rechazado"]
    persona: Texto | None = Field(default=None, description="Quién decide, solo en modo demostración. Con llave se ignora")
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
    tasa_linea_mensual_pct: float = Field(default=0.8, ge=0, le=20)
    visto: str | None = Field(default=None, max_length=60, description="El caso que muestra la pantalla: «<aviso> <seguimiento>», o vacío "
                              "si no hay. Si ya cambió, no se calcula nada. Si falta, no se revisa")


class Respuesta(BaseModel):
    acepta: bool
    persona: Texto | None = Field(default=None, description="Quién anota, solo en modo demostración. Con llave se ignora")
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
    except correo.SinLectura as e:
        raise HTTPException(503, str(e))


app.get("/estado")(permisos.estado)


@app.post("/proyectos/{id}/vigia", name="revisar_vigia")
def revisar(id: Proyecto, q: Quien = Depends(quien)):
    """Revisa la obra ahora. Si falta caja, deja un aviso y queda esperando la decisión."""
    with permisos.accion(q, "propone", id) as detalle:
        r = responder(vigia.revisar, app.state.vigia, id)
        detalle.append(r["resultado"])
    return r


@app.post("/proyectos/{id}/consejero", name="pedir_consejo")
def aconsejar(id: Proyecto, c: Consulta, q: Quien = Depends(quien)):
    """Compara las opciones ante un pago más tardío y deja una recomendación para decidir."""
    d = c.model_dump()
    fijos = {k: d.pop(k) for k in ("dias_pago", "dias_pactados", "contratista", "visto")}
    q.exigir("propone", id)  # antes de mirar la base: si la obra es ajena, no se consulta nada de ella
    if c.contratista:  # el consejo muestra la caja de esa otra obra
        q.exigir("ve", c.contratista)
    with datos.conectar() as con:  # pedir otro deja sin efecto el acuerdo que espera respuesta: lo pide quien puede aprobar
        acordado = con.execute("select 1 from bunker.avisos where proyecto = %s and propuesta->>'agente' = 'consejero' "
                               "and propuesta->>'seguimiento' = 'espera_respuesta'", (id,)).fetchone()
    with permisos.accion(q, "aprueba" if acordado else "propone", id) as detalle:
        r = responder(consejero.aconsejar, app.state.consejero, id, **fijos, parametros=d, pedido_por=q.persona)
        detalle.append(f"aviso {r['aviso']}: {r['resultado']}")
    return r


def _sin_caja_ajena(q, a):
    """Un consejo guarda la caja del contratista, que es otra obra: se quita si la llave no la alcanza.

    El texto y los motivos quedan iguales esté como esté esa caja. Queda una pista que no se puede quitar: la propia
    recomendación, porque el traspaso solo se recomienda si el contratista resiste.
    """
    p, visibles = a["propuesta"] or {}, q.visibles()
    if visibles is None or not p.get("contratista") or p["contratista"] in visibles:
        return a
    opciones = []
    for o in p["opciones"]:
        motivos = [m for m in o["por_que_no"] if "contratista" not in m]
        if o["id"] == "traspaso":  # la única que cambia su caja
            motivos.append("el impacto en el contratista es desconocido: tu llave no permite ver su caja")
        opciones.append({**o, "contratista": None, "por_que_no": motivos, "sirve": not motivos or o["id"] == p["recomendada"]})
    mensaje = a["mensaje"].rsplit(consejero.OJO, 1)[0] + " Impacto en el contratista desconocido: tu llave no permite ver su caja."
    return {**a, "mensaje": mensaje, "propuesta": {**p, "contratista": None, "contratista_hoy": None, "huella": None, "opciones": opciones}}


@app.get("/avisos")
def avisos(proyecto: Filtro = None, estado: Filtro = None, q: Quien = Depends(quien)):
    q.exigir("ve", proyecto)
    with datos.conectar() as con:
        filas = con.execute("select * from bunker.avisos where (%(p)s::text is null or proyecto = %(p)s) "
                            "and (%(e)s::text is null or estado = %(e)s) "
                            "and (%(v)s::text[] is null or proyecto = any(%(v)s)) order by id desc limit 100",
                            {"p": proyecto, "e": estado, "v": q.visibles()}).fetchall()
        return [_sin_caja_ajena(q, {**a, "vigente": consejero.vigente(con, a)}) for a in filas]


@app.post("/avisos/{id}/decidir", name="decidir_aviso")
def decidir(id: Aviso, d: Decision, q: Quien = Depends(quien)):
    """Retoma el grafo donde quedó y registra la decisión. No envía nada."""
    with datos.conectar() as con:
        a = con.execute("select propuesta->>'agente' as agente from bunker.avisos where id = %s", (id,)).fetchone()
    q = q.firma(d.persona)
    persona = q.persona or ""
    autor = None if d.estado == "rechazado" else permisos.autor_de(id)  # rechazar lo que uno pidió siempre se puede
    with permisos.accion(q, "aprueba", permisos.proyecto_de(id), autor) as detalle:
        detalle.append(f"aviso {id}: {d.estado}")
        if a and a["agente"] == "consejero":
            return responder(consejero.decidir, app.state.consejero, id, d.estado, persona, d.motivo, d.opcion, d.mensaje)
        return responder(vigia.decidir, app.state.vigia, id, d.estado, persona, d.motivo)


@app.post("/avisos/{id}/respuesta", name="anotar_respuesta")
def respuesta(id: Aviso, r: Respuesta, q: Quien = Depends(quien)):
    """Anota si la contraparte aceptó. Si acepta, cambia la proyección; si no, el Consejero propone otra opción."""
    q = q.firma(r.persona)
    with permisos.accion(q, "aprueba", permisos.proyecto_de(id)) as detalle:  # si acepta, cambia la caja
        detalle.append(f"aviso {id}: {'aceptó' if r.acepta else 'no aceptó'}")
        return responder(consejero.responder, app.state.consejero, id, r.acepta, q.persona or "", r.motivo)


class Cobro(BaseModel):
    id: Texto = Field(description="Estado de pago, por ejemplo «Estado de pago 10»")
    monto: float = Field(gt=0, le=1e9, description="Millones de pesos")
    presentado: date
    pago_anunciado: date | None = Field(default=None, description="Fecha en que la inmobiliaria dijo que pagará")
    pagado: date | None = None
    contratista: Texto | None = None
    compra_partida: Texto | None = None


@app.get("/proyectos/{id}/cobros", dependencies=[Depends(permisos.ver)])
def ver_cobros(id: Proyecto, q: Quien = Depends(quien)):
    """Si hay un cobro sin fecha de pago, puede venir un correo: se despierta el modelo para que lo lea sin demora."""
    with datos.conectar() as con:
        filas = con.execute("select * from bunker.cobros where proyecto = %s order by presentado desc, id", (id,)).fetchall()
    if any(not c["pagado"] and not c["pago_anunciado"] for c in filas):
        redactor.despertar()
    visibles = q.visibles()
    return [c if visibles is None or c["contratista"] in visibles else {**c, "contratista": None} for c in filas]


@app.post("/proyectos/{id}/cobros", name="anotar_cobro")
def anotar_cobro(id: Proyecto, c: Cobro, q: Quien = Depends(quien)):
    """Anota un estado de pago y revisa si hay atraso. Si lo hay y falta caja, el Consejero trabaja solo."""
    if c.contratista:  # el consejo muestra la caja de esa otra obra
        q.exigir("ve", c.contratista)
    with permisos.accion(q, "propone", id) as detalle:
        detalle.append(f"cobro {c.id}")
        responder(cobros.anotar, id, c.id, **c.model_dump(exclude={"id"}))
        r = responder(cobros.revisar, app.state.consejero, id, pedido_por=q.persona)
        detalle.append(r["resultado"])
    return r


class Correo(BaseModel):
    texto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000, pattern=SIN_NULO)]


@app.post("/proyectos/{id}/correos", name="recibir_correo")
def recibir_correo(id: Proyecto, c: Correo, q: Quien = Depends(quien)):
    """Lee el correo de la inmobiliaria y anota la fecha de pago. Si no está clara, responde 422 y no anota nada."""
    with permisos.accion(q, "propone", id) as detalle:
        r = responder(correo.recibir, app.state.consejero, id, c.texto, pedido_por=q.persona)
        detalle += [f"cobro {r['cobro']}", f"anunciado para el {r['pago_anunciado']}", r["resultado"]]
        return r


@app.get("/vigia/grafo", dependencies=[Depends(quien)])
def diagrama():
    """Diagrama del grafo en Mermaid, generado desde el código."""
    return {"mermaid": app.state.vigia.get_graph().draw_mermaid()}


@app.get("/consejero/grafo", dependencies=[Depends(quien)])
def diagrama_consejero():
    return {"mermaid": app.state.consejero.get_graph().draw_mermaid()}
