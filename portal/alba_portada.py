"""Alba conversa en la portada, sin registro: la misma del resto del sitio, en un hilo propio de cada visita. No decide nada."""
import hashlib, hmac, http.client, json, re, secrets, unicodedata
from pathlib import Path
import archivos
HACE = """Soy Alba, la asistente de Bunker. Cuido la plata y los plazos de las obras de una constructora.

Hago cuatro cosas:
1. Reviso la caja, los contratos, los materiales y la carta Gantt.
2. Aviso antes de que falte plata o se atrase la obra.
3. Comparo las salidas y te digo cuánto cuesta cada una.
4. Dejo lista la decisión. La tomas tú: yo no pago ni firmo.

Un ejemplo: a una obra le avisan que le pagarán a 75 días y no a 30. Yo aviso que faltarán $314,9 millones y qué conviene hacer.

¿Quieres ver ese caso, uno de una oferta que pierde plata o uno de una obra atrasada?"""
SALUDO = r"(hola+|ola|alo|buenas?|buenos dias|buenas (tardes|noches)|hey|holi)( alba)?( buenas?)?"
PIDE = r"(y )?((me )?(explica(me|r)?|cuentame)( (que (haces?|es esto|es bunker|hace bunker)|como funciona|mas|bunker|esto|lo que haces))?|(tu )?que haces?( tu| alba| bunker| esto)?|que (es|son) (esto|bunker|alba)|quien eres|(para )?que sirve(s)?( bunker| esto)?|como funciona( bunker| esto)?|(en )?que (puedes|sabes) hacer|(en )?que me (puedes )?ayud\w+|ayuda|que ofrecen|de que se trata( esto)?)( por mi( constructora| empresa)?)?"
def explica(texto):
    """Quien llega a la portada no conoce Bunker: si saluda o pregunta qué es, se le explica siempre igual y sin esperar al modelo."""
    t = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn"); t = re.sub(r"[^a-z0-9ñ]+", " ", t).strip()
    return HACE if re.fullmatch(SALUDO, t) or re.fullmatch(rf"({SALUDO} )?{PIDE}", t) else None
def con_plazo(texto):
    """En la portada el caso del Edificio T3 ya es el de 75 días. Sin decir el plazo, el motor contestaría con los 30 del contrato y contradiría la tarjeta."""
    t = texto.lower()
    return f"En el Edificio T3 a 75 días, {texto}" if re.search(r"factoring|caja propia|l[ií]nea del banco|qu[eé] salida", t) and not re.search(r"\d+\s*d[ií]as|mirador|colegio", t) else texto
def atender(h):
    def dice(n, obj, *cab):
        d = json.dumps(obj, ensure_ascii=False).encode(); h.close_connection = True; h.send_response(n)
        for k, v in (("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(d))), ("Connection", "close"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), *cab): h.send_header(k, v)
        h.end_headers()
        if h.command != "HEAD": h.wfile.write(d)
    if h.command != "POST": return dice(405, {"error": "Método no permitido"}, ("Allow", "POST"))
    if h.headers.get("X-Bunker-Pantalla") != "1" or h.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin": return dice(403, {"error": "Pedido no válido"})
    try:
        largo = int(h.headers.get("Content-Length") or 0)
        if h.headers.get("Transfer-Encoding") or not 0 < largo <= 4096: raise ValueError
        texto = json.loads(h.rfile.read(largo))["texto"]
        if not isinstance(texto, str) or not 1 <= len(texto.strip()) <= 500: raise ValueError
    except (ValueError, KeyError, TypeError): return dice(400, {"error": "Pedido no válido"})
    ip = archivos._client_ip(h)
    if archivos._hit(f"portada:{ip}", 60, 60) or archivos._hit(f"portada-dia:{ip}", 1500, 86400) or archivos._hit("portada:*", 240, 60) or archivos._hit("portada-dia:*", 5000, 86400): return dice(429, {"error": "Demasiados mensajes"})
    if fija := explica(texto): return dice(200, {"texto": fija})
    v = re.search(r"(?:^|;\s*)bunker_visita=([0-9a-f]{32})(?:;|$)", h.headers.get("Cookie") or ""); visita = v[1] if v else secrets.token_hex(16)
    cuenta = hashlib.sha256(b"portada|" + visita.encode()).hexdigest()[:32]
    sello = hmac.new((Path(__file__).parent / "llave-cuentas").read_text().strip().encode(), cuenta.encode(), hashlib.sha256).hexdigest()
    try:
        c = http.client.HTTPConnection("127.0.0.1", 19432, timeout=60)
        c.request("POST", "/v1/mensajes", json.dumps({"texto": con_plazo(texto.strip())}).encode(), {"Content-Type": "application/json", "X-Bunker-Pantalla": "1", "X-Bunker-Cuenta": cuenta, "X-Bunker-Sello": sello})
        x = c.getresponse(); d = x.read(); c.close()
        if x.status != 200: raise ValueError
        respuesta = json.loads(d)["texto"]
    except (OSError, http.client.HTTPException, ValueError, KeyError): return dice(502, {"error": "Alba no contestó"})
    dice(200, {"texto": respuesta}, ("Set-Cookie", f"bunker_visita={visita}; Path=/alba/; HttpOnly; Secure; SameSite=Strict; Max-Age=86400"))
