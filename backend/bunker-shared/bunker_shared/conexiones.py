"""Las cuentas propias de cada empresa: su OpenAI, para que Alba entienda, y su Resend, para que escriba y reciba.

Apagado por defecto. Se enciende con BUNKER_CONEXIONES (el archivo de datos) y BUNKER_CONEXIONES_LLAVE_ARCHIVO (32 bytes en base64, fuera del repositorio).
Todo se guarda cifrado con AES-256-GCM y amarrado a su empresa: una fila copiada a otra empresa no se puede leer. La llave de la cuenta nunca vuelve a la pantalla.
"""
import base64
import contextvars
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import httpx

OPENAI, RESEND = "https://api.openai.com/v1", "https://api.resend.com"
SERVICIOS = ("openai", "resend")
empresa_actual = contextvars.ContextVar("empresa_actual", default=None)  # de quién es el mensaje que se está contestando
_descontado = contextvars.ContextVar("_descontado", default=False)  # un mensaje descuenta una sola vez, aunque use el modelo dos veces
_con_tope = contextvars.ContextVar("_con_tope", default=True)


class NoSirve(Exception):
    """El motivo, en palabras para quien está conectando. Nunca trae la llave."""


def encendido():
    return bool(os.environ.get("BUNKER_CONEXIONES") and os.environ.get("BUNKER_CONEXIONES_LLAVE_ARCHIVO"))


def _cifra():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # solo hace falta si está encendido
    llave = base64.b64decode(Path(os.environ["BUNKER_CONEXIONES_LLAVE_ARCHIVO"]).expanduser().read_text().strip(), validate=True)
    if len(llave) != 32:
        raise ValueError("La llave de las conexiones debe tener 32 bytes")
    return AESGCM(llave)


def _abrir():
    ruta = Path(os.environ["BUNKER_CONEXIONES"]).expanduser()
    if not ruta.exists():
        os.close(os.open(ruta, os.O_CREAT | os.O_WRONLY, 0o600))
    con = sqlite3.connect(ruta, timeout=5)
    con.execute("create table if not exists conexiones (tenant_id text, servicio text, datos blob not null, primary key (tenant_id, servicio))")
    con.execute("create table if not exists vistos (tenant_id text, id text, primary key (tenant_id, id))")
    con.execute("create table if not exists prueba (tenant_id text primary key, usados integer not null)")
    return con


def _amarra(tenant, servicio):
    return json.dumps([tenant, servicio]).encode()


def guardar(tenant, servicio, **datos):
    datos["desde"] = datetime.now(timezone.utc).isoformat()
    nonce = secrets.token_bytes(12)
    cerrado = nonce + _cifra().encrypt(nonce, json.dumps(datos).encode(), _amarra(tenant, servicio))
    with closing(_abrir()) as con, con:
        con.execute("insert or replace into conexiones values (?, ?, ?)", (tenant, servicio, cerrado))


def leer(tenant, servicio):
    """Los datos de la conexión, con su llave. None si la empresa no la tiene. Si no se puede abrir, falla: no se usa la cuenta de otro."""
    if not tenant or not encendido():
        return None
    with closing(_abrir()) as con:
        fila = con.execute("select datos from conexiones where (tenant_id, servicio) = (?, ?)", (tenant, servicio)).fetchone()
    return json.loads(_cifra().decrypt(fila[0][:12], fila[0][12:], _amarra(tenant, servicio))) if fila else None


def borrar(tenant, servicio):
    with closing(_abrir()) as con, con:
        con.execute("delete from conexiones where (tenant_id, servicio) = (?, ?)", (tenant, servicio))


def prueba_total():
    return max(0, int(os.environ.get("BUNKER_PRUEBA_MENSAJES", "50")))


def prueba_quedan(tenant):
    with closing(_abrir()) as con:
        fila = con.execute("select usados from prueba where tenant_id = ?", (tenant,)).fetchone()
    return max(0, prueba_total() - (fila[0] if fila else 0))


def atender(tenant, con_tope=True):
    """Empieza un mensaje de esta empresa. `con_tope`: si gasta de sus mensajes de prueba."""
    _con_tope.set(con_tope)
    empresa_actual.set(tenant)
    _descontado.set(False)


def _descontar(tenant):
    """Gasta un mensaje de la prueba. False si ya no quedan. En un solo paso, para que dos mensajes a la vez no usen el mismo."""
    if _descontado.get():
        return True
    with closing(_abrir()) as con, con:
        con.execute("insert or ignore into prueba values (?, 0)", (tenant,))
        queda = con.execute("update prueba set usados = usados + 1 where tenant_id = ? and usados < ?", (tenant, prueba_total())).rowcount == 1
    _descontado.set(queda)
    return queda


def resumen(tenant):
    """Lo que puede ver la pantalla: la llave, solo por sus cuatro últimos caracteres."""
    r = {}
    for s in SERVICIOS:
        d = leer(tenant, s)
        r[s] = {"conectado": True, "llave_termina_en": d["llave"][-4:], **{k: v for k, v in d.items() if k != "llave"}} if d else {"conectado": False}
    r["openai"]["prueba"] = {"total": prueba_total(), "quedan": prueba_quedan(tenant)}
    return r


def visto(tenant, id_correo):
    with closing(_abrir()) as con:
        return con.execute("select 1 from vistos where (tenant_id, id) = (?, ?)", (tenant, id_correo)).fetchone() is not None


def marcar_visto(tenant, id_correo):
    with closing(_abrir()) as con, con:
        con.execute("insert or ignore into vistos values (?, ?)", (tenant, id_correo))


def _pedir(metodo, url, llave, quien, espera=15, **mas):
    if not llave.isascii() or not llave.isprintable() or re.search(r"\s", llave):
        raise NoSirve(f"La llave de {quien} está mal copiada")
    try:
        return httpx.request(metodo, url, headers={"Authorization": f"Bearer {llave}"}, timeout=espera, trust_env=False, **mas)
    except httpx.HTTPError:
        raise NoSirve(f"{quien} no respondió. Intenta de nuevo") from None


def modelos_openai(llave):
    """Los modelos que esa cuenta puede usar: la persona elige uno de la lista."""
    r = _pedir("GET", OPENAI + "/models", llave, "OpenAI")
    if r.status_code in (401, 403):
        raise NoSirve("OpenAI no aceptó la llave")
    try:
        return sorted(m["id"] for m in r.raise_for_status().json()["data"])
    except (httpx.HTTPError, ValueError, LookupError, TypeError):
        raise NoSirve("OpenAI no entregó la lista de modelos") from None


def conectar_openai(tenant, llave, modelo):
    """Prueba la llave y el modelo con la misma forma que usa Alba. Solo si contesta, se guarda."""
    r = _pedir("POST", OPENAI + "/chat/completions", llave, "OpenAI", espera=30, json={"model": modelo, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": 'Responde este JSON: {"ok": true}'}]})
    if not r.is_success:
        raise NoSirve({401: "OpenAI no aceptó la llave", 403: "OpenAI no aceptó la llave", 404: "Esa cuenta de OpenAI no tiene ese modelo", 429: "La cuenta de OpenAI no tiene saldo o llegó a su límite"}
                      .get(r.status_code, "Ese modelo de OpenAI no sirve para conversar con Alba"))
    try:
        json.loads(r.json()["choices"][0]["message"]["content"])
    except (ValueError, LookupError, TypeError):
        raise NoSirve("Ese modelo de OpenAI no sirve para conversar con Alba") from None
    guardar(tenant, "openai", llave=llave, modelo=modelo)


def conectar_resend(tenant, llave, remitente, recibe_en=None, autorizados=()):
    """Comprueba que la cuenta pueda enviar desde esa dirección y, si se pidió, recibir en la otra. No manda ningún correo."""
    r = _pedir("GET", RESEND + "/domains", llave, "Resend")
    if r.status_code in (400, 401, 403):
        limitada = "restricted" in r.text
        raise NoSirve("Esa llave de Resend solo sirve para enviar. Crea una con acceso completo" if limitada else "Resend no aceptó la llave")
    try:
        dominios = {d["name"].lower(): d for d in r.raise_for_status().json()["data"]}
    except (httpx.HTTPError, ValueError, LookupError, TypeError):
        raise NoSirve("Resend no entregó la lista de dominios") from None
    propio = lambda direccion: dominios.get(direccion.rpartition("@")[2].lower())
    puede = lambda d, que: (d.get("capabilities") or {}).get(que) == "enabled"
    if not (d := propio(remitente)) or d.get("status") != "verified" or not puede(d, "sending"):
        raise NoSirve("El dominio del remitente no está verificado para enviar en esa cuenta de Resend")
    if recibe_en and (not (d := propio(recibe_en)) or not puede(d, "receiving")):
        raise NoSirve("El dominio donde recibe Alba no tiene activada la recepción en esa cuenta de Resend")
    if recibe_en and not autorizados:
        raise NoSirve("Falta decir desde qué direcciones pueden escribirle a Alba")
    guardar(tenant, "resend", llave=llave, remitente=remitente, recibe_en=recibe_en, autorizados=sorted({a.lower() for a in autorizados}))


def nombre_modelo(tenant):
    """(nombre, si es de su propia cuenta), solo para mostrarlo: no descuenta mensajes de prueba ni entrega la llave."""
    if propia := leer(tenant, "openai"):
        return propia["modelo"], True
    return (os.environ.get("BUNKER_LLM_MODELO", "qwen3.6:27b") if os.environ.get("BUNKER_LLM_URL") else None), False


def modelo():
    """(dirección, llave, parámetros) del modelo de la empresa que escribió. Sin uno propio, usa el de Bunker mientras le queden mensajes de prueba.
    None si no hay ninguno: Alba sigue contestando con sus reglas."""
    tenant = empresa_actual.get()
    if propia := leer(tenant, "openai"):
        return OPENAI, propia["llave"], {"model": propia["modelo"]}
    if not (url := os.environ.get("BUNKER_LLM_URL")):
        return None
    if tenant and encendido() and _con_tope.get() and not _descontar(tenant):
        return None
    return url, os.environ.get("BUNKER_LLM_LLAVE", "ollama"), {"model": os.environ.get("BUNKER_LLM_MODELO", "qwen3.6:27b"), "temperature": 0, "reasoning_effort": "none"}
