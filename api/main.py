"""API de Bunker. Documentación interactiva en /docs."""
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi import Request as Pedido
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from psycopg import DataError
from pydantic import BaseModel, Field, FiniteFloat

import aprobacion
import cierre
import datos
import mercado
import permisos
import planilla
import sesiones
import ventas
from permisos import Quien, quien

sys.path.append(str(Path(__file__).resolve().parents[1] / "motor"))
import falta_caja  # noqa: E402

# Sin la variable, los agentes se buscan en la misma dirección que esta API, puerto 19007. Con otra base (BUNKER_DB) no:
# podrían estar mirando la base real.
AGENTES = os.environ.get("BUNKER_AGENTES_URL", "" if "BUNKER_DB" in os.environ else None)
ESPERA_VIGIA = 20  # segundos; el modelo local puede tardar más y quien aprueba no debe quedar esperando


@asynccontextmanager
async def vida(_):
    permisos.al_partir()
    yield


VER = [Depends(permisos.ver)]
app = FastAPI(title="Bunker: caja de proyectos", version="0.3", lifespan=vida)
app.add_middleware(permisos.MismaMaquina)
app.include_router(sesiones.rutas)


@app.exception_handler(RequestValidationError)
def datos_invalidos(pedido, e):
    """El 422 de siempre. El error repite lo recibido, y un NaN no se puede escribir en JSON: va como texto."""
    detalle = json.loads(json.dumps(jsonable_encoder(e.errors())), parse_constant=str)
    for x in detalle if pedido.url.path == "/sesion" else ():
        x.pop("input", None)  # ahí viene la clave
    # Solo ASCII: un medio carácter suelto no se puede escribir en UTF-8.
    return Response(json.dumps({"detail": detalle}), 422, media_type="application/json")


@app.exception_handler(DataError)
def datos_que_la_base_no_acepta(_, e):
    """Por ejemplo, un carácter nulo o un número fuera de rango."""
    logging.warning("La base rechazó un dato: %s", e)
    return JSONResponse({"detail": "El pedido trae un dato que la base no acepta"}, 422)


class Cierre(BaseModel):
    reales: dict[str, FiniteFloat] = Field(description="Monto real del mes por partida, en millones")
    decisiones: dict[str, str] = Field(default={}, description="Regla elegida por la persona, por partida")


class CierreDelMes(Cierre):
    mes: int = Field(ge=1, description="Mes que se está cerrando. Si no es el que sigue, responde 409")


class Variable(BaseModel):
    supuesto: float = Field(ge=0, le=100_000, description="Con qué valor se evaluó")
    actual: float = Field(ge=0, le=100_000, description="Cómo está hoy")


class Variables(BaseModel):
    variables: dict[str, Variable] = Field(description="Por id de riesgo de motor/riesgos.json",
                                           examples=[{"pago_atrasado": {"supuesto": 28, "actual": 56}}])


class Ventas(BaseModel):
    precio_pct: FiniteFloat = Field(default=0, description="Cambio del precio, en %")
    velocidad_pct: FiniteFloat = Field(default=0, description="Cambio de la velocidad de venta, en %")
    tasa_puntos: FiniteFloat = Field(default=0, description="Puntos anuales que cambia la tasa del crédito")


class Decision(BaseModel):
    estado: Literal["aprobado", "editado", "rechazado"]
    persona: str | None = Field(default=None, min_length=1,
                                description="Quién decide, solo en modo demostración. Con llave se ignora: vale la de la llave")
    motivo: str | None = Field(default=None, description="Obligatorio al rechazar")
    decisiones: dict[str, str] = Field(default={}, description="Solo al editar: regla por partida")


class Mercado(BaseModel):
    variables: list[str] | None = Field(default=None, max_length=10, description="Cuáles actualizar: dolar, cobre, tpm. Sin esto, "
                                        "todas las que cambiaron y tienen un dato válido")
    persona: str | None = Field(default=None, min_length=1, description="Quién propone, solo en modo demostración")


class DecisionMercado(BaseModel):
    estado: Literal["aprobado", "rechazado"]
    persona: str | None = Field(default=None, min_length=1, description="Quién decide, solo en modo demostración")
    motivo: str | None = Field(default=None, description="Obligatorio al rechazar")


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


def revisar_vigia(id, llave=None, direccion="127.0.0.1"):
    """Pide al Vigía que mire la obra de nuevo, con la llave o la sesión de quien aprobó: no hay una llave maestra.

    El cierre ya está guardado: ninguna falla aquí puede botarlo.
    """
    try:
        base = f"http://{direccion}:19007" if AGENTES is None else AGENTES
        pedido = Request(f"{base}/proyectos/{quote(id, safe='')}/vigia", method="POST",
                         headers=permisos.credencial(llave))
        with urlopen(pedido, timeout=ESPERA_VIGIA) as r:
            return {"revision": "hecha", **json.load(r)}
    except Exception as e:
        logging.warning("Revisión del Vigía pendiente en %s: %s", id, e)
        return {"revision": "pendiente", "mensaje": "El cierre quedó guardado, pero el Vigía no confirmó la revisión: "
                "sus avisos pueden tener cifras anteriores. Se revisa solo a las 7:00, o antes con "
                f"POST /proyectos/{id}/vigia "
                "en el servicio de agentes."}


app.get("/estado")(permisos.estado)


@app.get("/acciones")
def acciones(proyecto: str | None = None, resultado: Literal["hecho", "negado", "fallido"] | None = None,
             limite: int = Query(default=100, ge=1, le=1000), q: Quien = Depends(quien)):
    """Registro de acciones, de la más nueva a la más antigua: quién, qué, sobre qué proyecto, cuándo y resultado."""
    return permisos.acciones(q, proyecto, limite, resultado)


@app.get("/proyectos")
def listar(q: Quien = Depends(quien)):
    with datos.conectar() as con:
        return con.execute("select id, nombre, rol, mes_actual from bunker.proyectos "
                           "where %(v)s::text[] is null or id = any(%(v)s) order by id", {"v": q.visibles()}).fetchall()


@app.get("/proyectos/{id}", dependencies=VER)
def obra(id: str):
    """Datos, supuestos y partidas mes a mes."""
    return proyecto(id)


@app.get("/proyectos/{id}/caja", dependencies=VER)
def caja(id: str):
    """Saldo por mes, primer mes sin caja, TIR y ROI."""
    return cierre.indicadores(proyecto(id))


@app.get("/proyectos/{id}/alertas", dependencies=VER)
def alertas(id: str):
    return cierre.alertas(proyecto(id))


@app.post("/proyectos/{id}/diagnostico", dependencies=VER)
def diagnosticar(id: str, d: Variables):
    """Cuándo falta caja, cuánto y por qué, según cómo están hoy los riesgos. NO guarda nada."""
    p = proyecto(id)
    if "atraso_obra" in d.variables:
        # Se mide contra las semanas de obra ya corridas. Sin ellas, el motor diría que no hay atraso.
        o = responder(falta_caja._a_obra, p)
        if o["semana_actual"] <= o["semana_inicio"]:
            raise HTTPException(422, "La obra aún no parte: no se puede medir su atraso")
    return responder(falta_caja.diagnostico, p, d.model_dump()["variables"])


@app.get("/proyectos/{id}/escenarios", dependencies=VER)
def escenarios(id: str):
    """Caja normal, mala y muy mala. Los tamaños de cada riesgo son supuestos por validar."""
    p = proyecto(id)
    if p["mes_actual"] >= max((m for x in p["partidas"] for m in x["flujo"]), default=0):
        raise HTTPException(422, "El proyecto ya no tiene meses por proyectar")
    return responder(falta_caja.escenarios, p)


@app.post("/proyectos/{id}/cierre/simular", dependencies=VER)
def simular_cierre(id: str, datos_mes: Cierre):
    """Propone el cierre del mes siguiente y muestra antes y después. NO guarda nada."""
    return responder(cierre.cerrar_mes, proyecto(id), datos_mes.reales, datos_mes.decisiones)


@app.post("/proyectos/{id}/cierre", status_code=201)
def proponer_cierre(id: str, datos_mes: CierreDelMes, q: Quien = Depends(quien)):
    """Deja el cierre pendiente. La proyección no cambia hasta que una persona decide."""
    with permisos.accion(q, "propone", id) as detalle:
        a = responder(aprobacion.proponer, id, datos_mes.reales, datos_mes.decisiones, q.persona, datos_mes.mes)
        detalle.append(f"cierre {a['id']}")
    return a


@app.get("/proyectos/{id}/cierres", dependencies=VER)
def cierres(id: str):
    """Historial: qué se propuso, quién decidió, cuándo y por qué."""
    return aprobacion.historial(id)


@app.post("/cierres/{aviso}/decidir")
def decidir_cierre(aviso: int, d: Decision, pedido: Pedido, q: Quien = Depends(quien)):
    """Aprueba, edita o rechaza. Solo al aprobar o editar se guarda el mes y cambia la proyección.

    `vigia` dice si el Vigía alcanzó a revisar la obra con la proyección nueva (null al rechazar).
    """
    q = q.firma(d.persona)
    autor = None if d.estado == "rechazado" else permisos.autor_de(aviso)  # retirar lo propio siempre se puede
    with permisos.accion(q, "aprueba", permisos.proyecto_de(aviso), autor) as detalle:
        r = responder(aprobacion.decidir, aviso, d.estado, q.persona or "", d.motivo, d.decisiones)
        detalle.append(f"cierre {aviso}: {d.estado}")
    # La dirección sale de la conexión, no del encabezado Host: ese lo escribe quien llama.
    return {**r, "vigia": None if d.estado == "rechazado" else revisar_vigia(r["proyecto"], q.llave, pedido.scope["server"][0])}


# --- Mercado: dólar, cobre y tasa al día, con su efecto en la caja. ---
@app.get("/proyectos/{id}/mercado", dependencies=VER)
def ver_mercado(id: str):
    """Valor de la planificación contra el de hoy, con fuente y fecha, y la caja antes y después. NO guarda nada."""
    return responder(mercado.simular, proyecto(id))


@app.post("/proyectos/{id}/mercado", status_code=201)
def proponer_mercado(id: str, m: Mercado, q: Quien = Depends(quien)):
    """Deja el cambio pendiente. La caja no cambia hasta que una persona aprueba."""
    q = q.firma(m.persona)
    with permisos.accion(q, "propone", id) as detalle:
        a = responder(mercado.proponer, id, m.variables, q.persona)
        detalle.append(f"mercado {a['id']}")
    return a


@app.post("/mercado/{aviso}/decidir")
def decidir_mercado(aviso: int, d: DecisionMercado, pedido: Pedido, q: Quien = Depends(quien)):
    """Aprueba o rechaza. Solo al aprobar cambian los supuestos y la proyección."""
    q = q.firma(d.persona)
    autor = None if d.estado == "rechazado" else permisos.autor_de(aviso)
    with permisos.accion(q, "aprueba", permisos.proyecto_de(aviso), autor) as detalle:
        r = responder(mercado.decidir, aviso, d.estado, q.persona or "", d.motivo)
        detalle.append(f"mercado {aviso}: {d.estado}")
    return {**r, "vigia": None if d.estado == "rechazado" else revisar_vigia(r["proyecto"], q.llave, pedido.scope["server"][0])}


# --- Planillas: cargar una obra nueva desde Excel. El archivo viaja como cuerpo del pedido. ---
async def archivo(pedido: Pedido):
    """Corta apenas se pasa del máximo, sin guardar el resto en memoria."""
    partes, n = [], 0
    async for x in pedido.stream():
        n += len(x)
        if n > planilla.MAX_BYTES:
            raise HTTPException(413, "El archivo pesa más de 2 MB")
        partes.append(x)
    return b"".join(partes)


def puede_cargar(q: Quien = Depends(quien)):
    """Una obra nueva no está en ninguna llave: la crea quien aprueba en todas. Con login, quien aprueba en su
    empresa, y queda en ella. Se exige antes de abrir el archivo."""
    q.exigir("aprueba", None if q.empresa else "*")
    return q


def excel(contenido, nombre):
    return Response(contenido, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre, safe='')}.xlsx"})


@app.get("/planillas/plantilla", dependencies=[Depends(quien)])
def bajar_plantilla():
    """Planilla con las partidas típicas de una constructora, para llenar."""
    return excel(planilla.plantilla(), "plantilla-bunker")


@app.get("/proyectos/{id}/planilla", dependencies=VER)
def bajar_planilla(id: str):
    """La obra en el mismo formato que se puede cargar."""
    return excel(planilla.exportar(proyecto(id)), id)


@app.post("/planillas/revisar")
def revisar_planilla(q: Quien = Depends(puede_cargar), contenido: bytes = Depends(archivo)):
    """Muestra qué entendió, qué celda corregir y cómo queda la caja. NO guarda nada."""
    return planilla.revisar(contenido, q.empresa)


@app.post("/planillas", status_code=201)
def cargar_planilla(persona: str | None = Query(default=None, min_length=1, max_length=80), q: Quien = Depends(puede_cargar),
                    contenido: bytes = Depends(archivo)):
    """Crea una obra nueva. Con errores responde 422, y 409 si la obra ya existe: nunca la reemplaza."""
    q = q.firma(persona)
    obra, errores, _ = planilla.leer(contenido, q.empresa)
    if obra and q.empresa:  # la obra nueva será suya: su id ya parte con su empresa
        q = replace(q, proyectos=(*q.proyectos, obra["id"]))
    with permisos.accion(q, "aprueba", obra and obra["id"]) as detalle:
        if not permisos._nombre_valido((q.persona or "").replace("\x00", "")):
            raise HTTPException(422, "Falta el nombre de quien carga la obra. «sistema» está reservado")
        if errores:
            raise HTTPException(422, errores)
        responder(planilla.guardar, obra)
        detalle.append(f"{len(obra['partidas'])} partidas")
    return {"id": obra["id"], "nombre": obra["nombre"], "rol": obra["rol"]}


# --- Ventas: solo para proyectos de inmobiliaria (si no, 422). Nada de esto guarda. ---
@app.post("/proyectos/{id}/ventas/simular", dependencies=VER)
def simular_ventas(id: str, v: Ventas):
    """Antes y después de cambiar precio, velocidad de venta y tasa."""
    r = responder(ventas.simular, proyecto(id), v.precio_pct, v.velocidad_pct, v.tasa_puntos)
    return {k: x for k, x in r.items() if k != "proyecto"}


@app.get("/proyectos/{id}/ventas/precios", dependencies=VER)
def tabla_precio(id: str):
    """Tres precios abajo, el actual y tres arriba."""
    return responder(ventas.tabla_precio, proyecto(id))


@app.get("/proyectos/{id}/ventas/necesaria", dependencies=VER)
def venta_necesaria(id: str, baja_precio_pct: FiniteFloat):
    """Cuánto más rápido hay que vender para que una rebaja convenga."""
    return responder(ventas.venta_necesaria, proyecto(id), baja_precio_pct)


@app.get("/proyectos/{id}/ventas/semaforo", dependencies=VER)
def semaforo(id: str, umbral_tir: FiniteFloat):
    """Verde, amarillo o rojo, con sus motivos. `umbral_tir`: TIR anual mínima, en %."""
    return responder(ventas.semaforo, proyecto(id), umbral_tir)
