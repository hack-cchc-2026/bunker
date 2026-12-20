#!/usr/bin/env python3
"""Servidor local del laboratorio Bunker (obras públicas). Solo lectura, solo loopback, sin logs.

Uso: python3 servidor.py --port 8793
"""
import os

# Antes de que cualquier módulo importe numpy: un solo hilo de BLAS (no saturar la máquina).
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import argparse
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import rag as _rag  # noqa: E402
import semantica  # noqa: E402
import torre as _torre  # noqa: E402

try:  # agentes.py lo aporta otra pieza del laboratorio; si falta, se usa rag
    import agentes as _consultor  # noqa: E402
except ImportError:
    import rag as _consultor  # noqa: E402

MAX_Q = 240
MAX_CODIGO = 40
MAX_URL = 2048
MAX_CABECERAS = 64
TIMEOUT_SOCKET = 10        # s: un socket ocioso (conexión especulativa del navegador) se cierra solo
HOSTS_OK = {"127.0.0.1", "localhost", "[::1]"}
LIMITE_API = (20.0, 30)    # (peticiones/s sostenidas, ráfaga) para /api/v1/obras/*
FOTOS = BASE / "fotos"
RE_FOTO = re.compile(r"^[a-z0-9-]{1,64}\.jpg$")
RE_COD_Q = re.compile(r"\b\d{1,8}-\d{1,4}-[A-Za-z]{1,4}\d{2,3}\b")
RE_CODIGO = re.compile(r"^[0-9A-Za-z][0-9A-Za-z\-]{0,39}$")
HTML, JS, JSON_, ZIP = ("text/html; charset=utf-8", "text/javascript; charset=utf-8",
                        "application/json; charset=utf-8", "application/zip")

# ruta pública -> (archivo relativo a BASE, tipo). Allowlist estricta: nada más se sirve.
ESTATICAS = {
    "/": ("obras.html", HTML),
    "/obras-estado": ("obras.html", HTML),
    "/obras.html": ("obras.html", HTML),
    "/obras-estado.json": ("catalogo.json", JSON_),
    "/puente.html": ("puente.html", HTML),
    "/puente-cau-cau": ("puente.html", HTML),
    "/modelos.js": ("modelos.js", JS),
    "/obras-modelos.js": ("modelos.js", JS),
    "/obras-mcp.zip": ("obras-mcp.zip", ZIP),
    "/estatico/three.module.min.js": ("estatico/three.module.min.js", JS),
    "/estatico/three.core.min.js": ("estatico/three.core.min.js", JS),
    "/estatico/LICENSE": ("estatico/LICENSE", "text/plain; charset=utf-8"),
    "/esquema.html": ("esquema.html", HTML),
    "/Torre.html": ("Torre.html", HTML),  # lo genera otro agente; sin archivo, 404 limpio
    "/CChC.html": ("CChC.html", HTML),
    "/CChC.obj": ("CChC.obj", "text/plain; charset=utf-8"),
    "/visor-cau-cau.html": ("visor-cau-cau.html", HTML),
    "/planos": None,  # redirige a /planos/ (las rutas relativas de la página lo necesitan)
    "/planos/": ("planos/index.html", HTML),
    "/planos/index.html": ("planos/index.html", HTML),
    "/planos/datos.json": ("planos/datos.json", JSON_),
    "/planos/geometria.js": ("planos/geometria.js", JS),
    "/planos/ejemplo_sintetico.alturas.json": ("planos/ejemplo_sintetico.alturas.json", JSON_),
    "/planos/ejemplo_sintetico.dxf": ("planos/ejemplo_sintetico.dxf", "text/plain; charset=utf-8"),
}
DESCARGAS = {"/CChC.obj": "CChC.obj"}  # ruta -> nombre de archivo (Content-Disposition: attachment)
CABECERAS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class Limitador:
    """Cubo de fichas simple y seguro entre hilos."""

    def __init__(self, por_seg, rafaga):
        self.por_seg, self.rafaga = por_seg, rafaga
        self.fichas, self.t, self.lock = float(rafaga), time.monotonic(), threading.Lock()

    def permitir(self):
        with self.lock:
            ahora = time.monotonic()
            self.fichas = min(self.rafaga, self.fichas + (ahora - self.t) * self.por_seg)
            self.t = ahora
            if self.fichas >= 1:
                self.fichas -= 1
                return True
            return False


_LIMITE = Limitador(*LIMITE_API)
_LOCK_CONSULTA = threading.Lock()  # una consulta pesada (numpy/agentes) a la vez


def _host_ok(valor):
    if not valor:
        return False
    h = valor.strip().lower()
    h = h.rsplit(":", 1)[0] if not h.endswith("]") and ":" in h else h
    return h in HOSTS_OK


def _origen_ok(valor):
    if not valor:
        return True
    u = urlsplit(valor)
    return u.scheme in ("http", "https") and _host_ok(u.netloc)


def _codigo_ok(c):
    return c is None or (isinstance(c, str) and len(c) <= MAX_CODIGO and RE_CODIGO.match(c) is not None)


def _consultar(q, codigo):
    try:
        r = _consultor.consultar(q, BASE, codigo=codigo)
    except TypeError:  # consultor sin parámetro codigo (rag)
        r = _consultor.consultar(q, BASE)
        if codigo:
            r = dict(r, fuentes=[f for f in r.get("fuentes", []) if str(f.get("codigo", "")).lower() == codigo.lower()])
    r = dict(r)
    r.setdefault("respuesta", "")
    r.setdefault("fuentes", [])
    r.setdefault("metodo", "")
    r.setdefault("agentes", [])
    r.setdefault("alertas", [])
    return r


def _documentos():
    docs = {}
    d = BASE / "documentos"
    for a in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        try:
            with open(a, encoding="utf-8") as fh:
                for linea in fh:
                    try:
                        r = json.loads(linea)
                        codigo, texto = r["codigo"], r["texto"]
                    except Exception:
                        continue
                    if not isinstance(codigo, str) or not isinstance(texto, str):
                        continue
                    fuente = r.get("fuente") if isinstance(r.get("fuente"), str) else ""
                    titulo = r.get("titulo") if isinstance(r.get("titulo"), str) else codigo
                    try:
                        pag = int(r.get("pagina") or 0)
                    except (TypeError, ValueError):
                        pag = 0
                    e = docs.setdefault((codigo, fuente), {"codigo": codigo, "titulo": titulo, "fuente": fuente,
                                                           "paginas": set(), "fragmentos": 0})
                    e["paginas"].add(pag)
                    e["fragmentos"] += 1
        except OSError:
            continue
    out = []
    for e in docs.values():
        e["paginas"] = len(e["paginas"])
        out.append(e)
    return out


# ---------------------------------------------------------------- planos y medidas (determinista)
_N = r"(\d+(?:,\d+)?)"
# (dato, regex sobre el texto del fragmento, formato del valor). Frases específicas: solo calzan donde el texto las dice.
MEDIDAS = [
    ("Longitud total (nota de prensa MOP)", r"longitud total de " + _N + r" m\b", "{} m"),
    ("Brazos móviles (nota de prensa MOP)", r"brazos m[óo]viles de " + _N + r" m\b", "{} m"),
    ("Contrapesos (nota de prensa MOP)", r"contrapesos de " + _N + r" m\b", "{} m"),
    ("Ancho total del tablero (nota de prensa MOP)", r"Informa " + _N + r" m de ancho", "{} m"),
    ("Tránsito vehicular (nota de prensa MOP)", _N + r" m para tr[áa]nsito vehicular", "{} m"),
    ("Peatones (nota de prensa MOP)", _N + r" m para peatones", "{} m"),
    ("Calzada bidireccional (auditoría)", r"calzada bidireccional de " + _N + r" metros de ancho", "{} m"),
    ("Hojas del tramo móvil, cada una (auditoría)", r"dos hojas de " + _N + r" metros", "{} m"),
    ("Tramos con vanos de contrapeso, cada uno (auditoría)", r"dos tramos de " + _N + r" metros", "{} m"),
    ("Partes fijas, viaducto sector sur (auditoría)", r"sector sur " + _N + r" metros", "{} m"),
    ("Partes fijas, viaducto sector norte (auditoría)", r"(?:y por el )?norte " + _N + r" metros", "{} m"),
    ("Pavimentación del proyecto con accesos (auditoría)", r"pavimentaci[óo]n de " + _N + r" kil[óo]metros", "{} km"),
    ("Diámetro de pilotes (auditoría)", r"pilotes de di[áa]metro " + _N + r" metros", "{} m"),
    ("Largo de pilotes (auditoría)", r"longitudes variables entre (\d+ a \d+) metros", "{} m"),
    ("Veredas (auditoría)", r"veredas de " + _N + r" Y " + _N + r" metros", "{} m y {} m"),
    ("Dimensión declarada", r"\b(?:largo|longitud|ancho|alto|altura) (?:total )?(?:de|:) ?(\d+(?:[.,]\d+)?) ?(m2|m²|m|metros|km)\b",
     "{} {}"),
]
_MEDIDAS_RE = [(d, re.compile(r, re.I if d == "Dimensión declarada" else 0), f) for d, r, f in MEDIDAS]
RE_MEDIDA = re.compile(r"\b(pilotes?|brazos?|veredas?|calzada|contrapesos?|planos?|dimension\w*|medida\w*|mide|miden|largo|ancho|longitud|altura|metros)\b")
RE_ANTEC = re.compile(r"\bantecedentes disponibles\b|\bque (?:hay|tenemos|existe)\b.*\b(?:planos?)\b")
RE_MONTO = re.compile(r"\b(monto|precio|costo|cuesta|valor|pesos|presupuesto|inversion|adjudic\w*)\b")
AVISO_BASE = ("No hay planos originales (ni cotas de ellos) en los documentos cargados; las medidas citadas vienen "
              "de textos publicados. Faltan planos constructivos, planos as-built y mediciones en terreno.")
AVISO_CAU = (" La longitud de 90 m es la cifra de la nota de prensa del MOP y no equivale al largo con accesos: la "
             "auditoría de Contraloría (p. 4) describe 2 hojas de 35 m, 2 tramos de 15,5 m con vanos de contrapeso "
             "de 10 m y partes fijas de 120 m (sur) y 142 m (norte), más 2,6 km de pavimentación con accesos. "
             "Las cifras de nota web no traen página.")


def _codigo_cau():
    try:
        with open(BASE / "cau.csv", encoding="utf-8") as fh:
            fh.readline()
            return fh.readline().split(";")[0].strip() or None
    except OSError:
        return None


def _registros(codigo):
    """Fragmentos JSONL de un código (sin distinguir mayúsculas)."""
    out = []
    d = BASE / "documentos"
    for a in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        try:
            with open(a, encoding="utf-8") as fh:
                for linea in fh:
                    try:
                        r = json.loads(linea)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and isinstance(r.get("codigo"), str) and r["codigo"].lower() == codigo.lower() \
                            and isinstance(r.get("texto"), str):
                        out.append(r)
        except OSError:
            continue
    return out


def _catalogo_obra(codigo):
    try:
        c = json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, ""
    for o in c.get("obras", []):
        if isinstance(o, list) and o and str(o[0]).lower() == codigo.lower():
            return o, str(c.get("fuente", ""))
    return None, ""


def planos(codigo):
    """Datos de planos/medidas de un código; None si el código no se conoce."""
    regs = _registros(codigo)
    obra, fuente_cat = _catalogo_obra(codigo)
    cau = _codigo_cau()
    es_cau = bool(cau) and cau.lower() == codigo.lower()
    if not (regs or obra or es_cau):
        return None
    canon = (regs[0]["codigo"] if regs else obra[0] if obra else cau)
    medidas, vistos = [], set()
    for r in regs:
        try:
            pag = int(r["pagina"]) if r.get("pagina") not in (None, "") else None
        except (TypeError, ValueError):
            pag = None
        fte = r.get("fuente") if isinstance(r.get("fuente"), str) else ""
        web = fte.startswith("http") and "INFORME_FINAL" not in fte and "pdf" not in fte.lower()
        for dato, rx, fmt in _MEDIDAS_RE:
            for m in rx.finditer(r["texto"]):
                valor = fmt.format(*m.groups())
                k = (dato, valor)
                kv = ("*", valor, fte)  # una misma cifra de una misma fuente no se repite con la regla genérica
                if k in vistos or (dato == "Dimensión declarada" and kv in vistos):
                    continue
                vistos.add(k)
                vistos.add(("*", valor, fte))
                medidas.append({"dato": dato, "valor": valor, "fuente": fte, "pagina": None if web else pag,
                                "_texto": r["texto"][max(0, m.start() - 60):m.end() + 60]})
    docs, vd = [], set()
    for r in regs:
        t = r.get("titulo") if isinstance(r.get("titulo"), str) else canon
        f = r.get("fuente") if isinstance(r.get("fuente"), str) else ""
        if (t, f) not in vd:
            vd.add((t, f))
            docs.append({"titulo": t, "fuente": f})
    if obra:
        docs.append({"titulo": "Ficha de catálogo: " + str(obra[1]), "fuente": fuente_cat})
    aviso = AVISO_BASE + (AVISO_CAU if es_cau else "")
    if not medidas:
        aviso += " No se encontraron medidas explícitas para este código."
    return {"codigo": canon, "planos": [], "medidas": medidas, "documentos": docs, "aviso": aviso,
            "visor": "/planos/" if es_cau else None,
            "_titulo": (regs[0].get("titulo") if regs else obra[1] if obra else "")}


def _publico(d):
    out = {k: v for k, v in d.items() if not k.startswith("_")}
    out["medidas"] = [{k: v for k, v in m.items() if not k.startswith("_")} for m in d["medidas"]]
    return out


_TEMAS = [  # (palabras de la pregunta, etiqueta del tema, regex sobre el nombre del dato)
    (r"pilote", "Pilotes", r"pilote"),
    (r"brazo|hoja|basculante|tramo movil|movil", "Brazos móviles", r"brazos|hojas del tramo"),
    (r"contrapeso|vano", "Contrapesos", r"contrapeso"),
    (r"vereda|peaton|acera", "Veredas y peatones", r"vereda|peatones"),
    (r"ancho|calzada|tablero|transito|vehicular", "Ancho", r"calzada|ancho|tr[áa]nsito|peatones|veredas"),
    (r"largo|longitud|luz|viaducto|parte fija|partes fijas", "Largo", r"longitud|hojas|tramos|partes fijas|brazos|contrapesos"),
]
RE_PLANOS = re.compile(r"\bplanos?\b")
RE_ALCANCE = re.compile(r"\b(?:que|cuanto|cuantos)\b.*\b(?:mide|miden|dimension\w*|medida\w*)\b|\bdimension\w*|\bmedida\w*")
MP_FICHA = "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion="


def _ficha_mp(codigo):
    """Enlace oficial a la ficha de la licitación en Mercado Público (el catálogo trae el origen como texto plano)."""
    return MP_FICHA + quote(codigo, safe="")


def _etiqueta(dato):
    return dato.replace("nota de prensa MOP", "nota MOP").replace("(auditoría)", "(auditoría)")


def _titulo_fuente(url, d):
    for x in d["documentos"]:
        if x["fuente"] == url and x["titulo"]:
            return x["titulo"]
    return url.split("/")[2] if url.startswith("http") else url


def _sin_datos(cod, d=None, alertas=()):
    """Obra sin medidas: se dice y se da la ficha oficial; no se trae ninguna otra obra."""
    url = _ficha_mp(cod)
    titulo = d["_titulo"] if d and d["_titulo"] else ""
    cab = f"Obra {cod}" + (f" ({titulo})" if titulo else "")
    if d:
        resp = (f"{cab}: no tenemos medidas ni planos publicados en los documentos cargados. "
                "Solo hay datos de su ficha de catálogo (panel de datos).")
    else:
        resp = f"No tenemos datos de la obra {cod} en los documentos ni en el catálogo cargados."
    resp += f" Ficha oficial en Mercado Público [1].\nFuentes:\n[1] Ficha de la licitación {cod} en Mercado Público: {url}"
    return {"respuesta": resp,
            "fuentes": [{"codigo": cod, "titulo": f"Ficha Mercado Público {cod}", "url": url, "pagina": None, "texto": ""}],
            "metodo": "Planos y medidas: extracción determinista de JSONL y catálogo", "agentes": ["planosapi"],
            "alertas": list(alertas) + ["sin planos originales: sin medidas publicadas para esta obra"]}


def _consulta_planos(q, codigo):
    """Respuesta de planos/medidas si la pregunta es de ese tipo y la obra es inequívoca; si no, None."""
    ql = _rag.llano(q)
    medida = RE_MEDIDA.search(ql)
    if not (medida or RE_ANTEC.search(ql)):
        return None
    if RE_MONTO.search(ql) and not medida:
        return None
    en_q = {c.upper() for c in RE_COD_Q.findall(q)}
    par = codigo.upper() if isinstance(codigo, str) and codigo.strip() else None
    alertas = []
    if len(en_q) > 1 or (par and en_q and par not in en_q):
        return None
    cod = next(iter(en_q), par)
    if not cod:
        if "cau cau" in ql or "caucau" in ql:
            cod = _codigo_cau()
            if cod:
                alertas.append(f"se asumió la obra {cod.upper()} por el nombre «Cau Cau» de la pregunta")
        if not cod:
            return None
    d = planos(cod)
    if d is None:
        # código explícito y desconocido: se dice, sin traer otra obra
        return _sin_datos(cod, None, alertas) if RE_COD_Q.fullmatch(cod) else None
    if not d["medidas"]:
        return _sin_datos(d["codigo"], d, alertas)
    es_cau = bool(d["visor"])
    pide_planos = bool(RE_PLANOS.search(ql) or RE_ANTEC.search(ql))
    temas = [(et, rx) for pat, et, rx in _TEMAS if re.search(pat, ql)]
    sel = []
    for et, rx in temas:
        for m in d["medidas"]:
            if re.search(rx, m["dato"], re.I) and m not in sel:
                sel.append(m)
    generica = not sel
    if generica:
        sel = [m for m in d["medidas"] if not m["dato"].startswith("Pavimentación")]
        if es_cau:  # 90 m primero: es la cifra de la nota del MOP
            sel.sort(key=lambda m: not m["dato"].startswith("Longitud total"))
    # citas numeradas por (fuente, página), en orden de uso
    idx, fuentes = {}, []

    def cita(m):
        k = (m["fuente"], m["pagina"])
        if k not in idx:
            idx[k] = len(idx) + 1
            fuentes.append({"codigo": d["codigo"], "titulo": d["_titulo"] or d["codigo"], "url": m["fuente"],
                            "pagina": m["pagina"], "texto": m["_texto"][:300]})
        return f"[{idx[k]}]"

    obra = f"{d['codigo']}" + (f" ({d['_titulo']})" if d["_titulo"] else "")
    partes = []
    if pide_planos:
        partes.append(f"No tenemos planos originales de la obra {obra}; sí hay medidas documentadas en textos publicados:")
    elif generica and es_cau:
        m90 = next((m for m in sel if m["dato"].startswith("Longitud total")), None)
        if m90:
            partes.append(f"{m90['valor']} es la longitud total de la obra {d['codigo']} según la nota de prensa del MOP {cita(m90)}: cifra de la "
                          "estructura, no incluye los accesos ni se suma a ellos (la auditoría habla de 2,6 km de "
                          "pavimentación con accesos). Otras medidas publicadas:")
            sel = [m for m in sel if m is not m90]
        else:
            partes.append(f"Medidas publicadas de la obra {obra}:")
    elif generica:
        partes.append(f"Medidas publicadas de la obra {obra}:")
    else:
        et = temas[0][0] if len(temas) == 1 else "Medidas pedidas"
        partes.append(f"{et} de la obra {obra}:")
    for m in sel:
        partes.append(f"- {_etiqueta(m['dato'])}: {m['valor']} {cita(m)}")
    aviso = "Sin planos originales ni mediciones en terreno; solo cifras de textos publicados."
    if es_cau and any(m["dato"].startswith("Longitud total") for m in sel) and not generica:
        aviso += " Los 90 m son de la nota MOP y no equivalen al largo con accesos."
    partes.append(aviso)
    if es_cau:
        partes.append("Visor de referencia: " + d["visor"])
    partes.append("Fuentes:")
    for (url, pag), n in idx.items():
        partes.append(f"[{n}] {_titulo_fuente(url, d)}, {'p. ' + str(pag) if pag else 'nota web'}: {url}")
    alertas.append("sin planos originales: " + "solo medidas de textos publicados")
    return {"respuesta": "\n".join(partes), "fuentes": fuentes,
            "metodo": "Planos y medidas: extracción determinista de JSONL y catálogo",
            "agentes": ["planosapi"], "alertas": alertas}


def _servir_foto(nombre):
    """Bytes de /fotos/<nombre> (mapa.json o slug.jpg) o None. Sin symlinks ni traversal."""
    if nombre == "mapa.json":
        tipo = JSON_
    elif RE_FOTO.match(nombre):
        tipo = "image/jpeg"
    else:
        return None
    try:
        if FOTOS.is_symlink():
            return None
        p = FOTOS / nombre
        if p.is_symlink() or not p.is_file():
            return None
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as fh:
            return fh.read(), tipo
    except OSError:
        return None


class Manejador(BaseHTTPRequestHandler):
    server_version = "bunker-lab"
    sys_version = ""
    protocol_version = "HTTP/1.0"
    timeout = TIMEOUT_SOCKET

    def log_message(self, *a):  # sin logs
        pass

    def _enviar(self, codigo, cuerpo, tipo, head=False, descarga=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        if descarga:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % descarga)
        self.send_header("Content-Length", str(len(cuerpo)))
        for k, v in CABECERAS.items():
            self.send_header(k, v)
        self.end_headers()
        if not head:
            self.wfile.write(cuerpo)

    def _json(self, codigo, obj, head=False):
        self._enviar(codigo, json.dumps(obj, ensure_ascii=False).encode("utf-8"), JSON_, head)

    def _atender(self, head):
        if len(self.path) > MAX_URL:
            return self._json(414, {"error": "url demasiado larga"}, head)
        # Anti DNS-rebinding / páginas ajenas: solo Host y Origin de loopback.
        if not _host_ok(self.headers.get("Host")) or not _origen_ok(self.headers.get("Origin")):
            return self._json(403, {"error": "prohibido"}, head)
        u = urlsplit(self.path)
        ruta = u.path
        if ruta.startswith("/api/v1/obras/"):
            if not _LIMITE.permitir():
                return self._json(429, {"error": "demasiadas peticiones"}, head)
            return self._api(ruta, u.query, head)
        if ruta == "/planos":
            self.send_response(301)
            self.send_header("Location", "/planos/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if ruta.startswith("/fotos/"):
            f = _servir_foto(ruta[7:])
            if f is None:
                return self._json(404, {"error": "no encontrado"}, head)
            return self._enviar(200, f[0], f[1], head)
        e = ESTATICAS.get(ruta)
        if e is None:
            return self._json(404, {"error": "no encontrado"}, head)
        try:
            datos = (BASE / e[0]).read_bytes()
        except OSError:
            return self._json(404, {"error": "no encontrado"}, head)
        self._enviar(200, datos, e[1], head, DESCARGAS.get(ruta))

    def _api(self, ruta, query, head):
        try:
            qs = parse_qs(query, keep_blank_values=True, max_num_fields=8)
        except ValueError:
            return self._json(400, {"error": "demasiados parámetros"}, head)
        q = (qs.get("q") or [""])[0].replace("\x00", " ")[:MAX_Q]
        codigo = (qs.get("codigo") or [None])[0]
        if codigo == "":
            codigo = None
        if not _codigo_ok(codigo):
            return self._json(400, {"error": "codigo inválido"}, head)
        try:
            if ruta == "/api/v1/obras/planos":
                if not codigo:
                    return self._json(400, {"error": "falta codigo"}, head)
                if codigo.upper() == _torre.CODIGO:
                    d = _torre.planos(BASE)
                    if d is None:
                        return self._json(404, {"error": "código desconocido"}, head)
                    return self._json(200, d, head)
                d = planos(codigo)
                if d is None:
                    return self._json(404, {"error": "código desconocido"}, head)
                return self._json(200, _publico(d), head)
            if ruta == "/api/v1/obras/consulta":
                r = _torre.consulta(q, codigo, _rag.llano(q), BASE)
                if r is None:
                    r = _consulta_planos(q, codigo)
                if r is not None:
                    return self._json(200, r, head)
                with _LOCK_CONSULTA:
                    return self._json(200, _consultar(q, codigo), head)
            if ruta == "/api/v1/obras/estado":
                return self._json(200, semantica.estado(BASE), head)
            if ruta == "/api/v1/obras/buscar":
                return self._json(200, {"resultados": semantica.buscar(q, BASE, codigo=codigo)}, head)
            if ruta == "/api/v1/obras/documentos":
                return self._json(200, {"documentos": _documentos()}, head)
        except Exception:
            return self._json(500, {"error": "error interno"}, head)
        self._json(404, {"error": "no encontrado"}, head)

    def do_GET(self):
        self._atender(False)

    def do_HEAD(self):
        self._atender(True)

    def _no(self):
        self._json(405, {"error": "método no permitido"})

    do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _no


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True      # los hilos de sockets ociosos no frenan el cierre
    request_queue_size = 32


def crear(port=0):
    return _Servidor(("127.0.0.1", port), Manejador)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8793)
    a = ap.parse_args(argv)
    srv = crear(a.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
