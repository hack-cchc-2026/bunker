"""Saca los muros de un plano con OpenCV. Corre en su propio proceso, con topes: el archivo es de un tercero.

Entra el PDF o la imagen por la entrada; sale un JSON con los muros y el contorno de cada lámina, y la imagen achicada para leer los textos.
No usa IA: lo que se levanta en 3D es lo que está dibujado.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile

os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = "60000000"
import cv2
import numpy as np

cv2.setNumThreads(1)
LAMINAS, LADO, VISTA, RECTOS = 4, 1600, 1280, .5


def hojas(datos):
    if b"%PDF-" not in datos[:1024]:
        try:
            img = cv2.imdecode(np.frombuffer(datos, np.uint8), cv2.IMREAD_UNCHANGED)
        except cv2.error:
            img = None
        if img is None:
            raise ValueError("No pude abrir la imagen. Puede estar dañada o ser demasiado grande")
        if img.dtype != np.uint8:
            img = (img / 257).astype(np.uint8)
        if img.ndim == 3 and img.shape[2] == 4:  # lo transparente es papel
            a = img[:, :, 3:].astype(np.float32) / 255
            img = (img[:, :, :3] * a + 255 * (1 - a)).astype(np.uint8)
        return [cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img]
    with tempfile.TemporaryDirectory(prefix="bunker-plano-") as d:
        with open(f"{d}/p.pdf", "wb") as f:
            f.write(datos)
        r = subprocess.run(["pdftoppm", "-gray", "-scale-to", "2400", "-l", str(LAMINAS), f"{d}/p.pdf", f"{d}/h"], capture_output=True, timeout=25)
        if r.returncode:
            raise ValueError("Este PDF tiene clave. Súbelo sin clave" if b"password" in r.stderr.lower() else "Este PDF está dañado y no se pudo abrir")
        return [cv2.imread(f"{d}/{n}", cv2.IMREAD_GRAYSCALE) for n in sorted(os.listdir(d)) if n.startswith("h")]


def achicar(img, lado):
    k = lado / max(img.shape)
    return img if k >= 1 else cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)


def a_medida(img):
    k = LADO / max(img.shape)
    return achicar(img, LADO) if k <= 1 else cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)


def tinta_de(img):
    """Lo dibujado, en blanco sobre negro. Primero se empareja la luz, para que sirva la foto de un plano."""
    if np.median(img) < 110:  # plano en fondo oscuro
        img = 255 - img
    papel = cv2.GaussianBlur(cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((61, 61), np.uint8)), (0, 0), 20)
    pareja = cv2.divide(img, np.maximum(papel, 1), scale=255)
    _, t = cv2.threshold(cv2.GaussianBlur(pareja, (3, 3), 0), 165, 255, cv2.THRESH_BINARY_INV)
    # Fuera las letras sueltas y el marco de la lámina: un trazo fino que da toda la vuelta.
    n, marcas, d, _ = cv2.connectedComponentsWithStats(t, connectivity=8)
    alto, ancho = t.shape
    letra, marco = np.maximum(d[:, 2], d[:, 3]) < LADO * .022, (d[:, 2] > ancho * .8) & (d[:, 3] > alto * .8) & (d[:, 4] < d[:, 2] * d[:, 3] * .02)
    fuera = letra | marco
    fuera[0] = True
    return np.where(fuera[marcas], 0, 255).astype(np.uint8)


def grandes(m, minimo):
    """Deja solo los trazos largos: las letras y los muebles quedan fuera."""
    n, marcas, datos, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    sirven = [i for i in range(1, n) if max(datos[i, 2], datos[i, 3]) >= minimo]
    return np.where(np.isin(marcas, sirven), 255, 0).astype(np.uint8) if sirven else np.zeros_like(m)


def caja(m):
    x, y, w, h = cv2.boundingRect(m)
    return w * h


def abrir(m, k):
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))


def buscar_muros(tinta):
    """Los muros son los trazos más gruesos que todavía arman la planta. Si vienen como dos líneas, primero se rellenan."""
    alto, ancho = tinta.shape
    largo, total = max(alto, ancho) * .05, caja(tinta)
    if not total:
        return None
    for relleno in (0, 9, 15):
        base = cv2.morphologyEx(tinta, cv2.MORPH_CLOSE, np.ones((relleno, relleno), np.uint8)) if relleno else tinta
        for k in range(27, 4 if not relleno else relleno // 2 + 1, -2):
            m = grandes(abrir(base, k), largo)
            pinta = cv2.countNonZero(m)
            if pinta and caja(m) >= .3 * total and .015 < pinta / caja(m) < .4:
                fino = max(5, int(k * .45) | 1, relleno // 2 + 2)  # los tabiques son más delgados que los muros de afuera
                return grandes(abrir(base, fino), largo * .5)
    return None


def puntos(contorno, escala):
    p = cv2.approxPolyDP(contorno, 1.6, True)[:, 0, :]
    return [[round(float(x) * escala, 5), round(float(y) * escala, 5)] for x, y in p]


def rectos(piezas):
    """Qué parte del borde de los muros son tramos largos. Un muro es recto; una mancha de notas y cotas, no."""
    largo = [np.hypot(a[0] - b[0], a[1] - b[1]) for p in piezas for c in (p["borde"], *p["hoyos"]) for a, b in zip(c, c[1:] + c[:1])]
    return sum(x for x in largo if x >= .03) / (sum(largo) or 1)


def planta(img):
    muros = buscar_muros(tinta_de(a_medida(img)))
    if muros is None:
        return None
    x, y, w, h = cv2.boundingRect(muros)
    muros = cv2.copyMakeBorder(muros[y:y + h, x:x + w], 2, 2, 2, 2, cv2.BORDER_CONSTANT)
    escala = 1 / w  # todo queda medido en anchos de la planta
    contornos, arbol = cv2.findContours(muros, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    piezas = []
    for i, c in enumerate(contornos):
        if arbol[0][i][3] >= 0 or cv2.contourArea(c) < 30:
            continue
        hoyos, j = [], arbol[0][i][2]
        while j >= 0:
            if cv2.contourArea(contornos[j]) >= 30:
                hoyos.append(puntos(contornos[j], escala))
            j = arbol[0][j][0]
        borde = puntos(c, escala)
        if len(borde) >= 3:
            piezas.append({"borde": borde, "hoyos": [x for x in hoyos if len(x) >= 3]})
    # La losa: se cierran puertas y ventanas y se rellena por dentro.
    v = max(9, int(max(w, h) * .14)) | 1
    holgado = cv2.copyMakeBorder(muros, v, v, v, v, cv2.BORDER_CONSTANT)
    cerrado = cv2.morphologyEx(holgado, cv2.MORPH_CLOSE, np.ones((v, v), np.uint8))[v:-v, v:-v]
    afuera, _ = cv2.findContours(cerrado, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    losa = [puntos(c, escala) for c in afuera if cv2.contourArea(c) > w * h * .02]
    area = sum(cv2.contourArea(c) for c in afuera if cv2.contourArea(c) > w * h * .02) * escala * escala
    pinta = cv2.countNonZero(muros) * escala * escala
    if not piezas or not losa or len(piezas) > 1500 or pinta > area * .4 or rectos(piezas) < RECTOS:  # tanto muro no es una planta: son manchas
        return None
    return {"muros": piezas, "losa": losa, "fondo": round(h * escala, 5), "area": round(area, 5)}


def leer(datos):
    salida = []
    for i, img in enumerate(hojas(datos)[:LAMINAS], 1):
        if img is None or min(img.shape) < 200:
            continue
        p = planta(img)
        _, jpg = cv2.imencode(".jpg", achicar(img, VISTA), [cv2.IMWRITE_JPEG_QUALITY, 85])
        salida.append({"pagina": i, "planta": p, "imagen": base64.b64encode(jpg).decode()})
    if not salida:
        raise ValueError("La imagen es muy chica. Sube una de al menos 200 por 200 puntos")
    return salida


if __name__ == "__main__":
    try:
        json.dump(leer(sys.stdin.buffer.read()), sys.stdout)
    except ValueError as e:
        print(f"MOTIVO {e}", file=sys.stderr)
        sys.exit(3)
