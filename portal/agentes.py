"""Equipo de agentes deterministas (sin LLM, sin red) sobre rag.py y semantica.py.

API:  consultar(q: str, base: Path, codigo=None) -> {respuesta, fuentes, metodo, agentes, alertas}
  fuentes: [{codigo, titulo, url, pagina, texto}]  (pagina = None en fichas; texto acotado a UNA página)

Pensado para que Claude (u otro agente generativo externo) lo use como herramienta: devuelve
evidencia citada [n] -> fuentes[n-1] y alertas explícitas; nunca afirma lo que no esté en las fuentes.

Agentes (orden de ejecución):
  recuperador            semantica.buscar por obra (nunca mezcla códigos: una búsqueda por obra).
  analista-adjudicaciones rag.consultar para montos, rankings, totales y comparaciones.
  revisor-documental     pasajes de documentos (tipo 'documento') con su página.
  verificador-evidencia  exige coincidencia con la pregunta, recorta por página, oculta datos
                         privados, rechaza inferencias (avance, sobrecosto, causas) sin prueba.
Decisiones reversibles: el alcance con `codigo` fija una obra y cualquier otro código en la pregunta
se trata como comparación; sin documentos ingeridos solo hay fichas y se avisa; máx. 8 fuentes.
"""
import json
import re
from pathlib import Path

import rag
import semantica

MAX_FUENTES = 8
MAX_DOCS_POR_OBRA = 2
MAX_Q = 500
VENTANA = 220  # caracteres a cada lado de la coincidencia
METODO = ("Orquestador determinista: recuperador + analista de adjudicaciones (rag) + revisor documental "
          "+ verificador de evidencia (semantica); sin LLM")

DOC_W = {"documento", "documentos", "bases", "base", "pagina", "paginas", "informe", "anexo", "anexos", "auditoria",
         "clausula", "clausulas", "garantia", "garantias", "especificaciones", "dice", "indica", "establece", "segun", "pdf",
         "contraloria", "dicen", "indican", "informes"}
# Intenciones específicas: la respuesta SOLO vale si el pasaje las contiene (no basta nombrar la obra).
DIM_W = {"mide", "miden", "medir", "medida", "medidas", "longitud", "ancho", "altura", "metros", "dimension", "dimensiones",
         "tamano", "envergadura"}
OBS_W = {"observo", "observaron", "observa", "observan", "observacion", "observaciones", "observado", "observados",
         "hallazgo", "hallazgos", "reparo", "reparos", "cuestiono", "concluyo", "conclusion", "conclusiones", "detecto", "constato"}
RE_DIM = re.compile(r"\b(longitud|ancho|altura|metros?|m|mide|miden|dimension(?:es)?|largo)\b")
RE_OBS = re.compile(r"observ|hallazgo|reparo|concluy|conclus|detect|constat|objec|cuestion|incumpl|deficien|irregular")
MAX_EXP_BYTES = 40 * 1024 * 1024
_EXP = {}
DINERO_W = {"monto", "montos", "cuesta", "caro", "cara", "barato", "barata", "total", "suman", "promedio", "cuantas",
            "cuantos", "mayor", "menor", "ranking", "empresa", "empresas", "gano", "adjudicada", "adjudicado"}
COMP_W = {"compara", "comparar", "comparacion", "versus", "vs", "diferencia", "diferencias", "comparame"}
# Afirmaciones que NO se pueden hacer sin prueba documental: concepto -> raíces buscadas en los pasajes.
INFERENCIAS = {
    "avance": ("avance", "avanz", "ejecutado", "ejecutada"),
    "atraso": ("atraso", "retraso", "demora", "retras", "atras"),
    "sobrecosto": ("sobrecosto", "sobreprecio", "aumento de obra", "modificacion", "mayor costo"),
    "multa": ("multa", "sancion"),
    "causa": ("causa", "motivo", "debido a", "porque", "responsab"),
    "irregularidad": ("irregular", "fraude", "corrupcion", "colusion", "sumario"),
    "termino": ("recepcion", "terminad", "finalizad", "recibida"),
}
INF_PREG = {
    "avance": {"avance", "avances", "avanzando", "avanzada"},
    "atraso": {"atraso", "atrasada", "atrasado", "atrasos", "retraso", "retrasada", "retrasado", "retrasos", "demora", "demorada"},
    "sobrecosto": {"sobrecosto", "sobrecostos", "sobreprecio", "sobrepasado"},
    "multa": {"multa", "multas", "sancion", "sanciones"},
    "causa": {"culpa", "culpable", "responsable", "responsables", "causa", "causas", "motivo", "motivos"},
    "irregularidad": {"irregular", "irregularidad", "irregularidades", "fraude", "corrupcion", "colusion"},
    "termino": {"terminada", "terminado", "termino", "finalizada", "recibida", "recepcionada"},
}
RE_COD = re.compile(r"\b\d{1,8}-\d{1,4}-[A-Za-z]{1,4}\d{2,3}\b")
PRIVADOS = [
    (re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b"), "[RUT oculto]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[correo oculto]"),
    (re.compile(r"(?<!\w)(?:\+?56[\s-]?)?9[\s-]?\d{4}[\s-]?\d{4}(?!\d)"), "[teléfono oculto]"),
]


def _oculta(t):
    for rx, rep in PRIVADOS:
        t = rx.sub(rep, t)
    return t


def _cods(q, codigo):
    out = [codigo.strip().lower()] if isinstance(codigo, str) and codigo.strip() else []
    for c in RE_COD.findall(q):
        c = c.lower()
        if c not in out:
            out.append(c)
    return out


def _ventana(texto, claves):
    """Recorte alrededor de la primera clave (sigue dentro de la misma página/fragmento)."""
    bajo = texto.lower()
    pos = [bajo.find(c) for c in claves if c and bajo.find(c) >= 0]
    if not pos or len(texto) <= 2 * VENTANA:
        return texto.strip()[:2 * VENTANA + 200]
    i = min(pos)
    a, b = max(0, i - VENTANA), min(len(texto), i + VENTANA)
    return ("…" if a else "") + texto[a:b].strip() + ("…" if b < len(texto) else "")


def _ficha(f):
    return {"codigo": f["codigo"], "titulo": f["titulo"], "url": f["url"], "pagina": None,
            "texto": f"{f['titulo']}. Mandante: {f['mandante']}. Región: {f['region']}. Monto adjudicado: "
                     f"{rag.clp(f['monto'])}. Fecha: {f['fecha']}. Plazo: {f['plazo'] or 'no informado'}. Empresa: {f['empresa']}."}


def _expedientes(base):
    """Fragmentos de documentos/expedientes/*/fragmentos.jsonl (ingesta.py). semantica solo indexa documentos/*.jsonl,
    así que se leen aquí (solo lectura, con caché por tamaño y fecha)."""
    d = base / "documentos" / "expedientes"
    try:
        archivos = sorted(d.glob("*/fragmentos.jsonl"))
        firma = tuple((str(a), a.stat().st_size, a.stat().st_mtime_ns) for a in archivos)
    except OSError:
        return []
    k = (str(base.resolve()), firma)
    if k in _EXP:
        return _EXP[k]
    out = []
    for a, (_, tam, _) in zip(archivos, firma):
        if tam > MAX_EXP_BYTES:
            continue
        try:
            with open(a, encoding="utf-8") as fh:
                for linea in fh:
                    try:
                        r = json.loads(linea)
                        cod, txt = r["codigo"], r["texto"]
                    except Exception:
                        continue
                    if not isinstance(cod, str) or not isinstance(txt, str) or not txt.strip():
                        continue
                    try:
                        pag = int(r.get("pagina") or 0)
                    except (TypeError, ValueError):
                        pag = 0
                    fu = r.get("fuente") if isinstance(r.get("fuente"), str) else ""
                    ti = r.get("titulo") if isinstance(r.get("titulo"), str) else cod
                    out.append({"codigo": cod, "titulo": ti, "fuente": fu, "pagina": pag, "texto": txt,
                                "puntaje": 0.0, "tipo": "documento"})
        except OSError:
            continue
    _EXP.clear()
    _EXP[k] = out
    return out


def _spec_ok(spec, bajo):
    """¿El texto (ya «llano») contiene la intención específica pedida (medidas u observaciones)?"""
    bajo = re.sub(r"\b(metros?|m) ?(cubicos?|3)\b", " ", bajo)  # volumen no es una medida lineal
    for k in spec:
        if k == "dim" and RE_DIM.search(bajo) and re.search(r"\d", bajo):
            return True
        if k == "obs" and RE_OBS.search(bajo):
            return True
    return False


def _puntua(h, claves_c, spec):
    """Puntaje léxico del pasaje: cobertura de términos de contenido (título + texto) + intención específica."""
    bajo = rag.llano(h["texto"])
    tt = set(rag.toks(f"{h['titulo']} {h['texto']}"))
    cov = sum(1 for c in claves_c if c in tt) / len(claves_c) if claves_c else 0.0
    if not (spec and _spec_ok(spec, bajo)):
        return cov
    # más menciones de la intención => más relevante (acotado para no pisar la cobertura)
    n = len(RE_OBS.findall(bajo)) if "obs" in spec else len(RE_DIM.findall(bajo))
    return cov + 1.0 + min(n, 6) / 12.0


def _claves_pregunta(q, cods):
    q2 = RE_COD.sub(" ", q)
    return [t for t in dict.fromkeys(rag.toks(q2)) if t not in rag.STOP and len(t) > 2]


def _cobertura(claves, texto):
    if not claves:
        return 0.0
    tt = set(rag.toks(texto))
    return sum(1 for c in claves if c in tt) / len(claves)


def _barrido(base, c, inf, ya):
    """Pasajes del documento de la obra `c` que contienen términos de las inferencias preguntadas.
    semantica descarta como «stopwords» palabras como retraso/avance; aquí se buscan directo."""
    if not inf or c is None:
        return []
    ix = semantica._indice(base)
    vistos = {(h["fuente"], h["pagina"], h["texto"]) for h in ya}
    out = []
    for i in ix.por_codigo.get(c, ()):
        u = ix.unidades[i]
        if u["tipo"] != "documento" or (u["fuente"], u["pagina"], u["texto"]) in vistos:
            continue
        bajo = rag.llano(u["texto"])
        if any(rag.llano(sub) in bajo for k in inf for sub in INFERENCIAS[k]):
            out.append({"codigo": u["codigo"], "titulo": u["titulo"], "fuente": u["fuente"], "pagina": u["pagina"],
                        "texto": u["texto"], "puntaje": 0.0, "tipo": "documento"})
    return out


def consultar(q, base, codigo=None):
    try:
        return _consultar(q, Path(base), codigo)
    except Exception:  # la herramienta nunca debe romper al agente que la llama
        return {"respuesta": "No pude procesar esa consulta.", "fuentes": [], "metodo": METODO,
                "agentes": [], "alertas": ["error interno controlado"]}


def _consultar(q, base, codigo):
    q = ("" if q is None else str(q)).replace("\x00", " ")[:MAX_Q]
    agentes, alertas = [], []
    palabras = set(rag.llano(RE_COD.sub(" ", q)).split())
    if not palabras and not (isinstance(codigo, str) and codigo.strip()):
        return {"respuesta": "No recibí una pregunta con texto.", "fuentes": [], "metodo": METODO,
                "agentes": [], "alertas": ["pregunta vacía"]}
    cods = _cods(q, codigo)
    ix = rag._indice(base)
    sx = semantica._indice(base)
    exp = _expedientes(base)
    cau = ix.cau["codigo"].lower() if ix.cau else None
    # códigos con datos: catálogo (rag), caso Cau Cau, o documentos ingeridos (semantica / expedientes)
    en_rag = lambda c: c in ix.por_codigo or c == cau
    en_docs = lambda c: c in sx.por_codigo or any(e["codigo"].lower() == c for e in exp)
    if not cods and cau and ("cau cau" in rag.llano(q) or "caucau" in rag.llano(q)):
        cods = [cau]
        alertas.append(f"se asumió la obra {cau.upper()} por el nombre «Cau Cau» de la pregunta")
    conocidos = [c for c in cods if en_rag(c) or en_docs(c)]
    desconocidos = [c for c in cods if c not in conocidos]
    for c in desconocidos:
        alertas.append(f"código {c.upper()} no está en el catálogo ni en los documentos; no se mezcla con otra obra")
    if isinstance(codigo, str) and codigo.strip() and len(cods) > 1:
        alertas.append("la pregunta menciona otros códigos además del indicado: se trata como comparación, obra por obra")
    es_comp = bool(palabras & COMP_W) or len(cods) > 1
    spec = [k for k, w in (("dim", DIM_W), ("obs", OBS_W)) if palabras & w]
    quiere_doc = bool(palabras & DOC_W) or bool(spec)
    inf = [k for k, v in INF_PREG.items() if palabras & v]
    dinero = palabras & DINERO_W
    if spec:  # «cuántos metros mide» no es una pregunta de montos
        dinero = dinero - {"cuantos", "cuantas"}
    pide_dinero = bool(dinero) or es_comp
    claves = _claves_pregunta(q, cods)
    intencion = {t for w in (DOC_W | DIM_W | OBS_W) for t in rag.toks(w)}
    claves_c = [c for c in claves if c not in intencion] or claves  # términos de contenido

    fuentes, partes = [], []

    def agrega(f):
        if len(fuentes) >= MAX_FUENTES:
            return None
        fuentes.append(f)
        return len(fuentes)

    # --- analista de adjudicaciones (rag) ------------------------------------------------------
    # Solo para montos/rankings/fichas: una pregunta documental (medidas, observaciones, «qué dice…»)
    # no recibe fichas de catálogo irrelevantes; y un código solo documental no es un error de catálogo.
    solo_doc = quiere_doc and not pide_dinero
    doc_sin_catalogo = bool(cods) and not any(en_rag(c) for c in cods) and bool(conocidos)
    if cods and not conocidos and not es_comp:
        agentes.append("analista-adjudicaciones")
        partes.append(f"No encontré en el catálogo ni en los documentos {', '.join(c.upper() for c in desconocidos)}; no puedo responder sobre ella.")
    elif doc_sin_catalogo:
        if pide_dinero:
            partes.append(f"{', '.join(c.upper() for c in conocidos)} solo tiene documentos ingeridos, no ficha de adjudicación: no tengo montos.")
    elif not solo_doc:
        agentes.append("analista-adjudicaciones")
        cod_rag = isinstance(codigo, str) and RE_COD.fullmatch(codigo.strip())
        qr = q if not cod_rag or RE_COD.search(q) else f"{q} {codigo.strip()}"
        r = rag.consultar(qr, base)
        for f in r["fuentes"]:
            agrega(_ficha(f))
        partes.append(r["respuesta"])
        if not r["fuentes"]:
            alertas.append("el catálogo no tiene datos que respondan la pregunta")

    # --- recuperador + revisor documental -----------------------------------------------------
    docs_por_obra = {}
    if quiere_doc or inf or (conocidos and not (pide_dinero and not quiere_doc)):
        agentes.append("recuperador")
        ambitos = conocidos or [None]
        for c in ambitos:
            hits = semantica.buscar(q, base, limite=8, codigo=c) if (c is None or c in sx.por_codigo) else []
            hits = [h for h in hits if h["tipo"] == "documento" and (c is None or h["codigo"].lower() == c)]
            for e in exp:  # expedientes ingeridos (no indexados por semantica)
                if c is not None and e["codigo"].lower() != c:
                    continue
                if any(h["pagina"] == e["pagina"] and h["codigo"] == e["codigo"] and
                       rag.llano(e["texto"])[:60] in rag.llano(h["texto"]) for h in hits):
                    continue
                hits.append(e)
            hits += _barrido(base, c, inf, hits)
            hits.sort(key=lambda h: -_puntua(h, claves_c, spec))
            docs_por_obra[c] = hits
    hay_docs = any(docs_por_obra.values())
    if docs_por_obra and not hay_docs:
        alertas.append("no hay documentos ingeridos con pasajes sobre esto; solo fichas del catálogo")
    if hay_docs:
        agentes.append("revisor-documental")

    # --- verificador de evidencia -------------------------------------------------------------
    agentes.append("verificador-evidencia")
    evidencia = {}  # concepto -> hay pasaje probatorio
    lineas = []
    for c, hits in docs_por_obra.items():
        usados, vistos = 0, set()
        for h in hits:
            if usados >= MAX_DOCS_POR_OBRA:
                break
            bajo = rag.llano(h["texto"])
            clave_h = (h["codigo"], h["fuente"], h["pagina"], bajo[:60])
            if clave_h in vistos:
                continue
            prueba = [k for k in inf if any(rag.llano(sub) in bajo for sub in INFERENCIAS[k])]
            if spec and not prueba and not _spec_ok(spec, bajo):
                continue  # la obra se nombra, pero el pasaje no trata lo preguntado (medidas/observaciones)
            if not prueba and _cobertura(claves_c, f"{h['titulo']} {h['texto']}") < ((0.67 if spec else 0.34) if len(claves_c) > 1 else 1.0):
                continue
            vistos.add(clave_h)
            for k in inf:
                if any(rag.llano(s) in bajo for s in INFERENCIAS[k]):
                    evidencia[k] = True
            pista = [t for t in claves_c] + [s for k in inf for s in INFERENCIAS[k]] + (["longitud", "ancho", "metros", " m "] if "dim" in spec else []) \
                + (["observ", "hallazgo", "reparo", "concluy"] if "obs" in spec else [])
            fr = _ventana(_oculta(h["texto"]), [p for p in pista])
            n = agrega({"codigo": h["codigo"], "titulo": h["titulo"], "url": h["fuente"] or "", "pagina": h["pagina"] or None,
                        "texto": fr})
            if n is None:
                break
            usados += 1
            pag = f", pág. {h['pagina']}" if h["pagina"] else ""
            lineas.append(f"[{n}] {h['codigo'].upper()}{pag}: «{fr}»")
    if lineas:
        partes.append("Evidencia documental: " + " ".join(lineas))
    for k in inf:
        if not evidencia.get(k):
            alertas.append(f"inferencia rechazada ({k}): no hay pasaje de documento que lo pruebe")
    if inf and any(not evidencia.get(k) for k in inf):
        faltan = ", ".join(k for k in inf if not evidencia.get(k))
        partes.append(f"No puedo afirmar nada sobre {faltan}: ninguna fuente disponible lo respalda.")
    if quiere_doc and not lineas and not inf:
        partes.append("No encontré pasajes de documentos que respondan eso; no voy a suponerlo.")
        alertas.append("sin evidencia documental para la pregunta")
    if es_comp and len(conocidos) > 1:
        alertas.append("comparación: cada dato se atribuye a su propia obra; no se promedian ni mezclan documentos")

    # limpieza final: privados fuera, texto acotado, citas válidas
    for f in fuentes:
        f["texto"] = _oculta(f["texto"])[:700]
    resp = _oculta(" ".join(p for p in partes if p).strip())
    resp = re.sub(r"\[(\d+)\]", lambda m: m.group(0) if int(m.group(1)) <= len(fuentes) else "", resp)
    return {"respuesta": resp, "fuentes": fuentes, "metodo": METODO, "agentes": agentes, "alertas": list(dict.fromkeys(alertas))}
