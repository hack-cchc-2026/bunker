"""Complemento «conexión» de la puerta pública de Bunker (proxy.py).

Agrega, sin tocar la demo:
  * /api/v1/...            -> archivos.handle (API de archivos y llaves)
  * /home/archivos         -> panel.html (solo inscritos con cookie bunker_obra vigente)
  * /home/bunker-claude.zip-> bunker-claude.zip prearmado (mismo requisito)
  * /home                  -> para inscritos SIN sesión demo, una hoja con «Crear obra» y «Mis archivos»
  * inyectar()             -> enlace visible a la conexión en /home y /crear-obra.html de la demo

No importa proxy.py: recibe del proxy lo que necesita (el handler, el id ya validado desde la cookie
bunker_obra, y active(id) que vuelve a leer la inscripción en la base cada vez que se usa).
Solo biblioteca estándar, más el módulo hermano `archivos`.
"""
import base64
import hashlib
import json
import re
import sys

import archivos

PANEL, ZIP, HOME, API = "/home/archivos", "/home/bunker-claude.zip", "/home", "/api/v1"
ALBA = "/home/alba"  # cada empresa registrada habla con Alba en su propia conversación; sus pedidos van a /home/alba/v1/…
INYECTAR = frozenset({"/home", "/home/", "/crear-obra.html"})  # páginas de la demo donde se agrega el enlace
SIN_VALIDADORES = frozenset({"etag", "last-modified"})  # una página con enlace inyectado no se revalida contra la demo
MARCA = "<!--bunker-conexion-->"
ENLACE = MARCA + '<script src="/estatico/enlaces.js?v=ff7bec55"></script>'  # los botones se dibujan ahí, en la barra de arriba
_SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.I | re.S)


def _seguridad(tipo, largo, *extra):
    return [("Content-Type", tipo), ("Content-Length", str(largo)), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "SAMEORIGIN"), ("X-Robots-Tag", "noindex, nofollow"), ("Referrer-Policy", "no-referrer"), ("Connection", "close"), *extra]


def _enviar(h, n, cabeceras, datos):
    h.close_connection = True
    h.send_response(n)
    for k, v in cabeceras: h.send_header(k, v)
    h.end_headers()
    if h.command != "HEAD": h.wfile.write(datos)


def csp_panel(texto):
    """CSP del panel: sus scripts en línea se autorizan por hash exacto; no hay 'unsafe-inline' para scripts."""
    hashes = [f"'sha256-{base64.b64encode(hashlib.sha256(c.encode()).digest()).decode()}'" for a, c in _SCRIPT.findall(texto) if not re.search(r"\bsrc\s*=", a, re.I)]
    return ("default-src 'none'; script-src 'self' " + " ".join(hashes) + "; connect-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; "
            "font-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'self'")


def inyectar(datos):
    """Agrega el enlace antes de </body> (o al final). Idempotente."""
    if MARCA.encode() in datos: return datos
    z = datos.lower().rfind(b"</body>")
    return datos + ENLACE.encode() if z < 0 else datos[:z] + ENLACE.encode() + datos[z:]


def _error_json(h, n, mensaje):
    d = json.dumps({"error": {"message": mensaje}}, ensure_ascii=False).encode()
    _enviar(h, n, [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(d))), ("Cache-Control", "no-store"), ("Connection", "close")], d)


def purgar(aqui, existe):
    """Borra los archivos y llaves de inscripciones que olvidar() ya eliminó. No toca a las vigentes."""
    return archivos.purgar(aqui / "archivos.sqlite3", existe)


def _sin_acceso(h):
    """Sin pase vigente: a quien navega se le lleva a entrar con su correo; a lo demás, 401."""
    if h.command in ("GET", "HEAD") and "text/html" in h.headers.get("Accept", ""): return h.corto(303, "", ("Location", "/acceso"), ("Cache-Control", "no-store"))
    h.corto(401, "Tu sesión terminó. Vuelve a ingresar")


def _dueno(owner):
    """Un owner válido es un int (pruebas) o el texto «id:creado» (producción); bool y lo demás no cuentan."""
    return owner if type(owner) is int or (type(owner) is str and owner) else None


def atender(h, ruta, aqui, owner, demo, active, sitio):
    """True si el pedido era de este complemento y ya se respondió; False para que el proxy siga su camino.

    ruta: solo el path. owner: id de la cookie (int, o «id:creado» en producción) bunker_obra ya validada, o None. demo: hay sesión demo válida
    (nunca da acceso a nada de aquí). active(id)->bool: lee la inscripción en la base ahora mismo.
    """
    owner = _dueno(owner)
    if ruta == API or ruta.startswith(API + "/"):
        try: archivos.handle(h, _dueno(owner), active, aqui / "archivos.sqlite3", f"https://{sitio}")
        except Exception as e:
            print("api de archivos falló:", type(e).__name__, file=sys.stderr, flush=True)
            try: _error_json(h, 500, "Error interno")
            except Exception: pass
        h.close_connection = True  # el cuerpo puede quedar sin leer: no se reutiliza la conexión
        return True
    if ruta not in (PANEL, PANEL + "/", ZIP, HOME, HOME + "/", ALBA): return False
    vivo = _dueno(owner) is not None and bool(active(owner))  # vigencia en espera, por id, en cada uso
    if ruta in (HOME, HOME + "/"):
        if h.command not in ("GET", "HEAD") or demo or not vivo: return False  # la demo y quien no tiene pase siguen como antes
        h.aviso(200, "Tu espacio en Bunker.", '<p>Elige qué quieres hacer.</p>'
                f'<p><a href="{ALBA}" style="color:#F0A774">Hablar con Alba</a></p>'
                '<p><a href="/crear-obra.html" style="color:#F0A774">Crear mi obra</a></p>'
                '<p><a href="/mis-agentes" style="color:#F0A774">Mis agentes</a></p>'
                f'<p><a href="{PANEL}" style="color:#F0A774">Mis archivos y conexión con Claude</a></p>')
        return True
    if h.command not in ("GET", "HEAD"): h.corto(405, "Pedido no válido", ("Allow", "GET, HEAD")); return True
    if not vivo: _sin_acceso(h); return True
    if ruta == ALBA:
        texto = (aqui / "alba.html").read_text(encoding="utf-8"); d = texto.encode()
        _enviar(h, 200, _seguridad("text/html; charset=utf-8", len(d), ("Content-Security-Policy", csp_panel(texto))), d)
        return True
    if ruta == ZIP:
        try: d = (aqui / "bunker-claude.zip").read_bytes()
        except OSError: h.corto(503, "La descarga no está disponible. Intenta más tarde"); return True
        _enviar(h, 200, _seguridad("application/zip", len(d), ("Content-Disposition", 'attachment; filename="bunker-claude.zip"')), d)
        return True
    try: texto = (aqui / "panel.html").read_text(encoding="utf-8")
    except OSError: h.corto(503, "El panel no está disponible. Intenta más tarde"); return True
    d = texto.encode()
    _enviar(h, 200, _seguridad("text/html; charset=utf-8", len(d), ("Content-Security-Policy", csp_panel(texto))), d)
    return True
