"""Qué hizo cada quien, para mostrarlo en pantalla/agentes.html. Solo observa: no decide y no guarda en disco.

Cada servicio anota lo suyo en su propia memoria y la puerta junta las listas al leer. Así anotar es sumar a una lista corta: sin otro servicio,
sin red y sin nada que esperar. Si algo sale mal al anotar, se descarta el evento y el trabajo sigue.
`vuelta` une los eventos de un mismo pedido entre servicios. Viaja en una cabecera y no da ningún permiso.
"""
import contextvars
import logging
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import Depends

from .seguridad import empresa

CABECERA = "X-Bunker-Vuelta"
ULTIMOS = 240  # por empresa y por servicio: varias preguntas con cada uno de sus pasos
LARGO = 160
vuelta = contextvars.ContextVar("vuelta", default=None)
log = logging.getLogger("bunker")
_eventos = defaultdict(lambda: deque(maxlen=ULTIMOS))
_candado = threading.Lock()
_numero = 0


def evento(quien, que, resumen="", *, estado="ok", inicio=None, fin=None, obra=None, **datos):
    """`inicio` y `fin` en segundos de time.time(). `estado`: ok, duda (respondió, pero falta algo) o falla."""
    ahora = time.time()
    resumen = " ".join(str(resumen).split())
    return {"momento": datetime.fromtimestamp(inicio or ahora, timezone.utc).isoformat(), "quien": quien, "que": que, "estado": estado, "obra": obra,
            "ms": None if inicio is None else max(0, round(((fin or ahora) - inicio) * 1000)),
            "resumen": resumen if len(resumen) <= LARGO else resumen[:LARGO - 1].rstrip() + "…", "datos": datos}


def anotar(tenant, armar):
    """`armar` devuelve la lista de eventos. Se llama aquí adentro para que un error al armarla tampoco llegue a quien trabaja."""
    global _numero
    try:
        nuevos = armar()
        with _candado:
            for e in nuevos:
                _numero = max(_numero + 1, time.time_ns() // 1000)  # en microsegundos: ordena también entre servicios y después de reiniciar uno
                _eventos[tenant].append({"numero": _numero, "vuelta": vuelta.get(), **e})
    except Exception as error:  # a propósito, todo: mostrar el trabajo no puede botar el trabajo
        log.warning("No se anotó un evento (%s)", type(error).__name__)


def listar(tenant):
    with _candado:
        return list(_eventos.get(tenant, ()))


class _Vuelta:
    """Cada pedido parte con la vuelta que trae, o con una nueva."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            trae = dict(scope["headers"]).get(CABECERA.lower().encode(), b"").decode("latin-1")
            vuelta.set(trae if re.fullmatch(r"[0-9a-f]{32}", trae) else uuid.uuid4().hex)
        await self.app(scope, receive, send)


def activar(app):
    app.add_middleware(_Vuelta)

    @app.get("/v1/eventos")
    def eventos(tenant: str = Depends(empresa)):
        """Los últimos de esta empresa, del más viejo al más nuevo."""
        return listar(tenant)
