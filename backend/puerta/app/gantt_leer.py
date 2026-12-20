"""Lee una carta Gantt en Excel. Corre en otro proceso, con tope de memoria y de tiempo: `python gantt_leer.py AAAA-MM-DD < archivo.xlsx`.

Solo valores guardados: no calcula fórmulas, no corre macros y no abre enlaces. Lo dudoso se dice; lo que falta no se inventa.
Lo que trae el archivo es dato: nunca una orden ni HTML.
"""
import json
import math
import re
import sys
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from io import BytesIO

PARTIDAS, FILAS, COLUMNAS, HOJAS, ABIERTO, VACIAS = 1000, 3000, 60, 10, 60_000_000, 150
TITULOS = {  # en orden de preferencia: la primera forma que calza gana. «mejorado» permite volver a subir el Excel que entrega Bunker
    "nombre": (r"(?:nombre|descripcion)(?: de)?(?: la)? (?:tarea|partida|actividad)", r"partidas?|tareas?|actividad(?:es)?|task name|activity name", r"nombre|descripcion|task|activity|name"),
    "inicio": (r"inicio mejorado", r"(?:fecha )?(?:de )?(?:inicio|comienzo)(?: programad[oa]| planificad[oa]| previst[oa])?|start(?: date)?|desde"),
    "termino": (r"termino mejorado", r"(?:fecha )?(?:de )?(?:termino|fin|finalizacion)(?: programad[oa]| planificad[oa]| previst[oa])?|finish|end(?: date)?|finish date|hasta"),
    "avance": (r"(?:pct |porcentaje )?(?:de )?avance(?: real| fisico| actual)?(?: pct)?", r"(?:pct|porcentaje)(?: de)? ?completado|completado|(?:pct|percent) complete|progress"),
    "dura": (r"duracion(?: dias)? corridos",), "duracion": (r"duracion(?: .*)?|duration(?: .*)?",),
    "espera": (r"predecesor[ae]s?|predecessors?|depende(?: de)?|dependencias?|antecesor[ae]s?|precedencias?|depends on",),
    "id": (r"id|n|no|nro|num|numero|item|codigo",), "edt": (r"edt|wbs|outline number|numero de esquema",), "nivel": (r"nivel(?: de esquema)?|outline level",),
    "costo": (r"(?:costo|presupuesto|monto|valor|cost|budget)(?: total| de la partida)?(?: .{1,12})?",), "traslape": (r"traslape maximo(?: .*)?|max(?:imum)? overlap(?: .*)?",),
    "real": (r"(?:termino|fin) real|actual finish",)}
FECHA_AVANCE = re.compile(r"(?:fecha (?:de |del )?(?:avance|estado|corte|medicion|control)|avance al|status date|data date)\b")
MESES = {m: i % 12 + 1 for i, m in enumerate("ene feb mar abr may jun jul ago sep oct nov dic jan feb mar apr may jun jul aug sep oct nov dec".split())}
ENLACE = re.compile(r"([\w.]+?)\s*(fc|fs|cc|ss|ff|cf|sf)?\s*(?:([+-])\s*(\d+(?:[.,]\d+)?)\s*(d|dias?|days?|s|sem|semanas?|w|wks?|weeks?)?\.?)?", re.I)


class NoSeLee(Exception):
    """Con el motivo que ve la persona."""


def normal(v):
    t = unicodedata.normalize("NFKD", str(v if v is not None else "").lower().replace("%", " pct ").replace("°", " ").replace("º", " ").replace("#", " num ")).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", t))


def texto(v, largo=120):
    """Una línea, sin signos invisibles y corta."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    t = " ".join("".join(c if unicodedata.category(c)[0] != "C" else " " for c in str(v if v is not None else "")).split())
    return t if len(t) <= largo else t[:largo - 1] + "…"


def fecha(v, base):
    """La fecha, o None si no se entiende. En texto, siempre día/mes/año."""
    if isinstance(v, datetime):
        v = v.date()
    elif isinstance(v, (int, float)) and not isinstance(v, bool) and 30000 < v < 80000:
        v = (base + timedelta(days=int(v))).date()
    elif isinstance(v, str):
        t = normal(re.sub(r"\d{1,2}:\d\d.*$|T00:00.*$", "", v))
        m, a = re.search(r"\b(\d{1,2}) (?:de )?(\d{1,2}|[a-z]{3,10}) (?:de )?(\d{4}|\d\d)$", t), re.fullmatch(r"(\d{4}) (\d{1,2}) (\d{1,2})", t)
        try:
            v = date(*map(int, a.groups())) if a else date(int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[2]) if m[2].isdigit() else MESES[m[2][:3]], int(m[1])) if m else None
        except (ValueError, KeyError):
            v = None
    return v if isinstance(v, date) and 2000 <= v.year <= 2100 else None


def numero(v):
    """Un número, o None. En texto, el punto separa miles y la coma, decimales."""
    if isinstance(v, str):
        t = re.sub(r"(?i)uf|clp|dias?|d$|[$%\s]", "", v)
        v = float(re.sub(r"\.(?=\d{3}(?:\D|$))", "", t).replace(",", ".")) if re.fullmatch(r"-?[\d.,]*\d", t) and t.count(",") < 2 and not re.search(r"\.\d{1,2}\.", t) and re.sub(r"\.(?=\d{3}(?:\D|$))", "", t).count(".") + t.count(",") < 2 else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def columnas(fila):
    """{campo: columna} si la fila parece la de títulos."""
    titulos, donde = [normal(re.sub(r"[()]", " ", c)) if isinstance(c, str) else "" for c in fila], {}
    for campo, formas in TITULOS.items():
        for forma in formas:
            if (i := next((i for i, t in enumerate(titulos) if t and i not in donde.values() and re.fullmatch(forma, t)), None)) is not None:
                donde[campo] = i
                break
    return donde if {"nombre", "inicio"} <= donde.keys() and donde.keys() & {"termino", "duracion", "dura"} else {}


def revisar_zip(datos):
    try:
        with zipfile.ZipFile(BytesIO(datos)) as z:
            partes = z.infolist()
            nombres = {p.filename.lower() for p in partes}
            if any(n.endswith("vbaproject.bin") for n in nombres):
                raise NoSeLee("Este Excel trae macros (.xlsm). Guárdalo como .xlsx y súbelo de nuevo")
            if "xl/workbook.xml" not in nombres:
                raise NoSeLee("Este archivo no es un Excel .xlsx. Todavía no lo leo")
            if len(partes) > 2000 or sum(p.file_size for p in partes) > ABIERTO:
                raise NoSeLee("Este Excel es demasiado grande al abrirlo. Deja solo la hoja de la carta Gantt")
            for p in partes:
                if p.filename.lower().endswith((".xml", ".rels")):
                    with z.open(p) as f:
                        if b"<!DOCTYPE" in (cabeza := f.read(4096).upper().replace(b"\0", b"")) or b"<!ENTITY" in cabeza:
                            raise NoSeLee("Este Excel trae algo que no debería y no lo abrí")
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError):
        raise NoSeLee("Este Excel está dañado y no se pudo abrir") from None


def hojas_de(datos, valores=True):
    from openpyxl import load_workbook
    libro = load_workbook(BytesIO(datos), data_only=valores, read_only=True, keep_links=False)
    for h in libro.worksheets[:HOJAS]:
        h.reset_dimensions()  # el tamaño que declara el archivo puede ser mentira
    return libro


def tabla(hoja):
    """La fila de títulos, sus columnas y todo lo de antes y después, hasta que se acaban los datos."""
    antes, filas, donde, vacias = [], [], {}, 0
    for n, fila in enumerate(hoja.iter_rows(max_col=COLUMNAS, values_only=True), 1):
        vacia = all(c is None or c == "" for c in fila)
        vacias = vacias + 1 if vacia else 0
        if vacias > VACIAS or (not donde and n > 60):
            break
        if not donde:
            donde = columnas(fila)
            antes.append(fila)
        elif not vacia:
            filas.append((n, fila))
            if len(filas) > FILAS:
                raise NoSeLee(f"Esta carta Gantt trae más de {PARTIDAS} partidas. Sube solo la parte que importa".replace("1000", "1.000"))
    return antes, donde, filas


def leer(datos, hoy):
    revisar_zip(datos)
    try:
        libro = hojas_de(datos)
        halladas = [(h.title, *t) for h in libro.worksheets[:HOJAS] if (t := tabla(h))[1]]
    except NoSeLee:
        raise
    except Exception:  # openpyxl avisa de mil maneras que el archivo viene mal
        raise NoSeLee("Este Excel está dañado y no se pudo abrir") from None
    if not halladas:
        raise NoSeLee("No encontré una carta Gantt en este Excel. Necesito una fila de títulos con la partida, su inicio y su término")
    hoja, antes, donde, filas = max(halladas, key=lambda h: (len(h[2]), len(h[3])))
    base, dudas = libro.epoch, []
    titulo = {k: texto(antes[-1][i], 40) for k, i in donde.items()}
    if otras := [texto(h[0], 40) for h in halladas if h[0] != hoja]:
        dudas.append(f"Usé la hoja «{texto(hoja, 40)}». También vi: {', '.join(otras)}")
    if "avance" not in donde:
        raise NoSeLee("Falta una columna con el % de avance. Sin ella no puedo saber cuánto falta de cada partida")

    # Sobre la tabla: la obra, la fecha en que se midió el avance y si es un ejemplo.
    medido, obra, arriba = None, "", [[c for c in f if c not in (None, "")] for f in antes[:-1]]
    for f in arriba:
        for i, c in enumerate(f):
            if not isinstance(c, str):
                continue
            etiqueta, _, sigue = c.partition(":")
            vale = sigue.strip() or (f[i + 1] if i + 1 < len(f) else "")
            if FECHA_AVANCE.match(normal(c)):
                medido = medido or fecha(vale, base) or fecha(c, base)
            elif normal(etiqueta) in ("obra", "proyecto", "project") and not obra:
                obra = texto(vale, 80)
    if not medido:
        medido = hoy
        dudas.append(f"No dice la fecha del avance: usé hoy, {hoy:%d-%m-%Y}")
    elif medido > hoy:
        dudas.append(f"La fecha del avance, {medido:%d-%m-%Y}, todavía no llega")

    celda = lambda f, k: f[donde[k]] if k in donde and donde[k] < len(f) else None
    vacio = lambda v: v is None or (isinstance(v, str) and not v.strip())
    avances = [a for _, f in filas if not isinstance(celda(f, "avance"), str) and (a := numero(celda(f, "avance")))]
    chicos = sum(0 < a <= 1 for a in avances)
    fraccion = 100 if chicos == len(avances) or (any(0 < a < 1 for a in avances) and chicos * 2 >= len(avances)) else 1  # 45 % se guarda como 0,45. Un valor raro no cambia a los demás

    leidas, no_leidas, orden, sin_valor = [], [], [], []  # orden: todas las filas con nombre, para entender «predecesora 3»
    for n, f in filas:
        nombre = texto(celda(f, "nombre"))
        if not nombre:
            if fecha(celda(f, "inicio"), base):
                no_leidas.append({"fila": n, "nombre": "", "motivo": "no dice el nombre de la partida"})
            continue
        ini, ter, real = (fecha(celda(f, k), base) for k in ("inicio", "termino", "real"))
        crudo, dura, plazo = celda(f, "nombre"), numero(celda(f, "dura")), numero(celda(f, "duracion")) if "dura" not in donde else numero(celda(f, "dura"))
        x = {"fila": n, "nombre": nombre, "clave": texto(celda(f, "id"), 30), "edt": texto(celda(f, "edt"), 30), "nivel": numero(celda(f, "nivel")), "sangria": len(crudo) - len(crudo.lstrip()) if isinstance(crudo, str) else 0}
        orden.append(x)
        if vacio(celda(f, "inicio")) and vacio(celda(f, "termino")) and vacio(celda(f, "avance")):
            sin_valor.append((n, donde["inicio"], x))
            continue  # el título de una etapa o una nota
        if not ini and ter and plazo and plazo >= 1:
            ini = ter - timedelta(days=math.ceil(plazo) - 1)
        elif not ter and ini and plazo and plazo >= 1 and vacio(celda(f, "termino")):
            ter = ini + timedelta(days=math.ceil(plazo) - 1)
            x["por_duracion"] = True
        a = numero(celda(f, "avance"))
        a = None if a is None else round(a * (fraccion if not isinstance(celda(f, "avance"), str) else 1), 4)
        if a is None and ini and ini >= medido and vacio(celda(f, "avance")):
            a = 0  # todavía no le toca partir
        no_dice = lambda k, que: f"no dice su {que}" if vacio(celda(f, k)) else f"su {que} no se entiende: «{texto(celda(f, k), 30)}»"
        motivo = no_dice("inicio", "inicio") if not ini else no_dice("termino", "término") if not ter else "termina antes de empezar" if ter < ini else "dura más de 10 años" if (ter - ini).days > 3650 else \
            "no dice su avance y ya debería haber partido" if a is None and vacio(celda(f, "avance")) else no_dice("avance", "avance") if a is None else \
            "su avance no está entre 0 y 100 %" if not 0 <= a <= 100 else "dice que está lista, pero todavía no le toca partir" if a == 100 and ini > medido else ""
        if motivo:
            no_leidas.append({"fila": n, "nombre": nombre, "motivo": motivo})
            sin_valor += [(n, donde[k], no_leidas[-1]) for k in ("inicio", "termino", "avance") if k in donde and vacio(celda(f, k))]
            continue
        costo, traslape = numero(celda(f, "costo")), numero(celda(f, "traslape"))
        x |= {"id": f"p{n}", "inicio": ini, "termino": ter, "avance_pct": a, "espera": celda(f, "espera"), "costo": costo if costo is not None and costo >= 0 else None, "traslape": None if traslape is None or traslape < 0 else int(traslape),
              "dura_dias": dura if dura and dura > 0 else None, "real": real if a == 100 and real and ini <= real <= medido else medido if a == 100 and ter > medido else None}
        leidas.append(x)
    if sin_valor:  # una fórmula que nunca se calculó se ve igual que una celda vacía: se mira, pero no se calcula
        buscar, con_formula = {n: [] for n, *_ in sin_valor}, set()
        for n, i, x in sin_valor:
            buscar[n].append((i, x))
        try:
            for n, f in enumerate(hojas_de(datos, valores=False)[hoja].iter_rows(max_col=COLUMNAS, max_row=max(buscar), values_only=True), 1):
                for i, x in buscar.get(n, ()):
                    if i < len(f) and isinstance(f[i], str) and f[i].startswith("="):
                        x["motivo"] = "trae una fórmula sin resultado. Abre el archivo en Excel, guárdalo y súbelo de nuevo"
                        if "clave" in x and n not in con_formula:
                            no_leidas.append({"fila": n, "nombre": x["nombre"], "motivo": x["motivo"]})
                        con_formula.add(n)
        except Exception:
            pass  # es solo para explicar mejor: la fila ya está entre las que no se leyeron
    if len(leidas) > PARTIDAS:
        raise NoSeLee("Esta carta Gantt trae más de 1.000 partidas. Sube solo la parte que importa")

    # Una fila que resume a las de abajo no es trabajo aparte: se saca, y quien la espera pasa a esperar a las que resume.
    resumen = {}
    nivel = lambda x: x["nivel"] if x["nivel"] is not None else x["edt"].count(".") if x["edt"] else x["sangria"]
    for i, x in enumerate(leidas):
        hijas = []
        for y in leidas[i + 1:]:
            if nivel(y) <= nivel(x):
                break
            hijas.append(y)
        if hijas and min(y["inicio"] for y in hijas) == x["inicio"] and max(y["termino"] for y in hijas) == x["termino"]:
            resumen[x["id"]] = [y["id"] for y in hijas]
    for id in resumen:
        resumen[id] = [y for y in resumen[id] if y not in resumen]
    partidas = [x for x in leidas if x["id"] not in resumen]
    if not partidas:
        raise NoSeLee("Encontré los títulos, pero ninguna partida con fechas y avance que pueda usar" + (f". La fila {no_leidas[0]['fila']} {no_leidas[0]['motivo']}" if no_leidas else ""))

    # Quién espera a quién.
    faltan, especiales, corridos = [], 0, False
    trozos = lambda v: [t for t in re.split(r"[;,\n]", str(int(v) if isinstance(v, float) and v.is_integer() else v)) if t.strip()] if not vacio(v) else []
    por_nombre = {}
    for x in orden:
        por_nombre.setdefault(normal(x["nombre"]), x)
    modos = {"id": {x["clave"].lower(): x for x in orden if x["clave"]} | {x["edt"].lower(): x for x in orden if x["edt"]}}
    if not modos["id"]:  # sin columna de número: puede ser la posición en la lista o la fila de Excel. Gana la que respeta mejor las fechas
        modos = {"posicion": {str(i): x for i, x in enumerate(orden, 1)}, "fila": {str(x["fila"]): x for x in orden}}

    def enlaces(x, claves):
        if not vacio(x["espera"]) and (y := por_nombre.get(normal(x["espera"]))) and not str(x["espera"]).strip().isdigit():
            return [(y, "fc", 0, "")]
        salida = []
        for t in trozos(x["espera"]):
            t = t.strip()
            if y := claves.get(t.lower()) or (por_nombre.get(normal(t)) if not t.isdigit() else None):
                salida.append((y, "fc", 0, t))
            elif m := ENLACE.fullmatch(t):
                largo = float(m[4].replace(",", ".")) * (7 if (m[5] or "d").lower()[0] in "sw" else 1) if m[4] else 0
                salida.append((claves.get(m[1].lower()), (m[2] or "fc").lower(), math.ceil(largo) * (-1 if m[3] == "-" else 1), t))
            else:
                salida.append((None, "fc", 0, t))
        return salida
    malos = lambda claves: sum(1 for x in partidas for y, *_ in enlaces(x, claves) if y is None or y is x or ("id" in y and y["inicio"] > x["inicio"]))
    modo = min(modos, key=lambda k: malos(modos[k]))
    if len(modos) > 1 and "espera" in donde and any(str(t).strip()[:1].isdigit() for x in partidas for t in trozos(x["espera"])):
        dudas.append("No hay columna de número: leí las predecesoras como " + ("la fila de Excel" if modo == "fila" else "el orden en la lista"))
    vivas = {x["id"] for x in partidas}
    for x in partidas:
        x["depende_de"], x["desfase"], x["fija"] = [], {}, False
        for y, tipo, dias, dice in enlaces(x, modos[modo]):
            destinos = [] if y is None or y is x else [d for d in resumen.get(y.get("id"), [y.get("id")]) if d in vivas and d != x["id"]]
            if not destinos:
                x["fija"] = True  # no se sabe a quién espera: no se mueve
                faltan.append({"id": x["id"], "dice": texto(dice, 30), "porque": "se espera a sí misma" if y is x else "no está en el Excel" if y is None else "está en una fila que no pude leer"})
            for d in destinos:
                if d not in x["depende_de"]:
                    x["depende_de"].append(d)
                if tipo in ("fc", "fs"):
                    x["desfase"][d], corridos = max(dias, x["desfase"].get(d, dias)), corridos or bool(dias)
                else:
                    especiales += 1
    if especiales:
        dudas.append(f"{'Una dependencia no es' if especiales == 1 else f'{especiales} dependencias no son'} de término a comienzo (CC, FF o CF): respeté el traslape que ya tenían tus fechas")
    if corridos:
        dudas.append("Los días de espera entre partidas los conté corridos, con fines de semana")
    if any(x.get("por_duracion") for x in partidas):
        dudas.append("Donde faltaba el término usé la duración, en días corridos")
    sin_costo = sum(x["costo"] is None for x in partidas)
    if "costo" in donde and 0 < sin_costo < len(partidas):
        dudas.append(f"{sin_costo} {'partida no trae' if sin_costo == 1 else 'partidas no traen'} un costo que se entienda")
    iso = lambda f: f.isoformat() if f else None
    return {"hoja": texto(hoja, 40), "obra": obra, "titulos": titulo, "fecha_avance": iso(medido), "inventado": any(isinstance(c, str) and "inventado" in c.lower() for f in arriba for c in f),
            "unidad": "" if sin_costo == len(partidas) else next((u for u, p in (("UF", r"\buf\b"), ("millones", r"\bmm\b|\bmillones\b"), ("pesos", r"\bclp\b|\bpesos\b")) if re.search(p, normal(titulo["costo"]))), "pesos" if "$" in titulo["costo"] else "sin unidad"),
            "con_predecesoras": any(x["depende_de"] for x in partidas), "resumenes": len(resumen), "no_leidas": sorted(no_leidas, key=lambda x: x["fila"]), "faltan": faltan, "dudas": dudas,
            "partidas": [{"id": x["id"], "fila": x["fila"], "clave": x["clave"], "nombre": x["nombre"], "inicio": iso(x["inicio"]), "termino": iso(x["termino"]), "avance_pct": x["avance_pct"], "termino_real": iso(x["real"]),
                          **({"dura_dias": x["dura_dias"]} if x["dura_dias"] else {}), "depende_de": x["depende_de"], "desfase": x["desfase"], "costo": x["costo"], "traslape": x["traslape"], "fija": x["fija"]} for x in partidas]}


if __name__ == "__main__":
    try:
        salida = leer(sys.stdin.buffer.read(), date.fromisoformat(sys.argv[1]))
    except NoSeLee as e:
        salida = {"no_se_lee": str(e)}
    sys.stdout.write(json.dumps(salida))
