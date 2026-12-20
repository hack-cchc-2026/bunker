"""Lo único que ve el navegador: entrega la pantalla y deja pasar unos pocos pedidos. La llave de la empresa se queda aquí."""
import hmac
import json
import os
import re
import signal
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from bunker_shared import mercado
from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base, Direccion, Valoracion
from fastapi import BackgroundTasks, Depends, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import Field

from . import archivos, gantt, gantt_ver, historia, obra_3d, obra_descrita, planos, programa
from . import presupuesto

app = crear("puerta", docs_url=None, redoc_url=None, openapi_url=None)
# Un nombre ajeno que apunte a esta máquina no puede hacerse pasar por la pantalla.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", *filter(None, os.environ.get("BUNKER_PUERTA_NOMBRES", "").split(","))])
PANTALLA = Path(__file__).resolve().parents[3] / "pantalla"
ESTATAL = os.environ.get("BUNKER_ESTATAL") == "1"  # la empresa de las cinco obras del Estado
CORREO = Path(__file__).resolve().parent.parent / ("correo-ejemplo-estatal.json" if ESTATAL else "correo-ejemplo.json")
CARGADAS = Path(__file__).resolve().parent.parent / "obras-cargadas.json"
ARCHIVOS = {"tema.js", "obras-estado.html", "obras-estado.css", "obras-estado.js", "obras-estado.json", "crear-obra.html", "crear-obra.css", "crear-obra.js", "crear-obra-escena.js", "crear-obra-programa.js", "gantt-ejemplo.xlsx", "plano-ejemplo.png", "obsidiana.css", "inter.woff2", "manrope.woff2", "jetbrains-mono.woff2", "guia.js", "casos-chat.js", "correo-chat.js", "correo-chat.css", "casos-chat.css", "ajustes.html", "ajustes.css", "ajustes.js", "ajustes-alba.js", "barra.css", "barra.js", "alba-nueva.html", "alba-nueva.css", "alba-nueva.js", "alba-archivos.js", "alba-gantt.js", "alba-gantt.css", "ventana-excel.js", "ventana-excel.css", "agentes-chat.js", "adverso.css", "gerente.html", "gerente.js", "gerente-datos.js", "gerente-ejemplo.json", "gerente.css", "recorrido.css", "simulacion.js", "estilo.css", "mando.css", "avisos.css",
            "barlow-400.woff2", "barlow-600.woff2", "barlow-condensed-700.woff2",
            "obra3d.html", "obra3d.css", *(x.name for patron in ("obra3d*.js", "obra3d-datos*.json") for x in PANTALLA.glob(patron)),
            "agentes.html", "agentes.css", "agentes.js", "agentes-economia.json", "agentes-oficina.js", "agentes-historia.js", "oficina/LICENSE", *(f"oficina/{x.name}" for x in (PANTALLA / "oficina").glob("*.png")),
            *(f"mockup/{x.name}" for x in (PANTALLA / "mockup").iterdir()), "obra3d/three.module.min.js", "obra3d/three.core.min.js", "obra3d/LICENSE"}
ARCHIVOS.update({"presupuesto.html", "presupuesto.js", "presupuesto.css", "presupuesto-modelo.js", "presupuesto-graficos.js"})
mercado.partir()
ARRANQUE = uuid.uuid4().hex  # cambia cada vez que la demo parte: así la pantalla sabe que ya es la nueva
REGLAS = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"  # las secciones se abren dentro de la aplicación


def misma_pagina(x_bunker_pantalla: str | None = Header(default=None)):
    """Otra página abierta en el mismo navegador no puede agregar esta cabecera sin permiso, y aquí no se da."""
    if x_bunker_pantalla != "1":
        raise HTTPException(403, "El pedido no viene de la pantalla de Bunker")


def cuenta(x_bunker_cuenta: str | None = Header(default=None), x_bunker_sello: str = Header(default="")):
    """La empresa registrada que escribe, o None si es la demo compartida. El sello prueba que lo dice el sitio público y no el navegador."""
    if x_bunker_cuenta is None:
        return None
    llave = os.environ.get("BUNKER_CUENTAS_LLAVE", "")
    if len(llave) < 32 or not re.fullmatch(r"[0-9a-f]{32}", x_bunker_cuenta) or not hmac.compare_digest(hmac.new(llave.encode(), x_bunker_cuenta.encode(), "sha256").hexdigest().encode(), x_bunker_sello.encode()):
        raise HTTPException(403, "No pudimos comprobar tu empresa")
    return x_bunker_cuenta


def con_cuenta(suya: str | None = Depends(cuenta)):
    """Donde varias personas comparten la demo, nadie deja ahí su llave."""
    if suya is None and os.environ.get("BUNKER_CUENTAS_LLAVE"):
        raise HTTPException(403, "La demo es compartida. Para conectar tu cuenta, entra con tu acceso de empresa")
    return suya


def excel(nombre, datos):
    return Response(datos, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}"})


def al_mandante(x):
    """En una obra del Estado paga el mandante, no una inmobiliaria. Cambia solo las palabras que se muestran."""
    if isinstance(x, str):
        for a, b in (("de la inmobiliaria", "del mandante"), ("a la inmobiliaria", "al mandante"), ("la inmobiliaria", "el mandante"), ("La inmobiliaria", "El mandante"), ("inmobiliaria", "mandante"), ("Inmobiliaria", "Mandante")):
            x = x.replace(a, b)
        return x
    return [al_mandante(v) for v in x] if isinstance(x, list) else {k: al_mandante(v) for k, v in x.items()} if isinstance(x, dict) else x


def pasar(metodo, vecino, ruta, servicio, **mas):
    try:
        return (al_mandante if ESTATAL else lambda x: x)(llamar(metodo, os.environ[f"BUNKER_{vecino}_URL"] + ruta, servicio, llave=os.environ["BUNKER_LLAVE_EMPRESA"], **mas))
    except FallaVecino as e:
        raise HTTPException(502, "No pudimos preguntarle a Bunker. Intenta de nuevo") from e


@app.middleware("http")
async def cabeceras(pedido: Request, seguir):
    r = await seguir(pedido)
    r.headers["Content-Security-Policy"] = REGLAS
    r.headers["X-Frame-Options"] = "SAMEORIGIN"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store" if pedido.url.path.startswith("/v1/") else "no-cache"
    return r


class Mensaje(Base):
    obra_id: str | None = Field(default=None, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    texto: str = Field(min_length=1, max_length=1200, pattern=r"\S")
    visto: int | None = Field(default=None, ge=1)
    aviso: str | None = Field(default=None, max_length=200)  # la clave del aviso que abrió antes de escribir
    enviar_a: Direccion | None = None  # va aparte del texto: Alba no la lee ni la elige
    pedido: str | None = Field(default=None, pattern=r"^[0-9a-f]{16}$")  # une la pregunta con los pasos que muestra la pantalla


@app.get("/v1/semaforo", dependencies=[Depends(misma_pagina)])
def semaforo():
    return pasar("GET", "NOTIFICACIONES", "/v1/semaforo", "notificaciones", reintentos=1)


@app.get("/v1/importantes", dependencies=[Depends(misma_pagina)])
def importantes():
    """Los tres avisos por decidir que van primero. La bandeja ya los entrega por gravedad y prioridad."""
    abiertos = [a for a in pasar("GET", "NOTIFICACIONES", "/v1/avisos", "notificaciones", reintentos=1) if a["estado"] == "por_decidir"]
    return [{**{k: a[k] for k in ("obra_id", "clave", "titulo", "severidad", "texto", "respaldo")}, "agente": a["clave"].split("/")[0], "cuando": a["pendiente_desde"]} for a in abiertos[:3]]


@app.get("/v1/cargadas", dependencies=[Depends(misma_pagina)])
def cargadas():
    """Las cinco obras del Estado: lo que entró de Mercado Público y lo que los agentes encontraron. Solo para esa empresa."""
    if not ESTATAL:
        raise HTTPException(404, "No existe")
    avisos = [a for a in pasar("GET", "NOTIFICACIONES", "/v1/avisos", "notificaciones", reintentos=1) if a["estado"] != "resuelto"]
    luces = {o["obra_id"]: o for o in semaforo()}
    return [{**o, "color": luces.get(o["obra_id"], {}).get("color"), "razon": luces.get(o["obra_id"], {}).get("razon"),
             "avisos": [{**{k: a[k] for k in ("titulo", "texto", "severidad", "para", "estado", "plazo")}, "agente": a["clave"].split("/")[0]} for a in avisos if a["obra_id"] == o["obra_id"]]}
            for o in json.loads(CARGADAS.read_text(encoding="utf-8"))]


@app.get("/v1/conversacion", dependencies=[Depends(misma_pagina)])
def conversacion(suya: str | None = Depends(cuenta)):
    return pasar("GET", "ASISTENTE", "/v1/conversacion", "asistente", espera=40, cuenta=suya)


@app.get("/v1/sugerencias", dependencies=[Depends(misma_pagina)])
def sugerencias(suya: str | None = Depends(cuenta)):
    return pasar("GET", "ASISTENTE", "/v1/sugerencias", "asistente", espera=30, cuenta=suya)


@app.post("/v1/valoraciones", dependencies=[Depends(misma_pagina)])
def valorar(v: Valoracion, suya: str | None = Depends(cuenta)):
    return pasar("POST", "ASISTENTE", "/v1/valoraciones", "asistente", cuerpo=v.model_dump(exclude={"comentario"} if v.comentario is None else set()), cuenta=suya)


@app.post("/v1/mensajes", dependencies=[Depends(misma_pagina)])
def mensaje(m: Mensaje, suya: str | None = Depends(cuenta)):
    return pasar("POST", "ASISTENTE", "/v1/mensajes", "asistente", cuerpo=m.model_dump(exclude={k for k in ("obra_id", "aviso") if getattr(m, k) is None}), espera=60, cuenta=suya)


class Borrador(Base):
    para: Direccion
    asunto: str = Field(min_length=1, max_length=200, pattern=r"\S")
    cuerpo: str = Field(min_length=1, max_length=5000, pattern=r"\S")
    pedido: str = Field(pattern=r"^[0-9a-f]{16}$")


@app.post("/v1/borrador", dependencies=[Depends(misma_pagina)])
def mandar_borrador(b: Borrador):
    """El correo que la persona leyó y aprobó. A quién puede salir lo decide notificaciones, no la pantalla."""
    return pasar("POST", "NOTIFICACIONES", "/v1/borrador", "notificaciones", cuerpo=b.model_dump(), espera=15, reintentos=1)


@app.get("/v1/correos", dependencies=[Depends(misma_pagina)])
def correos():
    return pasar("GET", "BUZON", "/v1/correos", "buzon", reintentos=1)


@app.post("/v1/archivos", status_code=201, dependencies=[Depends(misma_pagina)])
async def subir_archivo(pedido: Request, x_bunker_nombre: str = Header(default="", max_length=1000)):
    """El archivo va tal cual en el cuerpo y su nombre, en una cabecera. Dice qué entendió y no cambia nada."""
    datos = await archivos.recibir(pedido)
    return await run_in_threadpool(archivos.leer, archivos.limpiar(x_bunker_nombre), datos, pasar)


@app.post("/v1/archivos/{id}/decision", dependencies=[Depends(misma_pagina)])
def decidir_archivo(id: str, d: archivos.Decision):
    return archivos.decidir(id, d, pasar)


@app.post("/v1/planos", dependencies=[Depends(misma_pagina)])
async def subir_plano(pedido: Request, x_bunker_nombre: str = Header(default="", max_length=1000)):
    """Un plano en PDF, PNG o JPG, o la carta Gantt en Excel. Devuelve los muros y los textos, o las partidas con sus fechas. Es solo lectura: no crea nada en Bunker."""
    datos = await archivos.recibir(pedido)
    return await run_in_threadpool(planos.leer, archivos.limpiar(x_bunker_nombre), datos)


@app.get("/v1/gantt/{id}", dependencies=[Depends(misma_pagina)])
def descargar_gantt(id: str, ver: bool = False):
    """El Excel mejorado, para descargar o para verlo en la página. El id es al azar, vence a la media hora y no queda en disco."""
    archivo = gantt.excel(id)
    return gantt_ver.ver(*archivo) if ver else excel(*archivo)


@app.get("/v1/obra3d/gantt", dependencies=[Depends(misma_pagina)])
def gantt_de_la_simulacion(datos: str = Query(max_length=80), dias: str | None = Query(default=None, pattern=r"^(60|75|90)$"), ver: bool = False):
    """La carta Gantt de la obra que se está viendo en 3D, con las fechas del mismo archivo que dibuja la página."""
    if datos not in ARCHIVOS or not datos.startswith("obra3d-datos"):
        raise HTTPException(404, "No existe")
    d = json.loads((PANTALLA / datos).read_text(encoding="utf-8"))
    d = d.get(dias, d)
    if "tareas" not in d:
        raise HTTPException(404, "No existe")
    archivo = f"Carta Gantt {d['obra']}, pago a {d['pago']['avisado_dias']} días - simulación.xlsx", gantt.gantt_escribir.simulacion(d)
    return gantt_ver.ver(*archivo) if ver else excel(*archivo)


@app.get("/v1/obra3d/describir", dependencies=[Depends(misma_pagina)])
def describir_obra(frase: str = Query(max_length=160)):
    """La forma del edificio que describe la frase, dicha por el modelo en volúmenes. Vacío si no se pudo: la página muestra la obra de siempre."""
    return obra_descrita.describir(frase) or {"volumenes": []}


@app.get("/v1/obra3d/archivos", dependencies=[Depends(misma_pagina)])
def obra_con_archivos(dias: int = Query(ge=30, le=120), id_gantt: str | None = Query(default=None, alias="gantt", max_length=80)):
    """El Edificio T3 en 3D con lo que dicen los archivos subidos. Se calcula al pedirlo y no se guarda."""
    partidas = gantt.para_3d(id_gantt) if id_gantt else None
    if id_gantt and not partidas:
        raise HTTPException(404, "Esa carta Gantt ya venció. Súbela de nuevo")
    return Response(obra_3d.simular(dias, partidas), media_type="application/json")


@app.get("/v1/eventos", dependencies=[Depends(misma_pagina)])
def eventos():
    """Lo último que anotó cada servicio, junto y en orden. Si uno no responde, se dice cuál y se muestra el resto."""
    def leer(vecino):
        try:
            return pasar("GET", vecino, "/v1/eventos", vecino.lower(), espera=4)
        except (HTTPException, KeyError):
            return None
    vecinos = ("BUZON", "ORQUESTADOR", "ASISTENTE")
    with ThreadPoolExecutor(len(vecinos)) as grupo:
        listas = dict(zip(vecinos, grupo.map(leer, vecinos)))
    if all(x is None for x in listas.values()):
        raise HTTPException(502, "No pudimos preguntarle a Bunker. Intenta de nuevo")
    return {"eventos": sorted((e for x in listas.values() for e in x or ()), key=lambda e: e["numero"]),
            "sin_respuesta": [v.lower() for v, x in listas.items() if x is None]}


def solo_demo():
    if os.environ.get("BUNKER_DEMO") != "1":
        raise HTTPException(404, "No existe")


@app.get("/v1/ejemplo/correo", dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def hay_correo_de_ejemplo():
    """La pantalla pregunta si muestra el botón. No hace llegar nada."""
    return {"ofrece": True}


@app.post("/v1/ejemplo/correo", status_code=201, dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def correo_de_ejemplo():
    """Hace llegar el correo inventado, como si lo mandara la inmobiliaria. El texto es fijo: el navegador no lo elige."""
    return pasar("POST", "BUZON", "/v1/correos", "buzon", cuerpo=json.loads(CORREO.read_text(encoding="utf-8")), espera=90)


class Entrante(Base):
    de: str = Field(min_length=1, max_length=120)
    asunto: str = Field(max_length=200)
    texto: str = Field(min_length=1, max_length=4800, pattern=r"\S")


def de_la_casilla(x_bunker_entrante: str = Header(default="")):
    """Solo entra quien recibe los correos de Alba, con su propia llave. Sin BUNKER_ENTRANTE_LLAVE, esta ruta no existe."""
    llave = os.environ.get("BUNKER_ENTRANTE_LLAVE", "")
    if len(llave) < 32:
        raise HTTPException(404, "No existe")
    if not hmac.compare_digest(x_bunker_entrante.encode(), llave.encode()):
        raise HTTPException(403, "La llave no corresponde")


@app.post("/v1/entrantes", status_code=201, dependencies=[Depends(de_la_casilla)])
def correo_entrante(c: Entrante):
    """Un correo real que le llegó a Alba. Si no nombra una sola obra, no se adivina: no cambia nada."""
    obra = pasar("POST", "BUZON", "/v1/lecturas", "buzon", cuerpo={"paginas": [f"{c.asunto}\n{c.texto}"]})["obra_id"]
    if not obra:
        return {"leido": False, "motivo": "No nombra una sola obra"}
    return pasar("POST", "BUZON", "/v1/correos", "buzon", cuerpo={**c.model_dump(), "obra_id": obra}, espera=90)


def conexion(metodo, suya, ruta="", cuerpo=None):
    """Las cuentas propias de la empresa las guarda `asistente`. Si algo no sirve, la persona lee por qué; la llave no vuelve."""
    try:
        return llamar(metodo, os.environ["BUNKER_ASISTENTE_URL"] + "/v1/conexiones" + ruta, "asistente", llave=os.environ["BUNKER_LLAVE_EMPRESA"], cuerpo=cuerpo, espera=45, cuenta=suya)
    except FallaVecino as e:
        if e.codigo in (404, 409):
            raise HTTPException(e.codigo, e.detalle or "No se pudo conectar") from None
        raise HTTPException(422 if e.codigo == 422 else 502, "Revisa los datos: hay algo mal escrito" if e.codigo == 422 else "No pudimos guardar la conexión. Intenta de nuevo") from None


@app.get("/v1/cerebro", dependencies=[Depends(misma_pagina)])
def ver_cerebro(suya: str | None = Depends(cuenta)):
    """El modelo y los prompts de Alba, para mostrarlos en Ajustes. No trae llaves, así que la demo compartida también lo ve."""
    try:
        return llamar("GET", os.environ["BUNKER_ASISTENTE_URL"] + "/v1/cerebro", "asistente", llave=os.environ["BUNKER_LLAVE_EMPRESA"], cuenta=suya)
    except FallaVecino:
        raise HTTPException(502, "No pudimos leer cómo piensa Alba. Intenta de nuevo") from None


@app.get("/v1/conexiones", dependencies=[Depends(misma_pagina)])
def ver_conexiones(suya: str | None = Depends(con_cuenta)):
    return conexion("GET", suya)


@app.post("/v1/conexiones/openai/modelos", dependencies=[Depends(misma_pagina)])
def ver_modelos(datos: dict, suya: str | None = Depends(con_cuenta)):
    return conexion("POST", suya, "/openai/modelos", datos)


@app.put("/v1/conexiones/{servicio}", dependencies=[Depends(misma_pagina)])
def conectar(servicio: Literal["openai", "resend"], datos: dict, suya: str | None = Depends(con_cuenta)):
    return conexion("PUT", suya, "/" + servicio, datos)


@app.delete("/v1/conexiones/{servicio}", dependencies=[Depends(misma_pagina)])
def desconectar(servicio: Literal["openai", "resend"], suya: str | None = Depends(con_cuenta)):
    return conexion("DELETE", suya, "/" + servicio)


def se_reinicia():
    if not os.environ.get("BUNKER_REINICIO"):
        raise HTTPException(404, "No existe")


@app.get("/v1/ejemplo/reinicio", dependencies=[Depends(solo_demo), Depends(se_reinicia), Depends(misma_pagina)])
def arranque():
    return {"arranque": ARRANQUE}


@app.post("/v1/ejemplo/reinicio", status_code=202, dependencies=[Depends(solo_demo), Depends(se_reinicia), Depends(misma_pagina)])
def reiniciar():
    """!clear en el chat: la demo vuelve a partir, sin conversación ni archivos. No existe fuera de la demo."""
    padre = int(os.environ["BUNKER_REINICIO"])
    if padre != os.getppid():
        raise HTTPException(409, "Esta demo no se puede reiniciar desde aquí")
    os.kill(padre, signal.SIGHUP)
    return {"arranque": ARRANQUE}


diario = programa.Diario(correo_de_ejemplo)
if os.environ.get("BUNKER_DEMO") == "1":
    diario.partir()


@app.get("/v1/mercado", dependencies=[Depends(misma_pagina)])
def ver_mercado():
    """Dólar, cobre y tasa con su fecha y su fuente. Sin lectura todavía, `cifras` viene vacío y la pantalla deja lo cargado a mano."""
    return mercado.ver()


@app.get("/v1/ajustes/correo", dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def ver_programa():
    return diario.ver()


@app.put("/v1/ajustes/correo", dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def programar(p: programa.Programa):
    """A qué hora se revisa el correo cada día. No revisa nada todavía."""
    return diario.guardar(p)


@app.post("/v1/ajustes/correo/revisar", status_code=202, dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def revisar_ahora(tareas: BackgroundTasks):
    tareas.add_task(diario.ahora)
    return {"revisando": True}


@app.get("/v1/ejemplo/historia", dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def ver_historia():
    """Las versiones de la obra de ejemplo y qué puede llegar todavía."""
    return historia.ver()


@app.post("/v1/ejemplo/historia", dependencies=[Depends(solo_demo), Depends(misma_pagina)])
def avanzar_historia(p: historia.Paso):
    """Hace llegar documentos fijos a esa obra. El navegador solo dice cuál de los dos pasos."""
    return historia.avanzar(p.paso)


@app.get("/v1/exposicion", dependencies=[Depends(misma_pagina)])
def exposicion(obra_id: str = Query(pattern=r"^[a-zA-Z0-9_-]{1,64}$")):
    """Lectura proactiva de la obra autorizada. Mantiene intacto el hilo del gerente."""
    vista = mercado.ver()
    brent = vista["cifras"].get("petroleo")
    salida = {"brent":brent, "sucesos":vista.get("sucesos", []), "estado":"sin precio"}
    if brent:
        try:
            r = pasar("GET", "ORQUESTADOR", "/v1/adverso", "orquestador",
                      params={"obra_id":obra_id,"brent":brent["numero"]}, espera=15)
        except HTTPException:
            return {**salida, "estado":"sin proyección"}
        if r.get("sensibilidad"):
            return {**salida, "estado":"calculado", "sensibilidad":r["sensibilidad"]}
    return salida


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/home")


@app.get("/home", include_in_schema=False)
def portada():
    """La vista de Alba, con una dirección corta. La anterior, /alba-nueva.html, sigue funcionando."""
    return FileResponse(PANTALLA / "alba-nueva.html")


@app.get("/v1/presupuesto", dependencies=[Depends(misma_pagina)])
def leer_presupuesto(suya: str | None = Depends(cuenta)):
    return presupuesto.operar(suya or ("estatal" if ESTATAL else "demo"))


@app.put("/v1/presupuesto", dependencies=[Depends(misma_pagina)])
def guardar_presupuesto(datos: presupuesto.Cartera, suya: str | None = Depends(cuenta)):
    return presupuesto.operar(suya or ("estatal" if ESTATAL else "demo"), datos)


@app.get("/{archivo:path}", include_in_schema=False)
def archivo(archivo: str):
    if archivo not in ARCHIVOS:
        raise HTTPException(404, "No existe")
    return FileResponse(PANTALLA / archivo)
