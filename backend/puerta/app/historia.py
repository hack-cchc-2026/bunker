"""La obra de ejemplo con historia, para la oficina de los agentes. Solo existe en la demo.

Lee o hace avanzar esa obra y ninguna otra: el navegador elige un paso de la lista y no puede mandar una obra ni un documento. Aprobar no se puede desde aquí, porque la llave de la persona no llega a la puerta.
"""
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base
from fastapi import HTTPException

EJEMPLO = json.loads((Path(__file__).resolve().parent.parent / "historia-ejemplo.json").read_text(encoding="utf-8"))
PASOS = {p["id"]: p for p in EJEMPLO["pasos"]}
hechos = {}  # lo que respondió el backend en cada paso, para volver a contarlo. Dura lo que dura la demo
turno = threading.Lock()


class Paso(Base):
    paso: Literal["medicion", "no_calza"]


def pedir(metodo, ruta, **mas):
    if not (llave := os.environ.get("BUNKER_LLAVE_HISTORIA")):  # la demo partió sin el histórico
        raise HTTPException(404, "No existe")
    try:
        return llamar(metodo, os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/pronostico" + ruta, "orquestador", llave=llave, **mas)
    except FallaVecino as e:
        raise HTTPException(502, "No pudimos leer la obra de ejemplo. Intenta de nuevo") from e


def historial():
    return pedir("GET", "/historial", params={"obra_id": EJEMPLO["obra_id"]}, espera=20)


def resumir(h):
    """Una fila por versión. Las fechas son las de cada medición; quién y por qué salen del registro, sin cambiar nada."""
    filas, antes = [], {}
    for p in h["pronosticos"]:
        ultimo = {c["que"]: c for c in p["cambios"]}
        filas.append({**{k: p[k] for k in ("version", "estado", "medido_el", "desvio_dias", "comprobacion")}, "de_version": filas[-1]["version"] if filas else None,
                      "documentos": sorted(n.split("/", 1)[1] for n, v in p["documentos"].items() if antes.get(n) != v) if antes else [],
                      "calculo": next((c["quien"] for c in p["cambios"]), None), "decidio": next((ultimo[q]["quien"] for q in ("aprobada", "rechazada") if q in ultimo), None),
                      "motivo": ultimo.get("por_revisar", {}).get("motivo", "")})
        antes = p["documentos"]
    return {"linea": filas, "alertas": h["alertas"]}


def ver():
    h = historial()
    ultimo = max(hechos.values(), key=lambda r: r["momento"], default=None)
    return {**{k: EJEMPLO[k] for k in ("nombre", "rotulo")}, **resumir(h), "ultimo": ultimo,
            "pasos": [{"id": i, "frase": p["frase"], "hecho": i in hechos} for i, p in PASOS.items()]}


def avanzar(paso):
    """Hace llegar los documentos de ese paso y corre el ciclo real. Un segundo clic, o dos pantallas a la vez, reciben lo que ya pasó."""
    with turno:
        if paso in hechos:
            return {**hechos[paso], "repetido": True}
        if paso == "no_calza" and "medicion" not in hechos:
            raise HTTPException(409, "Primero tiene que llegar la medición")
        conocidos, momento, desde = max((e["n"] for e in historial()["eventos"]), default=0), datetime.now(timezone.utc).isoformat(), time.perf_counter()
        r = pedir("POST", "/documentos", cuerpo={"obra_id": EJEMPLO["obra_id"], "documentos": PASOS[paso]["documentos"]}, espera=90)
        ms, c, llegan, h = round((time.perf_counter() - desde) * 1000), r["ciclo"], r["documentos"], historial()
        antes = {d["id"]: d["version"] for d in h["documentos"]}
        anotados = sum(e["n"] > conocidos for e in h["eventos"])
        r = {
            "paso": paso, "momento": momento, "ms": ms, "nombre": EJEMPLO["nombre"], "rotulo": EJEMPLO["rotulo"],
            "documentos": [{"nombre": d["nombre"], "version": d["version"], "antes": next((antes[i] for x in h["documentos"] if x["id"] == d["id"] for i in x["reemplaza_a"] if i in antes), None)} for d in llegan],
            "anotados": anotados,
            "lecturas": {n: {"estado": x["estado"], "mensaje": x["mensaje"], "hallazgos": [y["titulo"] for y in x["hallazgos"]]} for n, x in c["lecturas"].items()},
            "resultado": c["resultado"], "motivo": c["motivo"], "avisos": len(c["avisos"]), "falto": c["falto"], **resumir(h)}
        r["hecho"] = c["resultado"] != "sin_version" or bool(h["alertas"])  # no calcular porque no calzan es un resultado
        if r["hecho"]:  # si falló una fuente no se guarda: el mismo botón lo vuelve a intentar, y lo que ya llegó no se duplica
            hechos[paso] = r
        return {**r, "repetido": r["hecho"] and not anotados}  # sin nada nuevo que anotar, ya había llegado: la puerta partió de nuevo
