"""Manda por correo, con Resend, un aviso que el gerente ya aprobó. Parte apagado: se enciende con BUNKER_CORREO=1.

La dirección la escribe la persona al aprobar. No sale del aviso ni de un modelo. La llave se lee del archivo en cada envío y no se anota en ninguna parte.
"""
import os
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from bunker_shared import conexiones

URL = "https://api.resend.com/emails"
ESPERA = 4  # segundos por intento. La decisión ya está guardada: el gerente no espera más que esto
MOTIVOS = {401: "Resend no aceptó la llave", 403: "Resend no aceptó la llave o el remitente", 409: "Resend ya tiene otro correo para este aviso",
           422: "Resend no aceptó la dirección o el contenido", 429: "se llegó al límite de correos de Resend"}


class NoSalio(Exception):
    """El motivo, en palabras que puede leer el gerente. Nunca trae la llave."""


def encendido(tenant=None):
    """La empresa que conectó su Resend envía con su cuenta. Las demás, solo si se pidió con BUNKER_CORREO=1."""
    return os.environ.get("BUNKER_CORREO") == "1" or conexiones.leer(tenant, "resend") is not None


def _llave(tenant=None):
    if propia := conexiones.leer(tenant, "resend"):
        return propia["llave"], propia["remitente"]
    ruta = Path(os.environ.get("BUNKER_CORREO_LLAVE_ARCHIVO") or "~/.config/hack/resend-alba.env").expanduser()
    try:
        pares = dict(x.split("=", 1) for x in ruta.read_text(encoding="utf-8").splitlines() if "=" in x and not x.lstrip().startswith("#"))
    except (OSError, UnicodeDecodeError):
        raise NoSalio("falta la llave de Resend") from None
    llave, remitente = (pares.get(k, "").strip().strip("'\"") for k in ("RESEND_ALBA_API_KEY", "RESEND_ALBA_FROM"))
    if not llave or not remitente:
        raise NoSalio("falta la llave de Resend")
    if not (llave + remitente).isascii() or not (llave + remitente).isprintable():
        raise NoSalio("la llave de Resend está mal escrita")
    return llave, remitente


def armar(a):
    """(asunto, html, texto) con lo que decía el aviso al aprobarlo, sin cambiarle nada."""
    cuando = datetime.fromisoformat(a["cuando"]).astimezone(ZoneInfo("America/Santiago"))
    partes = [("Obra", a["obra"]), ("Qué pasa", "\n".join(x for x in (a["titulo"], a["respaldo"]) if x)), ("Qué se aprobó", a["texto"]),
              ("Quién lo aprobó", f"{a['cargo']}, el {cuando:%d-%m-%Y} a las {cuando:%H:%M}")]
    if a["nota"]:
        partes.append(("Nota de quien aprobó", a["nota"]))
    pie = "Bunker no contrata, no paga y no firma: este correo solo informa una decisión."
    if os.environ.get("BUNKER_DATOS_INVENTADOS") == "1":
        pie = "Es una demostración: la empresa, la obra y los montos son inventados. " + pie
    parrafo = lambda t: escape(t).replace("\n", "<br>")
    html = ('<!doctype html><html lang="es"><head><meta charset="utf-8"></head><body style="margin:0;padding:24px;font:16px/1.5 Arial,sans-serif;color:#14211f">'
            '<div style="max-width:600px;margin:0 auto"><p>Hola:</p><p>Te escribe Alba, de Bunker. Se aprobó esta decisión:</p>'
            + "".join(f'<h2 style="font-size:15px;margin:20px 0 4px;color:#1d6b57">{n}</h2><p style="margin:0">{parrafo(t)}</p>' for n, t in partes)
            + f'<p style="margin-top:28px;padding-top:12px;border-top:1px solid #d5dedb;font-size:14px;color:#4c5d59">{pie}</p></div></body></html>')
    texto = "Hola:\n\nTe escribe Alba, de Bunker. Se aprobó esta decisión:\n\n" + "\n\n".join(f"{n}\n{t}" for n, t in partes) + f"\n\n{pie}\n"
    return " ".join(f"{a['obra']}: {a['titulo']}".split()), html, texto


def destinos():
    """A quién puede salir un borrador escrito en la demo, que es pública: solo a las direcciones de esta lista. Vacía, no sale ninguno."""
    return {x.strip().lower() for x in os.environ.get("BUNKER_CORREO_DESTINOS", "").split(",") if x.strip()}


def enviar_borrador(para, asunto, cuerpo, idempotencia, tenant=None):
    """El correo que la persona leyó, editó y aprobó, tal cual. Si los datos son inventados, el pie lo dice."""
    pie = "Enviado con Bunker. Es una demostración: la empresa, la obra y los montos son inventados." if os.environ.get("BUNKER_DATOS_INVENTADOS") == "1" else "Enviado con Bunker."
    html = ('<!doctype html><html lang="es"><head><meta charset="utf-8"></head><body style="margin:0;padding:24px;font:16px/1.5 Arial,sans-serif;color:#14211f"><div style="max-width:600px;margin:0 auto">'
            + "".join(f'<p>{escape(p).replace(chr(10), "<br>")}</p>' for p in cuerpo.strip().split("\n\n"))
            + f'<p style="margin-top:28px;padding-top:12px;border-top:1px solid #d5dedb;font-size:14px;color:#4c5d59">{pie}</p></div></body></html>')
    return _entregar(para, " ".join(asunto.split()), html, f"{cuerpo.strip()}\n\n{pie}\n", idempotencia, tenant)


def enviar(a, para, idempotencia, tenant=None):
    """El id que entrega Resend si aceptó el correo. Si no, NoSalio. Repite una sola vez, con la misma clave: Resend no lo manda dos veces."""
    return _entregar(para, *armar(a), idempotencia, tenant)


def _entregar(para, asunto, html, texto, idempotencia, tenant):
    llave, remitente = _llave(tenant)
    for intento in (1, 2):
        try:
            r = httpx.post(URL, json={"from": f"Alba <{remitente}>", "to": [para], "subject": asunto, "html": html, "text": texto}, timeout=ESPERA, trust_env=False,
                           headers={"Authorization": f"Bearer {llave}", "Idempotency-Key": idempotencia})
        except httpx.HTTPError:
            if intento == 2:
                raise NoSalio("Resend no respondió, así que no sabemos si salió") from None
            continue
        if r.status_code < 500 or intento == 2:
            break
    if r.status_code >= 500:
        raise NoSalio(f"Resend tiene un problema (código {r.status_code})")
    if not r.is_success:
        raise NoSalio(MOTIVOS.get(r.status_code, f"Resend lo rechazó (código {r.status_code})"))
    try:
        id_resend = r.json()["id"]
    except (ValueError, LookupError, TypeError):
        id_resend = None
    if not isinstance(id_resend, str) or not id_resend:
        raise NoSalio("Resend contestó sin confirmar el envío")
    return id_resend
