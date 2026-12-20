"""Llamadas entre servicios. `reintentos` es solo para lo que se puede repetir sin duplicar nada. Un vecino caído o una respuesta rara llegan como FallaVecino, con un mensaje sin secretos."""
import time

import httpx

from . import registro


class FallaVecino(Exception):
    def __init__(self, servicio, motivo, codigo=None, detalle=None):
        super().__init__(f"{servicio}: {motivo}")
        self.servicio, self.motivo, self.codigo = servicio, motivo, codigo
        self.detalle = detalle  # lo que explicó el vecino, si lo hizo con una frase. No va en el mensaje


PASAJEROS = (None, 502, 503, 504)  # sin conexión o vecino ocupado: puede andar al segundo intento


def llamar(metodo, url, servicio, *, reintentos=0, **mas):
    for intento in range(reintentos + 1):
        try:
            return _llamar(metodo, url, servicio, **mas)
        except FallaVecino as e:
            if intento == reintentos or e.codigo not in PASAJEROS:
                raise
            time.sleep(0.2 * 2 ** intento)


def _llamar(metodo, url, servicio, *, cuerpo=None, llave=None, permiso=None, espera=15, params=None, cuenta=None):
    cabeceras = {"X-Bunker-Cuenta": cuenta} if cuenta else {}
    if llave:
        cabeceras["X-Bunker-Llave"] = llave
    if permiso:
        cabeceras["Authorization"] = f"Bearer {permiso}"
    if registro.vuelta.get():
        cabeceras[registro.CABECERA] = registro.vuelta.get()
    try:
        r = httpx.request(metodo, url, json=cuerpo, headers=cabeceras, timeout=espera, params=params, trust_env=False)
    except httpx.TimeoutException as e:
        raise FallaVecino(servicio, "no respondió a tiempo") from e
    except httpx.HTTPError as e:
        raise FallaVecino(servicio, "no se pudo conectar") from e
    if r.status_code >= 400:
        raise FallaVecino(servicio, f"respondió {r.status_code}", r.status_code, _detalle(r))
    try:
        return r.json()
    except ValueError as e:
        raise FallaVecino(servicio, "no respondió en JSON") from e


def _detalle(r):
    try:
        d = r.json()["detail"]
    except (ValueError, LookupError, TypeError):
        return None
    return d if isinstance(d, str) else None
