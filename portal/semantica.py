"""Búsqueda semántica latente (LSA) sobre fichas del catálogo y fragmentos de documentos.

API:
    buscar(q: str, base: Path, limite=6, codigo=None) -> list[dict]
        cada hit: {codigo, titulo, fuente (URL), pagina, texto, puntaje, tipo ('ficha'|'documento')}
    estado(base: Path) -> {metodo, dimensiones, fichas, fragmentos, documentos, ...}

Qué indexa (en memoria, una vez por proceso y por base; se recarga solo si cambian los archivos):
  * `catalogo.json` (1156 filas) y `cau.csv` (caso histórico Cau Cau): una ficha por obra.
  * `documentos/*.jsonl` con líneas {codigo, titulo, fuente, pagina, texto}: fragmentos con su página.
    Un documento es el par (codigo, fuente). Se admite ENTERO o no se admite: si no cabe en el
    presupuesto de fragmentos, se omite completo (y se cuenta en `documentos_omitidos`).
    Si `documentos/` no existe, solo hay fichas.

Método (determinista, sin red, sin LLM):
  1. Texto -> tokens (mismo normalizador/stemmer/sinónimos de rag.py) -> TF-IDF sublineal disperso.
  2. LSA real: SVD truncada ALEATORIA (Halko) de la matriz dispersa documentos x términos, con
     proyección gaussiana de semilla fija, 1 iteración de potencia y valores singulares obtenidos de
     una matriz de Gram pequeña (l x l, l = dimensiones + 16): nunca se arma una SVD densa grande.
     Dimensiones: hasta 64. Memoria típica < 40 MB (tope de diseño 180 MB, ver MAX_*).
  3. Ranking híbrido: 0,6 * coseno LSA + 0,4 * coseno TF-IDF léxico (+ bono por código exacto).
     `codigo` (parámetro, o un código de licitación escrito en la consulta y existente en el índice)
     filtra duro.
  4. `indice.bin` (generado por exportar_indice.py con numpy): proyección LSA precalculada en formato
     binario propio (cabecera JSON + float32 little-endian + SHA-256; sin pickle ni código). Si es
     compatible con las fuentes (hash de catalogo.json, cau.csv, documentos/*.jsonl, parámetros y
     vocabulario) se lee con `array` de la stdlib y la consulta se proyecta y puntúa en Python puro,
     SIN numpy. Si falta o es incompatible: con numpy se recalcula; sin numpy, ranking solo léxico
     (dimensiones = 0), mismo contrato.
"""
import os

# BLAS a 1 hilo: debe fijarse antes de importar numpy.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")

import csv
import hashlib
import json
import math
import re
import struct
import sys
from array import array
from operator import mul
from collections import Counter, defaultdict
from pathlib import Path

try:
    import numpy as _np
except Exception:  # sin numpy: fallback léxico
    _np = None

import rag  # normalizador y stemmer compartidos (llano, toks, STOP, URL_MP, RE_CODIGO)

# --- límites explícitos ---------------------------------------------------------------------
DIMENSIONES = 64          # dimensiones latentes máximas
SOBREMUESTREO = 16        # columnas extra de la proyección aleatoria
SEMILLA = 20261220
PESO_LSA, PESO_LEX = 0.6, 0.4
UMBRAL_LSA = 0.35         # sin coincidencia léxica, el coseno LSA debe superar esto
MAX_VOCAB_LSA = 20000     # términos en la matriz LSA (los más frecuentes en documentos)
MAX_Q = 500               # caracteres de consulta
MAX_LIMITE = 20
MAX_POR_DOCUMENTO = 2     # hits por (codigo, fuente) en un resultado
MAX_ARCHIVOS = 200
MAX_BYTES_ARCHIVO = 16 * 1024 * 1024
MAX_BYTES_TOTAL = 64 * 1024 * 1024
MAX_FRAGMENTOS = 4000     # medido: 6000 frag. = 188 MB pico, 1157 fichas = 78 MB => 4000 ~ 150 MB
MAX_PALABRAS_FRAGMENTO = 120
SOLAPE_PALABRAS = 20
MAX_TEXTO_HIT = 700       # caracteres del texto devuelto
MIN_TOKS_CONTENIDO = 8    # un documento con menos términos útiles (contraportada, pie) se atenúa en proporción
BONO_DIMENSION = 0.45     # suma a los textos que dan una medida con palabra de dimensión (longitud, largo, ancho...)
FACTOR_FICHA_DIM = 0.6    # atenúa fichas sin cifras cuando la consulta pide dimensiones
BONO_TOTAL = 0.15         # extra si la medida es total ("longitud total", "largo total"): responde "cuánto mide"
BONO_MEDIDA_SOLA = 0.05   # suma a un texto con una cifra en metros pero sin palabra de dimensión
BONO_DIM_TERMINO = 0.1    # suma extra por cada término de la consulta (p. ej. contrapeso) presente junto a la medida
RE_INTENCION_DIM = re.compile(r"\b(cu[aá]nto\s+(mide|miden|largo|ancho|alto|pesa)|longitud|largo|ancho|altura|dimension\w*|medidas?|metros|mide|miden)\b", re.I)
RE_PALABRA_DIM = re.compile(r"\b(longitud|largo|ancho|altura|luz|vano|mide[n]?|total)\b", re.I)
RE_TOTAL = re.compile(r"\b(longitud|largo|ancho|altura)\s+total\b", re.I)
RE_MEDIDA = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:m|mts?|metros?|km)\b(?!\w)", re.I)

METODO_LSA = "LSA (TF-IDF + SVD truncada aleatoria, 1 iteración de potencia) + coseno léxico, ranking híbrido; sin LLM"
METODO_BIN = "LSA precalculado (indice.bin, lectura stdlib sin numpy) + coseno léxico, ranking híbrido; sin LLM"
ARCHIVO_INDICE = "indice.bin"
MAGIA = b"BNKLSA01"
VERSION_INDICE = 1
MAX_BYTES_INDICE = 64 * 1024 * 1024
METODO_LEX = "TF-IDF léxico con coseno (fallback sin numpy); sin LLM"


_GENERICOS_DIM = {"mide", "miden", "cuanto", "largo", "ancho", "longitud", "metro", "metros", "medida", "medidas"}


def _clp(n):
    return "$" + f"{int(round(n)):,}".replace(",", ".")


def _recorta(t, n=MAX_TEXTO_HIT):
    t = " ".join(str(t).split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


# --- lectura -------------------------------------------------------------------------------
def _fichas(base):
    """Fichas del catálogo y, aparte, la del caso Cau Cau (fuente propia)."""
    out = []
    with open(base / "catalogo.json", encoding="utf-8") as fh:
        for codigo, titulo, mandante, region, monto, fecha, plazo, empresa in json.load(fh)["obras"]:
            texto = (f"{titulo}. Mandante: {mandante}. Región: {region}. Monto adjudicado: {_clp(monto)}. "
                     f"Fecha: {fecha}. Plazo: {plazo or 'no informado'}. Empresa: {empresa}.")
            out.append({"codigo": codigo, "titulo": titulo, "fuente": rag.URL_MP + codigo, "pagina": None,
                        "texto": texto, "tipo": "ficha", "_busca": f"{titulo} {titulo} {mandante} {empresa} {region} {codigo}"})
    p = base / "cau.csv"
    if p.exists():
        with open(p, encoding="utf-8", newline="") as fh:
            for f in csv.DictReader(fh, delimiter=";"):
                texto = (f"{f['obra']} (contrato original, caso histórico). Comuna: {f['comuna']}. Mandante: {f['mandante']}. "
                         f"Contratista: {f['contratista']}. Monto original: {_clp(int(f['monto_contrato_original_clp_iva_incluido']))}. "
                         f"Inicio: {f['fecha_inicio']}. Plazo: {f['plazo_dias_corridos']} días.")
                out.append({"codigo": f["id_licitacion"], "titulo": f["obra"], "fuente": f["fuente"], "pagina": None,
                            "texto": texto, "tipo": "ficha",
                            "_busca": f"{f['obra']} {f['obra']} {f['comuna']} {f['mandante']} {f['contratista']} {f['id_licitacion']} puente cau cau"})
                break
    return out


def _trozos(texto):
    """Parte un texto en trozos de <= MAX_PALABRAS_FRAGMENTO palabras con solape; uno si cabe."""
    pal = texto.split()
    if len(pal) <= MAX_PALABRAS_FRAGMENTO:
        return [" ".join(pal)] if pal else []
    paso = MAX_PALABRAS_FRAGMENTO - SOLAPE_PALABRAS
    return [" ".join(pal[i:i + MAX_PALABRAS_FRAGMENTO]) for i in range(0, len(pal), paso)
            if i == 0 or len(pal) - i > SOLAPE_PALABRAS]


def _documentos(base):
    """Fragmentos de documentos/*.jsonl. Devuelve (fragmentos, n_documentos, omitidos, avisos)."""
    d = base / "documentos"
    avisos = []
    if not d.is_dir():
        return [], 0, 0, avisos
    archivos = sorted(d.glob("*.jsonl"))
    if len(archivos) > MAX_ARCHIVOS:
        avisos.append(f"{len(archivos) - MAX_ARCHIVOS} archivos ignorados por el límite de {MAX_ARCHIVOS}")
        archivos = archivos[:MAX_ARCHIVOS]
    docs = {}  # (codigo, fuente) -> [(pagina, titulo, texto)] en orden de aparición
    total = 0
    for a in archivos:
        try:
            if a.stat().st_size > MAX_BYTES_ARCHIVO or total + a.stat().st_size > MAX_BYTES_TOTAL:
                avisos.append(f"{a.name} omitido por tamaño")
                continue
            total += a.stat().st_size
            with open(a, encoding="utf-8") as fh:
                for linea in fh:
                    try:
                        r = json.loads(linea)
                        codigo, texto = r["codigo"], r["texto"]
                    except Exception:
                        continue
                    if not isinstance(codigo, str) or not isinstance(texto, str) or not texto.strip():
                        continue
                    try:
                        pagina = int(r.get("pagina") or 0)
                    except (TypeError, ValueError):
                        pagina = 0
                    fuente = r.get("fuente") if isinstance(r.get("fuente"), str) else ""
                    titulo = r.get("titulo") if isinstance(r.get("titulo"), str) else codigo
                    docs.setdefault((codigo, fuente), []).append((pagina, titulo, texto))
        except OSError:
            avisos.append(f"{a.name} ilegible")
    frags, admitidos, omitidos = [], 0, 0
    for (codigo, fuente), paginas in docs.items():
        mios = []
        for pagina, titulo, texto in paginas:
            for t in _trozos(texto):
                mios.append({"codigo": codigo, "titulo": titulo, "fuente": fuente, "pagina": pagina, "texto": t,
                             "tipo": "documento", "_busca": f"{titulo} {t}"})
        if len(frags) + len(mios) > MAX_FRAGMENTOS:  # documento entero o nada
            omitidos += 1
            continue
        frags.extend(mios)
        admitidos += 1
    if omitidos:
        avisos.append(f"{omitidos} documentos omitidos completos por el límite de {MAX_FRAGMENTOS} fragmentos")
    return frags, admitidos, omitidos, avisos


# --- matrices dispersas mínimas -------------------------------------------------------------
def _mul_csr(indptr, indices, data, M, bloque=40000):
    """(CSR n x V) @ M (V x l) -> (n x l). Por bloques de filas para acotar la memoria."""
    np = _np
    n = len(indptr) - 1
    out = np.zeros((n, M.shape[1]), dtype=np.float64)
    r0 = 0
    while r0 < n:
        r1 = r0 + 1
        while r1 < n and indptr[r1 + 1] - indptr[r0] <= bloque:
            r1 += 1
        a, b = indptr[r0], indptr[r1]
        if b > a:
            seg = M[indices[a:b]] * data[a:b, None]
            cuentas = np.diff(indptr[r0:r1 + 1])
            no_vacias = np.nonzero(cuentas)[0]
            out[r0 + no_vacias] = np.add.reduceat(seg, indptr[r0:r1][no_vacias] - a, axis=0)
        r0 = r1
    return out


def _transpuesta(indptr, indices, data, ncols):
    np = _np
    n = len(indptr) - 1
    filas = np.repeat(np.arange(n), np.diff(indptr))
    orden = np.argsort(indices, kind="stable")
    cols = indices[orden]
    cnt = np.bincount(cols, minlength=ncols)
    tptr = np.concatenate(([0], np.cumsum(cnt))).astype(np.int64)
    return tptr, filas[orden].astype(np.int64), data[orden]


class Indice:
    def __init__(self, base, usar_bin=True):
        base = Path(base)
        fichas = _fichas(base)
        frags, self.n_documentos, self.omitidos, self.avisos = _documentos(base)
        self.unidades = fichas + frags
        self.n_fichas = len(fichas)
        self.n_frags = len(frags)
        self.por_codigo = defaultdict(list)
        for i, u in enumerate(self.unidades):
            self.por_codigo[u["codigo"].lower()].append(i)
        # TF-IDF léxico
        cuentas = [Counter(rag.toks(u["_busca"])) for u in self.unidades]
        for u, c in zip(self.unidades, cuentas):
            del u["_busca"]
            u["_ntok"] = len([t for t in rag.toks(u["texto"]) if t not in rag.STOP])  # sin el título, que se antepone a lo indexado
        df = Counter(t for c in cuentas for t in c)
        n = len(cuentas)
        self.idf = {t: math.log((n + 1) / (v + 1)) + 1 for t, v in df.items()}
        self.vec = []
        self.post = defaultdict(list)
        for i, c in enumerate(cuentas):
            v = {t: (1 + math.log(k)) * self.idf[t] for t, k in c.items()}
            nrm = math.sqrt(sum(x * x for x in v.values())) or 1.0
            v = {t: x / nrm for t, x in v.items()}
            self.vec.append(v)
            for t, x in v.items():
                self.post[t].append((i, x))
        self.dim = 0
        self.metodo = METODO_LEX
        self.X = self.Vk = self.col = None
        self.bin = False
        self._base = base
        if usar_bin:
            try:
                self._cargar_bin(base, df)
            except Exception as e:  # incompatible o corrupto: se ignora (nunca rompe)
                self.dim = 0
                self.bin = False
                self.X = self.Vk = self.col = None
                self.avisos.append(f"indice.bin ignorado: {e}")
        if not self.dim and _np is not None and n >= 3:
            try:
                self._lsa(df)
            except Exception as e:  # nunca rompe la búsqueda: queda léxico
                self.dim = 0
                self.avisos.append(f"LSA desactivado: {type(e).__name__}")

    def _lsa(self, df):
        np = _np
        n = len(self.vec)
        terminos = self._terminos(df)
        col = {t: j for j, t in enumerate(terminos)}
        V = len(col)
        indptr = np.zeros(n + 1, dtype=np.int64)
        idx, val = [], []
        for i, v in enumerate(self.vec):
            fila = sorted((col[t], x) for t, x in v.items() if t in col)
            idx.extend(j for j, _ in fila)
            val.extend(x for _, x in fila)
            indptr[i + 1] = len(idx)
        indices = np.array(idx, dtype=np.int64)
        data = np.array(val, dtype=np.float64)
        k = max(2, min(DIMENSIONES, n - 1, V - 1))
        l = min(k + SOBREMUESTREO, V, n)
        rng = np.random.default_rng(SEMILLA)
        omega = rng.standard_normal((V, l))
        tptr, tind, tdat = _transpuesta(indptr, indices, data, V)
        Y = _mul_csr(indptr, indices, data, omega)
        Z = _mul_csr(tptr, tind, tdat, Y)          # Aᵀ Y  (1 iteración de potencia)
        Y = _mul_csr(indptr, indices, data, Z)
        Q, _ = np.linalg.qr(Y)                      # n x l
        Bt = _mul_csr(tptr, tind, tdat, Q)          # V x l  = (QᵀA)ᵀ
        w, U = np.linalg.eigh(Bt.T @ Bt)            # Gram l x l: pequeña
        orden = np.argsort(w)[::-1][:k]
        w, U = w[orden], U[:, orden]
        ok = w > (w[0] * 1e-12 if w[0] > 0 else 0)
        w, U = w[ok], U[:, ok]
        if len(w) < 1:
            raise ValueError("matriz vacía")
        s = np.sqrt(w)
        Vk = Bt @ U / s                              # V x k: vectores singulares derechos
        for j in range(Vk.shape[1]):                 # signo determinista
            if Vk[np.argmax(np.abs(Vk[:, j])), j] < 0:
                Vk[:, j] = -Vk[:, j]
        X = _mul_csr(indptr, indices, data, Vk)      # n x k
        nr = np.linalg.norm(X, axis=1, keepdims=True)
        nr[nr == 0] = 1.0
        self.X = (X / nr).astype(np.float32)
        self.Vk = Vk.astype(np.float32)
        self.col = col
        self.dim = int(Vk.shape[1])
        self.bin = False
        self.metodo = METODO_LSA

    def _terminos(self, df):
        return sorted(df, key=lambda t: (-df[t], t))[:MAX_VOCAB_LSA]

    def _cargar_bin(self, base, df):
        p = base / ARCHIVO_INDICE
        if not p.is_file():
            return
        if p.stat().st_size > MAX_BYTES_INDICE:
            raise ValueError("demasiado grande")
        datos = p.read_bytes()
        if len(datos) < len(MAGIA) + 4 + 32 or datos[:len(MAGIA)] != MAGIA:
            raise ValueError("formato desconocido")
        cuerpo, pie = datos[:-32], datos[-32:]
        if hashlib.sha256(cuerpo).digest() != pie:
            raise ValueError("suma de verificación inválida")
        (hl,) = struct.unpack_from("<I", cuerpo, len(MAGIA))
        o = len(MAGIA) + 4
        if hl > 64 * 1024 * 1024 or o + hl > len(cuerpo):
            raise ValueError("cabecera inválida")
        h = json.loads(cuerpo[o:o + hl].decode("utf-8"))
        o += hl
        if h.get("version") != VERSION_INDICE or h.get("tipo") != "lsa-f32le":
            raise ValueError("versión incompatible")
        if h.get("fuentes") != _hash_fuentes(base) or h.get("parametros") != _parametros():
            raise ValueError("fuentes o parámetros distintos (regenerar con exportar_indice.py)")
        n, V, k = h["n"], h["V"], h["k"]
        terminos = self._terminos(df)
        if (n != len(self.unidades) or V != len(terminos) or h.get("vocab") != terminos
                or not (1 <= k <= DIMENSIONES) or V > MAX_VOCAB_LSA):
            raise ValueError("vocabulario o unidades distintos")
        if len(cuerpo) - o != 4 * k * (V + n):
            raise ValueError("tamaño de datos inconsistente")
        Vk, X = array("f"), array("f")
        Vk.frombytes(cuerpo[o:o + 4 * V * k])
        X.frombytes(cuerpo[o + 4 * V * k:])
        if sys.byteorder == "big":
            Vk.byteswap()
            X.byteswap()
        if any(x != x or x in (math.inf, -math.inf) for x in Vk[:4096]) or any(x != x for x in X[:4096]):
            raise ValueError("valores no finitos")
        self.Vk, self.X = Vk, X
        self.col = {t: j for j, t in enumerate(terminos)}
        self.dim = k
        self.bin = True
        self.metodo = METODO_BIN

    def _vk_fila(self, j):
        k = self.dim
        return self.Vk[j * k:(j + 1) * k]

    def _embed(self, qv):
        """Proyección de la consulta (dict término->peso) al espacio latente, normalizada. None si es nula."""
        if self.bin:
            k = self.dim
            e = [0.0] * k
            for t, x in qv.items():
                j = self.col.get(t)
                if j is not None:
                    e = [a + x * b for a, b in zip(e, self.Vk[j * k:(j + 1) * k])]
            ne = math.sqrt(sum(a * a for a in e))
            return [a / ne for a in e] if ne > 0 else None
        np = _np
        qm = np.zeros(self.Vk.shape[0], dtype=np.float32)
        for t, x in qv.items():
            j = self.col.get(t)
            if j is not None:
                qm[j] = x
        e = qm @ self.Vk
        ne = float(np.linalg.norm(e))
        return (e / ne) if ne > 0 else None

    def _sims(self, e, ids=None):
        """[(indice, coseno)] para todas las unidades o para `ids`. Solo devuelve el par (i, s)."""
        if self.bin:
            k = self.dim
            X = memoryview(self.X)
            it = range(len(self.unidades)) if ids is None else ids
            return [(i, sum(map(mul, X[i * k:(i + 1) * k], e))) for i in it]
        np = _np
        if ids is None:
            sims = self.X @ e
            return list(enumerate(sims.tolist()))
        ids = list(ids)
        sims = self.X[np.array(ids, dtype=np.int64)] @ e
        return list(zip(ids, sims.tolist()))

    def _toks_texto(self, u):
        return set(rag.toks(u["texto"]))

    # -- consulta --
    def _consulta(self, q):
        toks = [t for t in rag.toks(q) if t not in rag.STOP and t in self.idf]
        c = Counter(toks)
        if not c:
            return {}
        v = {t: (1 + math.log(k)) * self.idf[t] for t, k in c.items()}
        nq = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / nq for t, x in v.items()}

    def puntajes(self, q, candidatas):
        """{indice: (puntaje, lexico, lsa)} para las unidades candidatas (None = todas)."""
        qv = self._consulta(q)
        if not qv:
            return {}
        lex = defaultdict(float)
        for t, x in qv.items():
            for i, y in self.post.get(t, ()):
                if candidatas is None or i in candidatas:
                    lex[i] += x * y
        lsa = {}
        if self.dim:
            e = self._embed(qv)
            if e is not None:
                if candidatas is None:
                    sims = dict(self._sims(e))
                    for i, sv in sims.items():
                        if sv > UMBRAL_LSA:
                            lsa[i] = float(sv)
                    for i in lex:
                        lsa.setdefault(i, float(sims[i]))
                else:
                    for i, sv in self._sims(e, sorted(candidatas)):
                        lsa[i] = float(sv)
        out = {}
        dim = bool(RE_INTENCION_DIM.search(q))
        extra = set(candidatas) if (dim and candidatas is not None) else set()  # con código dado, toda medida del código compite
        for i in set(lex) | {i for i, s in lsa.items() if s >= UMBRAL_LSA} | extra:
            l = lex.get(i, 0.0)
            s = max(lsa.get(i, 0.0), 0.0)
            p = (PESO_LSA * s + PESO_LEX * l) if self.dim else l
            u = self.unidades[i]
            if u["tipo"] == "documento" and u["_ntok"] < MIN_TOKS_CONTENIDO:
                p *= u["_ntok"] / MIN_TOKS_CONTENIDO  # contraportada sin contenido: no gana
            if dim and u["tipo"] == "ficha" and not RE_MEDIDA.search(u["texto"]):
                p *= FACTOR_FICHA_DIM  # una ficha sin medidas no responde "cuánto mide"
            if dim and RE_MEDIDA.search(u["texto"]):
                p += (BONO_DIMENSION if RE_PALABRA_DIM.search(u["texto"]) else BONO_MEDIDA_SOLA) + (BONO_TOTAL if RE_TOTAL.search(u["texto"]) else 0.0) + BONO_DIM_TERMINO * sum(1 for t in qv if t in self._toks_texto(u) and t not in _GENERICOS_DIM)
            if p > 0:
                out[i] = (p, l, s)
        return out


# --- compatibilidad de indice.bin ----------------------------------------------------------------
def _parametros():
    return {"dimensiones": DIMENSIONES, "sobremuestreo": SOBREMUESTREO, "semilla": SEMILLA, "max_vocab": MAX_VOCAB_LSA,
            "max_fragmentos": MAX_FRAGMENTOS, "palabras_fragmento": MAX_PALABRAS_FRAGMENTO, "solape": SOLAPE_PALABRAS}


def _hash_fuentes(base):
    """SHA-256 del contenido de catalogo.json, cau.csv y documentos/*.jsonl (con sus nombres)."""
    h = hashlib.sha256()
    archivos = [base / "catalogo.json", base / "cau.csv"]
    if (base / "documentos").is_dir():
        archivos += sorted((base / "documentos").glob("*.jsonl"))
    for p in archivos:
        h.update(p.name.encode("utf-8") + b"\0")
        try:
            h.update(p.read_bytes())
        except OSError:
            h.update(b"<ausente>")
        h.update(b"\1")
    return h.hexdigest()


# --- caché ----------------------------------------------------------------------------------
_CACHE = {}


def _firma(base):
    partes = []
    archivos = [base / "catalogo.json", base / "cau.csv", base / ARCHIVO_INDICE]
    if (base / "documentos").is_dir():
        archivos += sorted((base / "documentos").glob("*.jsonl"))
    for p in archivos:
        try:
            st = p.stat()
            partes.append((p.name, st.st_size, st.st_mtime_ns))
        except OSError:
            partes.append((p.name, None, None))
    return (tuple(partes), _np is not None)


def _indice(base):
    base = Path(base).resolve()
    k = str(base)
    f = _firma(base)
    if k not in _CACHE or _CACHE[k][0] != f:
        _CACHE[k] = (f, Indice(base))
    return _CACHE[k][1]


# --- API ------------------------------------------------------------------------------------
def buscar(q, base, limite=6, codigo=None):
    if not isinstance(q, str):
        return []
    q = q[:MAX_Q]
    try:
        limite = max(1, min(int(limite), MAX_LIMITE))
    except (TypeError, ValueError):
        limite = 6
    ix = _indice(base)
    if codigo is None:
        m = re.search(r"\d{1,8}-\d{1,4}-[A-Za-z]{1,4}\d{2,3}", q)
        if m and m.group(0).lower() in ix.por_codigo:
            codigo = m.group(0)
    cand = None
    if codigo is not None:
        cand = set(ix.por_codigo.get(str(codigo).strip().lower(), ()))
        if not cand:
            return []
    pun = ix.puntajes(q, cand)
    if cand is not None and not pun:  # filtro por código sin términos útiles: fichas y fragmentos del código
        pun = {i: (0.0, 0.0, 0.0) for i in cand}
    orden = sorted(pun, key=lambda i: (-pun[i][0], ix.unidades[i]["tipo"] != "ficha", i))
    hits, por_doc = [], Counter()
    for i in orden:
        u = ix.unidades[i]
        clave = (u["codigo"], u["fuente"])
        if por_doc[clave] >= MAX_POR_DOCUMENTO:
            continue
        por_doc[clave] += 1
        bono = 0.1 if codigo is not None and cand is not None else 0.0
        hits.append({"codigo": u["codigo"], "titulo": u["titulo"], "fuente": u["fuente"], "pagina": u["pagina"],
                     "texto": _recorta(u["texto"]), "puntaje": round(min(pun[i][0] + bono, 1.0), 4), "tipo": u["tipo"]})
        if len(hits) >= limite:
            break
    return hits


def estado(base):
    ix = _indice(base)
    r = {"metodo": ix.metodo, "dimensiones": ix.dim, "indice_bin": ix.bin, "fichas": ix.n_fichas, "fragmentos": ix.n_frags,
         "documentos": ix.n_documentos}
    if ix.omitidos:
        r["documentos_omitidos"] = ix.omitidos
    if ix.avisos:
        r["avisos"] = list(ix.avisos)
    return r
