import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import servidor

web = TestClient(servidor.app)


class Pruebas(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = patch.object(servidor, "CACHE", Path(d.name) / "c")
        p.start()
        self.addCleanup(p.stop)

    def test_sin_ninguna_voz_avisa_y_no_falla(self):
        with patch.object(servidor, "LLAVES", Path("/no/existe")), patch.object(servidor, "VOZ_SOCKET", "/no/existe"):
            self.assertEqual(web.post("/api/voz", json={"texto": "hola"}).status_code, 503)

    def test_sin_llave_no_sale_nada_afuera(self):
        with patch.object(servidor, "LLAVES", Path("/no/existe")), patch.object(servidor, "por_elevenlabs", AsyncMock()) as nube, \
                patch.object(servidor, "por_local", AsyncMock(return_value={"audio": "AA==", "tiempos": [0], "fuente": "voz local"})) as local:
            for _ in range(2):
                self.assertEqual(web.post("/api/voz", json={"texto": "hola"}).json()["fuente"], "voz local")
            nube.assert_not_called()
            self.assertEqual(local.call_count, 1)   # la segunda sale de la copia

    def test_si_elevenlabs_falla_habla_la_local(self):
        with patch.object(servidor, "llaves", lambda: ("llave", "voz")), patch.object(servidor, "por_elevenlabs", AsyncMock(side_effect=servidor.httpx.ConnectError("x"))), \
                patch.object(servidor, "por_local", AsyncMock(return_value={"audio": "AA==", "tiempos": [0], "fuente": "voz local"})):
            r = web.post("/api/voz", json={"texto": "hola"})
            self.assertEqual(r.json()["fuente"], "voz local")
            self.assertNotIn("llave", r.text)

    def test_si_falla_el_modelo_nuevo_sigue_la_misma_voz_con_el_antiguo(self):
        async def nube(texto, llave, id, modelo):
            if modelo == servidor.VOZ_MODELOS[0]:
                raise servidor.httpx.ConnectError("x")
            return {"audio": "AA==", "tiempos": [0], "fuente": "ElevenLabs"}
        with patch.object(servidor, "llaves", lambda: ("llave", "voz")), patch.object(servidor, "por_elevenlabs", nube), patch.object(servidor, "por_local", AsyncMock()) as local:
            self.assertEqual(web.post("/api/voz", json={"texto": "hola"}).json()["fuente"], "ElevenLabs")
            local.assert_not_called()

    def test_el_modelo_solo_elige_de_la_lista(self):
        for dijo, queda in (("linea", "linea"), ("borrar_todo", "ninguna")):
            with patch.object(servidor, "clasificar", AsyncMock(return_value=dijo)):
                self.assertEqual(web.post("/api/entender", json={"texto": "x"}).json(), {"accion": queda})
        with patch.object(servidor, "clasificar", AsyncMock(side_effect=RuntimeError)):
            self.assertEqual(web.post("/api/entender", json={"texto": "x"}).json(), {"accion": "ninguna"})

    def test_entrega_la_pantalla(self):
        self.assertIn("avatar.js", web.get("/mando.html").text)


if __name__ == "__main__":
    unittest.main()
