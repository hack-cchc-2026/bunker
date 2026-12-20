"""Torre CChC (Apoquindo 6750): medidas y respuestas deterministas desde documentos/cchc.jsonl.

Sin red, sin otras obras. Las cifras salen de los fragmentos JSONL (Novum y tesis UTFSM).
"""
import json
import re
from pathlib import Path

CODIGO = "CCHC-6750"
VISOR = "/Torre.html"
RE_COD_Q = re.compile(r"\b\d{1,8}-\d{1,4}-[A-Za-z]{1,4}\d{2,3}\b")
# sobre texto «llano» (minúsculas, sin tildes ni signos)
RE_TORRE = re.compile(r"\bcchc\b|camara chilena de la construccion|apoquindo 6750|\bcchc 6750\b")
AVISO = ("Las figuras de la tesis son referencias indexadas, no planos; no hay planos completos de la torre "
         "y el PDF de la UTFSM puede requerir login.")
_NUM = r"(\d+(?:[.,]\d+)?)"
# (dato, regex, formato); el dato se llama igual en /planos y en la consulta
MEDIDAS = [
    ("Altura sobre la calle", r"mide " + _NUM + r" m sobre el nivel de la calle", "{} m"),
    ("Pisos", r"Tiene (\d+) pisos", "{}"),
    ("Subterráneos", r"(\d+) subterr[áa]neos", "{}"),
    ("Superficie total de losa", r"([\d.]+) m² totales de losa", "{} m²"),
    ("Superficie útil", r"([\d.]+) m² útiles", "{} m²"),
    ("Masa del amortiguador (AMS)", r"p[ée]ndulo de acero rojo pesa (\d+) toneladas", "{} toneladas"),
]
_RX = [(d, re.compile(r), f) for d, r, f in MEDIDAS]
RE_FIG = re.compile(r"figura (\d+\.\d+)", re.I)

# intención -> patrón sobre el texto llano de la pregunta
INTENCIONES = [
    ("altura", r"altur|\balto\b|\balta\b|mide|miden|metros|cuanto mide|\bm\b|82"),
    ("pisos", r"piso|subterran|niveles|plantas"),
    ("superficie", r"superficie|m2|cuadrad|losa|util|area|construid"),
    ("diseno", r"dise|arquitect|espiral|huidobro|\ba4\b|auditorio|oficina|novum"),
    ("ams", r"amortiguador|\bams\b|pendulo|masa sintonizada|toneladas"),
    ("figuras", r"figura|tesis|utfsm|\busm\b|acelerometro|elementos finitos|repositorio"),
    ("planos", r"plano|interior|reconstruir|as built"),
]
_INT = [(k, re.compile(p)) for k, p in INTENCIONES]
RE_ADJ = re.compile(r"monto|adjudic|licitaci|contrato|precio|costo|cuesta|valor|presupuesto|inversion")


_NOVUM = "https://novum.cl/portfolio-item/cchc/"
_UTFSM = "https://repositorio.usm.cl/bitstreams/bc4c2153-92c5-40de-9c7f-80a164c95c88/download"
# Dos fuentes de referencia (copia de las filas originales de documentos/cchc.jsonl). Otro agente regenera ese archivo
# (armar_torre.py) con otro esquema; estas filas garantizan las medidas exactas y se deduplican por texto.
REFERENCIA = [
    {"codigo": CODIGO, "titulo": "Torre CChC · ficha de Novum", "fuente": _NOVUM, "pagina": None,
     "texto": "La torre CChC mide 82,5 m sobre el nivel de la calle. Tiene 23 pisos y 9 subterráneos. "
              "Novum distingue 55.800 m² totales de losa y 24.300 m² útiles."},
    {"codigo": CODIGO, "titulo": "Torre CChC · ficha de Novum", "fuente": _NOVUM, "pagina": None,
     "texto": "Borja Huidobro y A4 diseñaron la torre CChC inspirándose en una espiral elíptica. Novum menciona "
              "oficinas de planta libre y un auditorio para más de 400 personas."},
    {"codigo": CODIGO, "titulo": "Torre CChC · ficha de Novum", "fuente": _NOVUM, "pagina": None,
     "texto": "En el último piso de la CChC hay un amortiguador de masa sintonizada (AMS). Su péndulo de acero rojo "
              "pesa 150 toneladas. La animación de la maqueta es ilustrativa."},
    {"codigo": CODIGO, "titulo": "Torre CChC · tesis UTFSM, capítulo 6", "fuente": _UTFSM, "pagina": 133,
     "texto": "La figura 6.4 de la tesis UTFSM compara dos modelos de elementos finitos del edificio de la CChC, "
              "uno con subterráneos y otro sin ellos."},
    {"codigo": CODIGO, "titulo": "Torre CChC · tesis UTFSM, capítulo 6", "fuente": _UTFSM, "pagina": 148,
     "texto": "La figura 6.12 de la tesis UTFSM ubica los acelerómetros en una vista en planta de la torre CChC. "
              "No permite reconstruir los interiores de cada nivel."},
]


def _registros(base):
    out = []
    try:
        with open(Path(base) / "documentos" / "cchc.jsonl", encoding="utf-8") as fh:
            for linea in fh:
                try:
                    r = json.loads(linea)
                except ValueError:
                    continue
                if isinstance(r, dict) and str(r.get("codigo", "")).upper() in (CODIGO, "CCHC") \
                        and isinstance(r.get("texto"), str):
                    out.append(r)
    except OSError:
        pass
    vistos = {r["texto"] for r in out}
    return out + [r for r in REFERENCIA if r["texto"] not in vistos]


def _pag(r):
    try:
        return int(r["pagina"]) if r.get("pagina") not in (None, "") else None
    except (TypeError, ValueError):
        return None


def medidas(base):
    """Lista de medidas exactas extraídas de los fragmentos; cada una con su fuente y página."""
    out, vistos = [], set()
    for r in _registros(base):
        for dato, rx, fmt in _RX:
            m = rx.search(r["texto"])
            if m and dato not in vistos:
                vistos.add(dato)
                out.append({"dato": dato, "valor": fmt.format(*m.groups()), "fuente": r.get("fuente", ""),
                            "pagina": _pag(r)})
    return out


def planos(base):
    """Mismo formato que servidor.planos(); None si no hay datos."""
    regs = _registros(base)
    if not regs:
        return None
    docs, v = [], set()
    for r in regs:
        k = (r.get("titulo", ""), r.get("fuente", ""))
        if k not in v:
            v.add(k)
            docs.append({"titulo": k[0], "fuente": k[1]})
    return {"codigo": CODIGO, "planos": [], "medidas": medidas(base), "documentos": docs,
            "aviso": "Torre CChC (Apoquindo 6750). " + AVISO + " La superficie de 55.800 m² es losa total.",
            "visor": VISOR}


def menciona(ql):
    return bool(RE_TORRE.search(ql))


def _fuente_txt(f):
    p = f"p. {f['pagina']}" if f["pagina"] else "ficha web"
    return f"[{f['n']}] {f['titulo']}, {p}: {f['url']}"


def consulta(q, codigo, llano, base):
    """Respuesta de la Torre CChC o None si la pregunta no es de esa obra.

    `llano` es la pregunta normalizada (sin tildes ni signos). Nunca mezcla otras obras.
    """
    ql = llano
    par = codigo.strip().upper() if isinstance(codigo, str) and codigo.strip() else None
    en_q = {c.upper() for c in RE_COD_Q.findall(q)}
    es_torre = menciona(ql) or par == CODIGO or CODIGO in {c.upper() for c in RE_COD_Q.findall(q)} or "cchc 6750" in ql
    if not es_torre:
        return None
    otros = {c for c in en_q if c != CODIGO}
    if par and par != CODIGO:
        otros.add(par)
    if otros:
        return {"respuesta": f"La consulta mezcla la Torre CChC ({CODIGO}) con otra obra ({', '.join(sorted(otros))}). "
                             "Haz una obra por consulta para no mezclar datos.",
                "fuentes": [], "metodo": "Torre CChC: extracción determinista de JSONL", "agentes": ["torreapi"],
                "alertas": ["consulta con más de una obra: no se respondió"]}
    regs = _registros(base)
    if not regs:
        return None
    # intenciones pedidas
    ints = [k for k, rx in _INT if rx.search(ql)]
    adj = bool(RE_ADJ.search(ql))
    if "altura" in ints and not re.search(r"altur|\balto\b|\balta\b|mide|miden|metros|\bm\b|82", ql):
        ints.remove("altura")
    if adj and not ints:
        return {"respuesta": f"La Torre CChC ({CODIGO}, Apoquindo 6750) no es una obra pública licitada en Mercado Público: "
                             "no hay monto ni adjudicación en los documentos cargados, y no se usan datos de otras obras. "
                             f"Visor de referencia: {VISOR}",
                "fuentes": [], "metodo": "Torre CChC: extracción determinista de JSONL", "agentes": ["torreapi"],
                "alertas": ["sin datos de adjudicación: no es una obra pública"]}
    if not ints:
        ints = ["altura", "pisos", "superficie"]
    med = {m["dato"]: m for m in medidas(base)}
    por_texto = {}
    for r in regs:
        por_texto[(r.get("fuente", ""), _pag(r))] = r
    usados, idx = [], {}

    def cita(fuente, pagina, titulo, texto):
        k = (fuente, pagina)
        if k not in idx:
            idx[k] = len(idx) + 1
            usados.append({"n": idx[k], "codigo": CODIGO, "titulo": titulo, "url": fuente, "pagina": pagina,
                           "texto": texto[:300]})
        return f"[{idx[k]}]"

    def c_med(dato):
        m = med.get(dato)
        if not m:
            return ""
        r = por_texto.get((m["fuente"], m["pagina"]), {})
        return cita(m["fuente"], m["pagina"], r.get("titulo", CODIGO), r.get("texto", ""))

    def v(dato):
        return med[dato]["valor"] if dato in med else None

    lineas = []
    if "altura" in ints and v("Altura sobre la calle"):
        lineas.append(f"- Altura: {v('Altura sobre la calle')} sobre el nivel de la calle {c_med('Altura sobre la calle')}")
    if "pisos" in ints and v("Pisos"):
        lineas.append(f"- {v('Pisos')} pisos y {v('Subterráneos')} subterráneos {c_med('Pisos')}")
    if "superficie" in ints and v("Superficie total de losa"):
        lineas.append(f"- Superficie: {v('Superficie total de losa')} es losa total (no el terreno ni solo lo útil) "
                      f"{c_med('Superficie total de losa')}; útil: {v('Superficie útil')} {c_med('Superficie útil')}")
    if "diseno" in ints:
        for r in regs:
            if "Borja Huidobro" in r["texto"]:
                lineas.append("- Diseño de Borja Huidobro y A4, inspirado en una espiral elíptica; oficinas de planta libre "
                              "y auditorio para más de 400 personas "
                              + cita(r.get("fuente", ""), _pag(r), r.get("titulo", CODIGO), r["texto"]))
    if "ams" in ints and v("Masa del amortiguador (AMS)"):
        lineas.append(f"- Amortiguador de masa sintonizada (AMS) en el último piso: péndulo de acero rojo de "
                      f"{v('Masa del amortiguador (AMS)')} {c_med('Masa del amortiguador (AMS)')} (la animación de la maqueta es ilustrativa)")
    if "figuras" in ints:
        for r in regs:
            m = RE_FIG.search(r["texto"])
            if m and "UTFSM" in r["texto"]:
                desc = r["texto"].split("UTFSM ", 1)[-1].rstrip(".")
                lineas.append(f"- Figura {m.group(1)} de la tesis UTFSM (p. {_pag(r)}): {desc} "
                              + cita(r.get("fuente", ""), _pag(r), r.get("titulo", CODIGO), r["texto"]))
    if "planos" in ints:
        lineas.append("- No tenemos planos de la torre; no hay planos completos ni se pueden reconstruir los interiores.")
    cab = f"Torre CChC (Cámara Chilena de la Construcción, Apoquindo 6750, {CODIGO}):"
    partes = [cab] + lineas
    partes.append(AVISO)
    partes.append(f"Visor: {VISOR}")
    partes.append("Fuentes:")
    partes += [_fuente_txt(f) for f in usados] or ["(sin citas para esta pregunta)"]
    resp = "\n".join(partes)
    if "planos" in ints:
        resp = "No tenemos planos de la torre. " + resp
    fuentes = [{k: f[k] for k in ("codigo", "titulo", "url", "pagina", "texto")} for f in usados]
    alertas = ["sin planos completos: solo textos publicados", "figuras de la tesis: referencias indexadas"]
    if adj:
        alertas.append("sin datos de adjudicación: no es una obra pública")
    return {"respuesta": resp, "fuentes": fuentes, "metodo": "Torre CChC: extracción determinista de JSONL",
            "agentes": ["torreapi"], "alertas": alertas}
