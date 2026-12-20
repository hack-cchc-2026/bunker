"""La carta Gantt en Excel que sube el gerente: la lee, dice qué problemas tiene y arma la mejorada para descargar.

Es un análisis: no cambia nada en Bunker. Vive en memoria, se descarga con un id al azar y vence. Aquí no hay IA.
"""
import json
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from collections import OrderedDict
from datetime import date
from pathlib import Path

from fastapi import HTTPException

from . import gantt_escribir
from .gantt_leer import NoSeLee
from .gantt_mejorar import ciclo, corta, dias, mejorar, plata

LECTURA, VENCE, GUARDA = 20, 30 * 60, 20  # segundos, segundos y análisis
VISTAS = 12  # barras en la pantalla
guardados, candado, cupo = OrderedDict(), threading.Lock(), threading.BoundedSemaphore(2)


def abrir(datos, hoy):
    """Otro proceso, con tope de tiempo, memoria y sin las llaves: un Excel malo no se lleva a la puerta."""
    orden = ("sh", "-c", 'ulimit -v 1500000; ulimit -t 20; exec "$@"', "sh", sys.executable, "-I", "-B", str(Path(__file__).with_name("gantt_leer.py")), hoy.isoformat())
    with tempfile.TemporaryFile() as entrada:
        entrada.write(datos)
        entrada.seek(0)
        try:
            r = subprocess.run(orden, stdin=entrada, capture_output=True, timeout=LECTURA, env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C.UTF-8", "OPENBLAS_NUM_THREADS": "1"})
        except subprocess.TimeoutExpired:
            raise NoSeLee("Este Excel tarda demasiado en abrirse") from None
    try:
        g = json.loads(r.stdout)
    except ValueError:
        raise NoSeLee("Este Excel es demasiado grande o está dañado, y no se pudo abrir") from None
    if "no_se_lee" in g:
        raise NoSeLee(g["no_se_lee"])
    return g


def analizar(nombre, datos, hoy=None):
    """(lo leído, lo propuesto)."""
    if datos.startswith(b"\xd0\xcf\x11\xe0"):
        raise NoSeLee("Este Excel es antiguo (.xls) o tiene clave. Guárdalo como .xlsx, sin clave, y súbelo de nuevo")
    g = abrir(datos, hoy or date.today())
    g["archivo"] = nombre
    if vuelta := ciclo(g):
        raise NoSeLee(f"Las predecesoras dan la vuelta y así ninguna puede partir: {' espera a '.join(f'«{n}»' for n in vuelta[:6])}. Corrige una y súbelo de nuevo")
    try:
        return g, mejorar(g)
    except (ValueError, OverflowError) as e:
        raise NoSeLee(f"No pude calcular esta carta Gantt: {e}") from None
    except AssertionError as e:  # la comprobación final no pasó: es mejor no entregar nada
        raise NoSeLee(f"No pude armar un programa que cumpla todas las reglas: {e}") from None


def fecha(f):
    return f"{corta(f)} de {f.year}"


def resumir(g, r):
    """Los bloques de la hoja «Resumen»."""
    terminos = [("Término escrito en tu Excel", fecha(r["plan"])), ("Término proyectado", f"{fecha(r['real'])}, si desde ahora se avanza al ritmo del programa"), ("Término mejorado", fecha(r["mejor"])), ("Días que se recuperan", r["ganados"])]
    if r["lento"] > r["real"]:
        terminos.insert(2, ("Si sigue igual de lento", fecha(r["lento"])))
    if r["imposible"]:
        terminos.append(("El plan original", "No se podía cumplir: hay partidas que parten antes de que termine lo que esperan. Por eso la mejora se compara con el término proyectado, no con el escrito"))
    if r["mes_cargado"] and r["mes_cargado"][0]:
        terminos += [("Mes con más gasto, antes", plata(r["mes_cargado"][0], r["unidad"])), ("Mes con más gasto, después", plata(r["mes_cargado"][1], r["unidad"]))]
    entendi = [("Archivo", g["archivo"]), ("Hoja", g["hoja"]), ("Partidas", len(g["partidas"])), ("Columnas que usé", ", ".join(g["titulos"].values())), *[("Ojo", d) for d in g["dudas"]], *[(f"Fila {x['fila']}, no la usé", f"{x['nombre'] or 'Sin nombre'}: {x['motivo']}") for x in g["no_leidas"]]]
    limites = [("Quién decide", "Es una propuesta: la revisa y aprueba el jefe de obra"), ("Qué no hace", "No acorta partidas, no supone más cuadrillas y no revisa si dos partidas usan la misma gente o la misma grúa"),
               ("Días", "Todo en días corridos, con fines de semana y feriados"), ("Orden", "Respeta las predecesoras. Solo traslapa donde tu Excel lo permite en «Traslape máximo (días)»"), ("En Bunker", "Subir este archivo no cambió ninguna cifra")]
    if g["unidad"]:
        limites.append(("Gasto por mes", "Supone que el costo de cada partida se reparte parejo en los días que le quedan"))
    if not g["con_predecesoras"]:
        limites.insert(0, ("Sin predecesoras", "Tu Excel no dice qué partida espera a cuál. Por eso no puedo saber cuál frena a otra ni mover fechas"))
    return [("Cuándo termina", terminos), *([("Queda sin resolver", [(f"Pendiente {i}", q) for i, q in enumerate(r["quedan"], 1)])] if r["quedan"] else []), *([("Para preguntarle al jefe de obra", [(f"Pregunta {i}", q) for i, q in enumerate(r["preguntas"], 1)])] if r["preguntas"] else []), ("Qué entendí", entendi), ("Límites", limites)]


def nombre_descarga(nombre):
    base = re.sub(r"(?i)\.xlsx?$", "", nombre)
    base = re.sub(r"[^\w .,()-]", "", re.sub(r"(?: - mejorad[ao])+$", "", base)).strip(" .")[:70]
    return f"{base or 'Carta Gantt'} - mejorada.xlsx"


def leer(nombre, datos):
    """Lo que ve la persona. Lanza NoSeLee con el motivo."""
    if not cupo.acquire(blocking=False):
        raise HTTPException(429, "Estoy leyendo otros archivos. Intenta en un momento")
    try:
        g, r = analizar(nombre, datos)
    finally:
        cupo.release()
    id = secrets.token_urlsafe(24)
    with candado:
        guardados[id] = time.monotonic() + VENCE, g, r
        while len(guardados) > GUARDA:
            guardados.popitem(last=False)
    iso = lambda par: [f.isoformat() for f in par]
    filas = [f for f in r["filas"] if f["avance"] < 100]
    orden = {p["id"]: i for i, p in enumerate(r["problemas"]) if p["id"]}
    elegidas = {f["id"] for f in sorted(filas, key=lambda f: (f["mejorado"] == f["proyectado"], not f["manda"], orden.get(f["id"], 99)))[:VISTAS]}
    return {"id": id, "descarga": nombre_descarga(nombre), "obra_nombre": g["obra"], "hoja": g["hoja"], "partidas": len(g["partidas"]), "medido": r["medido"].isoformat(), "plan": r["plan"].isoformat(), "real": r["real"].isoformat(),
            "lento": r["lento"].isoformat(), "mejor": r["mejor"].isoformat(), "ganados": r["ganados"], "imposible": r["imposible"], "cambia": r["cambia"], "con_predecesoras": g["con_predecesoras"], "columnas": list(g["titulos"].values()),
            "problemas": [{k: p[k] for k in ("tipo", "partida", "que", "dias", "entrega", "propone")} for p in r["problemas"][:3]], "cuantos": len(r["problemas"]), "preguntas": r["preguntas"][:3], "quedan": r["quedan"], "en_fila": r["en_fila"],
            "mandan": [f["nombre"] for f in r["filas"] if f["manda"]][:6], "mes": [plata(m, r["unidad"]) for m in r["mes_cargado"]] if r["mes_cargado"] and r["mes_cargado"][1] < r["mes_cargado"][0] * .97 else None,
            "dudas": g["dudas"], "no_leidas": g["no_leidas"][:20], "sin_leer": len(g["no_leidas"]), "mas_barras": len(filas) - len(elegidas),
            "barras": [{"nombre": f["nombre"], "antes": iso(f["proyectado"]), "despues": iso(f["mejorado"]), "manda": f["manda_despues"]} for f in filas if f["id"] in elegidas]}


def para_3d(id):
    """Las partidas del archivo con sus juegos de fechas, para la simulación. None si el análisis ya venció."""
    with candado:
        vence, g, r = guardados.get(id, (0, None, None))
    if vence < time.monotonic():
        return None
    iso = lambda par: [f.isoformat() for f in par]
    return {"archivo": g["archivo"], "partidas": [{**{k: f[k] for k in ("id", "nombre", "avance", "manda")}, **{k: iso(f[k]) for k in ("original", "lento", "mejorado")}} for f in r["filas"]]}


def excel(id):
    """(nombre, bytes). Se arma al pedirlo: no queda en disco."""
    with candado:
        for viejo in [k for k, (vence, *_) in guardados.items() if vence < time.monotonic()]:
            del guardados[viejo]
        hay = guardados.get(id)
    if not hay:
        raise HTTPException(404, "Ese análisis ya venció. Sube el Excel de nuevo")
    _, g, r = hay
    with cupo:
        return nombre_descarga(g["archivo"]), gantt_escribir.programa(g, r, resumir(g, r))
