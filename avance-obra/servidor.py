"""Recorrido de la obra y comparación con fotos. uvicorn servidor:app --host <ip> --port <puerto>"""
import json
from pathlib import Path
import cv2
import numpy as np
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
import caja, comparar as C, obra as O

AQUI = Path(__file__).parent; RES = AQUI / "resultados"; RES.mkdir(exist_ok=True)
app = FastAPI(title="Avance de obra")


@app.get("/api/obra")
def la_obra():
    fotos = {int(p.stem[3:]): json.loads(p.read_text()) for p in RES.glob("dia*.json")}
    return dict(obra=O.OBRA, ancho=O.ANCHO, fondo=O.FONDO, alto=O.ALTO, existente=O.EXISTENTE, elementos=O.ELEMENTOS, etapas=O.ETAPAS,
                camara=O.CAMARA, fov_y=O.math.degrees(O.fov_y()), esquinas=O.ANCLAS_NOMBRE, fotos=dict(sorted(fotos.items())))


@app.get("/api/caja")
def la_caja(p: str | None = None):
    """Sin p: lo fijo y el caso base. Con p={"g_petroleo": 40}: ese caso."""
    if p is None:
        return caja.inicio()
    try:
        return caja.calcular(caja.limpiar(json.loads(p)))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(422, "Esos valores no sirven.")


@app.post("/api/foto")
def una_foto(foto: UploadFile, dia: int = Form(...), puntos: str = Form(...)):
    """Foto propia: se calza con las 4 esquinas marcadas y se compara. No se guarda."""
    im = cv2.imdecode(np.frombuffer(foto.file.read(25_000_000), np.uint8), cv2.IMREAD_COLOR)
    if im is None or not 1 <= dia <= O.OBRA["dias"]:
        raise HTTPException(422, "No pude leer la foto o el día no es válido.")
    try:
        p = [[float(a), float(b)] for a, b in json.loads(puntos)]; assert len(p) == 4
        cam, error, _ = C.calzar(p, im.shape[1], im.shape[0])
    except (ValueError, AssertionError, TypeError) as e:
        raise HTTPException(422, str(e) or "Hay que marcar 4 esquinas.")
    return dict(C.resumen(C.analizar(im, cam), dia), ancho=im.shape[1], alto=im.shape[0], error_px=round(error, 1), propia=True)


app.mount("/fotos", StaticFiles(directory=AQUI / "fotos"))
app.mount("/avatar", StaticFiles(directory=AQUI.parent / "pantalla" / "avatar"))
app.mount("/letra", StaticFiles(directory=AQUI.parent / "pantalla"))
app.mount("/", StaticFiles(directory=AQUI / "web", html=True))
