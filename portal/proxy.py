"""Puerta pública de la demo de Bunker: pantalla de ingreso con cuenta demo; reenvía a la demo (19412) y a su mockup (19004). No modifica la demo."""
import hashlib, hmac, html, http.client, json, posixpath, re, secrets, sqlite3, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlencode, parse_qs, unquote, urlsplit
AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
from cifrado import abrir, cerrar, huella
import entrante, google_ingreso, google_prueba, conexion, agentes_api
USUARIO, CLAVE, SECRETO = "demo", (AQUI / "clave").read_text().strip(), (AQUI / "secreto").read_bytes()
# El usuario «estatal» ve otra demo: la de las cinco obras del Estado. Cada sesión queda atada a su usuario.
CUENTAS = {USUARIO: (CLAVE, 19432, "/home"), "estatal": ((AQUI / "clave-estatal").read_text().strip(), 19434, "/home#/obras-estado")}
LETRAS = {"/barlow-400.woff2", "/barlow-600.woff2", "/barlow-condensed-700.woff2"}
ICONO = b'<link rel="icon" href="/estatico/favicon.svg?v=1">'  # reemplaza el ícono vacío de cada página, también en las de la aplicación
PUBLICOS = {"/portada.jpg": ("portada.jpg", "image/jpeg"), "/estatico/favicon.svg": ("estatico/favicon.svg", "image/svg+xml"), "/estatico/enlaces.js": ("estatico/enlaces.js", "text/javascript; charset=utf-8"), "/favicon.ico": ("estatico/favicon.ico", "image/x-icon"), "/apple-touch-icon.png": ("estatico/apple-touch-icon.png", "image/png"), **{f"/estatico/{x}": (f"estatico/{x}", "text/javascript; charset=utf-8") for x in ("three.module.min.js", "three.core.min.js", "portada3d.js", "menu.js", "alba.js")}, "/estatico/LICENSE": ("estatico/LICENSE", "text/plain; charset=utf-8")}
DURA = 12 * 3600
BASE, candado, ultimos = AQUI / "espera.sqlite3", threading.Lock(), []
with sqlite3.connect(BASE) as b: b.execute("CREATE TABLE IF NOT EXISTS espera (id INTEGER PRIMARY KEY, creado TEXT DEFAULT (datetime('now')), empresa TEXT, nombre TEXT, correo TEXT, huella TEXT UNIQUE)")
with sqlite3.connect(BASE) as b:
    if "enviado" not in [c[1] for c in b.execute("PRAGMA table_info(espera)")]: b.execute("ALTER TABLE espera ADD COLUMN enviado TEXT")
with sqlite3.connect(BASE) as b:
    if "tipo" not in [c[1] for c in b.execute("PRAGMA table_info(espera)")]: b.execute("ALTER TABLE espera ADD COLUMN tipo TEXT NOT NULL DEFAULT ''")
with sqlite3.connect(BASE) as b:
    if "gracias" not in [c[1] for c in b.execute("PRAGMA table_info(espera)")]: b.execute("ALTER TABLE espera ADD COLUMN gracias TEXT")
with sqlite3.connect(BASE) as b:
    for c, t in (("estado", "TEXT NOT NULL DEFAULT 'pendiente'"), ("hasta", "INTEGER"), ("acceso", "TEXT"), ("verificado", "TEXT")):  # hasta: fin de los 30 días; acceso: id del correo con el enlace
        if c not in [x[1] for x in b.execute("PRAGMA table_info(espera)")]: b.execute(f"ALTER TABLE espera ADD COLUMN {c} {t}")
    b.execute("CREATE TABLE IF NOT EXISTS codigo (huella TEXT PRIMARY KEY, marca TEXT, vence INTEGER, intentos INTEGER, ultimo INTEGER, hora INTEGER, cuantos INTEGER)")
DIAS, MINUTOS, INTENTOS = 30, 10, 5
TIPOS = ("Constructora", "Inmobiliaria", "Contratista o subcontratista", "Proveedor de materiales o servicios", "Banco, factoring o aseguradora", "Otro")
hay_nuevos, SITIO = threading.Event(), "bunker.techforce.cl"
LLAVE_CORREO, FILTRO = AQUI / "resend.env", AQUI / "turnstile.json"
VERSION = hashlib.sha256(b"".join((AQUI / "estatico" / x).read_bytes() for x in ("portada3d.js", "menu.js", "alba.js"))).hexdigest()[:10]  # así nadie queda con un archivo viejo
def filtro(): return json.loads(FILTRO.read_text()) if FILTRO.exists() else None
def humano(token, ip):
    """Pregunta a Cloudflare si quien llenó el formulario pasó el filtro. Si no se puede comprobar, no se acepta."""
    if not 0 < len(token) <= 2048: return False
    try:
        with urllib.request.urlopen("https://challenges.cloudflare.com/turnstile/v0/siteverify", urlencode({"secret": filtro()["secret"], "response": token, "remoteip": ip}).encode(), timeout=10) as x: v = json.load(x)
    except (OSError, ValueError): return False
    return v.get("success") is True and v.get("action") == "lista_espera" and v.get("hostname") in (SITIO, "hackcchc.techforce.cl")
def agradecer():
    """Correo de confirmación a quien se inscribió. Texto aprobado por Francisco el 20-12-2026."""
    with sqlite3.connect(BASE) as b: filas = b.execute("SELECT id, creado, empresa, nombre, correo FROM espera WHERE gracias IS NULL ORDER BY id LIMIT 20").fetchall()
    if not filas: return
    llave = re.search(r"^RESEND_BUNKER_API_KEY=(\S+)", LLAVE_CORREO.read_text(), re.M)[1]
    raro = lambda t: re.search(r"://|www\.|[@/<>]|\w\.[a-z]{2,}", t, re.I)  # que nadie use el formulario para mandar enlaces a otros
    for n, creado, *datos in filas:
        empresa, nombre, correo = map(abrir, datos)
        saludo, cual = "Hola:" if raro(nombre) else f"Hola, {nombre}:", "tu empresa" if raro(empresa) else empresa
        lineas = [saludo, f"Recibimos la solicitud de {cual} para usar Bunker gratis por {DIAS} días.", "La revisaremos y te escribiremos a este correo con tu enlace de acceso.", "Si quieres contarnos algo de tus obras, responde este mensaje."]
        cuerpo = "".join(f"<p>{html.escape(x)}</p>" for x in lineas) + f'<p>Equipo Bunker<br><a href="https://{SITIO}">{SITIO}</a></p>'
        p = urllib.request.Request("https://api.resend.com/emails", json.dumps({"from": "Alba de Bunker <alba@techforce.cl>", "to": [correo], "reply_to": "fponce@techforce.cl", "subject": "Recibimos tu solicitud de acceso a Bunker", "html": cuerpo}).encode(),
            {"Authorization": f"Bearer {llave}", "Content-Type": "application/json", "User-Agent": "bunker/1", "Idempotency-Key": f"bunker-gracias-{n}-{hashlib.sha256((creado + correo).encode()).hexdigest()[:16]}"})
        try:
            with urllib.request.urlopen(p, timeout=20) as x: i = json.load(x)["id"]
        except urllib.error.HTTPError as e:
            if e.code != 422: raise
            i = "rechazado"  # dirección que Resend no acepta: no se reintenta
        with sqlite3.connect(BASE) as b: b.execute("UPDATE espera SET gracias = ? WHERE id = ?", (i, n))
        print("gracias", n, i, file=sys.stderr, flush=True); time.sleep(.6)
def avisar():
    """Manda un correo por cada inscripción. Si falla, queda pendiente y se reintenta cada 5 minutos."""
    while True:
        try:
            with sqlite3.connect(BASE) as b: filas, total = b.execute("SELECT id, datetime(creado, 'localtime'), creado, empresa, nombre, correo, tipo FROM espera WHERE enviado IS NULL AND verificado IS NOT NULL ORDER BY id LIMIT 20").fetchall(), b.execute("SELECT count(*) FROM espera WHERE verificado IS NOT NULL").fetchone()[0]
            if filas:
                llave = re.search(r"^RESEND_BUNKER_API_KEY=(\S+)", LLAVE_CORREO.read_text(), re.M)[1]
                para = (AQUI / "destinatarios").read_text().split()
            for n, creado, crudo, *datos in filas:
                datos = [*map(abrir, datos[:3]), datos[3]]
                e, q, c, tipo = map(html.escape, datos)
                cuerpo = f'<p>Una empresa pide usar <a href="https://{SITIO}">Bunker</a> gratis por {DIAS} días.</p><p><b>Empresa:</b> {e}<br><b>Tipo:</b> {tipo}<br><b>Nombre:</b> {q}<br><b>Correo:</b> <a href="mailto:{c}">{c}</a> (confirmado)<br><b>Fecha:</b> {creado}</p><p><a href="https://{SITIO}/aprobar?p={n}.{sello('aprobar', n, crudo)}">Revisar y aprobar</a></p><p>Inscripciones en total: {total}. Si respondes este correo, le escribes a esa persona.</p>'
                p = urllib.request.Request("https://api.resend.com/emails", json.dumps({"from": "Alba de Bunker <alba@techforce.cl>", "to": para, "reply_to": datos[2], "subject": f"Aprobar acceso a Bunker: {datos[0]} ({datos[3]})", "html": cuerpo}).encode(),
                    {"Authorization": f"Bearer {llave}", "Content-Type": "application/json", "User-Agent": "bunker/1", "Idempotency-Key": f"bunker-espera-{n}-{hashlib.sha256((creado + datos[2]).encode()).hexdigest()[:16]}"})
                with urllib.request.urlopen(p, timeout=20) as x: i = json.load(x)["id"]
                with sqlite3.connect(BASE) as b: b.execute("UPDATE espera SET enviado = ? WHERE id = ?", (i, n))
                print("aviso enviado", n, i, file=sys.stderr, flush=True); time.sleep(.6)
            dar_acceso(); olvidar()
        except urllib.error.HTTPError as e: print("aviso pendiente: Resend respondió", e.code, file=sys.stderr, flush=True)
        except Exception as e: print("aviso pendiente:", type(e).__name__, file=sys.stderr, flush=True)
        hay_nuevos.wait(300); hay_nuevos.clear()
def firma(vence, usuario=USUARIO): return hmac.new(SECRETO, f"{'' if usuario == USUARIO else usuario + '|'}{CUENTAS[usuario][0]}|{vence}".encode(), hashlib.sha256).hexdigest()
# Quien se inscribe recibe un pase solo para «Crear obra» y la simulación de ejemplo: no ve a Alba, los correos ni el resto de la demo.
PASE = re.compile(r"/(?:crear-obra(?:-escena|-programa)?\.(?:html|css|js)|plano-ejemplo\.png|gantt-ejemplo\.xlsx|obra3d(?:-[a-z0-9-]+)?\.(?:html|css|js|json)|obra3d/three\.(?:module|core)\.min\.js|(?:estilo|mando|ajustes|barra|obsidiana)\.css|(?:barra|simulacion)\.js|[a-z0-9-]+\.woff2)")
def sello(uso, n, creado): return hmac.new(SECRETO, f"{uso}|{n}|{creado}".encode(), hashlib.sha256).hexdigest()
def inscrito(uso, ficha):
    """La inscripción de un enlace «id.sello», o None si el sello no calza."""
    n, _, f = (ficha or "").partition(".")
    if not re.fullmatch(r"[0-9]{1,9}", n): return None
    with sqlite3.connect(BASE) as b: x = b.execute("SELECT id, creado, empresa, nombre, correo, tipo, estado, hasta FROM espera WHERE id = ?", (int(n),)).fetchone()
    return x if x and hmac.compare_digest(f.encode(), sello(uso, x[0], x[1]).encode()) else None
def vigente(x): return bool(x) and x[6] == "aprobada" and (x[7] or 0) > time.time()
def pase_obra(cabecera):
    """Se mira en la base en cada pedido: al vencer los 30 días o quitar el acceso, deja de servir."""
    try: return vigente(inscrito("acceso", SimpleCookie(cabecera or "")["bunker_obra"].value))
    except (KeyError, CookieError): return False
def pase_id(cabecera):
    """El id del inscrito con acceso vigente según la cookie bunker_obra, o None. La sesión demo nunca cuenta."""
    try: x = inscrito("acceso", SimpleCookie(cabecera or "")["bunker_obra"].value)
    except (KeyError, CookieError): return None
    return f"{x[0]}:{x[1]}" if vigente(x) else None  # id y alta: si el id se reutiliza, el dueño nuevo no hereda lo del anterior
def activa(i):
    """Vuelve a leer la inscripción en cada uso (se verifican id y alta): al vencer, quitar el acceso o reutilizarse el id, se corta."""
    n, _, creado = i.partition(":") if isinstance(i, str) else ("", "", "")
    if not re.fullmatch(r"[0-9]{1,9}", n) or not creado: return False
    with sqlite3.connect(BASE) as b: x = b.execute("SELECT id, creado, empresa, nombre, correo, tipo, estado, hasta FROM espera WHERE id = ?", (int(n),)).fetchone()
    return bool(x) and x[1] == creado and vigente(x)
DEMO = "demo"  # el espacio compartido de quien entra con el usuario demo; nunca se confunde con un inscrito, que es «id:creado»
def dueno(cabecera): return pase_id(cabecera) or (DEMO if sesion_valida(cabecera) is not None else None)
def activo(i): return i == DEMO or activa(i)
def existe_dueno(o):
    if o == DEMO: return True
    """¿Sigue existiendo la inscripción «id:creado» dueña de unos archivos? Con el id reutilizado, la vieja ya no existe."""
    n, _, creado = o.partition(":") if isinstance(o, str) else (str(o) if isinstance(o, int) else "", "", None)
    if not re.fullmatch(r"[0-9]{1,9}", n): return False
    with sqlite3.connect(BASE) as b: x = b.execute("SELECT creado FROM espera WHERE id = ?", (int(n),)).fetchone()
    return bool(x) and (creado is None or x[0] == creado)
def dia(t): m = time.localtime(t); return f"{m.tm_mday} de {'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()[m.tm_mon - 1]} de {m.tm_year}"
G = ('<svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true" style="flex:none;margin-right:12px"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>'
     '<path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>'
     '<path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>')
def boton_google(texto): return f'<a class="google" href="/probar/google" style="display:flex;align-items:center;justify-content:center;min-height:52px;margin:0;padding:0 22px;border:1px solid #B9B4AA;border-radius:26px;background:#fff;color:#141821;font-weight:600;font-size:19px;text-decoration:none">{G}{texto}</a>' if google_prueba.lista() else ""
def grupo():
    """Las formas de probar Bunker, juntas: 30 días gratis con Google o correo, y la demo con su usuario a la vista."""
    return (f'<div class="probar"><b>Prueba {DIAS} días gratis</b><div class="con">{boton_google("Con Google")}<a class="correo" href="/lista-de-espera#espera">Con tu correo</a></div>'
            f'<form method="post" action="/entrar"><input type="hidden" name="usuario" value="{USUARIO}"><input type="hidden" name="clave" value="{html.escape(CLAVE, quote=True)}">'
            f'<span>O mira la demo, sin registrarte.<br><i>Usuario <code>{USUARIO}</code></i> <i>Contraseña <code>{html.escape(CLAVE)}</code></i></span><button>Ver la demo</button></form></div>')
def marca_codigo(h, codigo): return hmac.new(SECRETO, f"codigo|{h}|{codigo}".encode(), hashlib.sha256).hexdigest()
def pedir_codigo(correo):
    """Manda un código de 6 números si el correo está inscrito. Uno por minuto y 5 por hora. Nunca dice si el correo existe."""
    h, ahora, codigo = huella(correo), int(time.time()), f"{secrets.randbelow(10**6):06d}"
    with candado, sqlite3.connect(BASE) as b:
        if not b.execute("SELECT 1 FROM espera WHERE huella = ? AND estado != 'rechazada'", (h,)).fetchone(): return
        ultimo, hora, cuantos = b.execute("SELECT ultimo, hora, cuantos FROM codigo WHERE huella = ?", (h,)).fetchone() or (0, 0, 0)
        if ahora - hora >= 3600: hora, cuantos = ahora, 0
        if ahora - ultimo < 60 or cuantos >= 5: return
        b.execute("INSERT OR REPLACE INTO codigo VALUES (?, ?, ?, 0, ?, ?, ?)", (h, marca_codigo(h, codigo), ahora + MINUTOS * 60, ahora, hora, cuantos + 1))
    threading.Thread(target=mandar_codigo, args=(correo, codigo), daemon=True).start()
def mandar_codigo(correo, codigo):
    cuerpo = f'<p>Tu código para entrar a Bunker es:</p><p style="font-size:30px;font-weight:700;letter-spacing:6px">{codigo}</p><p>Vence en {MINUTOS} minutos. Si no lo pediste, ignora este correo.</p><p>Equipo Bunker<br>{SITIO}</p>'
    try:
        llave = re.search(r"^RESEND_BUNKER_API_KEY=(\S+)", LLAVE_CORREO.read_text(), re.M)[1]
        p = urllib.request.Request("https://api.resend.com/emails", json.dumps({"from": "Alba de Bunker <alba@techforce.cl>", "to": [correo], "reply_to": "fponce@techforce.cl", "subject": "Tu código de Bunker", "html": cuerpo}).encode(), {"Authorization": f"Bearer {llave}", "Content-Type": "application/json", "User-Agent": "bunker/1"})
        with urllib.request.urlopen(p, timeout=20) as x: print("código enviado", json.load(x)["id"], file=sys.stderr, flush=True)
    except Exception as e: print("código no enviado:", type(e).__name__, getattr(e, "code", ""), file=sys.stderr, flush=True)
def probar_codigo(correo, codigo):
    """La inscripción si el código calza. Sirve una vez, con 5 intentos."""
    h = huella(correo)
    with candado, sqlite3.connect(BASE) as b:
        c = b.execute("SELECT marca, vence, intentos FROM codigo WHERE huella = ?", (h,)).fetchone()
        if not c or not c[0] or c[1] < time.time() or c[2] >= INTENTOS: return None
        if not hmac.compare_digest(c[0], marca_codigo(h, codigo)): b.execute("UPDATE codigo SET intentos = intentos + 1 WHERE huella = ?", (h,)); return None
        b.execute("UPDATE codigo SET marca = NULL WHERE huella = ?", (h,)); b.execute("UPDATE espera SET verificado = COALESCE(verificado, datetime('now')) WHERE huella = ?", (h,))
        return b.execute("SELECT id, creado, empresa, nombre, correo, tipo, estado, hasta FROM espera WHERE huella = ?", (h,)).fetchone()
def olvidar():
    """Lo que promete la política: borra a los 30 días lo no confirmado, y a los 6 meses lo demás."""
    ahora = int(time.time())
    with candado, sqlite3.connect(BASE) as b:
        n = b.execute("DELETE FROM espera WHERE (verificado IS NULL AND creado < datetime('now', '-30 days')) OR (verificado IS NOT NULL AND max(CAST(strftime('%s', creado) AS INTEGER), COALESCE(hasta, 0)) < ?)", (ahora - 183 * 86400,)).rowcount
        b.execute("DELETE FROM codigo WHERE ultimo < ?", (ahora - 86400,))
    if n: print("inscripciones borradas por antigüedad:", n, file=sys.stderr, flush=True)
    try:  # sus archivos y llaves se van con ellas; las inscripciones vigentes no se tocan
        agentes_api.purgar(existe_dueno)
        a, k = conexion.purgar(AQUI, existe_dueno)
        if a or k: print("archivos y llaves de inscripciones olvidadas borrados:", a, k, file=sys.stderr, flush=True)
    except Exception as e: print("purga de archivos falló:", type(e).__name__, file=sys.stderr, flush=True)
def dar_acceso():
    """Manda el enlace a quienes ya fueron aprobados."""
    with sqlite3.connect(BASE) as b: filas = b.execute("SELECT id, creado, nombre, correo, hasta FROM espera WHERE estado = 'aprobada' AND acceso IS NULL ORDER BY id LIMIT 20").fetchall()
    if not filas: return
    llave = re.search(r"^RESEND_BUNKER_API_KEY=(\S+)", LLAVE_CORREO.read_text(), re.M)[1]
    for n, creado, nombre, correo, hasta in filas:
        nombre, correo = abrir(nombre), abrir(correo); saludo = "Hola:" if re.search(r"://|www\.|[@/<>]|\w\.[a-z]{2,}", nombre, re.I) else f"Hola, {nombre}:"
        enlace = f"https://{SITIO}/acceso"
        lineas = [saludo, f"Aprobamos tu acceso a Bunker. Puedes usarlo gratis hasta el {dia(hasta)}.", "Sube los planos y la carta Gantt de una obra, y Bunker la levanta en 3D con sus fechas."]
        cuerpo = "".join(f"<p>{html.escape(x)}</p>" for x in lineas) + f'<p><a href="{enlace}">Crear mi obra</a></p><p>Para entrar, escribe este correo y te enviaremos un código. Bunker está en prueba: no subas planos confidenciales.</p><p>Equipo Bunker<br><a href="https://{SITIO}">{SITIO}</a></p>'
        p = urllib.request.Request("https://api.resend.com/emails", json.dumps({"from": "Alba de Bunker <alba@techforce.cl>", "to": [correo], "reply_to": "fponce@techforce.cl", "subject": "Tu acceso a Bunker está listo", "html": cuerpo}).encode(),
            {"Authorization": f"Bearer {llave}", "Content-Type": "application/json", "User-Agent": "bunker/1", "Idempotency-Key": f"bunker-acceso-{n}-{hashlib.sha256((creado + str(hasta)).encode()).hexdigest()[:16]}"})
        try:
            with urllib.request.urlopen(p, timeout=20) as x: i = json.load(x)["id"]
        except urllib.error.HTTPError as e:
            if e.code != 422: raise
            i = "rechazado"
        with sqlite3.connect(BASE) as b: b.execute("UPDATE espera SET acceso = ? WHERE id = ?", (i, n))
        print("acceso", n, i, file=sys.stderr, flush=True); time.sleep(.6)
def sesion_valida(cabecera):
    """El usuario de la sesión, o None. La del usuario demo no lleva nombre."""
    try:
        vence, f, *u = SimpleCookie(cabecera or "")["bunker_sesion"].value.split(".")
        usuario = u[0] if u else USUARIO
        return usuario if int(vence) > time.time() and hmac.compare_digest(f, firma(vence, usuario)) else None
    except (KeyError, ValueError, CookieError, TypeError): return None
# Obras del Estado: página pública sin ingreso. Solo estas tres rutas exactas, solo GET/HEAD, sin cookies y sin pasar a la demo.
OBRAS_ESTADO = {"/obras-estado": ("obras.html", "text/html; charset=utf-8"), "/obras-estado/": ("obras.html", "text/html; charset=utf-8"), "/obras-estado.json": ("catalogo.json", "application/json; charset=utf-8"),
                "/obras-modelos.js": ("modelos.js", "text/javascript; charset=utf-8"), "/obras-mcp.zip": ("obras-mcp.zip", "application/zip"), "/puente-cau-cau": ("puente.html", "text/html; charset=utf-8")}
# Lista cerrada y literal de lo demás que sirve la versión de obras (copias de servidor.py: ESTATICAS, DESCARGAS y /fotos). Nada interno: ni documentos/, ni conector/, ni .py, ni la base.
_HTML, _JS, _JSON, _TXT = "text/html; charset=utf-8", "text/javascript; charset=utf-8", "application/json; charset=utf-8", "text/plain; charset=utf-8"
OBRAS_ESTADO.update({"/esquema.html": ("esquema.html", _HTML), "/Torre.html": ("Torre.html", _HTML), "/CChC.html": ("CChC.html", _HTML), "/CChC.obj": ("CChC.obj", _TXT), "/visor-cau-cau.html": ("visor-cau-cau.html", _HTML),
                     "/planos/": ("planos/index.html", _HTML), "/planos/index.html": ("planos/index.html", _HTML), "/planos/datos.json": ("planos/datos.json", _JSON), "/planos/geometria.js": ("planos/geometria.js", _JS),
                     "/planos/ejemplo_sintetico.alturas.json": ("planos/ejemplo_sintetico.alturas.json", _JSON), "/planos/ejemplo_sintetico.dxf": ("planos/ejemplo_sintetico.dxf", _TXT),
                     "/fotos/mapa.json": ("fotos/mapa.json", _JSON), **{f"/fotos/{x}.jpg": (f"fotos/{x}.jpg", "image/jpeg") for x in ("cau", "cchc", *(f"r{i}" for i in range(16)))}})
OBRAS_ESTADO.update({"/atlas-3d": ("atlas.html", _HTML), "/CChC-52-modelos.zip": ("CChC-52-modelos.zip", "application/zip")})
OBRAS_DESCARGAS = {"/obras-mcp.zip": "obras-mcp.zip", "/CChC.obj": "CChC.obj", "/CChC-52-modelos.zip": "CChC-52-modelos.zip"}  # ruta -> nombre (Content-Disposition: attachment)
OBRAS_CONSULTA = "/api/v1/obras/consulta"  # pública, solo GET/HEAD; la consulta no se guarda
OBRAS_API = {OBRAS_CONSULTA, *(f"/api/v1/obras/{x}" for x in ("estado", "documentos", "buscar", "planos"))}
RUTAS_OBRAS = set(OBRAS_ESTADO) | OBRAS_API | {"/planos"}
CSP_OBRAS = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; font-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
CSP_PUENTE = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
# Torre.html lleva la maqueta en un iframe srcdoc (hereda esta política) con script en línea, foto en data: y descarga por blob; el visor del Cau Cau trae three en un importmap data:.
CSP_VISOR = CSP_PUENTE.replace("script-src 'self' 'unsafe-inline'", "script-src 'self' 'unsafe-inline' data:")
CSP_RUTA = {**{r: CSP_PUENTE for r in ("/puente-cau-cau", "/Torre.html", "/CChC.html", "/esquema.html", "/planos/", "/planos/index.html")}, "/visor-cau-cau.html": CSP_VISOR}
CSP_RUTA["/Torre.html"] = CSP_PUENTE + "; frame-src 'self'"
CSP_CONSULTA = "default-src 'none'; frame-ancestors 'none'"
IP, MOCKUP, MAX = "100.65.253.46", "/mockup-ui/mockup/", 25 * 1024 * 1024
ALBA_RUTAS = {"/v1/conversacion": ("GET",), "/v1/mensajes": ("POST",), "/v1/conexiones": ("GET",), "/v1/conexiones/openai": ("PUT", "DELETE"), "/v1/conexiones/openai/modelos": ("POST",)}
QUITAR = {"x-bunker-cuenta", "x-bunker-sello", "connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authorization", "authorization", "cookie", "host", "accept-encoding", "content-length"}
_lab_mod, _lab_candado = [], threading.Lock()
def _lab():
    """servidor.py (laboratorio de obras) cargado una vez bajo otro nombre: sin chocar con otros imports ni abrir su puerto."""
    with _lab_candado:
        if not _lab_mod:
            import importlib.util
            e = importlib.util.spec_from_file_location("bunker_lab_servidor", AQUI / "servidor.py"); m = importlib.util.module_from_spec(e); e.loader.exec_module(m); _lab_mod.append(m)
        return _lab_mod[0]
class _salida_obras:
    """Hace de «self» para Manejador._api: solo recoge el estado y el objeto que habría escrito."""
    n = obj = None
    def _json(self, n, obj, head=False): self.n, self.obj = n, obj
class P(BaseHTTPRequestHandler):
    protocol_version, timeout = "HTTP/1.1", 120
    def log_message(self, *a): pass
    def corto(self, n, texto, *cab):
        d = texto.encode(); self.close_connection = True; self.send_response(n)
        for k, v in (("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(d))), ("Connection", "close"), *cab): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(d)
    def pagina(self, n, error=""):
        self.html(n, (AQUI / "entrar.html").read_text(encoding="utf-8").replace("<!--ERROR-->", f'<p class="error" role="alert">{error}</p>' if error else "").replace("<!--PROBAR-->", grupo()))
    def landing(self, n=200, error="", listo=False, **d):
        f = f'<div class="listo" role="status"><b>Recibimos tu solicitud</b><p>La revisaremos y te avisaremos por correo cuando puedas usar Bunker gratis por {DIAS} días.</p></div>' if listo else (AQUI / "formulario.html").read_text(encoding="utf-8").format(
            google=(x + '<p class="o">o con tu correo</p>' if (x := boton_google("Continuar con Google")) else ""), filtro=f'<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script><div class="cf-turnstile" data-sitekey="{html.escape(filtro()["sitekey"])}" data-action="lista_espera" data-theme="light" data-language="es" data-size="flexible"></div>' if filtro() else "",
            tipos="".join(f'<option{" selected" if d.get("tipo") == x else ""}>{x}</option>' for x in TIPOS),
            error=f'<p class="error" role="alert">{error}</p>' if error else "", **{k: html.escape(d.get(k, ""), quote=True) for k in ("empresa", "nombre", "correo")})
        self.html(n, (AQUI / "landing.html").read_text(encoding="utf-8").replace("<!--FORM-->", f).replace("<!--PROBAR-->", grupo()).replace("?v=0", "?v=" + VERSION))
    def espera(self):
        if self.command in ("GET", "HEAD"): return self.landing(listo=urlsplit(self.path).query == "listo")
        try: largo = int(self.headers.get("Content-Length") or 0)
        except ValueError: largo = -1
        if self.command != "POST" or not 0 <= largo <= 8192: return self.corto(400, "Pedido no válido")
        q = parse_qs(self.rfile.read(largo).decode("utf-8", "replace"))
        d = {k: " ".join(q.get(k, [""])[0].split())[:160] for k in ("empresa", "nombre", "correo", "tipo")}
        if not q.get("sitio"):
            if not all(d.values()): return self.landing(422, "Completa todos los datos para anotarte.", **d)
            if d["tipo"] not in TIPOS: return self.landing(422, "Elige el tipo de empresa de la lista.", **d)
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]{2,}", d["correo"]): return self.landing(422, "Revisa el correo: falta algo, como el @ o el dominio.", **d)
            if filtro() and not humano(q.get("cf-turnstile-response", [""])[0], self.headers.get("CF-Connecting-IP", "")): return self.landing(403, "No pudimos comprobar que eres una persona. Marca la casilla e intenta de nuevo.", **d)
            with candado:
                ahora = time.time(); ultimos[:] = [t for t in ultimos if ahora - t < 60]
                if len(ultimos) >= 60: return self.landing(429, "Hay muchas personas anotándose. Intenta de nuevo en un minuto.", **d)
                ultimos.append(ahora)
                with sqlite3.connect(BASE) as b: b.execute("INSERT INTO espera (empresa, nombre, correo, tipo, huella) VALUES (?, ?, ?, ?, ?) ON CONFLICT(huella) DO UPDATE SET empresa = excluded.empresa, nombre = excluded.nombre, tipo = excluded.tipo WHERE verificado IS NULL", (cerrar(d["empresa"]), cerrar(d["nombre"]), cerrar(d["correo"]), d["tipo"], huella(d["correo"])))
            pedir_codigo(d["correo"]); return self.hoja_codigo(d["correo"])
        self.corto(303, "", ("Location", "/lista-de-espera?listo#espera"), ("Cache-Control", "no-store"))
    def aviso(self, n, titulo, cuerpo, *cab):
        hoja = (AQUI / "entrar.html").read_text(encoding="utf-8"); a, z = hoja.index("<main>"), hoja.index("</main>")
        self.html(n, f"{hoja[:a]}<main><h1>Bunker</h1><p><b>{titulo}</b></p>{cuerpo}{hoja[z:]}", *cab)
    def hoja_codigo(self, correo, error="", n=200):
        c = html.escape(correo, quote=True); mal = f'<p class="error" role="alert">{error}</p>' if error else ""
        self.aviso(n, "Revisa tu correo.", f'<p>Enviamos un código de 6 números a {c}. Vence en {MINUTOS} minutos.</p>{mal}<form method="post" action="/acceso"><input type="hidden" name="correo" value="{c}"><label for="k">Código</label><input id="k" name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required autofocus><button>Continuar</button></form><form method="post" action="/acceso" style="margin-top:14px"><input type="hidden" name="correo" value="{c}"><button style="background:none;border:1px solid #4B5262">Enviar otro código</button></form><p>Si no llega, revisa el correo no deseado. Puedes pedir otro después de un minuto.</p>')
    def acceso(self):
        """Entrar con el correo y un código. Quien aún no está aprobado solo confirma su correo."""
        pide = lambda n=200, error="": self.aviso(n, "Entra con tu correo.", f'<p>Te enviaremos un código si tu empresa pidió acceso.</p>{error}<form method="post" action="/acceso"><label for="c">Correo</label><input id="c" name="correo" type="email" autocomplete="email" maxlength="160" required><button>Enviar código</button></form><div style="margin-top:14px">{boton_google("Entrar con Google")}</div><p><a href="/lista-de-espera#espera" style="color:#F0A774">Pedir 30 días gratis</a></p>')
        if self.command in ("GET", "HEAD"): return pide()
        try: largo = int(self.headers.get("Content-Length") or 0)
        except ValueError: largo = -1
        if self.command != "POST" or not 0 < largo <= 2048: return self.corto(400, "Pedido no válido")
        q = parse_qs(self.rfile.read(largo).decode("utf-8", "replace")); correo = " ".join(q.get("correo", [""])[0].split())[:160]
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]{2,}", correo): return pide(422, '<p class="error" role="alert">Revisa el correo.</p>')
        if "codigo" not in q: pedir_codigo(correo); return self.hoja_codigo(correo)
        x = probar_codigo(correo, re.sub(r"\s", "", q["codigo"][0])[:12])
        if not x: return self.hoja_codigo(correo, "El código no calza o ya venció. Revísalo o pide otro.", 401)
        self.entra(x)
    def entra(self, x, *cab):
        """El correo ya está confirmado: entra si está aprobada y vigente; si no, se le dice en qué va."""
        hay_nuevos.set()
        if vigente(x): return self.corto(303, "", ("Location", "/crear-obra.html"), ("Set-Cookie", f"bunker_obra={x[0]}.{sello('acceso', x[0], x[1])}; Path=/; HttpOnly; SameSite=Lax; Max-Age={int(x[7] - time.time())}" + ("; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else "")), ("Cache-Control", "no-store"), *cab)
        if x[6] == "aprobada": return self.aviso(403, "Tus 30 días terminaron.", "<p>Si quieres seguir usando Bunker, escríbenos a fponce@techforce.cl.</p>", *cab)
        self.aviso(200, "Recibimos tu solicitud.", f"<p>Tu correo está confirmado. Te avisaremos cuando puedas usar Bunker gratis por {DIAS} días.</p>", *cab)
    def probar_google(self, ruta):
        """Cualquier cuenta de Google. Google confirma el correo; faltan la empresa y su tipo. La aprobación sigue siendo de los dueños."""
        if not google_prueba.lista(): return self.corto(303, "", ("Location", "/lista-de-espera#espera"), ("Cache-Control", "no-store"))
        vuelta, paso = f"https://{SITIO}/probar/google", "bunker_prueba={}; Path=/probar/google; HttpOnly; Secure; SameSite=Lax; Max-Age={}"
        busca = lambda b, correo: b.execute("SELECT id, creado, empresa, nombre, correo, tipo, estado, hasta FROM espera WHERE huella = ? AND verificado IS NOT NULL", (huella(correo),)).fetchone()
        if ruta == "/probar/google/datos":
            try: largo = int(self.headers.get("Content-Length") or 0)
            except ValueError: largo = -1
            if self.command != "POST" or not 0 < largo <= 8192: return self.corto(400, "Pedido no válido")
            q = parse_qs(self.rfile.read(largo).decode("utf-8", "replace")); d = {k: " ".join(q.get(k, [""])[0].split())[:160] for k in ("empresa", "nombre", "correo", "tipo", "vence", "sello")}
            if not (d["vence"].isascii() and d["vence"].isdigit() and int(d["vence"]) > time.time() and hmac.compare_digest(d["sello"].encode(), sello("google", d["correo"], d["vence"]).encode())): return self.aviso(403, "Pasó mucho rato.", '<p><a href="/probar/google" style="color:#F0A774">Vuelve a entrar con Google</a></p>')
            if not d["empresa"] or not d["nombre"] or d["tipo"] not in TIPOS: return self.hoja_google(d, "Completa todos los datos.", 422)
            with candado, sqlite3.connect(BASE) as b:
                b.execute("INSERT INTO espera (empresa, nombre, correo, tipo, huella, verificado) VALUES (?, ?, ?, ?, ?, datetime('now')) ON CONFLICT(huella) DO UPDATE SET empresa = excluded.empresa, nombre = excluded.nombre, tipo = excluded.tipo, verificado = excluded.verificado WHERE verificado IS NULL", (cerrar(d["empresa"]), cerrar(d["nombre"]), cerrar(d["correo"]), d["tipo"], huella(d["correo"])))
                x = busca(b, d["correo"])
            return self.entra(x)
        if self.command != "GET": return self.corto(400, "Pedido no válido")
        q = parse_qs(urlsplit(self.path).query)
        if not q:
            estado, destino = google_prueba.partir(vuelta)
            return self.corto(303, "", ("Location", destino), ("Set-Cookie", paso.format(estado, 600)), ("Cache-Control", "no-store"))
        try: guardado = SimpleCookie(self.headers.get("Cookie") or "")["bunker_prueba"].value
        except (KeyError, CookieError): guardado = ""
        soy = None
        if guardado and q.get("code") and hmac.compare_digest(guardado.encode(), q.get("state", [""])[0].encode()):
            try: soy = google_prueba.quien(q["code"][0], guardado, vuelta)
            except Exception as e: print("prueba con Google falló:", type(e).__name__, getattr(e, "code", ""), file=sys.stderr, flush=True)
        fin = ("Set-Cookie", paso.format("", 0))
        if not soy: return self.aviso(403, "No pudimos entrar con Google.", '<p><a href="/lista-de-espera#espera" style="color:#F0A774">Pide tu acceso con tu correo</a></p>', fin)
        with sqlite3.connect(BASE) as b: x = busca(b, soy[0])
        if x: return self.entra(x, fin)
        vence = str(int(time.time()) + 1800); self.hoja_google({"correo": soy[0], "nombre": soy[1], "vence": vence, "sello": sello("google", soy[0], vence)}, "", 200, fin)
    def hoja_google(self, d, error="", n=200, *cab):
        v = lambda k: html.escape(d.get(k, ""), quote=True); mal = f'<p class="error" role="alert">{error}</p>' if error else ""
        ops = "".join(f'<option{" selected" if d.get("tipo") == t else ""}>{t}</option>' for t in TIPOS); oculto = "".join(f'<input type="hidden" name="{k}" value="{v(k)}">' for k in ("correo", "vence", "sello"))
        self.aviso(n, "Cuéntanos de tu empresa.", f'<p>Entraste como {v("correo")}.</p>{mal}<form method="post" action="/probar/google/datos">{oculto}<label for="e">Empresa</label><input id="e" name="empresa" value="{v("empresa")}" maxlength="120" autocomplete="organization" required><label for="t">Tipo de empresa</label><select id="t" name="tipo" required style="width:100%;min-height:52px;margin:0 0 20px;padding:12px 16px;border:1px solid #4B5262;border-radius:10px;background:#18212F;color:#fff;font:inherit"><option value="">Elige una opción</option>{ops}</select><label for="n">Tu nombre</label><input id="n" name="nombre" value="{v("nombre")}" maxlength="120" autocomplete="name" required><button>Pedir {DIAS} días gratis</button></form><p>Al pedir tu acceso aceptas la <a href="/privacidad" target="_blank" style="color:#F0A774">política de privacidad</a>.</p>', *cab)
    def decidir(self, ruta):
        """Los dueños deciden desde su correo. Abrir el enlace nunca aprueba: hay que tocar el botón."""
        ficha = parse_qs(urlsplit(self.path).query).get("p", [""])[0]; x = inscrito("aprobar", ficha)
        if not x: return self.aviso(404, "Este enlace no sirve.", "<p>Revisa que esté completo, tal como llegó en el correo.</p>")
        if self.command == "POST":
            try: largo = int(self.headers.get("Content-Length") or 0)
            except ValueError: largo = -1
            if not 0 < largo <= 1024: return self.corto(400, "Pedido no válido")
            que = parse_qs(self.rfile.read(largo).decode("utf-8", "replace")).get("que", [""])[0]
            with candado, sqlite3.connect(BASE) as b:
                if que == "si": b.execute("UPDATE espera SET estado = 'aprobada', hasta = ?, acceso = NULL WHERE id = ? AND NOT (estado = 'aprobada' AND hasta > ?)", (int(time.time()) + DIAS * 86400, x[0], int(time.time())))
                elif que == "no": b.execute("UPDATE espera SET estado = 'rechazada', hasta = NULL WHERE id = ?", (x[0],))
                else: return self.corto(400, "Pedido no válido")
            hay_nuevos.set(); return self.corto(303, "", ("Location", f"/aprobar?p={ficha}"), ("Cache-Control", "no-store"))
        e, q, c = (html.escape(abrir(v)) for v in x[2:5]); bien = vigente(x)
        como = f"Aprobada hasta el {dia(x[7])}. Le avisamos por correo." if bien else {"rechazada": "No aprobada.", "aprobada": "Su acceso terminó."}.get(x[6], "Espera tu decisión.")
        boton = lambda que, texto: f'<form method="post" action="/aprobar?p={html.escape(ficha)}" style="margin-top:12px"><input type="hidden" name="que" value="{que}"><button>{texto}</button></form>'
        self.aviso(200, como, f"<p>{e}<br>{html.escape(x[5])}<br>{q}<br>{c}</p>" + ("" if bien else boton("si", f"Aprobar {DIAS} días")) + (boton("no", "Quitar acceso") if bien else boton("no", "No aprobar") if x[6] == "pendiente" else ""))
    def html(self, n, texto, *cab):
        d = texto.encode()
        self.close_connection = True; self.send_response(n)
        for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(d))), ("Connection", "close"), ("Cache-Control", "no-store"), ("X-Frame-Options", "SAMEORIGIN"), ("X-Robots-Tag", "noindex, nofollow"), ("Referrer-Policy", "no-referrer"), *cab,
                     ("Content-Security-Policy", "default-src 'none'; script-src 'self' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; connect-src 'self'; style-src 'unsafe-inline'; font-src 'self'; img-src 'self' data:; form-action 'self'; base-uri 'none'")): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(d)
    def ingreso(self, ruta):
        galleta = "bunker_sesion={}; Path=/; HttpOnly; SameSite=Lax; Max-Age={}" + ("; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else "")
        if ruta == "/salir": return self.corto(303, "", ("Location", "/entrar"), ("Set-Cookie", galleta.format("", 0)), ("Set-Cookie", galleta.format("", 0).replace("bunker_sesion=", "bunker_obra=", 1)))
        if ruta == "/entrar/google":
            if self.command != "GET": return self.corto(400, "Pedido no válido")
            vuelta, q, paso = f"https://{SITIO}/entrar/google", parse_qs(urlsplit(self.path).query), "bunker_google={}; Path=/entrar/google; HttpOnly; Secure; SameSite=Lax; Max-Age={}"
            if not q:
                estado, destino = google_ingreso.partir(vuelta)
                return self.corto(303, "", ("Location", destino), ("Set-Cookie", paso.format(estado, 600)), ("Cache-Control", "no-store"))
            try: guardado = SimpleCookie(self.headers.get("Cookie") or "")["bunker_google"].value
            except (KeyError, CookieError): guardado = ""
            correo = None
            if guardado and q.get("code") and hmac.compare_digest(guardado, q.get("state", [""])[0]):
                try: correo = google_ingreso.quien(q["code"][0], guardado, vuelta)
                except Exception as e: print("ingreso con Google falló:", type(e).__name__, getattr(e, "code", ""), file=sys.stderr, flush=True)
            if not correo: return self.pagina(403, "No pudimos ingresar con esa cuenta de Google. Usa una cuenta de techforce.cl o ingresa con tu usuario.")
            print("ingreso con Google", file=sys.stderr, flush=True); vence = str(int(time.time()) + DURA)
            return self.corto(303, "", ("Location", "/home"), ("Set-Cookie", galleta.format(f"{vence}.{firma(vence)}", DURA)), ("Set-Cookie", paso.format("", 0)), ("Cache-Control", "no-store"))
        if self.command in ("GET", "HEAD"): return self.pagina(200)
        try: largo = int(self.headers.get("Content-Length") or 0)
        except ValueError: largo = -1
        if self.command != "POST" or not 0 <= largo <= 4096: return self.corto(400, "Pedido no válido")
        d = parse_qs(self.rfile.read(largo).decode("utf-8", "replace"))
        u, c = d.get("usuario", [""])[0].strip().lower(), d.get("clave", [""])[0].strip()
        if u not in CUENTAS or not hmac.compare_digest(c.encode(), CUENTAS[u][0].encode()):
            time.sleep(.5); return self.pagina(401, "El usuario o la contraseña no coinciden. Revísalos e intenta de nuevo.")
        vence = str(int(time.time()) + DURA)
        self.corto(303, "", ("Location", CUENTAS[u][2]), ("Set-Cookie", galleta.format(f"{vence}.{firma(vence, u)}" + ("" if u == USUARIO else f".{u}"), DURA)), ("Cache-Control", "no-store"))
    def obras_estado(self, ruta):
        """Sirve /obras-estado (y /), y /obras-estado.json desde archivos locales. Nada de esto toca la demo ni la base."""
        if self.command not in ("GET", "HEAD"): return self.corto(405, "Método no permitido", ("Allow", "GET, HEAD"), ("Cache-Control", "no-store"))
        if ruta == "/planos": return self.corto(301, "", ("Location", "/planos/"), ("Cache-Control", "no-store"))  # las rutas relativas del visor necesitan la barra
        archivo, tipo = OBRAS_ESTADO[ruta]
        try: d = (AQUI / archivo).read_bytes()
        except OSError: return self.corto(503, "No disponible por ahora", ("Cache-Control", "no-store"))
        self.close_connection = True; self.send_response(200)
        for k, v in (("Content-Type", tipo), ("Content-Length", str(len(d))), ("Connection", "close"), ("Cache-Control", "no-cache"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"), ("Content-Security-Policy", CSP_RUTA.get(ruta, CSP_OBRAS)), ("X-Robots-Tag", "noindex, nofollow"), *((("Content-Disposition", f'attachment; filename="{OBRAS_DESCARGAS[ruta]}"'),) if ruta in OBRAS_DESCARGAS else ())): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(d)
    def consulta_obras(self):
        """API pública de obras (estado, documentos, buscar, planos, consulta), GET/HEAD. Usa la lógica de servidor.py sin levantarlo. Sin cookies; la pregunta no se guarda ni se registra. Los errores no dan detalles."""
        if self.command not in ("GET", "HEAD"): return self.corto(405, "Método no permitido", ("Allow", "GET, HEAD"), ("Cache-Control", "no-store"))
        def json_(n, obj, *cab):
            d = json.dumps(obj, ensure_ascii=False).encode("utf-8"); self.close_connection = True; self.send_response(n)
            for k, v in (("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(d))), ("Connection", "close"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", CSP_CONSULTA), ("X-Robots-Tag", "noindex, nofollow"), *cab): self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD": self.wfile.write(d)
        if len(self.path) > 2048: return json_(414, {"error": "Pedido no válido"})
        ruta, consulta = urlsplit(self.path).path, urlsplit(self.path).query
        try: q = parse_qs(consulta, keep_blank_values=True, max_num_fields=10)
        except ValueError: return json_(400, {"error": "Pedido no válido"})
        if set(q) - {"q", "codigo"} or any(len(v) != 1 for v in q.values()): return json_(400, {"error": "Pedido no válido"})
        if ruta in (OBRAS_CONSULTA, "/api/v1/obras/buscar") and not 1 <= len(q.get("q", [""])[0].strip()) <= 240: return json_(400, {"error": "Pedido no válido"})
        try:
            import archivos  # helper de frecuencia del proxy: IP real del túnel (CF-Connecting-IP solo si el par es local)
            ip = archivos._client_ip(self)
            espera = (archivos._hit(f"obras:{ip}", 12, 60) or archivos._hit("obras:*", 240, 60)) if ruta == OBRAS_CONSULTA else (archivos._hit(f"obras-api:{ip}", 60, 60) or archivos._hit("obras-api:*", 600, 60))
        except Exception: return json_(503, {"error": "No disponible por ahora"}, ("Retry-After", "30"))
        if espera: return json_(429, {"error": "Demasiadas consultas"}, ("Retry-After", str(espera)))
        try: salida = _salida_obras(); _lab().Manejador._api(salida, ruta, consulta, False)
        except Exception: return json_(503, {"error": "No disponible por ahora"}, ("Retry-After", "30"))
        # servidor.py ya validó el código y limitó la pregunta; el candado de consulta pesada vive allá
        json_(salida.n, salida.obj)
    def pasar(self):
        if self.headers.get("Host", "") == "hackcchc.techforce.cl" and self.command in ("GET", "HEAD"): return self.corto(302, "", ("Location", f"https://{SITIO}{self.path if self.path.startswith('/') and not self.path.startswith('//') else '/'}"))
        ruta = urlsplit(self.path).path
        if ruta in OBRAS_ESTADO: return self.obras_estado(ruta)
        if ruta in OBRAS_API: return self.consulta_obras()
        if ruta == "/planos": return self.obras_estado(ruta)
        if ruta == "/obras-estado.html" and self.command in ("GET", "HEAD") and not sesion_valida(self.headers.get("Cookie")): return self.corto(302, "", ("Location", "/obras-estado"), ("Cache-Control", "no-store"))
        if ruta == "/" and self.command in ("GET", "HEAD"): return self.landing()
        if ruta == "/lista-de-espera": return self.espera()
        if ruta == "/alba/v1/mensajes": import alba_portada; return alba_portada.atender(self)
        if ruta == "/privacidad" and self.command in ("GET", "HEAD"): return self.html(200, (AQUI / "privacidad.html").read_text(encoding="utf-8"))
        if ruta == "/app" or ruta.startswith("/app/"): import app_movil; return app_movil.atender(self, ruta)
        if ruta in PUBLICOS and self.command == "GET":
            archivo, tipo = PUBLICOS[ruta]; d = (AQUI / archivo).read_bytes(); self.send_response(200)
            for k, v in (("Content-Type", tipo), ("X-Content-Type-Options", "nosniff"), ("Content-Length", str(len(d))), ("Cache-Control", "public, max-age=600")): self.send_header(k, v)
            self.end_headers(); return self.wfile.write(d)
        if ruta == "/correo-entrante":
            try: largo = int(self.headers.get("Content-Length") or 0)
            except ValueError: largo = -1
            if self.command != "POST" or not 0 < largo <= 262144: return self.corto(400, "Pedido no válido")
            cuerpo = self.rfile.read(largo)
            bien = entrante.firmado(self.headers, cuerpo)
            print("aviso de correo:", "firma válida" if bien else "firma no válida", len(cuerpo), "svix-id" in self.headers, file=sys.stderr, flush=True)
            if not bien: return self.corto(401, "Firma no válida")
            return self.corto(*((200, "ok") if entrante.recibir(cuerpo) else (503, "Intenta de nuevo")))
        if ruta == "/v1/entrantes": return self.corto(404, "No existe")
        if ruta == "/acceso": return self.acceso()
        if ruta in ("/probar/google", "/probar/google/datos"): return self.probar_google(ruta)
        if ruta == "/aprobar": return self.decidir(ruta)
        if ruta in ("/entrar", "/salir", "/entrar/google"): return self.ingreso(ruta)
        if agentes_api.es_mia(ruta): return agentes_api.atender(self, ruta, dueno(self.headers.get("Cookie")), activo, SITIO)
        if ruta == conexion.PANEL or ruta.startswith(conexion.API + "/"):  # el usuario demo también prueba la API y sus claves
            if conexion.atender(self, ruta, AQUI, dueno(self.headers.get("Cookie")), False, activo, SITIO): return
        if conexion.atender(self, ruta, AQUI, pase_id(self.headers.get("Cookie")), sesion_valida(self.headers.get("Cookie")) is not None, activa, SITIO): return
        cuenta = None  # la empresa registrada que habla con Alba: la dice este sitio, firmada; nunca el navegador
        if ruta.startswith("/home/alba/v1/"):
            quien, ruta = pase_id(self.headers.get("Cookie")), ruta.removeprefix("/home/alba")
            if not quien: return self.corto(401, "Tu acceso terminó. Vuelve a entrar con tu correo")
            if ruta not in ALBA_RUTAS or self.command not in ALBA_RUTAS[ruta]: return self.corto(404, "No existe")
            import archivos
            if self.command != "GET" and (archivos._hit(f"alba:{quien}", 15, 60) or archivos._hit("alba:*", 120, 60)): return self.corto(429, "Demasiados mensajes seguidos")
            cuenta, self.path = hashlib.sha256(quien.encode()).hexdigest()[:32], ruta
        con_pase = cuenta or pase_obra(self.headers.get("Cookie")) and (self.command in ("GET", "HEAD") and PASE.fullmatch(ruta) or self.command == "POST" and ruta == "/v1/planos")
        if not con_pase and not sesion_valida(self.headers.get("Cookie")) and not (ruta in LETRAS and self.command == "GET"):
            if self.command == "GET" and "text/html" in self.headers.get("Accept", ""): return self.corto(303, "", ("Location", "/entrar"), ("Cache-Control", "no-store"))
            return self.corto(401, "Tu sesión terminó. Vuelve a ingresar")
        if not cuenta and self.command == "POST":  # la clave de la demo está a la vista de todos
            import archivos
            if archivos._hit(f"demo:{self.headers.get('CF-Connecting-IP', '')}", 120, 60): return self.corto(429, "Demasiados pedidos seguidos. Espera un minuto")
        if not self.path.startswith("/") or self.headers.get("Transfer-Encoding"): return self.corto(400, "Pedido no válido")
        try: largo = int(self.headers.get("Content-Length") or 0)
        except ValueError: return self.corto(400, "Pedido no válido")
        if not 0 <= largo <= MAX: return self.corto(413, "Archivo demasiado grande")
        cuerpo = self.rfile.read(largo) if largo else None
        ruta = unquote(urlsplit(self.path).path); limpia = posixpath.normpath(ruta)
        maqueta = ruta.startswith("/mockup-ui")
        if maqueta and (not entrante.EN_CASA or not (limpia + "/").startswith(MOCKUP) or self.command not in ("GET", "HEAD")): return self.corto(404, "No existe")
        destino, puerto = (IP, 19004) if maqueta else ("127.0.0.1", 19432) if cuenta else ("127.0.0.1", CUENTAS[sesion_valida(self.headers.get("Cookie")) or USUARIO][1])
        try:
            # Mientras la demo se reinicia, las lecturas esperan: si un archivo falla, la sección queda en blanco hasta recargar.
            for quedan in range(30 if self.command == "GET" else 0, -1, -1):
                c = http.client.HTTPConnection(destino, puerto, timeout=110)
                try: c.connect(); break
                except ConnectionRefusedError:
                    if not quedan: raise
                    time.sleep(1)
            c.request(self.command, self.path, cuerpo, {**{k: v for k, v in self.headers.items() if k.lower() not in QUITAR and not (k.lower() in ("if-none-match", "if-modified-since") and "text/html" in self.headers.get("Accept", ""))}, "Host": f"{destino}:{puerto}", **({"X-Bunker-Cuenta": cuenta, "X-Bunker-Sello": hmac.new((AQUI / "llave-cuentas").read_text().strip().encode(), cuenta.encode(), hashlib.sha256).hexdigest()} if cuenta else {})})
            r = c.getresponse(); datos = r.read(); c.close()
        except (OSError, http.client.HTTPException): return self.corto(502, "La demo se está reiniciando. Intenta de nuevo en un momento")
        if limpia == "/barra.js": datos = datos.replace(b"`${location.protocol}//${location.hostname}:19004/mockup-ui/mockup/`", b"'/mockup-ui/mockup/'")
        inyectado = self.command == "GET" and r.status == 200 and ruta in conexion.INYECTAR and "text/html" in r.getheader("Content-Type", "").lower()
        if inyectado: datos = conexion.inyectar(datos)
        if b'<link rel="icon" href="data:,">' in datos[:4000] and "text/html" in r.getheader("Content-Type", "").lower(): datos, inyectado = datos.replace(b'<link rel="icon" href="data:,">', ICONO, 1), True
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in {"connection", "keep-alive", "transfer-encoding", "content-length", "server", "date"} | (conexion.SIN_VALIDADORES if inyectado else set()):
                self.send_header(k, v.replace(f"http://{destino}:{puerto}", "") if k.lower() == "location" else "private, no-cache" if k.lower() == "cache-control" and v == "no-cache" and not limpia.endswith((".png", ".jpg", ".webp", ".woff2", ".glb", ".min.js")) else v)  # con «private», Cloudflare no lo guarda 4 horas
        if self.command == "GET" and r.status == 200 and ruta in ("/home", "/home/") and "bunker_cache=1" not in (self.headers.get("Cookie") or ""):  # una vez: bota los archivos viejos
            self.send_header("Clear-Site-Data", "\"cache\""); self.send_header("Set-Cookie", "bunker_cache=1; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        if r.status not in (204, 304): self.send_header("Content-Length", r.getheader("Content-Length", "0") if self.command == "HEAD" else str(len(datos)))
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(datos)
    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = pasar
    def otro(self):  # PATCH, OPTIONS y demás: 405 en las rutas de Obras del Estado; en el resto, 501 como antes
        if agentes_api.es_mia(urlsplit(self.path).path): return self.pasar()
        if urlsplit(self.path).path in OBRAS_ESTADO or urlsplit(self.path).path == "/planos": return self.obras_estado(urlsplit(self.path).path)
        if urlsplit(self.path).path in OBRAS_API: return self.consulta_obras()
        self.send_error(501, f"Unsupported method ({self.command!r})")
    do_PATCH = do_OPTIONS = otro
threading.Thread(target=avisar, daemon=True).start()
ThreadingHTTPServer(("127.0.0.1", 19430), P).serve_forever()
