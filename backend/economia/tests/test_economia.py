import json
import os
import unittest
from unittest.mock import patch

from app.dominio import RAIZ, UF_PCT, indicadores
from app.main import app
from fastapi.testclient import TestClient


class Economia(unittest.TestCase):
    def test_cada_cifra_trae_fuente_y_fecha(self):
        for c in indicadores():
            self.assertTrue(all(c[k] for k in ("id", "nombre", "valor", "unidad", "fecha", "fuente", "url")), c)

    def test_calza_con_lo_que_ya_muestra_la_pantalla(self):
        self.assertEqual({c["id"]: c["valor"] for c in indicadores()}, {"materiales_vs_uf": 5.0, "sueldos_reales": 3.3, "tpm": 4.75})
        texto = next(c for c in json.loads((RAIZ / "macro-cchc.json").read_text(encoding="utf-8"))["cifras"] if c["id"] == "materiales_vs_uf")["efecto_en_caja"]
        self.assertIn(f"La UF subió {UF_PCT:g} % en el mismo período", texto)

    def test_solo_atiende_al_supervisor(self):
        llaves = {n: n.ljust(32, "x") for n in ("supervisor", "orquestador")}
        with patch.dict(os.environ, {"BUNKER_LLAVES": ",".join(f"{n}:{s}" for n, s in llaves.items())}):
            pedir = lambda n: TestClient(app).get("/v1/indicadores", headers={"X-Bunker-Llave": llaves[n]}).status_code
            self.assertEqual((pedir("supervisor"), pedir("orquestador")), (200, 403))

    def test_solo_tiene_rutas_de_lectura(self):
        self.assertEqual({m for r in app.routes for m in getattr(r, "methods", ())} - {"GET", "HEAD"}, set())


if __name__ == "__main__":
    unittest.main()
