import base64
import os
from datetime import datetime
from typing import Any, Literal
from urllib.parse import quote
from zoneinfo import ZoneInfo

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base, Cargo, Contraste, Veredicto
from bunker_shared.seguridad import permiso, quien_llama, solo
from fastapi import Depends, HTTPException
from pydantic import Field, SecretStr

from . import pronostico
from .documentos import preparar, preparar_lista
from .dominio import contrastar
from .entrada import ORDEN, NoSeLee, duda_de_carpeta, leer_archivo, sin_leer, su_espera

app = crear("supervisor")


def datos(metodo, ruta, p, **mas):
    return llamar(metodo, os.environ["BUNKER_DATOS_URL"] + ruta, "datos", permiso=p, llave=os.environ["BUNKER_DATOS_LLAVE"], **mas)


def buscador(p, run_id):
    def buscar(ref):
        r = datos("GET", "/v1/respaldo", p, params={"ref": ref})
        if r["run_id"] != run_id:
            raise HTTPException(403, "El permiso es de otra corrida")
        return r["respaldo"]
    return buscar


@app.post("/v1/contrastar")
def revisar(pedido: Contraste, _=Depends(solo("orquestador")), p: str = Depends(permiso)) -> Veredicto:
    try:
        return contrastar(pedido.hallazgo_id, pedido.evidencia, buscador(p, pedido.run_id))
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None


# --- Obras versionadas. El supervisor es el único que escribe versiones; lo pide el orquestador, con un permiso de una sola obra.

def _pasar(hacer):
    """Un choque de versiones pasa como 409: hay que volver a calcular."""
    try:
        return hacer()
    except FallaVecino as e:
        if e.codigo == CAIDO:
            raise HTTPException(503, SIN_ALMACEN) from None
        raise HTTPException(e.codigo if e.codigo in (404, 409) else 502, e.detalle if e.codigo in (404, 409) and e.detalle else str(e)) from None


class Llegan(Base):
    documentos: list[Any] = Field(min_length=1, max_length=20)  # cada ficha se revisa aparte, para poder decir cuál falla


@app.post("/v1/documentos")
def recibir(l: Llegan, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """La lista entra completa o no entra: primero se revisan todos y después se guardan en una sola transacción."""
    leido = _pasar(lambda: datos("GET", "/v1/vigentes", p))
    try:
        cuerpos = preparar_lista(l.documentos, leido)
    except ValueError as e:
        raise HTTPException(422, f"No se guardó ninguno. {e}") from None
    hechas = _pasar(lambda: datos("POST", "/v1/versiones/lote", p, cuerpo={"versiones": cuerpos}, espera=40))
    return [{"resultado": r["version"]["estado"] if r["nueva"] else "sin_cambios", "motivo": c["motivo"], **{k: r["version"][k] for k in ("id", "tipo", "nombre", "version", "estado")}} for c, r in zip(cuerpos, hechas)]


POR_VEZ = 10  # archivos por llamada. Los demás quedan para la siguiente
CAIDO = 504  # así dice `datos` que no pudo llegar al almacén de documentos
SIN_ALMACEN = "No se pudo llegar al almacén de documentos (Google Drive no responde o rechazó el acceso)"


@app.post("/v1/entrada")
def revisar_entrada(_=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """Registra los archivos nuevos de la carpeta de entrada. Cada uno queda como versión o esperando a una persona; ninguno se pierde ni se repite.

    Si el almacén se cae a la mitad, lo ya registrado vale y lo demás se toma la próxima vez."""
    hechos, ignoradas = [], []
    try:
        mirada = datos("GET", "/v1/entrada", p, espera=40)
        pendientes, ignoradas = mirada["archivos"], mirada["ignoradas"]
        leidos = []
        for a in pendientes[:POR_VEZ]:
            original, d, motivo, por_carpeta = None, None, a["problema"] and f"El archivo {a['problema']}", False
            if not motivo:
                try:
                    r = datos("POST", f"/v1/entrada/{quote(a['id'], safe='')}/original", p, espera=120)
                    original = r["original"]  # antes de leer: si no se entiende, la fila igual lleva su original
                    motivo = a["duda"]
                    if not motivo:
                        d = leer_archivo(a["nombre"], base64.b64decode(r["contenido"]))
                        motivo = duda_de_carpeta(a, d)
                    por_carpeta = bool(motivo)
                except NoSeLee as e:
                    motivo = str(e)
                except FallaVecino as e:
                    if e.codigo != 413:
                        raise
                    motivo = "El archivo es demasiado grande"
            leidos.append((a, original, None if motivo else d, motivo, por_carpeta))
        for a, original, d, motivo, por_carpeta in sorted(leidos, key=lambda x: ORDEN.index(x[2].tipo) if x[2] else len(ORDEN)):
            leido = datos("GET", "/v1/vigentes", p)
            if d:
                try:
                    cuerpo = preparar(d, leido) | {"original": original}
                    cuerpo["reemplaza_a"] = sorted({*cuerpo["reemplaza_a"], *su_espera(a, leido)})
                except ValueError as e:
                    motivo = str(e)
            if motivo:
                cuerpo = sin_leer(a, original, motivo, leido, por_carpeta)
            try:
                r = datos("POST", "/v1/versiones", p, cuerpo=cuerpo | {"entrada": {"archivo": a["id"], "marca": a["marca"]}}, espera=40)
            except FallaVecino as e:
                if e.codigo != 409:
                    raise
                continue  # otro ciclo lo tomó recién, o cambió el documento que reemplaza: si sigue pendiente, vuelve a aparecer
            v = r["version"]
            hechos.append({"archivo": a["nombre"], "carpeta": a["carpeta"], "resultado": "por_revisar_por_una_persona" if motivo else v["estado"] if r["nueva"] else "sin_cambios", "motivo": motivo or cuerpo["motivo"],
                           "id": v["id"], "tipo": v["tipo"], "nombre": v["nombre"], "version": v["version"]})
    except FallaVecino as e:
        return {"archivos": hechos, "ignoradas": ignoradas, "quedan": None, "falla": SIN_ALMACEN if e.codigo == CAIDO else str(e)}
    return {"archivos": hechos, "ignoradas": ignoradas, "quedan": len(pendientes) - len(hechos), "falla": None}


@app.post("/v1/pronostico")
def pronosticar(_=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """Lee lo vigente, calcula, compara con otro documento y deja la versión esperando a una persona. Si algo falta, no escribe nada y el pronóstico anterior sigue."""
    try:
        leido = datos("GET", "/v1/vigentes", p, params={"comprobar": True}, espera=40)
    except FallaVecino as e:
        if e.codigo != CAIDO:
            raise HTTPException(e.codigo if e.codigo in (404, 409) else 502, str(e)) from None
        return {"resultado": "sin_version", "motivo": f"{SIN_ALMACEN}: no se puede comprobar que los originales sigan iguales", "version": None}
    try:
        if leido["originales_malos"]:
            raise pronostico.SinPronostico("No se calcula con documentos que cambiaron por fuera. " + ". ".join(f"{m['nombre']} {m['problema']}" for m in leido["originales_malos"]))
        pronostico.separar(leido["vigentes"])
        try:
            externos = llamar("GET", os.environ["BUNKER_ECONOMIA_URL"] + "/v1/indicadores", "economia", llave=os.environ["BUNKER_ECONOMIA_LLAVE"], reintentos=1)
        except FallaVecino as e:  # sin el dato de afuera, el costo bajaría sin motivo
            raise pronostico.SinPronostico(f"No se pudo leer la fuente externa ({e})") from None
        calculo = pronostico.calcular(leido["vigentes"], externos)
    except pronostico.SinPronostico as e:
        return {"resultado": "sin_version", "motivo": str(e), "version": None}
    veredicto = _pasar(lambda: contrastar("pronostico", pronostico.evidencia(leido["vigentes"]), buscador(p, leido["run_id"])))
    hoy, vigencia = datetime.now(ZoneInfo("America/Santiago")).date(), float(os.environ.get("BUNKER_DATOS_VIGENTES_DIAS", 31))
    cuerpo, igual, motivo = pronostico.armar(leido, calculo, externos, veredicto, hoy, vigencia)
    if cuerpo is None:
        return {"resultado": "sin_cambios", "motivo": motivo, "version": igual}
    r = _pasar(lambda: datos("POST", "/v1/versiones", p, cuerpo=cuerpo))
    return {"resultado": r["version"]["estado"], "motivo": cuerpo["motivo"], "version": r["version"]}


class Resolucion(Base):
    version_id: int
    decision: Literal["aprobar", "rechazar"]
    cargo: Cargo
    motivo: str = ""
    llave_persona: SecretStr  # no se muestra si algo la escribe en un registro


@app.post("/v1/decision")
def decidir(r: Resolucion, _=Depends(solo("orquestador")), p: str = Depends(permiso)):
    """La llave de la persona se comprueba aquí y otra vez en `datos`. No se guarda ni se devuelve: en la fila queda el cargo."""
    empresa = quien_llama(r.llave_persona.get_secret_value(), "BUNKER_LLAVES_PERSONA")
    if empresa != _pasar(lambda: datos("GET", "/v1/vigentes", p))["tenant_id"]:
        raise HTTPException(403, "La llave es de otra empresa")
    return _pasar(lambda: datos("POST", f"/v1/versiones/{r.version_id}/decision", p, espera=40,
                                cuerpo={"decision": r.decision, "cargo": r.cargo, "motivo": r.motivo, "llave_persona": r.llave_persona.get_secret_value()}))
