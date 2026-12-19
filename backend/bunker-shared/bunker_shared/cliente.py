"""Llamadas entre servicios. Un vecino caído o una respuesta rara llegan como FallaVecino, con un mensaje sin secretos."""
import httpx


class FallaVecino(Exception):
    def __init__(self, servicio, motivo, codigo=None):
        super().__init__(f"{servicio}: {motivo}")
        self.servicio, self.motivo, self.codigo = servicio, motivo, codigo


def llamar(metodo, url, servicio, *, cuerpo=None, llave=None, permiso=None, espera=15, params=None):
    cabeceras = {}
    if llave:
        cabeceras["X-Bunker-Llave"] = llave
    if permiso:
        cabeceras["Authorization"] = f"Bearer {permiso}"
    try:
        r = httpx.request(metodo, url, json=cuerpo, headers=cabeceras, timeout=espera, params=params, trust_env=False)
    except httpx.TimeoutException as e:
        raise FallaVecino(servicio, "no respondió a tiempo") from e
    except httpx.HTTPError as e:
        raise FallaVecino(servicio, "no se pudo conectar") from e
    if r.status_code >= 400:
        raise FallaVecino(servicio, f"respondió {r.status_code}", r.status_code)
    try:
        return r.json()
    except ValueError as e:
        raise FallaVecino(servicio, "no respondió en JSON") from e
