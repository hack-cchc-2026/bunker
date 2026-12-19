import os
import unittest
from unittest import mock

from app import main
from bunker_shared import registro
from fastapi.testclient import TestClient

from .test_orquestador import Falsos, hallazgo

LLAVE = "u" * 32


class Relato(unittest.TestCase):
    def revisar(self):
        vecinos = Falsos({"caja": [hallazgo("caja")], "materiales": "error"})
        vecinos.tiempos = {"caja": [(10.0, 10.5)]}
        with mock.patch.dict(os.environ, {"BUNKER_LLAVES_EMPRESA": f"una:{LLAVE}"}), mock.patch.object(main, "_obra", return_value=vecinos):
            r = TestClient(main.app).post("/v1/revisar", json={"obra_id": "o"}, headers={"X-Bunker-Llave": LLAVE})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_si_el_registro_falla_la_revision_sigue_igual(self):
        registro._eventos.clear()
        buena = self.revisar()
        self.assertEqual([(e["quien"], e["estado"], e["ms"]) for e in registro.listar("una") if e["que"] == "reviso"], [("caja", "ok", 500), ("materiales", "falla", None)])
        for donde, que in ((main.relato, "de_revision"), (registro, "_eventos"), (registro, "time")):
            with self.subTest(que), mock.patch.object(donde, que, None), self.assertLogs("bunker", "WARNING"):
                self.assertEqual(self.revisar(), buena)


if __name__ == "__main__":
    unittest.main()
