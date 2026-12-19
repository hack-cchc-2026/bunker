"""El ciclo del pronóstico. Coordina y avisa con reglas, sin IA: no calcula, no lee versiones por su cuenta y no puede escribirlas.

Llega un documento, o la hora de revisar → los agentes internos leen lo vigente → el supervisor calcula, comprueba y publica → el histórico anota → se vuelve a consultar con lo nuevo.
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
    v = ConVersiones(tenant, obra_id)
    try:
        v.existe()
    except FallaVecino as e:
        raise HTTPException(404 if e.codigo == 404 else 502, "No existe esa obra" if e.codigo == 404 else str(e)) from None
    return v


def _falla(e):
    return HTTPException(e.codigo if e.codigo in (403, 404, 409, 422, 503) else 502, str(e))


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
            {"id": h.id, "titulo": h.titulo, "comprobacion": "sin_revisar" if isinstance(contraste[h.id], FallaVecino) else contraste[h.id].resultado} for h in r.hallazgos]}
    try:
        lecturas["caja"]["costos"] = v.costos()
    except FallaVecino as e:
        lecturas["caja"]["costos"] = {"error": str(e)}
    return lecturas


def estado_actual(linea):
    de = lambda estado: next((p for p in reversed(linea["pronosticos"]) if p["estado"] == estado), None)
    return {"vigente": de("vigente"), "por_revisar": de("a_revisar")}


def armar_avisos(v, ahora, alertas, resultado, sin_leer=()):
    """Borradores para una persona. La acción hacia afuera sale solo de un pronóstico vigente: uno por revisar todavía no propone nada."""
    nuevo = lambda clave, **x: Aviso(clave=f"pronostico/{clave}", tenant_id=v.tenant, obra_id=v.obra, **x)
    avisos, rango = [], lambda r: f"{r['min']:g}" if r["min"] == r["max"] else f"entre {r['min']:g} y {r['max']:g}"
    if p := ahora["por_revisar"]:
        motivo = p["cambios"][0]["motivo"]
        avisos.append(nuevo("por_revisar", severidad="critica", para="Administrador de obra", requiere_decision=False, titulo=f"Un pronóstico nuevo espera tu revisión: {rango(p['desvio_dias'])} días de desvío",
                            texto=f"La versión {p['version']} no reemplaza a la vigente hasta que una persona la apruebe o la rechace.", motivo=motivo[:400]))
    if (p := ahora["vigente"]) and p["accion"]["externa"]:
        avisos.append(nuevo("carta", severidad="critica", para="Administrador de contrato", requiere_decision=True, titulo="Preparar la carta de aumento de plazo", texto=p["accion"]["texto"],
                            motivo=f"El pronóstico vigente da {rango(p['dias_con_multa'])} días con multa", respaldo=f"Pronóstico v{p['version']}, comprobación {p['comprobacion']}"))
    if resultado["resultado"] == "sin_version":
        avisos.append(nuevo("sin_calcular", severidad="media", para="Administrador de obra", requiere_decision=False, titulo="No se pudo actualizar el pronóstico", texto=f"{resultado['motivo']}. El anterior sigue vigente."[:2000]))
    if sin_leer:
        avisos.append(nuevo("sin_leer", severidad="media", para="Administrador de obra", requiere_decision=False, titulo=f"Bunker no pudo usar {len(sin_leer)} {'archivo' if len(sin_leer) == 1 else 'archivos'}: los revisa una persona",
                            texto=". ".join(f"{d['nombre']}: {d['motivo']}" for d in sin_leer)[:2000]))
    if alertas:
        avisos.append(nuevo("documentos", severidad="media", para="Administrador de contrato", requiere_decision=False, titulo="Hay documentos que no calzan entre sí", texto=". ".join(alertas)[:2000]))
    return avisos


def ciclo(v):
    try:
        v.pedir("historico", "POST", "/v1/registrar")  # primero: si hay documentos que no calzan, el supervisor tiene que saberlo antes de publicar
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
        ahora, sin_leer = estado_actual(linea), [d for d in linea["documentos"] if d["tipo"] == "sin_leer" and d["estado"] == "a_revisar"]
    except FallaVecino as e:
        raise _falla(e) from None
    caja = None
    if ahora["vigente"]:  # se vuelve a consultar a caja, ya con los días que quedaron vigentes. Los montos en UF no se suman: está en pesos
        try:
            caja = v.proyectar(dias_atraso=max(0, ahora["vigente"]["desvio_dias"]["max"]))
        except FallaVecino as e:
            caja = {"error": str(e)}
    avisos, falto = armar_avisos(v, ahora, registrado["alertas"], resultado, sin_leer), []
    if any(isinstance(r, FallaVecino) for _, r in _a_la_vez(v.avisar, avisos)):
        falto.append("entrega de avisos")
    falto += [n for n, x in lecturas.items() if x["estado"] == "error"]
    try:
        v.cerrar([a.clave for a in avisos], ["pronostico"], falto, {})
    except FallaVecino:
        falto.append("entrega de avisos")
    version = resultado["version"]
    return {"obra_id": v.obra, "resultado": resultado["resultado"], "motivo": resultado["motivo"], "version_id": version and version["id"], "lecturas": lecturas, **ahora, "caja_con_el_pronostico": caja,
            "alertas": registrado["alertas"], "sin_leer": [{k: d[k] for k in ("id", "nombre", "motivo")} for d in sin_leer], "avisos": [a.clave for a in avisos], "falto": sorted(set(falto)), "enviado": False}


class Llegada(Base):
    obra_id: str
    documentos: list[dict[str, Any]] = Field(min_length=1, max_length=20)


class Decision(Base):
    obra_id: str
    version_id: int
    decision: Literal["aprobar", "rechazar"]
    cargo: Cargo
    motivo: str = Field(default="", max_length=400)


@rutas.post("/documentos", status_code=201)
def llegan_documentos(l: Llegada, tenant: str = Depends(empresa)):
    """Entran uno o varios documentos y el pronóstico se actualiza solo, en la misma llamada. Juntos, porque la Gantt nueva se comprueba con el informe de la misma fecha."""
    v, recibidos = vecinos_de(l.obra_id, tenant), []
    for d in l.documentos:
        r = pedir(v, "supervisor", "POST", "/v1/documentos", cuerpo=d)
        recibidos.append({"resultado": r["resultado"], "motivo": r["motivo"], **({k: r["version"][k] for k in ("id", "tipo", "nombre", "version", "estado")} if r["version"] else {"nombre": d.get("nombre")})})
    if all(r["resultado"] == "rechazado" for r in recibidos):
        raise HTTPException(422, ". ".join(r["motivo"] for r in recibidos))
    return {"documentos": recibidos, "ciclo": ciclo(v)}


@rutas.post("/entrada")
def revisar_entrada(obra_id: str, tenant: str = Depends(empresa)):
    """Mira la carpeta de entrada de la obra. Si hay algo nuevo, lo registra y corre el ciclo; si no, no hace nada."""
    v = vecinos_de(obra_id, tenant)
    r = pedir(v, "supervisor", "POST", "/v1/entrada", espera=280)
    return {**r, "ciclo": ciclo(v) if r["archivos"] else None}


@rutas.post("/ciclo")
def correr_ciclo(obra_id: str, tenant: str = Depends(empresa)):
    """Para el reloj diario. Repetirlo sin novedades no crea versiones."""
    return ciclo(vecinos_de(obra_id, tenant))


@rutas.get("")
def ver(obra_id: str, tenant: str = Depends(empresa)):
    return estado_actual(pedir(vecinos_de(obra_id, tenant), "historico", "GET", "/v1/linea"))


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
    """Además de la llave de la empresa pide la de una persona. El orquestador la pasa y no la puede comprobar: solo el supervisor sabe cuál es."""
    v = vecinos_de(d.obra_id, tenant)
    r = pedir(v, "supervisor", "POST", "/v1/decision", cuerpo={**d.model_dump(exclude={"obra_id"}), "llave_persona": x_bunker_persona})
    return {"version": {k: r[k] for k in ("id", "tipo", "version", "estado")}, "ciclo": ciclo(v)}
