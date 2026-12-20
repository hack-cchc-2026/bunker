"""Los correos que le llegan a la Alba de cada empresa, en la cuenta de Resend de esa empresa. Solo mira si hay conexiones encendidas.

Entra lo que viene de una dirección autorizada y con el remitente comprobado por Resend. Lo demás se ignora y no se vuelve a mirar."""
import logging
import re
import time
from datetime import datetime

import httpx
from bunker_shared import conexiones

CADA = 20  # segundos
log = logging.getLogger("bunker")
intentos = {}


def _sola(direccion):
    m = re.search(r"<([^<>]+)>\s*$", direccion or "")
    return (m[1] if m else direccion or "").strip().lower()


def _traer(llave, ruta):
    r = httpx.get(conexiones.RESEND + ruta, headers={"Authorization": f"Bearer {llave}"}, timeout=15, trust_env=False)
    return r.raise_for_status().json()


def nuevos(tenant, c):
    """(id, correo) de cada uno que sirve, del más viejo al más nuevo. Los que no sirven quedan vistos."""
    for m in reversed(_traer(c["llave"], "/emails/receiving?limit=50")["data"]):
        if conexiones.visto(tenant, m["id"]) or c["recibe_en"].lower() not in map(_sola, m["to"]):
            continue
        if datetime.fromisoformat(m["created_at"]) < datetime.fromisoformat(c["desde"]) or _sola(m["from"]) not in c["autorizados"]:
            conexiones.marcar_visto(tenant, m["id"])
            continue
        e = _traer(c["llave"], "/emails/receiving/" + m["id"])
        comprobado = e.get("authentication") or {}
        texto = (e.get("text") or "").strip()
        if _sola(e["from"]) not in c["autorizados"] or "pass" not in (comprobado.get("dkim"), comprobado.get("dmarc")) or not texto or len(texto) > 4800:
            conexiones.marcar_visto(tenant, m["id"])
            continue
        yield m["id"], {"de": _sola(e["from"])[:120], "asunto": (e.get("subject") or "")[:200], "texto": texto}


def revisar(tenant, entregar):
    """Una vuelta por la casilla de una empresa. Si entregar falla, lo intenta tres veces en total."""
    c = conexiones.leer(tenant, "resend")
    if not c or not c["recibe_en"]:
        return
    for id_correo, correo in nuevos(tenant, c):
        try:
            entregar(tenant, correo)
        except Exception as e:
            intentos[id_correo] = intentos.get(id_correo, 0) + 1
            log.warning("no se pudo entregar un correo recibido (%s)", type(e).__name__)
            if intentos[id_correo] < 3:
                continue
        intentos.pop(id_correo, None)
        conexiones.marcar_visto(tenant, id_correo)


def vigilar(tenants, entregar):
    while True:
        for t in tenants:
            try:
                revisar(t, entregar)
            except Exception as e:  # la casilla de una empresa no detiene a las otras. Sin detalle: podría traer datos
                log.warning("no se pudo mirar la casilla de una empresa (%s)", type(e).__name__)
        time.sleep(CADA)
