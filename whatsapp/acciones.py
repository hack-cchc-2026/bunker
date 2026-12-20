"""Lo que Alba hace por WhatsApp, además de contestar: cambiar el presupuesto de Mirador y mandar correos.
Nada ocurre sin un «sí» a lo que se mostró. El presupuesto es de cada conversación: no cambia la demo de nadie más.
Los correos salen solo desde conversaciones autorizadas; a las demás se les entrega el borrador."""
import contextlib, hashlib, html, io, json, os, re, sqlite3, time, unicodedata, urllib.error, urllib.request, zipfile
from pathlib import Path
BASE = Path(os.environ.get("BUNKER_ACCIONES_BASE") or Path(__file__).parent / "acciones.sqlite3")
RESEND = os.environ.get("BUNKER_ACCIONES_RESEND", "https://api.resend.com/emails")
VENCE, POR_DIA = 900, 10  # segundos que dura una propuesta sin contestar; correos al día por conversación
PARTE = {"metros": 6, "excavacion": 50_000, "acero": 2_200, "oferta": 2_400_000_000}  # el caso Mirador de pantalla/mockup/demo.js
SUPERFICIE, KILOS, EDIFICACION = 2000, 100_000, 1_900_000_000
NOMBRE = {"metros": "Profundidad de excavación", "excavacion": "Excavación, por m³", "acero": "Acero, por kilo", "oferta": "Precio de la oferta"}
LIMITE = {"metros": (1, 20), "excavacion": (5_000, 500_000), "acero": (300, 20_000), "oferta": (500_000_000, 20_000_000_000)}
SI = r"(si|sii+|sip|sipo|dale|ok|ya|confirmo|confirmado|correcto|hazlo|mandalo|envialo|si (dale|mandalo|envialo|hazlo|confirmo|por favor))"
NO = r"(no|nop|cancela(r|lo)?|dejalo|olvidalo|no gracias|mejor no|no lo (mandes|envies|hagas))"
CORREO = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"

def llano(t): return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
def miles(n): return f"{round(n):,}".replace(",", ".")
def mm(n): return f"${f'{n / 1e6:,.1f}'.replace(',', '_').replace('.', ',').replace('_', '.').removesuffix(',0')} millones"
def valor(k, v): return f"{v:g} metros".replace(".", ",") if k == "metros" else mm(v) if k == "oferta" else f"${miles(v)}"
def cuenta(p):
    m3 = SUPERFICIE * p["metros"]; partidas = [("Edificación y adicionales", 1, "global", EDIFICACION), ("Excavación", m3, "m³", p["excavacion"]), ("Acero", KILOS, "kg", p["acero"])]
    costo = sum(c * u for _, c, _, u in partidas); return partidas, costo, p["oferta"] - costo
def queda(p):
    _, costo, gana = cuenta(p)
    return f"Construir cuesta {mm(costo)} y la oferta es de {mm(p['oferta'])}: " + (f"ganas {mm(gana)}." if gana > 0 else f"pierdes {mm(-gana)}." if gana else "no ganas ni pierdes.")

@contextlib.contextmanager
def base():
    b = sqlite3.connect(BASE, timeout=10); os.chmod(BASE, 0o600)
    try:
        with b:
            b.execute("CREATE TABLE IF NOT EXISTS presupuesto (hilo TEXT, version INTEGER, datos TEXT, cuando REAL, PRIMARY KEY (hilo, version))")
            b.execute("CREATE TABLE IF NOT EXISTS propuesta (hilo TEXT PRIMARY KEY, que TEXT, datos TEXT, cuando REAL)")
            b.execute("CREATE TABLE IF NOT EXISTS envio (clave TEXT PRIMARY KEY, hilo TEXT, estado TEXT, cuando REAL)")
            yield b
    finally: b.close()
def actual(hilo):
    with base() as b: x = b.execute("SELECT version, datos FROM presupuesto WHERE hilo = ? ORDER BY version DESC LIMIT 1", (hilo,)).fetchone()
    return (x[0], {**PARTE, **json.loads(x[1])}) if x else (1, dict(PARTE))
def proponer(hilo, que, datos):
    with base() as b: b.execute("INSERT OR REPLACE INTO propuesta VALUES (?, ?, ?, ?)", (hilo, que, json.dumps(datos, ensure_ascii=False), time.time()))
def tomar(hilo, borrar=True):
    """La propuesta pendiente. Al tomarla se borra en la misma operación: dos «sí» seguidos no la hacen dos veces."""
    with base() as b:
        x = b.execute(("DELETE FROM propuesta WHERE hilo = ? RETURNING que, datos, cuando") if borrar else "SELECT que, datos, cuando FROM propuesta WHERE hilo = ?", (hilo,)).fetchone()
    return (x[0], json.loads(x[1])) if x and time.time() - x[2] < VENCE else None

NUM = r"\$?\s*(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(mil(?! ?millones)\b|mil millones|millones|mm\b|%|por ciento)?"
def numero(n, unidad):
    n = float(n.replace(".", "").replace(",", ".")) if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n) else float(n.replace(",", "."))
    return n * {"mil": 1e3, "mil millones": 1e9, "millones": 1e6, "mm": 1e6}.get(unidad or "", 1)
CUAL = (("metros", r"profundidad|metros de (?:excavacion|profundidad)"), ("acero", r"acero|fierro"), ("excavacion", r"excavacion|excavar|m3|movimiento de tierra"), ("oferta", r"oferta|precio de venta|ofrecemos|cobr\w+"))
def cambios(texto, p):
    """{partida: valor nuevo}. Solo con una orden clara; una pregunta («¿y si sube…?») no cambia nada."""
    t = llano(texto).replace("m³", "m3")
    if not re.search(r"\b(cambia\w*|modifica\w*|sube\w*|baja\w*|pon\w*|deja\w*|actualiza\w*|ajusta\w*|corrige\w*)\b", t) or re.search(r"\b(y si|que pasa si|cuanto|por que)\b", t): return {}
    nuevos = {}
    for trozo in re.split(r"\s+y\s+(?!medio)|;|,\s+", t):
        k = next((k for k, patron in CUAL if re.search(rf"\b(?:{patron})\b", trozo)), None)
        if not k or k in nuevos: continue
        hallados = [m for m in re.finditer(NUM, trozo)]
        if not hallados: continue
        m = next((m for m in hallados if re.search(r"\b(a|en|son)\s*$", trozo[:m.start()])), hallados[-1])  # «de 2.200 a 2.500» es 2.500
        n = numero(m[1], m[2])
        if m[2] in ("%", "por ciento"): n = p[k] * (1 + (-n if re.search(r"\bbaj\w+", t) else n) / 100)
        elif re.search(r"\b(en)\s*$", trozo[:m.start()]) and re.search(r"\b(sub|baj)\w+", trozo): n = p[k] + (-n if re.search(r"\bbaj\w+", trozo) else n)
        elif k == "oferta" and n < 100_000: n *= 1e6  # «la oferta a 2.850»
        nuevos[k] = round(n, 1) if k == "metros" else round(n)
    return nuevos

def excel(p, version):
    """El presupuesto con fórmulas, para poder seguir cambiándolo en Excel. Se arma a mano: no hay biblioteca de Excel en este servicio."""
    e = html.escape; t = lambda r, s, x=0: f'<c r="{r}" s="{x}" t="inlineStr"><is><t>{e(s)}</t></is></c>'
    n = lambda r, v, x=2: f'<c r="{r}" s="{x}"><v>{v}</v></c>'; f = lambda r, q, v, x=2: f'<c r="{r}" s="{x}"><f>{q}</f><v>{v}</v></c>'
    partidas, costo, gana = cuenta(p)
    filas = [t("A1", f"Presupuesto Mirador, versión {version}", 1), t("A2", "Datos de ejemplo de la demo de Bunker. Valores en pesos, sin IVA."), "".join(t(f"{c}4", x, 1) for c, x in zip("ABCDE", ("Partida", "Cantidad", "Unidad", "Precio unitario", "Total")))]
    filas += [t(f"A{i}", a) + n(f"B{i}", c) + t(f"C{i}", u) + n(f"D{i}", v) + f(f"E{i}", f"B{i}*D{i}", c * v) for i, (a, c, u, v) in enumerate(partidas, 5)]
    filas += [t("A8", "Costo total", 1) + f("E8", "SUM(E5:E7)", costo, 3), t("A9", "Precio de la oferta") + n("E9", p["oferta"]), t("A10", "Resultado", 1) + f("E10", "E9-E8", gana, 3)]
    hoja = "".join(f'<row r="{i}">{x}</row>' for i, x in zip((1, 2, 4, 5, 6, 7, 8, 9, 10), filas))
    cab, ns, rel = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    s = io.BytesIO()
    with zipfile.ZipFile(s, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", cab + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
        z.writestr("_rels/.rels", cab + f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", cab + f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Presupuesto" sheetId="1" r:id="rId1"/></sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", cab + f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{rel}/styles" Target="styles.xml"/></Relationships>')
        z.writestr("xl/styles.xml", cab + f'<styleSheet xmlns="{ns}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="4"><xf/><xf fontId="1" applyFont="1"/><xf numFmtId="3" applyNumberFormat="1"/><xf numFmtId="3" fontId="1" applyNumberFormat="1" applyFont="1"/></cellXfs></styleSheet>')
        z.writestr("xl/worksheets/sheet1.xml", cab + f'<worksheet xmlns="{ns}"><cols><col min="1" max="1" width="30" customWidth="1"/><col min="2" max="5" width="18" customWidth="1"/></cols><sheetData>{hoja}</sheetData></worksheet>')
    return s.getvalue()
def planilla(p, version):
    return {"es": "document", "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "nombre": f"Presupuesto Mirador v{version}.xlsx", "leyenda": f"Presupuesto de Mirador, versión {version}. Datos de ejemplo.", "datos": excel(p, version)}

def borrador(texto, hilo):
    """(para, asunto, cuerpo, adjunta) o un texto con lo que falta. La dirección sale solo de lo que escribió la persona."""
    direcciones = list(dict.fromkeys(x.lower().rstrip(".") for x in re.findall(CORREO, texto)))
    if not direcciones: return "¿A qué correo lo mando? Escríbeme el pedido completo, por ejemplo: «manda un correo a nombre@empresa.cl con el presupuesto de Mirador»."
    if len(direcciones) > 1: return "Mando a una sola dirección por correo. ¿A cuál de ellas?"
    t = llano(texto); dicho = re.search(r"\b(?:diciendo(?:le)?(?: que)?|que diga(?: que)?|dile que|con el texto)\b[:\s]*(.+)", re.sub(CORREO, "", texto), re.S | re.I)
    version, p = actual(hilo); partidas, _, _ = cuenta(p)
    if dicho: cuerpo = dicho[1].strip(" «»\"'"); cuerpo = cuerpo[:1].upper() + cuerpo[1:]; asunto, adjunta = "Mensaje desde Bunker", "presupuesto" in t
    elif "presupuesto" in t or "mirador" in t:
        asunto, adjunta = f"Presupuesto de Mirador, versión {version}", True
        cuerpo = "Te comparto el presupuesto de Mirador.\n\n" + "\n".join(f"{n}: {mm(c * u)}" for n, c, _, u in partidas) + f"\n\n{queda(p)}\n\nVa adjunto en Excel."
    elif re.search(r"\b(t3|calendario|inmobiliaria|pago)\b", t):
        asunto, adjunta = "Edificio T3: calendario de pago", False
        cuerpo = "Recibimos su aviso de pagar los estados de pago del Edificio T3 a 75 días, en vez de 30. Con ese plazo no podemos sostener la caja de la obra.\n\nLes proponemos un calendario de pago a 45 días. ¿Podemos revisarlo esta semana?"
    else: return f"¿Qué quieres que diga el correo a {direcciones[0]}? Puedes escribirme: «manda un correo a {direcciones[0]} diciendo que…»."
    return direcciones[0], asunto, f"Hola:\n\n{cuerpo}\n\nAlba, asistente de Bunker", adjunta
PIE = "Correo de demostración: la empresa, las obras y los montos son de ejemplo."
def conexion():
    """(llave, remitente). Se lee en cada envío y la llave nunca se anota."""
    pares = dict(x.split("=", 1) for x in Path(os.environ["BUNKER_ACCIONES_RESEND_ARCHIVO"]).expanduser().read_text().splitlines() if "=" in x and not x.startswith("#"))
    llave, de = (next(v.strip().strip("'\"") for k, v in pares.items() if k.endswith(fin)) for fin in ("API_KEY", "FROM"))
    return llave, de if "<" in de else f"Alba, de Bunker <{de}>"
def remitente():
    try: return conexion()[1]
    except (KeyError, OSError, StopIteration): return None
def enviar(hilo, d):
    llave, de = conexion()
    cuerpo = {"from": de, "to": [d["para"]], "subject": d["asunto"], "text": f"{d['cuerpo']}\n\n{PIE}", "html": "".join(f"<p>{html.escape(x).replace(chr(10), '<br>')}</p>" for x in d["cuerpo"].split("\n\n")) + f'<p style="color:#667">{PIE}</p>'}
    if d["adjunta"]:
        import base64; cuerpo["attachments"] = [{"filename": f"Presupuesto Mirador v{d['version']}.xlsx", "content": base64.b64encode(excel(d["presupuesto"], d["version"])).decode()}]
    p = urllib.request.Request(RESEND, json.dumps(cuerpo).encode(), {"Authorization": f"Bearer {llave}", "Content-Type": "application/json", "User-Agent": "bunker", "Idempotency-Key": d["clave"]})
    with urllib.request.urlopen(p, timeout=15) as r: return json.load(r)["id"]

def hacer(hilo, que, d, autorizado):
    if que == "presupuesto":
        with base() as b:
            x = b.execute("SELECT max(version) FROM presupuesto WHERE hilo = ?", (hilo,)).fetchone()[0] or 1
            b.execute("INSERT INTO presupuesto VALUES (?, ?, ?, ?)", (hilo, x + 1, json.dumps(d), time.time()))
        return [f"Listo, cambié el presupuesto de Mirador. Es la versión {x + 1}. {queda(d)}", planilla(d, x + 1)]
    if not autorizado: return ["Desde esta conversación no puedo mandar correos. Puedes copiar el borrador y enviarlo tú."]
    with base() as b:
        if b.execute("SELECT count(*) FROM envio WHERE hilo = ? AND cuando > ?", (hilo, time.time() - 86400)).fetchone()[0] >= POR_DIA: return ["Ya llegué al máximo de correos por hoy. No lo mandé."]
        b.execute("INSERT INTO envio VALUES (?, ?, 'saliendo', ?)", (d["clave"], hilo, time.time()))
    try: enviar(hilo, d); estado, dice = "enviado", f"Listo, el correo salió hacia {d['para']}."
    except urllib.error.HTTPError as x: estado, dice = f"rechazado {x.code}", "El servicio de correo lo rechazó, así que no salió."
    except (KeyError, StopIteration, FileNotFoundError): estado, dice = "sin llave", "Todavía no tengo conectado el correo, así que no salió."
    except (OSError, ValueError): estado, dice = "no se sabe", "El servicio de correo no me respondió. No sé si salió: revísalo antes de pedirme otro."
    with base() as b: b.execute("UPDATE envio SET estado = ? WHERE clave = ?", (estado, d["clave"]))
    return [dice]

def atender(hilo, texto, autorizado=False):
    """None si no es una acción. Si lo es, la lista de textos y archivos para contestar."""
    t = re.sub(r"[^a-z0-9ñ@.%$, ]+", " ", llano(texto)).strip(" .,"); corto = re.sub(r"[^a-zñ ]", "", t).strip()
    corto = re.sub(r"\s+", " ", corto)
    if re.fullmatch(SI, corto): x = tomar(hilo); return hacer(hilo, *x, autorizado) if x else None
    if re.fullmatch(NO, corto): return ["Listo, no hice nada."] if tomar(hilo) else None
    tomar(hilo)  # habló de otra cosa: un «sí» que venga después ya no vale para lo que estaba pendiente
    if re.search(r"\b(correo|mail|email|e mail)\b|@", t) and re.search(r"\b(mand\w+|envi\w+|reenvi\w+)\b", t):
        if not autorizado: return None  # el borrador lo redacta cabeza.py; aquí solo se envía
        r = borrador(texto, hilo)
        if isinstance(r, str): return [r]
        para, asunto, cuerpo, adjunta = r; version, p = actual(hilo)
        vista = f"Este es el correo:\n\n*De:* {remitente() or 'sin correo conectado'}\n*Para:* {para}\n*Asunto:* {asunto}" + (f"\n*Adjunto:* Presupuesto Mirador v{version}.xlsx" if adjunta else "") + f"\n\n{cuerpo}\n\n{PIE}"
        proponer(hilo, "correo", {"para": para, "asunto": asunto, "cuerpo": cuerpo, "adjunta": adjunta, "version": version, "presupuesto": p, "clave": hashlib.sha256(f"{hilo}|{time.time_ns()}".encode()).hexdigest()})
        return [vista, "¿Lo mando? Responde *sí* o *no*."]
    version, p = actual(hilo)
    if nuevos := cambios(texto, p):
        for k, v in nuevos.items():
            if not LIMITE[k][0] <= v <= LIMITE[k][1]: return [f"{NOMBRE[k]}: {valor(k, v)} no parece correcto. ¿Me lo confirmas con el número completo?"]
        if re.search(r"\b(t3|colegio)\b", t): return ["Por ahora solo puedo cambiar el presupuesto de Mirador."]
        nuevos = {k: v for k, v in nuevos.items() if v != p[k]}
        if not nuevos: return ["El presupuesto ya está así. " + queda(p)]
        proponer(hilo, "presupuesto", {**p, **nuevos})
        return ["Cambiaría esto en Mirador:\n" + "\n".join(f"• {NOMBRE[k]}: de {valor(k, p[k])} a {valor(k, v)}" for k, v in nuevos.items()) + f"\n\nHoy: {queda(p)}\nQuedaría: {queda({**p, **nuevos})}\n\n¿Lo cambio? Responde *sí* o *no*."]
    if "presupuesto" in t:
        if re.search(r"\b(vuelve|deshaz|deshacer|restaura|reinicia|original)\b", t): proponer(hilo, "presupuesto", dict(PARTE)); return [f"Volvería al presupuesto original de Mirador. {queda(PARTE)}\n\n¿Lo cambio? Responde *sí* o *no*."]
        if not re.search(r"\b(t3|colegio)\b", t) and re.search(r"\b(manda\w*|dame|muestra\w*|pasa\w*|quiero|ver|excel|planilla)\b", t): return [f"Presupuesto de Mirador, versión {version}. {queda(p)}", planilla(p, version)]
    return None
