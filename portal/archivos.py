"""API /api/v1 de archivos y llaves del Bunker (solo libreria estandar).

Punto de entrada:  handle(h, owner, active, db, origin)

  h       BaseHTTPRequestHandler de la peticion (se lee h.path, h.command, h.headers, h.rfile)
  owner   int | None   usuario ya validado desde la cookie bunker_obra; None si no hay sesion web
  active  callable(int) -> bool   vigencia de la inscripcion; se llama en cada uso de Bearer
  db      pathlib.Path   base sqlite (se crea sola)
  origin  str   Origin exacto aceptado para mutaciones web (p. ej. https://bunker.techforce.cl)

Escribe la respuesta completa en h.wfile. No toca el proxy ni sirve otras rutas: lo que no
cuelga de /api/v1 responde 404.
"""
import base64
import binascii
import hashlib
import ipaddress
import json
import pathlib
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from urllib.parse import quote

API_PREFIX = "/api/v1"

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_USER_BYTES = 50 * 1024 * 1024
MAX_USER_FILES = 100
MAX_ACTIVE_KEYS = 10
KEY_TTL_SECONDS = 30 * 86400
MAX_NAME_CHARS = 255
MAX_KEY_NAME_CHARS = 64
MAX_B64_CHARS = ((MAX_FILE_BYTES + 2) // 3) * 4
MAX_BODY_FILES = MAX_B64_CHARS + 8192
MAX_BODY_KEYS = 4096

# Limites de frecuencia (ventanas deslizantes en memoria, por proceso)
RATE_REQUESTS_PER_MIN = 300   # por usuario (web y Bearer comparten)
RATE_WRITES_PER_MIN = 60      # POST/DELETE por usuario
RATE_KEYS_PER_HOUR = 30       # llaves creadas por usuario
RATE_FAILED_AUTH = 20         # Bearer invalidos por IP cada 10 minutos
FAILED_AUTH_WINDOW = 600

_now = time.time  # reemplazable en pruebas

_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_KEY_ID_RE = re.compile(r"^[0-9a-f]{16}$")
_KEY_RE = re.compile(r"^bk_[A-Za-z0-9_-]{43}$")
_SCOPES = ("read", "read_write")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
  rowid_ INTEGER PRIMARY KEY AUTOINCREMENT,
  id TEXT NOT NULL UNIQUE,
  owner BLOB NOT NULL,
  name TEXT NOT NULL,
  size INTEGER NOT NULL,
  content BLOB NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS files_owner ON files(owner);
CREATE TABLE IF NOT EXISTS api_keys (
  rowid_ INTEGER PRIMARY KEY AUTOINCREMENT,
  id TEXT NOT NULL UNIQUE,
  owner BLOB NOT NULL,
  name TEXT NOT NULL,
  scope TEXT NOT NULL CHECK (scope IN ('read','read_write')),
  key_hash TEXT NOT NULL UNIQUE,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS api_keys_owner ON api_keys(owner);
"""

_init_lock = threading.Lock()
_initialized = set()


class ApiError(Exception):
    def __init__(self, status, message, headers=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.headers = headers or {}


# ---------------------------------------------------------------- frecuencia

_rate_lock = threading.Lock()
_rate = defaultdict(deque)


def reset_limits():
    with _rate_lock:
        _rate.clear()


def _hit(key, limit, window, count=True):
    """Registra un evento y devuelve 0 si cabe, o los segundos a esperar."""
    now = _now()
    with _rate_lock:
        q = _rate[key]
        while q and q[0] <= now - window:
            q.popleft()
        if len(q) >= limit:
            return max(1, int(q[0] + window - now) + 1)
        if count:
            q.append(now)
        elif not q:
            del _rate[key]
        if len(_rate) > 20000:  # poda de llaves ociosas
            for k in [k for k, v in _rate.items() if not v or v[-1] <= now - 3600]:
                del _rate[k]
        return 0


def _throttle(key, limit, window, count=True):
    wait = _hit(key, limit, window, count)
    if wait:
        raise ApiError(429, "Demasiadas solicitudes; reintenta en %d s." % wait,
                       {"Retry-After": str(wait)})


# ---------------------------------------------------------------- respuestas

def _send(h, status, payload=None, headers=None, raw=None, ctype=None):
    if raw is None:
        raw = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ctype = "application/json; charset=utf-8" if payload is not None else None
    h.send_response(status)
    if ctype:
        h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(raw)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("X-Content-Type-Options", "nosniff")
    for k, v in (headers or {}).items():
        h.send_header(k, v)
    h.end_headers()
    if raw and h.command != "HEAD":
        h.wfile.write(raw)


def _error(h, e):
    if e.status in (400, 411, 413, 415):
        h.close_connection = True  # cuerpo posiblemente sin leer
    _send(h, e.status, {"error": {"message": e.message}}, e.headers)


# ---------------------------------------------------------------- base de datos

def _connect(db):
    key = str(db)
    with _init_lock:
        first = key not in _initialized
        c = sqlite3.connect(key, timeout=15, isolation_level=None)
        if first:
            try:
                c.execute("PRAGMA journal_mode=WAL")
                c.executescript(_SCHEMA)
            except Exception:
                c.close()
                raise
            _initialized.add(key)
    c.execute("PRAGMA busy_timeout=15000")
    return c


class _Tx:
    """BEGIN IMMEDIATE ... COMMIT; serializa las cuotas entre hilos y procesos."""

    def __init__(self, c):
        self.c = c

    def __enter__(self):
        self.c.execute("BEGIN IMMEDIATE")
        return self.c

    def __exit__(self, et, ev, tb):
        self.c.execute("ROLLBACK" if et else "COMMIT")
        return False


# ---------------------------------------------------------------- validacion

def _body_json(h, limit):
    if "Transfer-Encoding" in h.headers:
        raise ApiError(411, "Se requiere Content-Length; no se admite Transfer-Encoding.")
    raw_len = h.headers.get("Content-Length")
    if raw_len is None:
        raise ApiError(411, "Se requiere Content-Length.")
    if not raw_len.isascii() or not raw_len.isdigit() or len(raw_len) > 12:
        raise ApiError(400, "Content-Length inválido.")
    n = int(raw_len)
    if n > limit:
        raise ApiError(413, "Cuerpo demasiado grande.")
    ctype = (h.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if ctype != "application/json":
        raise ApiError(415, "Content-Type debe ser application/json.")
    data = h.rfile.read(n) if n else b""
    if len(data) != n:
        raise ApiError(400, "Cuerpo incompleto.")

    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError("clave duplicada")
            d[k] = v
        return d

    def bad_const(_):
        raise ValueError("constante no valida")

    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad_const)
    except (ValueError, RecursionError):
        raise ApiError(400, "JSON inválido.")
    if not isinstance(obj, dict):
        raise ApiError(400, "El cuerpo debe ser un objeto JSON.")
    return obj


def _check_fields(obj, required):
    if set(obj) != set(required):
        raise ApiError(400, "Campos esperados: %s." % ", ".join(required))


def _valid_label(s, field, maxlen):
    if not isinstance(s, str) or not s:
        raise ApiError(400, "%s debe ser texto no vacío." % field)
    if len(s) > maxlen:
        raise ApiError(400, "%s supera %d caracteres." % (field, maxlen))
    if s != s.strip():
        raise ApiError(400, "%s no puede empezar ni terminar con espacios." % field)
    for ch in s:
        if ord(ch) < 32 or ord(ch) == 127 or 0x80 <= ord(ch) < 0xA0 or ch in "\u2028\u2029":
            raise ApiError(400, "%s contiene caracteres de control." % field)
    try:
        s.encode("utf-8")
    except UnicodeEncodeError:
        raise ApiError(400, "%s no es Unicode válido." % field)
    return s


def _valid_filename(s):
    _valid_label(s, "name", MAX_NAME_CHARS)
    if "/" in s or "\\" in s:
        raise ApiError(400, "name no puede contener separadores de ruta.")
    if s in (".", ".."):
        raise ApiError(400, "name inválido.")
    if len(s.encode("utf-8")) > MAX_NAME_CHARS:
        raise ApiError(400, "name supera %d bytes." % MAX_NAME_CHARS)
    return s


def _decode_b64(s):
    if not isinstance(s, str):
        raise ApiError(400, "content_base64 debe ser texto.")
    if len(s) > MAX_B64_CHARS:
        raise ApiError(413, "El archivo supera el máximo de 5 MiB.")
    if not s.isascii():
        raise ApiError(400, "content_base64 inválido.")
    try:
        data = base64.b64decode(s.encode("ascii"), validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(400, "content_base64 inválido.")
    if len(data) > MAX_FILE_BYTES:
        raise ApiError(413, "El archivo supera el máximo de 5 MiB.")
    return data


# ---------------------------------------------------------------- autenticacion

class _Principal:
    def __init__(self, uid, web, scope=None):
        self.uid, self.web, self.scope = uid, web, scope


def _client_ip(h):
    """IP del cliente. CF-Connecting-IP solo se acepta si el par directo es loopback
    (el tunel de Cloudflare local) y el valor es una IP valida; si no, la del par."""
    try:
        peer = h.client_address[0]
    except Exception:
        return "?"
    try:
        if ipaddress.ip_address(peer).is_loopback:
            cf = h.headers.get("CF-Connecting-IP")
            if cf:
                return str(ipaddress.ip_address(cf.strip()))
    except ValueError:
        pass
    return peer


def _authenticate(h, owner, active, db):
    auth = h.headers.get("Authorization")
    if owner is not None:
        if auth is not None:
            raise ApiError(400, "No mezcles Authorization con la sesión web.")
        return _Principal(owner, True)
    ip = _client_ip(h)
    # frena la fuerza bruta antes de tocar la base
    _throttle(("authfail", ip), RATE_FAILED_AUTH, FAILED_AUTH_WINDOW, count=False)

    def fail(msg="No autenticado."):
        _hit(("authfail", ip), RATE_FAILED_AUTH, FAILED_AUTH_WINDOW)
        return ApiError(401, msg, {"WWW-Authenticate": "Bearer"})

    if not auth:
        raise ApiError(401, "No autenticado.", {"WWW-Authenticate": "Bearer"})
    parts = auth.split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer" or not _KEY_RE.match(parts[1]):
        raise fail()
    digest = hashlib.sha256(parts[1].encode("ascii")).hexdigest()
    c = _connect(db)
    try:
        row = c.execute("SELECT owner, scope, expires_at FROM api_keys WHERE key_hash=?",
                        (digest,)).fetchone()
    finally:
        c.close()
    if not row or row[2] <= _now():
        raise fail()
    uid = row[0]
    try:
        ok = bool(active(uid))
    except Exception:
        raise ApiError(503, "No se pudo verificar la inscripción.")
    if not ok:
        raise fail("Inscripción no vigente.")
    return _Principal(uid, False, row[1])


# ---------------------------------------------------------------- rutas

def _meta(row):
    return {"id": row[0], "name": row[1], "size": row[2]}


def _files_list(h, p, db):
    c = _connect(db)
    try:
        rows = c.execute("SELECT id,name,size FROM files WHERE owner=? ORDER BY rowid_",
                         (p.uid,)).fetchall()
    finally:
        c.close()
    _send(h, 200, {"data": [_meta(r) for r in rows]})


def _files_create(h, p, db):
    obj = _body_json(h, MAX_BODY_FILES)
    _check_fields(obj, ("name", "content_base64"))
    name = _valid_filename(obj["name"])
    data = _decode_b64(obj["content_base64"])
    fid = secrets.token_hex(16)
    c = _connect(db)
    try:
        with _Tx(c):
            n, total = c.execute("SELECT COUNT(*), COALESCE(SUM(size),0) FROM files WHERE owner=?",
                                 (p.uid,)).fetchone()
            if n >= MAX_USER_FILES:
                raise ApiError(409, "Límite de %d archivos alcanzado." % MAX_USER_FILES)
            if total + len(data) > MAX_USER_BYTES:
                raise ApiError(409, "Cuota de 50 MiB excedida.")
            c.execute("INSERT INTO files(id,owner,name,size,content,created_at) VALUES(?,?,?,?,?,?)",
                      (fid, p.uid, name, len(data), data, int(_now())))
    finally:
        c.close()
    _send(h, 201, {"data": {"id": fid, "name": name, "size": len(data)}})


def _ascii_fallback(name):
    out = "".join(ch if (32 <= ord(ch) < 127 and ch not in '"\\%;') else "_" for ch in name)
    return out or "archivo"


def _files_get(h, p, db, fid):
    c = _connect(db)
    try:
        row = c.execute("SELECT name, content FROM files WHERE id=? AND owner=?",
                        (fid, p.uid)).fetchone()
    finally:
        c.close()
    if not row:
        raise ApiError(404, "Archivo no encontrado.")
    name, content = row
    cd = 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (_ascii_fallback(name),
                                                              quote(name, safe=""))
    _send(h, 200, raw=bytes(content), ctype="application/octet-stream",
          headers={"Content-Disposition": cd})


def _files_delete(h, p, db, fid):
    c = _connect(db)
    try:
        cur = c.execute("DELETE FROM files WHERE id=? AND owner=?", (fid, p.uid))
        gone = cur.rowcount
    finally:
        c.close()
    if not gone:
        raise ApiError(404, "Archivo no encontrado.")
    _send(h, 204)


def _keys_list(h, p, db):
    c = _connect(db)
    try:
        rows = c.execute("SELECT id,name,scope,expires_at FROM api_keys "
                         "WHERE owner=? AND expires_at>? ORDER BY rowid_",
                         (p.uid, int(_now()))).fetchall()
    finally:
        c.close()
    _send(h, 200, {"data": [{"id": r[0], "name": r[1], "scope": r[2], "expires_at": r[3]}
                            for r in rows]})


def _keys_create(h, p, db):
    obj = _body_json(h, MAX_BODY_KEYS)
    _check_fields(obj, ("name", "scope"))
    name = _valid_label(obj["name"], "name", MAX_KEY_NAME_CHARS)
    scope = obj["scope"]
    if scope not in _SCOPES:  # incluye tipos no hashables vía str() abajo
        raise ApiError(400, 'scope debe ser "read" o "read_write".')
    _throttle(("keys", p.uid), RATE_KEYS_PER_HOUR, 3600)
    key = "bk_" + secrets.token_urlsafe(32)
    kid = secrets.token_hex(8)
    now = int(_now())
    exp = now + KEY_TTL_SECONDS
    c = _connect(db)
    try:
        with _Tx(c):
            c.execute("DELETE FROM api_keys WHERE expires_at<=?", (now,))
            (n,) = c.execute("SELECT COUNT(*) FROM api_keys WHERE owner=?", (p.uid,)).fetchone()
            if n >= MAX_ACTIVE_KEYS:
                raise ApiError(409, "Máximo de %d llaves activas." % MAX_ACTIVE_KEYS)
            c.execute("INSERT INTO api_keys(id,owner,name,scope,key_hash,created_at,expires_at) "
                      "VALUES(?,?,?,?,?,?,?)",
                      (kid, p.uid, name, scope, hashlib.sha256(key.encode("ascii")).hexdigest(),
                       now, exp))
    finally:
        c.close()
    _send(h, 201, {"data": {"id": kid, "name": name, "scope": scope, "expires_at": exp,
                            "key": key}})


def _keys_delete(h, p, db, kid):
    c = _connect(db)
    try:
        gone = c.execute("DELETE FROM api_keys WHERE id=? AND owner=?", (kid, p.uid)).rowcount
    finally:
        c.close()
    if not gone:
        raise ApiError(404, "Llave no encontrada.")
    _send(h, 204)


# ---------------------------------------------------------------- despacho

def _route(method, path):
    """Devuelve (nombre, arg, metodos_permitidos) o None si la ruta no existe."""
    if path == API_PREFIX + "/files":
        return "files", None, ("GET", "POST")
    if path == API_PREFIX + "/keys":
        return "keys", None, ("GET", "POST")
    pre = API_PREFIX + "/files/"
    if path.startswith(pre) and _ID_RE.match(path[len(pre):]):
        return "file", path[len(pre):], ("GET", "DELETE")
    pre = API_PREFIX + "/keys/"
    if path.startswith(pre) and _KEY_ID_RE.match(path[len(pre):]):
        return "key", path[len(pre):], ("DELETE",)
    return None


def purgar(db, existe):
    """Borra archivos y llaves cuyo owner ya no existe: existe(owner) -> bool, lo decide quien conoce las inscripciones.

    No crea la base si no existe. Primero decide con todos los owners (si existe() falla, no se borra nada) y
    recién después borra, en una sola transacción. Devuelve (archivos, llaves) borrados.
    """
    if not pathlib.Path(db).exists():
        return (0, 0)
    c = _connect(db)
    try:
        duenos = {r[0] for t in ("files", "api_keys") for r in c.execute(f"SELECT DISTINCT owner FROM {t}")}
        fuera = [o for o in duenos if not existe(o)]
        n = [0, 0]
        c.execute("BEGIN IMMEDIATE")
        try:
            for o in fuera:
                n[0] += c.execute("DELETE FROM files WHERE owner=?", (o,)).rowcount
                n[1] += c.execute("DELETE FROM api_keys WHERE owner=?", (o,)).rowcount
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise
        return tuple(n)
    finally:
        c.close()


def handle(h, owner, active, db, origin):
    try:
        method = h.command
        path = h.path.split("?", 1)[0].split("#", 1)[0]
        route = _route(method, path)
        if route is None:
            raise ApiError(404, "Ruta no encontrada.")
        name, arg, allowed = route
        if method not in allowed:
            raise ApiError(405, "Método no permitido.", {"Allow": ", ".join(allowed)})
        mutation = method in ("POST", "DELETE")

        p = _authenticate(h, owner, active, db)
        _throttle(("req", p.uid), RATE_REQUESTS_PER_MIN, 60)

        if p.web:
            if mutation and h.headers.get("Origin") != origin:
                raise ApiError(403, "Origin no permitido.")
        else:
            if name in ("keys", "key"):
                raise ApiError(403, "Las llaves solo se gestionan desde la web.")
            if name == "file" and method == "DELETE":
                raise ApiError(403, "Borrar archivos solo se permite desde la web.")
            if mutation and p.scope != "read_write":
                raise ApiError(403, "La llave es de solo lectura.")
        if mutation:
            _throttle(("write", p.uid), RATE_WRITES_PER_MIN, 60)

        if name == "files":
            (_files_list if method == "GET" else _files_create)(h, p, db)
        elif name == "file":
            (_files_get if method == "GET" else _files_delete)(h, p, db, arg)
        elif name == "keys":
            (_keys_list if method == "GET" else _keys_create)(h, p, db)
        else:
            _keys_delete(h, p, db, arg)
    except ApiError as e:
        _error(h, e)
    except sqlite3.Error:
        _error(h, ApiError(503, "Base de datos no disponible."))
    except (BrokenPipeError, ConnectionResetError):
        h.close_connection = True
    except Exception:
        _error(h, ApiError(500, "Error interno."))
