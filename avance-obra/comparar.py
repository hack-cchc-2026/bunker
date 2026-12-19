"""Compara una foto con el modelo: ubica cada elemento del plano en la foto, lo recorta y le pregunta a un modelo con visión en qué etapa está.
La IA solo mira y clasifica. El avance y la plata los calcula este código. Lo que la cámara no ve queda para una persona."""
import base64, hashlib, json, math, os, subprocess, tempfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import obra as O

URL = os.environ.get("AVANCE_OLLAMA", "http://127.0.0.1:11434"); MODELO = os.environ.get("AVANCE_MODELO", "gemma3:27b")
CAJAS = np.array(O.EXISTENTE, float)

PREGUNTA = {
    "tabique": ("un tabique (muro liviano)", {
        "falta": "no hay nada construido: el espacio está abierto y se ve el piso o el fondo",
        "estructura": "solo hay perfiles metálicos delgados, verticales y separados; se ve a través de ellos",
        "placa": "está cerrado con planchas grises y se notan franjas más claras en las uniones de las planchas",
        "terminado": "es una superficie cerrada, blanca y pareja, sin franjas en las uniones"}),
    "puerta": ("una puerta", {"falta": "el vano está vacío y se ve a través", "terminado": "hay una hoja de puerta de madera café que tapa el vano"}),
    "ventana": ("una ventana de vidrio", {"falta": "el vano está vacío, sin marcos verticales ni vidrio", "terminado": "hay marcos blancos verticales y vidrio con un tinte celeste"}),
    "piso": ("el piso vinílico tipo madera", {"falta": "se ve el radier de hormigón gris", "terminado": "se ven tablas de color madera"}),
}


def camara(c=O.CAMARA):
    """Matrices de la cámara a partir de posición, punto de mira y ángulo."""
    p, m = np.array(c["pos"], float), np.array(c["mira"], float)
    z = (m - p) / np.linalg.norm(m - p); x = np.cross(z, [0, 0, 1]); x /= np.linalg.norm(x); R = np.array([x, np.cross(z, x), z])
    f = c["ancho"] / 2 / math.tan(math.radians(c["fov"]) / 2)
    return dict(K=np.array([[f, 0, c["ancho"] / 2], [0, f, c["alto"] / 2], [0, 0, 1]]), R=R, t=-R @ p, pos=p)


def calzar(puntos, ancho, alto):
    """Cámara de una foto cualquiera desde las 4 esquinas marcadas. Busca el ángulo del lente que mejor calza."""
    obj, img = np.array(O.ANCLAS, float), np.array(puntos, float); mejor = None
    for fov in np.arange(25, 95, .5):
        f = max(ancho, alto) / 2 / math.tan(math.radians(fov) / 2); K = np.array([[f, 0, ancho / 2], [0, f, alto / 2], [0, 0, 1]])
        ok, rs, ts, er = cv2.solvePnPGeneric(obj, img, K, None, flags=cv2.SOLVEPNP_IPPE)
        for r, t, e in zip(rs, ts, er):
            R = cv2.Rodrigues(r)[0]; pos = (-R.T @ t).ravel()
            if pos[2] > O.ALTO and (mejor is None or e[0] < mejor[0]):
                mejor = (float(e[0]), dict(K=K, R=R, t=t.ravel(), pos=pos), float(fov))
    if not mejor or mejor[0] > .02 * ancho:
        raise ValueError("Las esquinas no calzan con el plano. Revisa el orden y márcalas de nuevo.")
    return mejor[1], mejor[0], mejor[2]


def proyectar(P, cam):
    q = (cam["R"] @ np.asarray(P, float).T).T + cam["t"]; q = (cam["K"] @ q.T).T
    return q[:, :2] / q[:, 2:]


def visible(e, cam, tapan):
    """Qué parte del elemento se alcanza a ver, descontando muros y lo construido que lo tapa."""
    n = v = 0
    for x0, y0, z0, x1, y1, z1 in e["cajas"]:
        G = np.stack(np.meshgrid(*[np.linspace(a, b, k) for a, b, k in ((x0, x1, 9), (y0, y1, 9), (z0, z1, 7))], indexing="ij"), -1).reshape(-1, 3)
        # solo las caras que miran a la cámara
        c = cam["pos"]; cara = ((G[:, 0] == (x1 if c[0] > x1 else x0)) & (not x0 <= c[0] <= x1)) | ((G[:, 1] == (y1 if c[1] > y1 else y0)) & (not y0 <= c[1] <= y1)) | (G[:, 2] == z1)
        G = G[cara]; d = G - c
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (tapan[:, None, :3] - c) / d, (tapan[:, None, 3:] - c) / d
            entra, sale = np.nanmax(np.minimum(a, b), -1), np.nanmin(np.maximum(a, b), -1)
        tapado = ((entra < sale) & (entra < .985) & (sale > 0)).any(0)
        n += len(G); v += (~tapado).sum()
    return v / n if n else 0


def contorno(e, cam):
    out = []
    for x0, y0, z0, x1, y1, z1 in e["cajas"]:
        p = proyectar([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], cam)
        out.append(cv2.convexHull(p.astype(np.float32)).reshape(-1, 2).round(1).tolist())
    return out


def referencias(cam, ancho, alto):
    """Cómo se vería la obra en cada etapa desde esta misma cámara. Blender las dibuja una vez y quedan guardadas."""
    if ancho < alto:
        raise ValueError("Saca la foto con el teléfono acostado.")
    R, pos = cam["R"], cam["pos"]; fov = math.degrees(2 * math.atan(ancho / 2 / cam["K"][0, 0])); w = 960; h = round(w * alto / ancho)
    c = dict(pos=[round(float(v), 2) for v in pos], mira=[round(float(v), 2) for v in pos + R[2] * 8], fov=round(fov, 1), ancho=w, alto=h)
    d = Path(__file__).parent / "referencias" / hashlib.sha1((json.dumps(c) + json.dumps(O.ELEMENTOS)).encode()).hexdigest()[:12]
    if not (d / "terminado.jpg").exists():
        d.mkdir(parents=True, exist_ok=True)
        t = [dict(salida=str(d / f"{et}.jpg"), camara=c, semilla=None, estado={} if et == "falta" else {e["id"]: et for e in O.ELEMENTOS if et in O.ETAPAS[e["tipo"]]}) for et in ("falta", "estructura", "placa", "terminado")]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(t, f)
        subprocess.run(["blender", "-b", "--python-exit-code", "1", "-P", str(Path(__file__).parent / "blender_fotos.py"), "--", f.name], check=True, capture_output=True, timeout=300)
    return {p.stem: cv2.resize(cv2.imread(str(p)), (ancho, alto), interpolation=cv2.INTER_CUBIC) for p in d.glob("*.jpg")}


def _recorte(foto, polis, lado=448):
    """Recorta la zona del elemento y oscurece lo de afuera, para que no se confunda con los muros vecinos."""
    al, an = foto.shape[:2]; p = np.concatenate([np.array(q) for q in polis]); (x0, y0), (x1, y1) = p.min(0), p.max(0); m = .06 * max(x1 - x0, y1 - y0) + 6
    X0, Y0, X1, Y1 = [int(v) for v in (max(0, x0 - m), max(0, y0 - m), min(an, x1 + m), min(al, y1 + m))]
    if X1 - X0 < 8 or Y1 - Y0 < 8:
        return None
    masc = np.zeros((al, an), np.uint8)
    for q in polis:
        cv2.fillPoly(masc, [np.array(q, np.int32)], 255)
    f = np.where(masc[..., None] > 0, foto, (foto * .18).astype(np.uint8))[Y0:Y1, X0:X1]; k = lado / max(f.shape[:2])
    return cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC), cv2.resize(masc[Y0:Y1, X0:X1], None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST) > 0


def _parecido(a, b, masc):
    """Distancia entre dos recortes: color sin el brillo general, y bordes. Menor es más parecido."""
    A, B = [cv2.cvtColor(cv2.GaussianBlur(i, (0, 0), 3), cv2.COLOR_BGR2LAB).astype(float) for i in (a, b)]
    def norm(X):
        v = X[masc]; return (X - [np.median(v[:, 0]), 128, 128]) / [40, 12, 12]
    color = np.minimum(np.abs(norm(A) - norm(B)), 2)[masc].mean()
    G = [np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)) for g in (cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY), (0, 0), 2.5) for i in (a, b))]
    u, v = G[0][masc], G[1][masc]; c = np.corrcoef(u, v)[0, 1] if u.std() > 1e-3 and v.std() > 1e-3 else 0
    return float(color + .6 * (1 - c))


def _preguntar(foto, e, polis, refs):
    que, ops = PREGUNTA[e["tipo"]]; r = _recorte(foto, polis)
    if r is None:
        return None
    img, masc = r; rs = {k: _recorte(refs[k], polis)[0] for k in ops}; dist = {k: _parecido(img, v, masc) for k, v in rs.items()}
    b64 = lambda i: base64.b64encode(cv2.imencode(".jpg", i)[1]).decode(); letras = dict(zip("ABCD", ops))
    texto = (f"Estás revisando {que} en una obra. Todas las imágenes muestran la misma zona desde la misma cámara; lo oscuro no importa. "
             "Las primeras son referencias:\n" + "\n".join(f"- Imagen {i + 1} = {l}: {ops[k]}" for i, (l, k) in enumerate(letras.items()))
             + f"\nLa última imagen ({len(ops) + 1}) es la foto real de hoy. Puede haber cajas u otra luz. ¿A cuál referencia se parece más? En 'veo' di en una frase corta qué se ve en la foto de hoy, sin nombrar referencias ni letras.")
    esquema = {"type": "object", "properties": {"veo": {"type": "string"}, "referencia": {"type": "string", "enum": list(letras)}}, "required": ["veo", "referencia"]}
    d = json.dumps(dict(model=MODELO, stream=False, format=esquema, keep_alive="2m", options=dict(temperature=0, num_predict=160, num_ctx=4096), messages=[dict(role="user", content=texto, images=[b64(i) for i in (*rs.values(), img)])])).encode()
    with urllib.request.urlopen(urllib.request.Request(URL + "/api/chat", d, {"Content-Type": "application/json"}), timeout=120) as q:
        o = json.loads(json.loads(q.read())["message"]["content"])
    return dict(veo=o["veo"], ia=letras[o["referencia"]], medida=min(dist, key=dist.get), dist={k: round(v, 2) for k, v in dist.items()})


NOMBRE = {"falta": "no está", "estructura": "solo estructura", "placa": "con planchas", "terminado": "terminado"}


def decidir(r):
    """Solo se da por bueno si la medición y la IA dicen lo mismo. Si no, decide una persona y no suma plata."""
    if r.get("ia") and r["ia"] != r["medida"]:
        r.update(etapa=None, duda=True, veo=f'Por confirmar: puede ser «{NOMBRE[r["medida"]]}» o «{NOMBRE[r["ia"]]}».')
    return r


def analizar(foto, cam, estricto=True):
    res = {}; refs = referencias(cam, foto.shape[1], foto.shape[0])

    def uno(e):
        if e["tipo"] == "oculto":
            return e["id"], dict(etapa=None, veo="Queda dentro del muro o tapa la vista: lo confirma una persona.", contorno=[])
        pol = contorno(e, cam); v = visible(e, cam, CAJAS)
        if v < .15:
            return e["id"], dict(etapa=None, veo="Desde esta cámara no se alcanza a ver.", contorno=pol, visible=round(v, 2))
        r = _preguntar(foto, e, pol, refs)
        return e["id"], dict(etapa=r and r["medida"], medida=r and r["medida"], ia=r and r["ia"], dist=r and r["dist"], veo=r["veo"] if r else "Queda fuera de la foto.", contorno=pol, visible=round(v, 2))
    with ThreadPoolExecutor(3) as ex:
        res = dict(ex.map(uno, O.ELEMENTOS))
    # Lo recién construido puede tapar a otro: si ahora casi no se ve, no se da por bueno.
    hechos = {i for i, r in res.items() if r["etapa"] in ("placa", "terminado")}
    for e in O.ELEMENTOS:
        r = res[e["id"]]
        if r["etapa"] is None:
            continue
        tapan = [c for o in O.ELEMENTOS if o["id"] in hechos and o["id"] != e["id"] and o["tipo"] in ("tabique", "puerta") for c in o["cajas"]]
        v = visible(e, cam, np.array(O.EXISTENTE + tapan, float)); r["visible"] = round(v, 2)
        if v < .15:
            r.update(etapa=None, veo="Lo tapa otro elemento ya construido: lo confirma una persona.")
    return {k: decidir(v) for k, v in res.items()} if estricto else res


def resumen(res, dia):
    """Avance y plata, por código. Lo que no se ve no suma ni resta: se informa aparte."""
    filas, plan = [], 0; foto = sin_ver = plan_visto = 0
    for e in O.ELEMENTOS:
        p = O.avance_plan(e, dia); r = res.get(e["id"], {}); et = r.get("etapa"); a = None if et is None else O.ETAPAS[e["tipo"]][et]
        plan += p * e["valor"]
        if a is None:
            sin_ver += p * e["valor"]
        else:
            foto += a * e["valor"]; plan_visto += p * e["valor"]
        filas.append(dict(id=e["id"], nombre=e["nombre"], valor=e["valor"], plan=round(p, 3), foto=a, etapa=et, veo=r.get("veo"), duda=r.get("duda", False), contorno=r.get("contorno", []), visible=r.get("visible")))
    t = sum(e["valor"] for e in O.ELEMENTOS)
    return dict(dia=dia, total=t, plan=round(plan), foto=round(foto), plan_visto=round(plan_visto), sin_ver=round(sin_ver), brecha=round(plan_visto - foto), filas=filas)
