import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import servidor

web = TestClient(servidor.app)


class Pruebas(unittest.TestCase):
    def test_sin_llave_avisa_y_no_falla(self):
        with patch.object(servidor, "LLAVES", Path("/no/existe")):
            self.assertEqual(web.post("/api/voz", json={"texto": "hola"}).status_code, 503)

    def test_lo_ya_dicho_no_gasta_creditos(self):
        with tempfile.TemporaryDirectory() as d, patch.object(servidor, "CACHE", Path(d) / "c"), \
                patch.object(servidor, "llaves", lambda: ("llave", "voz")), patch("httpx.AsyncClient.post", new_callable=AsyncMock) as post:
            post.return_value = servidor.httpx.Response(200, json={"audio_base64": "AA==", "alignment": {"character_start_times_seconds": [0]}},
                                                        request=servidor.httpx.Request("POST", "http://x"))
            for _ in range(2):
                r = web.post("/api/voz", json={"texto": "hola"})
                self.assertEqual(r.json(), {"audio": "AA==", "tiempos": [0]})
                self.assertNotIn("llave", r.text)
            self.assertEqual(post.call_count, 1)

    def test_el_modelo_solo_elige_de_la_lista(self):
        for dijo, queda in (("linea", "linea"), ("borrar_todo", "ninguna")):
            with patch.object(servidor, "clasificar", AsyncMock(return_value=dijo)):
                self.assertEqual(web.post("/api/entender", json={"texto": "x"}).json(), {"accion": queda})
        with patch.object(servidor, "clasificar", AsyncMock(side_effect=RuntimeError)):
            self.assertEqual(web.post("/api/entender", json={"texto": "x"}).json(), {"accion": "ninguna"})

    def test_entrega_la_pantalla(self):
        self.assertIn("alba.js", web.get("/alba.html").text)


if __name__ == "__main__":
    unittest.main()
