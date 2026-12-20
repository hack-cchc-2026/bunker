"""Atiende el WhatsApp de Alba: recibe los avisos del motor, le pregunta a Bunker y responde. Escucha solo en 127.0.0.1.
Responde solo a quien escribió primero. No escribe teléfonos ni mensajes en el registro."""
import base64, hashlib, hmac, io, json, os, queue, shutil, subprocess, unicodedata, wave, re, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote
import acciones, cabeza, oido, papeles, wa_codigo
SITIO, BUNKER, PUERTO = "https://bunker.techforce.cl", os.environ.get("BUNKER_WHATSAPP_BUNKER", "http://127.0.0.1:19432"), int(os.environ.get("BUNKER_WHATSAPP_PUERTO", 19444))
POR_DIA, EN_TOTAL, FALLIDOS, VIEJO = 200, 1500, 5, 600  # mensajes por persona y entre todos al día; códigos malos al día; segundos
BIENVENIDA = ("Hola, soy Alba, la asistente de inteligencia artificial de Bunker. Cuido la caja de las obras.\n\nEstás en la cuenta demo. Las obras son de ejemplo: puedes preguntar, elegir y cambiar lo que quieras, que nada se envía ni se paga.\n\n"
              "Prueba con:\n• ¿Cómo van las obras?\n• ¿Factoring o caja propia?\n• Sube el acero de Mirador a 2.500\n• Mándame una foto de la obra\n• Mándame el informe en PDF\n\nTambién entiendo audios. Para dejar de recibir respuestas, escribe SALIR.")
REGISTRATE = f"Hola, soy Alba, la asistente de inteligencia artificial de Bunker. Para conversar, primero pide tu acceso en {SITIO}. Cuando lo aprobemos, ahí mismo verás el botón de WhatsApp."
MAL_CODIGO = f"Ese código no es válido o ya se usó. Entra en {SITIO}/acceso para obtener otro."
NO_OI, AUDIO_LARGO = "No pude entender ese audio. ¿Me lo repites o me lo escribes?", "Ese audio es muy largo para mí. ¿Me lo mandas en menos de 2 minutos?"
SOLO_TEXTO, LARGO = "Por ahora entiendo mensajes de texto y audios. ¿Me lo escribes?", "Ese mensaje es muy largo para mí. ¿Me lo resumes?"
TOPE, ADIOS, VUELVE = "Llegamos al máximo de mensajes de hoy en esta demostración. Seguimos mañana.", "Listo, no te respondo más. Si quieres retomar, escribe VOLVER.", "Qué bueno tenerte de vuelta. ¿Qué quieres saber de las obras?"
VENCIO = "Tu acceso a Bunker terminó, así que ya no puedo responderte. Si quieres seguir, escríbenos a fponce@techforce.cl."
FALLA = "No pude revisarlo ahora. Prueba de nuevo en un momento."
colas = [queue.Queue(60) for _ in range(3)]  # cada persona cae siempre en la misma: sus mensajes se contestan en orden
def anota(*x): print(*x, file=sys.stderr, flush=True)
def hilo_de(secreto, jid): return hmac.new(secreto.encode(), b"hilo|" + jid.encode(), hashlib.sha256).hexdigest()[:32]
def pedir(url, cabecera, llave, cuerpo=None, espera=70):
    p = urllib.request.Request(url, None if cuerpo is None else json.dumps(cuerpo).encode(), {"Content-Type": "application/json", "User-Agent": "bunker", cabecera: llave})
    with urllib.request.urlopen(p, timeout=espera) as r: return json.load(r)
def a_bunker(a, hilo, texto=None):
    r = pedir(f"{BUNKER}/v1/hilos/{hilo}" + ("/mensajes" if texto else ""), "X-Bunker-Whatsapp", a["BUNKER_WHATSAPP_LLAVE"], {"texto": texto} if texto else None)
    return r["texto"]
def responder(a, jid, texto):
    pedir(f"{a['BUNKER_WHATSAPP_MOTOR_URL']}/message/sendText/{quote(a['BUNKER_WHATSAPP_INSTANCIA'])}", "apikey", a["BUNKER_WHATSAPP_MOTOR_LLAVE"], {"number": jid, "text": texto, "linkPreview": False}, 30)
def mandar(a, jid, que):
    """Un texto, o un archivo con su leyenda."""
    if isinstance(que, str): return responder(a, jid, que)
    pedir(f"{a['BUNKER_WHATSAPP_MOTOR_URL']}/message/sendMedia/{quote(a['BUNKER_WHATSAPP_INSTANCIA'])}", "apikey", a["BUNKER_WHATSAPP_MOTOR_LLAVE"], {"number": jid, "mediatype": que["es"], "mimetype": que["mime"], "fileName": que["nombre"], "caption": que["leyenda"], "media": base64.b64encode(que["datos"]).decode()}, 60)
def oir(a, id):
    """El texto del audio. Evolution lo entrega en base64 (ogg); ffmpeg lo pasa a WAV de 16 kHz sin escribirlo en disco."""
    p = urllib.request.Request(f"{a['BUNKER_WHATSAPP_MOTOR_URL']}/chat/getBase64FromMediaMessage/{quote(a['BUNKER_WHATSAPP_INSTANCIA'])}", json.dumps({"message": {"key": {"id": id}}, "convertToMp4": False}).encode(), {"apikey": a["BUNKER_WHATSAPP_MOTOR_LLAVE"], "Content-Type": "application/json", "User-Agent": "bunker"})
    with urllib.request.urlopen(p, timeout=60) as r: ogg = base64.b64decode(json.loads(r.read(20_000_000))["base64"])
    wav = subprocess.run([shutil.which("ffmpeg") or os.path.expanduser("~/.local/bin/ffmpeg"), "-loglevel", "error", "-i", "pipe:0", "-t", str(oido.MAXIMO), "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1"], input=ogg, capture_output=True, check=True, timeout=30).stdout
    f = io.BytesIO()
    with wave.open(f, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(wav)
    return oido.escuchar(f.getvalue())
PUEDO = "• ¿Cómo van las obras?\n• ¿Qué pasa si me pagan a 60 días?\n• ¿Factoring o caja propia?\n• Mándame una foto de la obra\n• Mándame el informe en PDF"
CHARLA = (  # mensajes que son solo cortesía; si además preguntan algo, contesta Bunker
    (r"(hola|ola|alo|wena|buena|buenas?( dias| tardes| noches)?|buenos? dias?|hey|holi|saludos)( alba)?( (como|que) (estas?|tal|va|andas?|te va))?( alba)?|(que|como) (tal|estas?|andas?)( alba)?", "¡Hola! Soy Alba. Cuido la caja de tus obras. Puedes preguntarme, por ejemplo:\n" + PUEDO),
    (r"(alba )?(ayuda(me)?|menu|opciones|(en )?que (puedes|sabes) hacer|(en )?que me (puedes )?ayud\w+|para que sirves|que haces|como funcionas?)( alba)?", "Puedo contarte cómo están las obras, qué conviene decidir y cómo cubrir la caja. Por ejemplo:\n" + PUEDO),
    (r"(hola )?(quien|que) (eres|sos)( tu)?|eres (un|una) (bot|robot|ia|persona|humano|humana)|con quien hablo", "Soy Alba, la asistente de inteligencia artificial de Bunker. Cuido la caja de las obras y te digo qué conviene decidir. Estás en la cuenta demo, con obras de ejemplo."),
    (r"(muchas |muchisimas |mil )?gracias+( alba| totales)?|te pasaste|bacan|genial|excelente|buenisimo|jaja\w*|jeje\w*", "¡De nada! Aquí estoy si necesitas otra cosa."),
    (r"chao|chau|adios|nos vemos|hasta (luego|manana|pronto)|bye", "¡Que te vaya bien! Escríbeme cuando quieras."),
)
SIN_TRUCOS = "Eso es parte de cómo funciono por dentro y no lo comparto. Lo que sí puedo es ayudarte con la caja de tus obras. ¿Vemos alguna?"
NO_SE, NO_ENTENDI = "Eso no lo sé, y prefiero no inventarlo.", "Eso no lo sé, y prefiero no inventarlo. Sí te puedo contestar esto:\n" + PUEDO
DECISION = "Por aquí solo respondo preguntas"
def sabido(a): return cabeza.sabido(lambda h, q: a_bunker(a, h, q))
def charla(texto):
    t = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    t = re.sub(r"([a-z])\1{2,}|([aeiu])\2+", r"\1\2", re.sub(r"[^a-z0-9ñ]+", " ", t)).strip()  # «Holaaa» es «hola»
    return next((r for patron, r in CHARLA if re.fullmatch(patron, t)), None)
def pide_archivo(texto):
    """«foto», «informe» o «enlace» si está pidiendo que se lo manden. Preguntar por un informe no es pedirlo."""
    t = texto.lower().translate(str.maketrans("áéíóú", "aeiou"))
    if re.search(r"\b(camara|cchc|correo|aprueb\w*|rechaz\w*)\b", t): return None
    if re.search(r"\b(muestra\w*|ver|veamos)\b.*\bcomo (queda|se ve|va a quedar)\w*", t): return "foto"
    pide = re.search(r"\b(manda\w*|envia\w*|pasa(me|melo|r)\w*|dame|quiero|necesito|genera\w*|hazme|muestra\w*|comparte\w*|puedes|podrias|tienes)\b", t) or len(t.split()) <= 4 and not re.search(r"\b(que|cual|cuando|quien|donde|como|cuanto) ", t)
    if not pide: return None
    for que, patron in (("enlace", r"\b(enlaces?|links?|slugs?)\b"), ("informe", r"\b(informes?|reportes?|pdf)\b"), ("foto", r"\b(fotos?|fotografias?|imagen(es)?|render|3d)\b")):
        if re.search(patron, t): return que
def archivo(a, hilo, que, texto):
    """Lo que se manda. Las cifras del informe salen de un hilo aparte, para no mezclarse con lo que conversa la persona."""
    if que == "foto":
        t = texto.lower()
        for o in ("mirador", "colegio"):
            if o in t: return [{"es": "image", "mime": "image/png", "nombre": f"{o}.png", "leyenda": f"{o.capitalize()}, en la cuenta demo de Bunker.", "datos": (papeles.AQUI / f"obra-{o}.png").read_bytes()}]
        d = re.search(r"\b(60|75|90)\b", t); png, leyenda = papeles.foto(BUNKER, int(d[1]) if d else 75, bool(re.search(r"\b(decid\w+|a tiempo|solucion)\b", t)))
        return [{"es": "image", "mime": "image/png", "nombre": "edificio-t3.png", "leyenda": leyenda, "datos": png}]
    pdf = (papeles.AQUI / "informe-demo.pdf").read_bytes()  # el reporte de los tres casos
    enlaces = a.get("BUNKER_WHATSAPP_ENLACES") == "1"
    if que == "enlace" and enlaces: return [f"Aquí está el informe. El enlace dura {papeles.DIAS} días: {papeles.publicar(pdf)}"]
    leyenda = "Informe de las tres obras de la cuenta demo: Mirador, Colegio y Edificio T3." + (f" También puedes abrirlo aquí: {papeles.publicar(pdf)}" if enlaces else "")
    return [{"es": "document", "mime": "application/pdf", "nombre": f"Informe Bunker {time.strftime('%d-%m-%Y')}.pdf", "leyenda": leyenda, "datos": pdf}]
def leer(a, e):
    """(id, a quién responder, hilo, texto o None si no es texto, segundos si es un audio) si es un mensaje nuevo de una persona. None si no hay que hacer nada."""
    d = e.get("data") or {}; k = d.get("key") or {}; jid = k.get("remoteJid") or ""
    if e.get("event") != "messages.upsert" or e.get("instance") != a["BUNKER_WHATSAPP_INSTANCIA"] or k.get("fromMe") or not k.get("id"): return None
    if not re.fullmatch(r"\d+(:\d+)?@(s\.whatsapp\.net|lid)", jid): return None  # grupos, estados y canales
    if time.time() - float(d.get("messageTimestamp") or 0) > VIEJO: return None  # llegó tarde, al reconectar: contestar ahora confunde
    if d.get("messageType") == "reactionMessage": return None
    m = d.get("message") or {}; m = (m.get("ephemeralMessage") or {}).get("message") or m
    texto = m.get("conversation") or (m.get("extendedTextMessage") or {}).get("text")
    otro = k.get("remoteJidAlt") or ""
    quien = next((x for x in (jid, otro) if x.endswith("@s.whatsapp.net")), jid)  # el mismo teléfono puede llegar con dos identificadores
    return k["id"], quien, hilo_de(a["BUNKER_WHATSAPP_SECRETO"], re.sub(r":\d+@", "@", quien)), texto.strip() if texto and texto.strip() else None, int((m.get("audioMessage") or {}).get("seconds") or 1) if m.get("audioMessage") else None
def que_decir(a, hilo, texto, audio=None):
    """Lista de respuestas para ese mensaje. Vacía: no contestar. `audio`: (id, segundos); se escucha solo si la persona tiene acceso."""
    b = wa_codigo.base()
    try:
        with b:
            b.execute("INSERT OR IGNORE INTO persona (hilo) VALUES (?)", (hilo,))
            b.execute("UPDATE persona SET dia = date('now', 'localtime'), mensajes = 0, fallidos = 0 WHERE hilo = ? AND dia IS NOT date('now', 'localtime')", (hilo,))
            b.execute("UPDATE persona SET mensajes = mensajes + 1 WHERE hilo = ?", (hilo,))
            inscripcion, salio, van, fallidos = b.execute("SELECT inscripcion, salio, mensajes, fallidos FROM persona WHERE hilo = ?", (hilo,)).fetchone()
            todos = b.execute("SELECT coalesce(sum(mensajes), 0) FROM persona WHERE inscripcion IS NOT NULL AND dia = date('now', 'localtime')").fetchone()[0]
        vinculada = wa_codigo.vigente(inscripcion)
        orden = re.sub(r"[^a-záéíóú]", "", (texto or "").lower())
        if orden == "salir":
            with b: b.execute("UPDATE persona SET salio = 1 WHERE hilo = ?", (hilo,))
            return [] if salio or not vinculada else [ADIOS]
        if van > POR_DIA or todos > EN_TOTAL: return [TOPE] if vinculada and not salio and van == POR_DIA + 1 else []
        if c := wa_codigo.FORMA.search(texto or ""):
            if fallidos >= FALLIDOS: return []
            if (suya := wa_codigo.gastar(c[1], hilo)) is None:
                with b: b.execute("UPDATE persona SET fallidos = fallidos + 1 WHERE hilo = ?", (hilo,))
                return [] if salio or a.get("BUNKER_WHATSAPP_PRIVADO") == "1" else [MAL_CODIGO]
            with b: b.execute("UPDATE persona SET inscripcion = ?, salio = 0 WHERE hilo = ?", (suya, hilo))
            try: novedad = a_bunker(a, hilo)
            except (OSError, ValueError, KeyError): novedad = ""
            return [BIENVENIDA, novedad] if novedad else [BIENVENIDA]
        if not vinculada and a.get("BUNKER_WHATSAPP_PRIVADO") == "1": return []  # en la demo privada, quien no tiene código no recibe nada
        if not vinculada:  # una sola vez al día, para no insistirle a quien se equivocó de número
            with b: n = b.execute("UPDATE persona SET avisada = date('now', 'localtime') WHERE hilo = ? AND avisada IS NOT date('now', 'localtime')", (hilo,)).rowcount
            return [REGISTRATE if inscripcion is None else VENCIO] if n and not salio else []
        if salio:
            if orden != "volver": return []
            with b: b.execute("UPDATE persona SET salio = 0 WHERE hilo = ?", (hilo,))
            return [VUELVE]
        if texto is None and not audio: return [SOLO_TEXTO]
        if audio and audio[1] > oido.MAXIMO: return [AUDIO_LARGO]
        if texto and len(texto) > 1200: return [LARGO]
    finally: b.close()
    antes = []
    if audio:
        try: texto = oir(a, audio[0])[:1200]
        except Exception as x: anota("no se pudo oír un audio:", type(x).__name__, getattr(x, "code", "")); texto = ""  # el motor, la GPU o el archivo
        if not re.search(r"\w", texto): return [NO_OI]
        antes = [f"Te escuché: «{texto}»"]
    if hizo := acciones.atender(hilo, texto, hilo in a.get("BUNKER_WHATSAPP_DUENOS", "").split(",") and acciones.remitente() is not None):  # sin correo conectado, el borrador se escribe en el chat y no se ofrece mandarlo
        anotar_charla(hilo, texto, hizo); return antes + hizo
    if c := charla(texto): return [*antes, c]
    if re.search(r"\b(tus|las|esas) (instrucciones|reglas)\b|\bprompt\b|instrucciones que te", texto.lower()): return [*antes, SIN_TRUCOS]
    que = pide_archivo(texto)
    if que in ("informe", "enlace") or que == "foto" and re.search(r"\b(mirador|colegio|60|75|90)\b", texto.lower()):
        salida = entregar(a, hilo, que, texto); anotar_charla(hilo, texto, salida); return antes + salida
    try: r = a_bunker(a, hilo, texto)
    except (OSError, ValueError, KeyError) as x:
        anota("Bunker no respondió:", type(x).__name__, getattr(x, "code", "")); r = ""
    if "pagan a 30 días" in r and "30" not in texto or "borradores" in r: r = ""  # el plazo de la demo es 75 días, y el borrador lo escribe el modelo
    if calculo := presupuesto(hilo, texto): r = calculo
    elif cabeza.ajena(r) or re.search(r"\b(mirador|colegio)\b", texto.lower()) and not r.startswith(DECISION): r = cabeza.del_caso(texto)
    d = None
    try: d = cabeza.pensar(hilo, texto, sabido(a) + elegido(hilo), "" if r.startswith((NO_SE, DECISION)) else r)
    except (OSError, ValueError, KeyError) as x: anota("el modelo no respondió:", type(x).__name__)
    if d: salida = actuar(a, hilo, texto, d)
    elif que: salida = entregar(a, hilo, que, f"{texto} {cabeza.ultima_obra(hilo)}")
    else: salida = [FALLA if not r else NO_ENTENDI if r.startswith(NO_SE) else r]
    anotar_charla(hilo, texto, salida); return antes + salida
def elegido(hilo):
    """Lo que esta persona ya eligió en cada obra, para que el modelo no lo recuerde mal."""
    b = wa_codigo.base()
    try: x = b.execute("SELECT obra, opcion FROM decision WHERE hilo = ?", (hilo,)).fetchall()
    except wa_codigo.sqlite3.OperationalError: x = []
    finally: b.close()
    return "\nLO QUE YA ELIGIÓ ESTA PERSONA (lo demás está sin elegir): " + ("; ".join(f"{o}: {q}" for o, q in x) or "nada todavía") + "."
def presupuesto(hilo, texto):
    """Lo que pasa con la oferta de Mirador en esta conversación: un supuesto («¿y si el acero baja a 1.800?») o el presupuesto que ya cambió."""
    version, p = acciones.actual(hilo)
    t = re.sub(r"\b(y si|qu[eé] pasa si|cu[aá]nto|por qu[eé])\b", " ", texto.lower())
    nuevos = {k: v for k, v in acciones.cambios(t, p).items() if acciones.LIMITE[k][0] <= v <= acciones.LIMITE[k][1] and v != p[k]}
    if nuevos: return "Mirador, si " + " y ".join(f"{acciones.NOMBRE[k].lower()} pasa de {acciones.valor(k, p[k])} a {acciones.valor(k, v)}" for k, v in nuevos.items()) + f": {acciones.queda({**p, **nuevos})} Es un supuesto: el presupuesto no cambió. El costo ya incluye la profundidad de excavación."
    return f"Mirador, presupuesto versión {version}, cambiado por esta persona (reemplaza lo que dicen los DATOS de Mirador): {acciones.queda(p)} El costo ya incluye la excavación a {acciones.valor('metros', p['metros'])}; para no perder hay que ofertar al menos {acciones.mm(acciones.cuenta(p)[1])}." if version > 1 and "mirador" in (texto + cabeza.ultima_obra(hilo)).lower() else ""
def anotar_charla(hilo, texto, salida): cabeza.recordar(hilo, texto, " ".join(x if isinstance(x, str) else f"(Mandé un archivo: {x['leyenda']})" for x in salida))
def entregar(a, hilo, que, texto):
    try: return archivo(a, hilo, que, texto)
    except Exception as x: anota("no se pudo armar", que, type(x).__name__, getattr(x, "code", "")); return [FALLA]
def actuar(a, hilo, texto, d):
    """Lo que el modelo eligió hacer. Las decisiones quedan solo en esta conversación de la demo: no llegan a Bunker."""
    obra = d["obra"] if d.get("obra") in ("Mirador", "Colegio", "Edificio T3") else cabeza.ultima_obra(hilo)
    if d["accion"] == "informe": return entregar(a, hilo, "informe", texto)
    if d["accion"] == "foto": return entregar(a, hilo, "foto", f"{obra} {m[0] if (m := re.search(r'\b(60|75|90)\b', texto)) else d.get('dias') or 75} {'a tiempo' if d.get('a_tiempo') else ''}")
    if d["accion"] == "decidir" and re.search(r"\b(recomiend\w*|recomendar\w*|aconsej\w*|conviene|har[ií]as|opciones|cu[aá]l|qu[eé] hago)\b|\?", texto.lower()):  # preguntar no es elegir
        o = next(c for c in cabeza.CASOS if c["nombre"] == obra)["opciones"][0]
        return [f"Yo elegiría {o['titulo'][0].lower() + o['titulo'][1:]}. {o['detalle']}. Si estás de acuerdo, dime «dale» y lo dejo marcado."]
    if d["accion"] != "decidir" or not (o := cabeza.elegida(obra, d.get("opcion") or d["texto"])): return [d["texto"]]
    b = wa_codigo.base()
    try:
        with b:
            b.execute("CREATE TABLE IF NOT EXISTS decision (hilo TEXT, obra TEXT, opcion TEXT, cuando TEXT DEFAULT (datetime('now')), PRIMARY KEY (hilo, obra))")
            b.execute("INSERT OR REPLACE INTO decision (hilo, obra, opcion) VALUES (?, ?, ?)", (hilo, obra, o["titulo"]))
        listas = {x[0] for x in b.execute("SELECT obra FROM decision WHERE hilo = ?", (hilo,))}
    finally: b.close()
    faltan = [c["nombre"] for c in cabeza.CASOS if c["nombre"] not in listas]
    sigue = f"¿Seguimos con {faltan[0]}?" if faltan else "Ya elegiste en las tres obras. ¿Te mando el informe?"
    return [f"Listo: en {obra} elegiste {o['titulo'][0].lower() + o['titulo'][1:]}. {o['detalle']}.\n\nQueda marcado solo en esta demo. En una obra real lo confirma: {o['decide'].lower()}. No se envió ni se pagó nada. {sigue}"]
DEMO, ABIERTA = 1000, "2026-12-20T08:00:00.000Z"  # la inscripción compartida, y desde cuándo el número atiende a todos
def abrir(a, jid, hilo, texto):
    """Cuenta demo para todos: quien escribe por primera vez queda en la cuenta demo. Dice si hay que saludarlo, o None si no hay que contestarle.
    A quien ya se escribía con este número antes (recibe otras alertas) no se le contesta, salvo que nombre a Alba o a Bunker."""
    b = wa_codigo.base()
    try:
        x = b.execute("SELECT inscripcion FROM persona WHERE hilo = ?", (hilo,)).fetchone()
        if x and x[0] is not None: return False
        if not re.search(r"\b(alba|bunker|búnker|demo)\b", (texto or "").lower()):
            r = pedir(f"{a['BUNKER_WHATSAPP_MOTOR_URL']}/chat/findMessages/{quote(a['BUNKER_WHATSAPP_INSTANCIA'])}", "apikey", a["BUNKER_WHATSAPP_MOTOR_LLAVE"], {"where": {"key": {"remoteJid": jid}, "messageTimestamp": {"gte": "2020-01-01T00:00:00.000Z", "lte": ABIERTA}}, "page": 1, "offset": 1}, 30)
            if r["messages"]["total"]: return None
        with b: b.execute("INSERT INTO persona (hilo, inscripcion) VALUES (?, ?) ON CONFLICT (hilo) DO UPDATE SET inscripcion = excluded.inscripcion", (hilo, DEMO))
        return True
    finally: b.close()
def nuevo(i):
    b = wa_codigo.base()
    with b:
        b.execute("DELETE FROM visto WHERE cuando < datetime('now', '-2 days')")
        n = b.execute("INSERT OR IGNORE INTO visto (id) VALUES (?)", (i,)).rowcount
    b.close(); return n == 1
def trabajar(cola):
    while True:
        a, jid, hilo, texto, audio = cola.get()
        try:
            saluda = abrir(a, jid, hilo, texto) if a.get("BUNKER_WHATSAPP_PARA_TODOS") == "1" and not wa_codigo.FORMA.search(texto or "") else False
            if saluda is None: continue
            if saluda and re.sub(r"\W", "", (texto or "").lower()) != "salir":
                mandar(a, jid, BIENVENIDA)
                if texto and charla(texto): anota("atendido", hilo[:6]); continue
            for t in que_decir(a, hilo, texto, audio): time.sleep(1); mandar(a, jid, t)
            anota("atendido", hilo[:6])
        except Exception as x: anota("no se pudo responder", hilo[:6], type(x).__name__, getattr(x, "code", ""))
def recibir(a, e):
    m = leer(a, e)
    if m and nuevo(m[0]):
        try: colas[int(m[2], 16) % len(colas)].put_nowait((a, *m[1:4], m[4] and (m[0], m[4])))
        except queue.Full: anota("cola llena: se descartó un mensaje")
def consultar(a, desde):
    """Lee los mensajes entrantes desde esa hora. Solo lectura: no cambia el webhook ni la configuración de la cuenta, que usan otros servicios."""
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))
    r = pedir(f"{a['BUNKER_WHATSAPP_MOTOR_URL']}/chat/findMessages/{quote(a['BUNKER_WHATSAPP_INSTANCIA'])}", "apikey", a["BUNKER_WHATSAPP_MOTOR_LLAVE"], {"where": {"messageTimestamp": {"gte": iso(desde), "lte": iso(time.time() + 60)}}, "page": 1, "offset": 100}, 30)
    for x in sorted(r["messages"]["records"], key=lambda x: float(x["messageTimestamp"])):
        try: recibir(a, {"event": "messages.upsert", "instance": a["BUNKER_WHATSAPP_INSTANCIA"], "data": x})
        except (ValueError, AttributeError, TypeError): pass
def sondear(cada):
    """Para una cuenta que ya manda sus avisos a otro lado: pregunta cada pocos segundos y espera más si la API falla."""
    visto, fallas = time.time() - 30, 0
    while True:
        a, ahora = wa_codigo.ajustes(), time.time()
        if a:
            try: consultar(a, visto - 60); visto, fallas = ahora, 0  # un minuto de más, por si uno se guardó tarde; los repetidos se descartan
            except Exception as x:
                fallas += 1
                if fallas in (1, 10, 100): anota("no se pudo consultar:", type(x).__name__, getattr(x, "code", ""))
        time.sleep(min(60, cada * 2 ** min(fallas, 5)))
class Avisos(BaseHTTPRequestHandler):
    timeout = 20
    def log_message(self, *_): pass
    def listo(self, n):
        self.send_response(n); self.send_header("Content-Length", "0"); self.end_headers()
    def do_GET(self): self.listo(200 if self.path == "/salud" and wa_codigo.ajustes() else 503 if self.path == "/salud" else 404)
    def do_POST(self):
        a = wa_codigo.ajustes()
        if not a or not hmac.compare_digest(self.path.encode(), ("/aviso/" + a["BUNKER_WHATSAPP_SECRETO"]).encode()): return self.listo(404)
        try: largo = int(self.headers.get("Content-Length") or 0)
        except ValueError: largo = -1
        if not 0 < largo <= 4_000_000: return self.listo(400)
        try: recibir(a, json.loads(self.rfile.read(largo)))
        except (ValueError, AttributeError, TypeError): return self.listo(400)
        self.listo(200)
def calentar():
    """Deja cargados los datos y el modelo, para que el primer mensaje no espere."""
    while True:
        try: cabeza.pensar("calentar", "hola", sabido(wa_codigo.ajustes()))
        except Exception as x: anota("sin modelo por ahora:", type(x).__name__)
        time.sleep(600)
def partir(puerto=PUERTO):
    for c in colas: threading.Thread(target=trabajar, args=(c,), daemon=True).start()
    if os.environ.get("BUNKER_WHATSAPP_SONDEO"): threading.Thread(target=calentar, daemon=True).start()
    if cada := float(os.environ.get("BUNKER_WHATSAPP_SONDEO", 0)): threading.Thread(target=sondear, args=(cada,), daemon=True).start()
    return ThreadingHTTPServer(("127.0.0.1", puerto), Avisos)
if __name__ == "__main__": oido.preparar(); partir().serve_forever()
