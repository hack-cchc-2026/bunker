import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app import casilla
from bunker_shared import conexiones

FUTURO, PASADO = "2999-01-01T00:00:00Z", "2020-01-01T00:00:00Z"


class Casilla(unittest.TestCase):
    def setUp(self):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (d / "llave").write_text(base64.b64encode(os.urandom(32)).decode())
        self.enterContext(patch.dict(os.environ, {"BUNKER_CONEXIONES": str(d / "c.sqlite3"), "BUNKER_CONEXIONES_LLAVE_ARCHIVO": str(d / "llave")}))
        conexiones.guardar("uno", "resend", llave="re_1", remitente="alba@uno.cl", recibe_en="alba@correo.uno.cl", autorizados=["pagos@cliente.cl"])
        self.correos = {}
        self.enterContext(patch.object(casilla, "_traer", lambda llave, ruta: {"data": list(self.correos.values())} if "?" in ruta else self.correos[ruta.rsplit("/", 1)[1]]))

    def llega(self, i, de="Pagos <pagos@cliente.cl>", cuando=FUTURO, dkim="pass"):
        self.correos[i] = {"id": i, "from": de, "to": ["alba@correo.uno.cl"], "created_at": cuando, "subject": "Plazo", "text": "Pagaremos a 75 días", "authentication": {"dkim": dkim, "dmarc": "fail"}}

    def test_entrega_una_vez_solo_lo_autorizado_y_comprobado(self):
        self.llega("bueno"); self.llega("ajeno", "otro@x.cl"); self.llega("viejo", cuando=PASADO); self.llega("falso", dkim="fail")
        entregar = Mock()
        casilla.revisar("uno", entregar)
        casilla.revisar("uno", entregar)
        casilla.revisar("dos", entregar)
        entregar.assert_called_once_with("uno", {"de": "pagos@cliente.cl", "asunto": "Plazo", "texto": "Pagaremos a 75 días"})

    def test_si_falla_lo_intenta_tres_veces(self):
        self.llega("bueno")
        entregar = Mock(side_effect=RuntimeError)
        with self.assertLogs("bunker", "WARNING"):
            for _ in range(5):
                casilla.revisar("uno", entregar)
        self.assertEqual(entregar.call_count, 3)
