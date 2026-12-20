"""El ciclo del pronóstico. Coordina y avisa con reglas, sin IA: no calcula, no lee versiones por su cuenta y no puede escribirlas.

Llega un documento, o la hora de revisar → los agentes internos leen lo vigente → el supervisor calcula y deja la versión esperando → el histórico anota → se avisa a la persona que la aprueba.
"""
import os
from typing import Any, Literal

from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Aviso, Base, Cargo
from bunker_shared.seguridad import empresa
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import Field

from .dominio import _a_la_vez
from .vecinos import Vecinos

INTERNOS = ("planificacion", "caja", "contratos")  # los que hoy leen documentos versionados. Caja lee además los costos
SIN_MOTIVOS = "Cambio chico, dentro del umbral"  # así lo dice el supervisor
RESULTADO = {"confirmada": "coincide"}  # en estas obras no se sabe quién cargó cada documento: dos que calzan no son una segunda fuente verificada
rutas = APIRouter(prefix="/v1/pronostico")


class ConVersiones(Vecinos):
    """Las mismas reglas de siempre: cada llamada abre y cierra un permiso para un solo servicio."""

    def pedir(self, servicio, metodo, ruta, **mas):
        if f"BUNKER_{servicio.upper()}_URL" not in os.environ:
            raise HTTPException(503, f"El servicio {servicio} no está conectado")
        with self._permiso(servicio) as (_, permiso):
            return llamar(metodo, os.environ[f"BUNKER_{servicio.upper()}_URL"] + ruta, servicio, permiso=permiso, llave=os.environ[f"BUNKER_{servicio.upper()}_LLAVE"], **{"espera": 60, **mas})

    def costos(self):
        return self._agente("caja", "/v1/costos")[1]


def vecinos_de(obra_id, tenant):
    if "BUNKER_HISTORICO_URL" not in os.environ:  # apagado. Se mira antes que todo: no puede dejar ni un aviso
        raise HTTPException(503, "El pronóstico con versiones está apagado")
    v = ConVersiones(tenant, obra_id)
    try:
        v.existe()
    except FallaVecino as e:
        raise HTTPException(404 if e.codigo == 404 else 502, "No existe esa obra" if e.codigo == 404 else str(e)) from None
    return v


def _falla(e):
    return HTTPException(e.codigo if e.codigo in (403, 404, 409, 422, 503) else 502, e.detalle or str(e))


def pedir(v, *a, **mas):
    try:
        return v.pedir(*a, **mas)
    except FallaVecino as e:
        raise _falla(e) from None


def leer_internos(v):
    """Lo que dice cada agente con el documento vigente, y si otra fuente lo respalda. Si uno falla, los demás siguen."""
    lecturas = {}
    for nombre, r in _a_la_vez(lambda n: v.correr(n, "documento_nuevo"), INTERNOS):
        if isinstance(r, FallaVecino):
            lecturas[nombre] = {"estado": "error", "mensaje": str(r), "hallazgos": []}
            continue
        contraste = {h.id: x for h, x in _a_la_vez(v.contrastar, r.hallazgos)}
        lecturas[nombre] = {"estado": r.estado, "mensaje": r.mensaje, "hallazgos": [
            {"id": h.id, "titulo": h.titulo, "comprobacion": "sin_revisar" if isinstance(contraste[h.id], FallaVecino) else RESULTADO.get(contraste[h.id].resultado, contraste[h.id].resultado)} for h in r.hallazgos]}
    try:
        lecturas["caja"]["costos"] = v.costos()
    except FallaVecino as e:
        lecturas["caja"]["costos"] = {"error": str(e)}
    return lecturas


def estado_actual(linea):
    de = lambda estado: next((p for p in reversed(linea["pronosticos"]) if p["estado"] == estado), None)
    return {"vigente": de("vigente"), "por_revisar": de("a_revisar")}


def armar_avisos(v, ahora, alertas, resultado, sin_leer=(), esperan=()):
    """Borradores para una persona. La acción hacia afuera sale solo de un pronóstico vigente: uno por revisar todavía no propone nada."""
    nuevo = lambda clave, **x: Aviso(clave=f"pronostico/{clave}", tenant_id=v.tenant, obra_id=v.obra, **x)
    avisos, rango = [], lambda r: f"{r['min']:g}" if r["min"] == r["max"] else f"entre {r['min']:g} y {r['max']:g}"
    if p := ahora["por_revisar"]:
        motivo = ". ".join(p["motivos"])
        avisos.append(nuevo("por_revisar", severidad="media" if p["motivos"] == [SIN_MOTIVOS] else "critica", para="Administrador de obra", requiere_decision=False, titulo=f"Un pronóstico nuevo espera tu revisión: {rango(p['desvio_dias'])} días de desvío",
                            texto=f"La versión {p['version']} no reemplaza a la vigente hasta que una persona la apruebe o la rechace.", motivo=motivo[:400]))
    if (p := ahora["vigente"]) and p["accion"]["externa"]:
        avisos.append(nuevo("carta", severidad="critica", para="Administrador de contrato", requiere_decision=True, titulo="Preparar la carta de aumento de plazo", texto=p["accion"]["texto"],
                            motivo=f"El pronóstico vigente da {rango(p['dias_con_multa'])} días con multa", respaldo=f"Pronóstico v{p['version']}, comprobación {p['comprobacion']}"))
    if resultado["resultado"] == "sin_version":
        avisos.append(nuevo("sin_calcular", severidad="media", para="Administrador de obra", requiere_decision=False, titulo="No se pudo actualizar el pronóstico", texto=(f"{resultado['motivo']}." + (f" Sigue vigente la versión {ahora['vigente']['version']}." if ahora["vigente"] else ""))[:2000]))
    if esperan:
        avisos.append(nuevo("documentos_por_revisar", severidad="media", para="Administrador de obra", requiere_decision=False, titulo=f"{len(esperan)} {'documento espera' if len(esperan) == 1 else 'documentos esperan'} tu revisión",
                            texto=". ".join(f"{d['nombre']} v{d['version']}: {d['motivo']}" for d in esperan)[:2000]))
    if sin_leer:
        avisos.append(nuevo("sin_leer", severidad="media", para="Administrador de obra", requiere_decision=False, titulo=f"Bunker no pudo usar {len(sin_leer)} {'archivo' if len(sin_leer) == 1 else 'archivos'}: los revisa una persona",
                            texto=". ".join(f"{d['nombre']}: {d['motivo']}" for d in sin_leer)[:2000]))
    if alertas:
        avisos.append(nuevo("documentos", severidad="media", para="Administrador de contrato", requiere_decision=False, titulo="Hay documentos que no calzan entre sí", texto=". ".join(alertas)[:2000]))
    return avisos


def ciclo(v):
    """Si se corta, lo registrado queda guardado. Se deja un aviso y la próxima vez que se mire la entrada se vuelve a intentar."""
    try:
        return _ciclo(v)
    except HTTPException as e:
        if e.status_code != 409:  # con 409, otro ciclo se adelantó: no es una falla
            try:
                v.avisar(Aviso(clave="pronostico/sin_calcular", tenant_id=v.tenant, obra_id=v.obra, severidad="media", para="Administrador de obra", requiere_decision=False, titulo="No se pudo actualizar el pronóstico",
                               texto="Se cortó antes de terminar. Lo que se alcanzó a guardar sigue guardado. Vuelve a correr el ciclo para ver qué versión rige."))
            except FallaVecino:
                pass  # tampoco hay cómo avisar: el error lo dice igual, y `al_dia` queda en falso
        raise HTTPException(e.status_code, f"{e.detail}. Se cortó antes de terminar y lo que se alcanzó a guardar sigue guardado: hay que volver a correr el ciclo") from None


def _ciclo(v):
    try:
        v.pedir("historico", "POST", "/v1/registrar")  # primero: si hay documentos que no calzan, el supervisor tiene que saberlo para decirlo
        lecturas = leer_internos(v)
        for intento in (1, 2):
            try:
                resultado = v.pedir("supervisor", "POST", "/v1/pronostico")
                break
            except FallaVecino as e:
                if e.codigo != 409 or intento == 2:  # llegó algo mientras calculaba: se vuelve a leer y a calcular, una vez
                    raise
        registrado = v.pedir("historico", "POST", "/v1/registrar")
        linea = v.pedir("historico", "GET", "/v1/linea")
        ahora, esperan = estado_actual(linea), [d for d in linea["documentos"] if d["estado"] == "a_revisar"]
        sin_leer, esperan = [d for d in esperan if d["tipo"] == "sin_leer"], [d for d in esperan if d["tipo"] != "sin_leer"]
    except FallaVecino as e:
        raise _falla(e) from None
    caja = None
    if ahora["vigente"]:  # se vuelve a consultar a caja, ya con los días que quedaron vigentes. Los montos en UF no se suman: está en pesos
        try:
            caja = v.proyectar(dias_atraso=max(0, ahora["vigente"]["desvio_dias"]["max"]))
        except FallaVecino as e:
            caja = {"error": str(e)}
    avisos, falto = armar_avisos(v, ahora, registrado["alertas"], resultado, sin_leer, esperan), []
    if any(isinstance(r, FallaVecino) for _, r in _a_la_vez(v.avisar, avisos)):
        falto.append("entrega de avisos")
    falto += [n for n, x in lecturas.items() if x["estado"] == "error"]
    try:
        v.cerrar([a.clave for a in avisos], ["pronostico"], falto, {})
    except FallaVecino:
        falto.append("entrega de avisos")
    version = resultado["version"]
    return {"obra_id": v.obra, "resultado": resultado["resultado"], "motivo": resultado["motivo"], "version_id": version and version["id"], "lecturas": lecturas, **ahora, "caja_con_el_pronostico": caja,
            "alertas": registrado["alertas"], "documentos_por_revisar": [{k: d[k] for k in ("id", "tipo", "nombre", "version", "motivo")} for d in esperan], "sin_leer": [{k: d[k] for k in ("id", "nombre", "motivo")} for d in sin_leer], "avisos": [a.clave for a in avisos], "falto": sorted(set(falto)), "enviado": False}


class Llegada(Base):
    obra_id: str
    documentos: list[Any] = Field(min_length=1, max_length=20)


class Decision(Base):
    obra_id: str
    version_id: int
    decision: Literal["aprobar", "rechazar"]
    cargo: Cargo
    motivo: str = Field(default="", max_length=400)


@rutas.post("/documentos", status_code=201)
def llegan_documentos(l: Llegada, tenant: str = Depends(empresa)):
    """Entran uno o varios documentos y el pronóstico se actualiza solo, en la misma llamada. Juntos, porque la Gantt nueva se compara con el informe de la misma fecha.

    Si uno viene malo, no entra ninguno."""
    v = vecinos_de(l.obra_id, tenant)
    recibidos = pedir(v, "supervisor", "POST", "/v1/documentos", cuerpo={"documentos": l.documentos})
    return {"documentos": recibidos, "ciclo": ciclo(v)}


@rutas.post("/entrada")
def revisar_entrada(obra_id: str, tenant: str = Depends(empresa)):
    """Mira la carpeta de entrada de la obra. Si hay algo nuevo, lo registra y corre el ciclo. También lo corre si la vez anterior se cortó antes de calcular."""
    v = vecinos_de(obra_id, tenant)
    r = pedir(v, "supervisor", "POST", "/v1/entrada", espera=280)
    r["ciclo"] = ciclo(v) if r["archivos"] or not pedir(v, "historico", "GET", "/v1/linea")["al_dia"] else None
    if r["ignoradas"]:
        try:
            v.avisar(Aviso(clave="pronostico/carpetas", tenant_id=v.tenant, obra_id=v.obra, severidad="media", para="Administrador de obra", requiere_decision=False, titulo="Hay carpetas en la entrada que Bunker no mira",
                           texto=f"Los archivos de estas carpetas no se leyeron: {', '.join(r['ignoradas'])}"[:2000], motivo="Solo se miran las cinco carpetas de tema, con su nombre exacto y sin otras adentro"))
        except FallaVecino:
            pass  # la respuesta lo dice igual
    return r


@rutas.post("/ciclo")
def correr_ciclo(obra_id: str, tenant: str = Depends(empresa)):
    """Para el reloj diario. Repetirlo sin novedades no crea versiones."""
    return ciclo(vecinos_de(obra_id, tenant))


@rutas.get("")
def ver(obra_id: str, tenant: str = Depends(empresa)):
    """`al_dia` en falso: hay documentos más nuevos que el pronóstico y falta correr el ciclo."""
    linea = pedir(vecinos_de(obra_id, tenant), "historico", "GET", "/v1/linea")
    return {**estado_actual(linea), "al_dia": linea["al_dia"], "danadas": linea["danadas"]}


@rutas.get("/historial")
def historial(obra_id: str, tenant: str = Depends(empresa)):
    return pedir(vecinos_de(obra_id, tenant), "historico", "GET", "/v1/linea")


@rutas.get("/traza")
def traza(obra_id: str, version_id: int, tenant: str = Depends(empresa)):
    return pedir(vecinos_de(obra_id, tenant), "historico", "GET", "/v1/traza", params={"version_id": version_id})


@rutas.get("/exposicion")
def exposicion(obra_id: str, tenant: str = Depends(empresa)):
    """La plata en riesgo de toda la empresa, por RUT. La obra sirve solo para abrir el permiso."""
    return pedir(vecinos_de(obra_id, tenant), "historico", "GET", "/v1/exposicion")


@rutas.post("/decision")
def decidir(d: Decision, tenant: str = Depends(empresa), x_bunker_persona: str = Header()):
    """Además de la llave de la empresa pide la de una persona. El orquestador la pasa y no la puede comprobar: lo hacen el supervisor y `datos`."""
    v = vecinos_de(d.obra_id, tenant)
    r = pedir(v, "supervisor", "POST", "/v1/decision", cuerpo={**d.model_dump(exclude={"obra_id"}), "llave_persona": x_bunker_persona})
    return {"version": {k: r[k] for k in ("id", "tipo", "version", "estado")}, "ciclo": ciclo(v)}
