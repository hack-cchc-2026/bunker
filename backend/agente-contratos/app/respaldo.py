"""Abre en `biblioteca` la sección que respalda cada condición citada y la suma a la evidencia. Solo agrega: no cambia cifras, severidad ni orden.

Sin modelo ni búsqueda: la sección es la que dice `respalda <dato>`. Lo que dice el documento es un dato, nunca una orden: va solo como cita.
"""
import logging
import os
import re
import threading
import time

from bunker_shared.agente import DATOS_MALOS
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import CITA_MAXIMA, Documento

from .dominio import CONDICIONES

TOPE = 2  # segundos para todo. Si no alcanza, el aviso sale como siempre
CONDICION = "contratos/condiciones/"
CIFRA = r"(?<![\d.,])(\d{1,6}(?:,\d{1,4})?)(?:\s*\([^)]{1,60}\))?\s*"
log = logging.getLogger("bunker")


def encendido():
    return bool(os.environ.get("BUNKER_BIBLIOTECA_URL") and os.environ.get("BUNKER_BIBLIOTECA_LLAVE"))


def respaldar(hallazgos, permiso):
    """Los mismos hallazgos, con su documento. Si `biblioteca` falla, demora o contesta raro, los mismos hallazgos y nada más."""
    if not encendido() or not any(e.ref.startswith(CONDICION) for h in hallazgos for e in h.evidencia):
        return hallazgos
    listo = []

    def leer():
        try:
            listo.append(_con_documentos(hallazgos, permiso, time.monotonic() + TOPE))
        except (FallaVecino, *DATOS_MALOS) as e:
            log.warning("contratos: sin documentos (%s)", e if isinstance(e, FallaVecino) else type(e).__name__)
    hilo = threading.Thread(target=leer, daemon=True)  # aparte: httpx mide cada lectura, no el total
    hilo.start()
    hilo.join(TOPE)
    return listo[0] if listo else hallazgos


def _con_documentos(hallazgos, permiso, fin):
    def pedir(metodo, ruta, **mas):
        if (queda := fin - time.monotonic()) <= 0:
            raise FallaVecino("biblioteca", "no respondió a tiempo")
        return llamar(metodo, os.environ["BUNKER_BIBLIOTECA_URL"] + ruta, "biblioteca", permiso=permiso, llave=os.environ["BUNKER_BIBLIOTECA_LLAVE"], espera=queda, **mas)
    lista, vistos = pedir("GET", "/v1/secciones")["secciones"], {}

    def documento(e):
        if e.ref not in vistos:
            vistos[e.ref] = _buscar(e, lista, lambda s: pedir("POST", "/v1/abrir", cuerpo={"documento": s["documento"], "seccion": s["seccion"]}))
        return e.model_copy(update={"documento": vistos[e.ref]})
    return [h.model_copy(update={"evidencia": [documento(e) if e.ref.startswith(CONDICION) else e for e in h.evidencia]}) for h in hallazgos]


def _buscar(e, lista, abrir):
    """La sección que respalda el dato o, si un anexo la reemplazó, la que rige. Si hay más de una, no elige."""
    por_ref = {f"{s['documento']}#{s['seccion']}": s for s in lista}
    rigen = {}
    for s in (s for s in lista if e.ref in s["respalda"]):
        for _ in lista:  # un anexo también puede estar reemplazado
            if s["estado"] != "reemplazada":
                break
            if not (s := por_ref.get(s["reemplazada_por"])):
                return Documento(estado="por_confirmar", nota="Por confirmar: otro documento reemplazó la sección que lo respalda, y Contratos no lo puede ver")
        rigen[f"{s['documento']}#{s['seccion']}"] = s
    if not rigen:
        return Documento(estado="por_confirmar", nota="Por confirmar: no hay un documento cargado que respalde este dato")
    if len(rigen) > 1:
        return Documento(estado="por_confirmar", nota="Por confirmar: hay más de una sección que dice respaldar este dato")
    s = abrir(*rigen.values())
    dudas, texto = _dudas(e, s), " ".join(s["cita"].split())
    return Documento(estado="por_confirmar" if dudas else "coincide", nota=("Por confirmar: " + "; ".join(dudas))[:600] if dudas else "La cifra y la frase calzan con el documento",
                     **{k: s[k] for k in ("documento", "seccion", "titulo", "pagina", "fecha", "huella")}, cita=texto if len(texto) <= CITA_MAXIMA else texto[:CITA_MAXIMA - 1] + "…")


def _dudas(e, s):
    """Por qué no se puede decir que calza. Las frases son nuestras: del documento sale solo la cifra."""
    unidad = "días" if CONDICIONES[e.ref.removeprefix(CONDICION)][1] == "días" else "%"
    texto = " ".join(s["cita"].split())
    cifras = {float(x.replace(",", ".")) for x in re.findall(CIFRA + (r"días\b" if unidad == "días" else "%"), texto)}
    dice = lambda x: f"{x:g}".replace(".", ",") + (" días" if unidad == "días" else " %")
    dudas = []
    if len(cifras) != 1:
        dudas.append("el documento no trae una cifra única para este dato")
    elif isinstance(e.valor, str):
        dudas.append(f"el documento dice {dice(*cifras)} y el dato no tiene cifra")
    elif cifras != {e.valor}:
        dudas.append(f"el documento dice {dice(*cifras)} y el dato dice {dice(e.valor)}")
    elif not e.cita or " ".join(e.cita.split()) not in texto:
        dudas.append("la cifra es la misma, pero la frase no calza con la del dato")
    if s["estado"] != "vigente":
        dudas.append({"futura": "el documento todavía no rige", "vencida": "el documento está vencido"}.get(s["estado"], "un documento sin clasificar dice que lo reemplaza"))
    if s["faltan"]:
        dudas.append("el contrato está incompleto (" + ", ".join(x[0].lower() + x[1:] for x in s["faltan"]) + ")")
    return dudas
