"""Motor de consulta (RAG sin LLM) para la API pública de obras adjudicadas por el Estado.

Interfaz:  consultar(q: str, base: Path) -> {"respuesta": str, "fuentes": [..], "metodo": str}

Cómo funciona (todo determinista, solo biblioteca estándar, sin red ni costo):
  1. Indexa una vez por proceso `catalogo.json` (1156 filas [codigo, titulo, mandante, region,
     monto, fecha, plazo, empresa]) y `cau.csv` (contrato ORIGINAL del Puente Cau Cau, caso histórico
     aparte: nunca se mezcla con el ranking del catálogo 2026).
  2. Normaliza (minúsculas, sin tildes, sin puntuación), aplica sinónimos y un stemmer simple de
     plurales/vocal final, igual en documentos y consultas.
  3. Recuperación: vectores TF-IDF (título pesa x2) y similitud coseno. Antes se aplican filtros
     duros: región (con alias), mes de adjudicación y código de licitación.
  4. Generación: PLANTILLAS fijas que solo insertan datos del catálogo, citados como [1], [2]…
     que remiten a `fuentes` (máx. 5). No se inventa nada: si no hay coincidencia se dice y no se
     devuelven fuentes. Preguntas de avance, atraso o sobrecosto reciben un aviso: el catálogo solo
     registra la adjudicación, así que no se puede afirmar nada de eso.
  Tipos de pregunta: código, región, tema, empresa, mes, superlativos (más cara/barata), totales,
  promedio, conteo, comparación de regiones o de dos códigos, y el caso Cau Cau.
Decisiones reversibles: «grande» se lee como mayor monto; el stemmer es agresivo pero simétrico;
la región del caso Cau Cau (Los Ríos) es la de la comuna de Valdivia; sin filtro ni tema se ordena
por monto descendente.
"""
import csv
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

METODO = "TF-IDF + coseno con filtros (región, mes, código) y respuesta por plantillas; sin LLM"
URL_MP = "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion="
MAX_Q = 500
MAX_FUENTES = 5
MESES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
MES_TXT = {v: k for k, v in MESES.items()}

REGIONES = {
    "Arica y Parinacota": ["arica", "parinacota", "arica y parinacota"],
    "Tarapacá": ["tarapaca", "iquique"],
    "Antofagasta": ["antofagasta"],
    "Atacama": ["atacama", "copiapo"],
    "Coquimbo": ["coquimbo", "la serena"],
    "Valparaíso": ["valparaiso", "valpo", "vina del mar"],
    "Metropolitana": ["metropolitana", "santiago", "rm", "region metropolitana"],
    "O'Higgins": ["o higgins", "ohiggins", "libertador", "rancagua"],
    "Maule": ["maule", "talca"],
    "Ñuble": ["nuble", "chillan"],
    "Biobío": ["biobio", "bio bio", "concepcion"],
    "La Araucanía": ["araucania", "la araucania", "temuco"],
    "Los Ríos": ["los rios", "valdivia"],
    "Los Lagos": ["los lagos", "puerto montt"],
    "Aysén": ["aysen", "coyhaique"],
    "Magallanes": ["magallanes", "punta arenas"],
}

SINONIMOS = {
    "liceo": "colegio", "escuela": "colegio", "establecimiento": "colegio", "colegios": "colegio",
    "hospital": "salud", "cesfam": "salud", "consultorio": "salud", "posta": "salud", "sapu": "salud",
    "ruta": "camino", "carretera": "camino", "caminos": "camino",
    "cancha": "deportivo", "multicancha": "deportivo", "estadio": "deportivo", "gimnasio": "deportivo", "polideportivo": "deportivo",
    "bomberos": "bombero", "cuartel": "bombero",
    "sala": "sala", "cuna": "cuna", "kinder": "jardin", "parvulos": "jardin",
    "municipio": "municipalidad", "muni": "municipalidad", "comuna": "municipalidad",
    "ampliacion": "ampliacion", "reposicion": "reposicion", "arreglo": "mejoramiento", "reparacion": "mejoramiento",
    "construccion": "construccion", "edificio": "edificacion", "pavimento": "pavimentacion", "pavimentar": "pavimentacion",
}

# Palabras de pregunta o de intención: no son tema de búsqueda.
STOP_TXT = """a al algo alguna algunas alguno algunos ante como con contra cual cuales cuando cuanta cuantas cuanto cuantos
de del desde donde dos e el ella ellas ello ellos en entre era es esa esas ese esos esta estan este estos fue ha han hay la las le les lo los
me mi muy no nos o para pero por que quien quienes se si sin sobre su sus te tiene tienen todo todas todos tu un una uno unas unos y ya
dame dime muestrame mostrar listar lista quiero necesito saber puedes puede podrias hablame cuentame informacion datos dato
obra obras licitacion licitaciones adjudicacion adjudicaciones adjudicada adjudicadas adjudicado adjudicados adjudico adjudicaron
proyecto proyectos contrato contratos original histori historico monto montos valor valores precio plata dinero pesos clp
mayor mayores menor menores mas menos caro cara caros caras barato barata baratos baratas grande grandes chico chica maximo minimo costoso costosa economico
top primera primero ultima ultimo ganar gano gana ganaron ganado gane
total totales suman suma sumar sumas gasto gastado gastos invertido inversion promedio media
compara comparar comparacion comparame comparado versus vs diferencia diferencias
avance avances atraso atrasada atrasado atrasos retraso retrasada retrasado retrasos sobrecosto sobrecostos demora demoras demorada multa multas
terminada terminado termino ejecucion estado va vamos
region regiones zona sector mes anio ano 2026 hubo existe existen exista disponible registrada registrado publicado publicada
tema temas sobre acerca tipo""".split()
AVANCE = {"avance", "avances", "atraso", "atrasada", "atrasado", "atrasos", "retraso", "retrasada", "retrasado", "retrasos",
          "sobrecosto", "sobrecostos", "demora", "demoras", "demorada", "multa", "multas", "terminada", "terminado",
          "ejecucion", "estado", "sobrecostos", "sobrecosto", "sobrepaso", "sobrepasado"}
MAX_W = {"mayor", "mayores", "caro", "cara", "caros", "caras", "maximo", "grande", "grandes", "costoso", "costosa", "top"}
MIN_W = {"menor", "menores", "barato", "barata", "baratos", "baratas", "minimo", "economico", "chico", "chica", "pequena", "pequeno"}
TOTAL_W = {"total", "totales", "suman", "suma", "sumar", "sumas", "gasto", "gastado", "gastos", "invertido", "inversion"}
PROM_W = {"promedio", "media"}
CONT_W = {"cuantas", "cuantos"}
COMP_W = {"compara", "comparar", "comparacion", "comparame", "comparado", "versus", "vs", "diferencia", "diferencias"}

RE_CODIGO = re.compile(r"\b\d{1,8}-\d{1,4}-[a-z]{1,4}\d{2,3}\b")


def llano(t):
    t = unicodedata.normalize("NFD", str(t)).lower()
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def raiz(w):
    """Stemmer simple y simétrico: plural (-es/-s) y vocal final (calle/calles/jardín/jardines coinciden)."""
    if len(w) > 4:
        if w.endswith("es"):
            w = w[:-2]
        elif w.endswith("s"):
            w = w[:-1]
        if len(w) > 4 and w[-1] in "aeo":
            w = w[:-1]
    return w


def toks(texto):
    return [raiz(SINONIMOS.get(w, w)) for w in llano(texto).split() if w]


STOP = {w for p in STOP_TXT for w in (p, raiz(p))} | {raiz(SINONIMOS.get(p, p)) for p in STOP_TXT}


def clp(n):
    return "$" + f"{int(round(n)):,}".replace(",", ".")


def fecha_larga(f):
    try:
        y, m, d = f.split("-")
        return f"{int(d)} de {MES_TXT[int(m)]} de {y}"
    except Exception:
        return f or "fecha no informada"


class Indice:
    def __init__(self, base):
        base = Path(base)
        with open(base / "catalogo.json", encoding="utf-8") as fh:
            d = json.load(fh)
        self.obras = []
        for codigo, titulo, mandante, region, monto, fecha, plazo, empresa in d["obras"]:
            self.obras.append({"codigo": codigo, "titulo": titulo, "url": URL_MP + codigo, "monto": int(monto), "region": region,
                               "fecha": fecha, "plazo": plazo or "", "empresa": empresa, "mandante": mandante})
        self.por_codigo = {o["codigo"].lower(): o for o in self.obras}
        self.periodo = (d.get("desde", ""), d.get("hasta", ""))
        self.cau = None
        p = base / "cau.csv"
        if p.exists():
            with open(p, encoding="utf-8", newline="") as fh:
                for f in csv.DictReader(fh, delimiter=";"):
                    self.cau = {"codigo": f["id_licitacion"], "titulo": f["obra"], "url": f["fuente"],
                                "monto": int(f["monto_contrato_original_clp_iva_incluido"]),
                                "region": "Los Ríos", "fecha": f["fecha_inicio"], "plazo": f"{f['plazo_dias_corridos']} días",
                                "empresa": f["contratista"], "mandante": f["mandante"]}
                    self.cau_extra = {"presupuesto": int(f["presupuesto_oficial_clp_iva_incluido"]), "comuna": f["comuna"],
                                      "termino": f["fecha_termino_original"], "modalidad": f["modalidad"]}
                    break
        # TF-IDF
        docs = []
        for o in self.obras:
            c = Counter(toks(o["titulo"] + " " + o["titulo"]))
            c.update(toks(f"{o['mandante']} {o['empresa']} {o['region']} {o['codigo']}"))
            docs.append(c)
        df = Counter(t for c in docs for t in c)
        n = len(docs)
        self.idf = {t: math.log((n + 1) / (v + 1)) + 1 for t, v in df.items()}
        self.vec = []
        for c in docs:
            v = {t: (1 + math.log(k)) * self.idf[t] for t, k in c.items()}
            nrm = math.sqrt(sum(x * x for x in v.values())) or 1.0
            self.vec.append({t: x / nrm for t, x in v.items()})

    def puntajes(self, tema, idxs):
        c = Counter(t for t in tema if t in self.idf)
        if not c:
            return {}
        q = {t: (1 + math.log(k)) * self.idf[t] for t, k in c.items()}
        nq = math.sqrt(sum(x * x for x in q.values())) or 1.0
        out = {}
        for i in idxs:
            v = self.vec[i]
            s = sum(x * v.get(t, 0.0) for t, x in q.items()) / nq
            if s > 0:
                out[i] = s
        return out


_CACHE = {}


def _indice(base):
    k = str(Path(base).resolve())
    if k not in _CACHE:
        _CACHE[k] = Indice(base)
    return _CACHE[k]


def _regiones_en(txt):
    """Regiones mencionadas, en orden de aparición, y el texto sin esas menciones."""
    hallazgos = []
    for reg, alias in REGIONES.items():
        for a in sorted(alias, key=len, reverse=True):
            m = re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", txt)
            if m:
                hallazgos.append((m.start(), reg, a))
                break
    hallazgos.sort()
    resto = txt
    for _, _, a in hallazgos:
        resto = re.sub(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", " ", resto)
    return [h[1] for h in hallazgos], resto


def _citas(fuentes):
    return " ".join(f"[{i}]" for i in range(1, len(fuentes) + 1))


def _linea(o, n):
    plazo = f", plazo publicado {o['plazo']}" if o["plazo"] else ", plazo no informado"
    emp = "una persona natural" if o["empresa"] == "Persona natural" else o["empresa"]
    return f"[{n}] {o['titulo']} (código {o['codigo']}): {clp(o['monto'])}, {o['mandante']}, {o['region']}; adjudicada a {emp} el {fecha_larga(o['fecha'])}{plazo}."


AVISO = ("Nota: el catálogo solo registra la adjudicación (monto, fecha, plazo publicado y empresa); "
         "no puedo afirmar avance, sobrecostos ni retrasos de ninguna obra. El detalle oficial está en el enlace de cada fuente.")
AYUDA = ("Puedes preguntarme por tema (p. ej. «alcantarillado»), región («obras en Coquimbo»), código de licitación, empresa, mes, "
         "montos («la obra más cara en Maule», «cuánto suman las obras en Aysén»), comparaciones («compara Valparaíso con Coquimbo») "
         "o el caso histórico del puente Cau Cau.")


def _resp(texto, fuentes, extra=""):
    return {"respuesta": (texto + (" " + extra if extra else "")).strip(), "fuentes": fuentes[:MAX_FUENTES], "metodo": METODO}


def _cau_texto(ix):
    c, e = ix.cau, ix.cau_extra
    return (f"Caso histórico, aparte del catálogo de adjudicaciones 2026: el contrato original de «{c['titulo']}» ({e['comuna']}), "
            f"código {c['codigo']}, mandante {c['mandante']}, contratista {c['empresa']}, modalidad {e['modalidad'].lower()}. "
            f"Presupuesto oficial {clp(e['presupuesto'])} y monto del contrato original {clp(c['monto'])} (IVA incluido), "
            f"inicio {fecha_larga(c['fecha'])}, plazo {c['plazo']} corridos y término original previsto el {fecha_larga(e['termino'])} [1]. "
            "Son los datos del contrato original según el informe de auditoría del MOP; no forman parte de las adjudicaciones 2026 "
            "y no dicen nada sobre cómo terminó la obra.")


EMP_W = {"empresa", "empresas", "contratista", "contratistas", "constructoras"}


def _ranking_empresas(ix, regs, mes, aviso):
    cnt, ej = Counter(), {}
    for o in ix.obras:
        if mes and int(o["fecha"][5:7]) != mes:
            continue
        if regs and o["region"] not in regs:
            continue
        e = o["empresa"]
        if not e or e == "Persona natural" or re.match(r"\s*(\d+|varios|multiples)\s+adjudicatarios?", llano(e)):
            continue  # personas naturales y adjudicaciones a varios adjudicatarios no se cuentan
        cnt[e] += 1
        ej.setdefault(e, o)
    if not cnt:
        return _resp("No pude armar un recuento de empresas para ese filtro con el catálogo. " + AYUDA, [], aviso)
    top = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_FUENTES]
    fuentes = [ej[e] for e, _ in top]
    lista = " ".join(f"[{i}] {e}: {n} obras." for i, (e, n) in enumerate(top, 1))
    return _resp("Empresas con más obras adjudicadas en el catálogo (cada fuente es una de sus obras de ejemplo; "
                 "excluye personas naturales y adjudicaciones a varios adjudicatarios): " + lista,
                 fuentes, "Limitación: el recuento cuenta adjudicaciones, no monto ni obras terminadas. " + aviso)


def consultar(q, base):
    try:
        return _consultar(q, base)
    except Exception:  # nunca romper la API pública por una consulta rara
        return _resp("No pude procesar esa consulta. " + AYUDA, [])


def _consultar(q, base):
    ix = _indice(base)
    if not isinstance(q, str):
        q = "" if q is None else str(q)
    q = q.replace("\x00", " ")[:MAX_Q]
    bajo = q.lower()
    codigos = list(dict.fromkeys(RE_CODIGO.findall(bajo)))
    sin_codigo = RE_CODIGO.sub(" ", bajo)
    txt = llano(sin_codigo)
    palabras = set(txt.split())
    if not palabras and not codigos:
        return _resp("No recibí una pregunta con texto. " + AYUDA, [])

    avance = bool(palabras & AVANCE)
    aviso = AVISO if avance else ""
    es_cau = "cau cau" in txt or "caucau" in txt

    # --- por código -------------------------------------------------------------
    if codigos:
        halladas, faltan = [], []
        for c in codigos:
            o = ix.por_codigo.get(c) or (ix.cau if ix.cau and ix.cau["codigo"].lower() == c else None)
            (halladas if o else faltan).append(o or c.upper())
        if not halladas:
            return _resp(f"No encontré en el catálogo la licitación {', '.join(faltan)}. Revisa el código (formato 845-19-LR26).", [])
        partes = []
        for i, o in enumerate(halladas[:MAX_FUENTES], 1):
            partes.append(_cau_texto(ix) if o is ix.cau and len(halladas) == 1 else _linea(o, i))
        if len(halladas) >= 2 and ix.cau not in halladas[:2]:
            a, b = halladas[0], halladas[1]
            mayor, menor = (1, 2) if a["monto"] >= b["monto"] else (2, 1)
            if a["monto"] == b["monto"]:
                partes.append("Ambas tienen el mismo monto [1] [2].")
            else:
                partes.append(f"La obra [{mayor}] tiene el mayor monto: {clp(abs(a['monto'] - b['monto']))} más que la [{menor}] "
                              f"({max(a['monto'], b['monto']) / min(a['monto'], b['monto']):.1f} veces).")
        if faltan:
            partes.append(f"No encontré: {', '.join(faltan)}.")
        return _resp(" ".join(partes), halladas, aviso)

    regs, resto = _regiones_en(txt)
    mes = next((MESES[w] for w in resto.split() if w in MESES), None)
    tema_palabras = [w for w in resto.split() if w not in MESES]
    if es_cau:
        tema_palabras = [w for w in tema_palabras if w not in ("cau", "caucau", "puente", "puentes")]
    # los números sueltos no son tema (los códigos se detectan aparte)
    tema = [t for t in toks(" ".join(tema_palabras)) if t not in STOP and not t.isdigit()]
    es_max, es_min = bool(palabras & MAX_W), bool(palabras & MIN_W)
    es_total, es_prom = bool(palabras & TOTAL_W), bool(palabras & PROM_W)
    es_cont = bool(palabras & CONT_W)
    es_comp = bool(palabras & COMP_W) or len(regs) >= 2

    if not (tema or regs or mes or es_max or es_min or es_total or es_prom or es_cont or es_cau):
        return _resp("No encontré en tu pregunta algo que buscar (tema, región, código, mes o monto). " + AYUDA, [], aviso)

    # --- caso Cau Cau (siempre aparte; solo se mezcla si queda un tema adicional) ----
    # Si se nombra el Cau Cau y hay ficha, siempre se responde la ficha histórica (nunca obras ajenas);
    # no se infiere costo final ni desenlace: solo el contrato original.
    if es_cau and ix.cau:
        return _resp(_cau_texto(ix), [ix.cau], AVISO)

    # --- ranking de empresas (recuento de obras adjudicadas) -------------------------
    if palabras & EMP_W and ("mas" in palabras or es_max or es_cont or palabras & {"ranking", "top"}):
        return _ranking_empresas(ix, regs, mes, aviso)

    idxs = [i for i, o in enumerate(ix.obras) if (not mes or int(o["fecha"][5:7]) == mes)]
    if len(regs) == 1 or (regs and not es_comp):
        idxs = [i for i in idxs if ix.obras[i]["region"] in regs]
    puntaje = {}
    if tema:
        puntaje = ix.puntajes(tema, idxs)
        idxs = [i for i in idxs if i in puntaje]
    filtros = []
    if tema:
        vis = [w for w in tema_palabras if raiz(SINONIMOS.get(w, w)) not in STOP and not w.isdigit()]
        filtros.append("sobre «" + " ".join(vis) + "»")
    if regs and not es_comp:
        filtros.append("en " + regs[0])
    if mes:
        filtros.append(f"con fecha de adjudicación en {MES_TXT[mes]}")
    desc = (" " + " ".join(filtros)) if filtros else ""

    if not idxs:
        msg = f"No encontré obras adjudicadas{desc} en el catálogo ({fecha_larga(ix.periodo[0])} al {fecha_larga(ix.periodo[1])}). " + AYUDA
        return _resp(msg, [], aviso)

    def orden(lista, clave):
        return sorted(lista, key=clave)

    por_monto = lambda i: (-ix.obras[i]["monto"], ix.obras[i]["codigo"])
    por_score = lambda i: (-puntaje.get(i, 0), -ix.obras[i]["monto"], ix.obras[i]["codigo"])

    # --- comparación de regiones --------------------------------------------------
    if es_comp and len(regs) >= 2:
        regs = regs[:MAX_FUENTES]
        fuentes, partes, resumen = [], [], []
        for r in regs:
            sub = [i for i in idxs if ix.obras[i]["region"] == r]
            if not sub:
                partes.append(f"{r}: sin obras{desc.replace('en ' + r, '')}.")
                continue
            mejor = ix.obras[orden(sub, por_monto)[0]]
            fuentes.append(mejor)
            tot = sum(ix.obras[i]["monto"] for i in sub)
            resumen.append((r, len(sub), tot))
            partes.append(f"{r}: {len(sub)} obras por {clp(tot)} en total; la mayor es [{len(fuentes)}] «{mejor['titulo']}» ({clp(mejor['monto'])}).")
        if len(resumen) == 2:
            (r1, n1, t1), (r2, n2, t2) = resumen
            if t1 == t2:
                partes.append("Suman el mismo monto.")
            else:
                g, p = ((r1, t1), (r2, t2)) if t1 > t2 else ((r2, t2), (r1, t1))
                partes.append(f"{g[0]} suma {clp(g[1] - p[1])} más que {p[0]}.")
        return _resp("Comparación" + desc + ". " + " ".join(partes), fuentes, aviso)

    n = len(idxs)
    total = sum(ix.obras[i]["monto"] for i in idxs)
    # --- agregados ------------------------------------------------------------------
    if (es_total or es_prom or es_cont) and not es_max and not es_min:
        top = orden(idxs, por_monto)[:MAX_FUENTES]
        fuentes = [ix.obras[i] for i in top]
        txt_r = f"Hay {n:,} obras adjudicadas{desc}".replace(",", ".")
        if es_prom:
            txt_r += f", con un monto promedio de {clp(total / n)} (total {clp(total)})"
        elif es_cont and not es_total:
            txt_r += f" (monto total {clp(total)})"
        else:
            txt_r += f", por un monto total de {clp(total)}"
        txt_r += f". Las de mayor monto son: " + " ".join(f"[{k}] {o['titulo']} ({clp(o['monto'])})." for k, o in enumerate(fuentes, 1))
        return _resp(txt_r, fuentes, aviso)

    # --- ranking de obras -------------------------------------------------------------
    if es_max or es_min:
        crit = "mayor monto" if es_max else "menor monto"
        top = orden(idxs, por_monto if es_max else (lambda i: (ix.obras[i]["monto"], ix.obras[i]["codigo"])))[:MAX_FUENTES]
    elif tema:
        crit = "mayor coincidencia con la búsqueda"
        top = orden(idxs, por_score)[:MAX_FUENTES]
    else:
        crit = "mayor monto"
        top = orden(idxs, por_monto)[:MAX_FUENTES]
    fuentes = [ix.obras[i] for i in top]
    k = len(fuentes)
    cab = f"Encontré {n:,} obras adjudicadas{desc} (monto total {clp(total)})".replace(",", ".") if n > 1 else f"Encontré 1 obra adjudicada{desc}"
    cab += f". {'Muestro las ' + str(k) if k > 1 else 'Muestro la'} de {crit}:" if n > 1 else ":"
    return _resp(cab + " " + " ".join(_linea(o, j) for j, o in enumerate(fuentes, 1)), fuentes, aviso)


if __name__ == "__main__":  # uso manual: python3 -I rag.py "pregunta"
    import sys
    print(json.dumps(consultar(" ".join(sys.argv[1:]), Path(__file__).resolve().parent), ensure_ascii=False, indent=2))
