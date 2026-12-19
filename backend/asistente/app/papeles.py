"""De dónde lee Alba los documentos y los correos que cita. Solo lee."""
import os

from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.seguridad import leer_llaves


class Papeles:
    """Va junto a `Vecinos`, que pone `llave` (la de la empresa) y `tenant`."""

    def correos(self):
        """Los que recibió el buzón, el más nuevo primero."""
        url = os.environ.get("BUNKER_BUZON_URL")
        return llamar("GET", url + "/v1/correos", "el correo", llave=self.llave, reintentos=1) if url else []

    def documentos(self, obra, tema):
        """Un tema de una obra, más sus contratos completos. None si la biblioteca no tiene documentos de esa obra."""
        url, llave = os.environ.get("BUNKER_BIBLIOTECA_URL"), leer_llaves(os.environ.get("BUNKER_BIBLIOTECA_LLAVES")).get(self.tenant)
        if not url or not llave:
            raise FallaVecino("la biblioteca", "no está conectada")
        try:
            return llamar("GET", url + "/v1/gerente/lectura", "la biblioteca", llave=llave, reintentos=1, espera=5, params={"obra_id": obra, "tema": tema})
        except FallaVecino as e:
            if e.codigo == 404:
                return None
            raise
