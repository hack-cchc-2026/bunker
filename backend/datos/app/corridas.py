"""Permiso corto: una empresa, una obra, un agente y pocos minutos. Se guarda solo su huella.

Quedan en memoria: si el servicio se reinicia, los permisos vigentes dejan de servir y la corrida se repite.
"""
import hashlib
import secrets
import threading
import time
import uuid
from dataclasses import dataclass

VIGENCIA = 300  # segundos


class PermisoInvalido(Exception):
    pass


@dataclass(frozen=True)
class Corrida:
    run_id: str
    tenant_id: str
    obra_id: str
    agente: str
    vence: float


class Corridas:
    def __init__(self, reloj=time.monotonic):
        self._reloj, self._abiertas, self._candado = reloj, {}, threading.Lock()

    @staticmethod
    def _huella(permiso):
        return hashlib.sha256(permiso.encode()).hexdigest()

    def abrir(self, tenant, obra, agente):
        permiso = secrets.token_urlsafe(32)
        c = Corrida(str(uuid.uuid4()), tenant, obra, agente, self._reloj() + VIGENCIA)
        with self._candado:
            ahora = self._reloj()
            self._abiertas = {h: x for h, x in self._abiertas.items() if x.vence > ahora}
            self._abiertas[self._huella(permiso)] = c
        return c, permiso

    def de(self, permiso):
        with self._candado:
            c = self._abiertas.get(self._huella(permiso))
        if c is None or c.vence <= self._reloj():
            raise PermisoInvalido("El permiso no existe, venció o ya se cerró")
        return c

    def cerrar(self, run_id):
        with self._candado:
            self._abiertas = {h: x for h, x in self._abiertas.items() if x.run_id != run_id}
