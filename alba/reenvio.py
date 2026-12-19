"""Un solo origen: la página habla solo con este servidor, que reenvía a la API y a los agentes.

Pasan la cookie de sesión, el cuerpo, su tipo y de qué página viene. Lo demás que mande el navegador se descarta, para que
nadie invente su identidad con un encabezado. Quién puede ver cada obra lo deciden la API y los agentes, no este archivo.
"""
import os
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request, Response

DESTINOS = {"caja": os.environ.get("BUNKER_CAJA_URL", "http://127.0.0.1:19005").rstrip("/"),
            "agentes": os.environ.get("BUNKER_AGENTES_URL", "http://127.0.0.1:19007").rstrip("/")}
COOKIE = "bunker_sesion"
VAN = ("origin", "sec-fetch-site")
VUELVEN = ("content-type", "content-disposition", "cache-control", "retry-after")
MAXIMO = 10 * 1024 * 1024
router = APIRouter()


def con_login():
    return os.environ.get("BUNKER_LOGIN", "").strip() not in ("", "0")


def mismo_origen(request: Request):
    """La cookie no distingue puertos: una página de otro puerto de esta máquina no puede mandar acciones."""
    origen = request.headers.get("origin")
    ajeno = (origen and urlsplit(origen).netloc != request.headers.get("host")
             or request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none"))
    if request.method not in ("GET", "HEAD") and ajeno:
        raise HTTPException(403, "Ese pedido viene de otra página")


async def pedir(destino, ruta, request, metodo="GET", consulta=b"", cuerpo=None):
    encabezados = {k: request.headers[k] for k in VAN if k in request.headers}
    if COOKIE in request.cookies:
        encabezados["cookie"] = f"{COOKIE}={request.cookies[COOKIE]}"
    if cuerpo and request.headers.get("content-type"):
        encabezados["content-type"] = request.headers["content-type"]
    url = httpx.URL(DESTINOS[destino])
    url = url.copy_with(raw_path=url.raw_path.rstrip(b"/") + b"/" + ruta.lstrip(b"/") + (b"?" + consulta if consulta else b""))
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(150, connect=3), trust_env=False) as c:
            return await c.request(metodo, url, headers=encabezados, content=cuerpo)
    except httpx.HTTPError:
        raise HTTPException(503, "Bunker no responde. Intenta de nuevo en un momento")


async def con_sesion(request: Request):
    """Dependencia: quién está conectado, según la API. Sin BUNKER_LOGIN no se pide (modo demostración)."""
    mismo_origen(request)
    if not con_login():
        return None
    if COOKIE not in request.cookies:
        raise HTTPException(401, "Entra con tu correo y tu clave")
    r = await pedir("caja", b"/sesion", request)
    if r.status_code in (401, 403):
        raise HTTPException(401, "Tu sesión terminó. Entra de nuevo")
    if r.status_code != 200:
        raise HTTPException(503, "No pude revisar tu sesión. Intenta de nuevo")
    return r.json()


@router.api_route("/api/{destino}/{ruta:path}", methods=["GET", "POST"])
async def reenviar(destino: str, ruta: str, request: Request):
    if destino not in DESTINOS:
        raise HTTPException(404, "Esa dirección no existe")
    mismo_origen(request)
    cuerpo = bytearray()
    async for parte in request.stream():
        cuerpo += parte
        if len(cuerpo) > MAXIMO:
            raise HTTPException(413, "El archivo es muy grande")
    cruda = request.scope["raw_path"].split(b"?")[0].split(f"/api/{destino}".encode(), 1)[1]   # conserva tildes y espacios codificados
    r = await pedir(destino, cruda, request, request.method, request.scope["query_string"], bytes(cuerpo) or None)
    salida = Response(r.content, r.status_code, {k: r.headers[k] for k in VUELVEN if k in r.headers})
    for galleta in r.headers.get_list("set-cookie"):
        if galleta.startswith(COOKIE + "="):
            salida.headers.append("set-cookie", galleta)
    salida.headers.setdefault("cache-control", "no-store")
    return salida
