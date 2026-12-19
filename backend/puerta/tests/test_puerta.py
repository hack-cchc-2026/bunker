import os
import unittest
from unittest import mock

from app import main
from bunker_shared.cliente import FallaVecino
from fastapi.testclient import TestClient

LLAVE = "e" * 32
ENTORNO = {"BUNKER_LLAVE_EMPRESA": LLAVE, "BUNKER_ASISTENTE_URL": "http://asistente", "BUNKER_NOTIFICACIONES_URL": "http://avisos"}
PROPIA = {"X-Bunker-Pantalla": "1"}


class Puerta(unittest.TestCase):
    def setUp(self):
        self.vecino = mock.Mock(return_value={"mensajes": []})
        for p in (mock.patch.dict(os.environ, ENTORNO), mock.patch.object(main, "llamar", self.vecino)):
            p.start()
            self.addCleanup(p.stop)
        self.web = TestClient(main.app, base_url="http://127.0.0.1")

    def test_pone_la_llave_y_no_la_muestra(self):
        r = self.web.get("/v1/conversacion", headers=PROPIA)
        self.assertEqual((r.status_code, r.json()), (200, {"mensajes": []}))
        self.assertEqual(self.vecino.call_args.kwargs["llave"], LLAVE)
        self.assertNotIn(LLAVE, r.text + str(r.headers))
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_otra_pagina_no_puede_hablar_por_el_gerente(self):
        for r in (self.web.post("/v1/mensajes", json={"texto": "sí"}), self.web.get("/v1/conversacion"), self.web.get("/v1/semaforo")):
            self.assertEqual(r.status_code, 403)
        permiso = self.web.options("/v1/mensajes", headers={"Origin": "http://otra", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-bunker-pantalla"})
        self.assertNotIn("access-control-allow-origin", permiso.headers)
        self.vecino.assert_not_called()

    def test_un_nombre_ajeno_no_sirve(self):
        self.assertEqual(self.web.get("/v1/conversacion", headers={**PROPIA, "Host": "malo.cl"}).status_code, 400)
        self.vecino.assert_not_called()

    def test_solo_pasan_tres_pedidos(self):
        for metodo, ruta in (("POST", "/v1/avisos/decision"), ("POST", "/v1/revisar"), ("GET", "/v1/avisos")):
            self.assertIn(self.web.request(metodo, ruta, headers=PROPIA).status_code, (404, 405))
        self.assertEqual(self.web.post("/v1/mensajes", headers=PROPIA, json={"texto": "hola", "empresa": "otra"}).status_code, 422)
        self.assertEqual(self.web.post("/v1/mensajes", headers=PROPIA, json={"texto": "  "}).status_code, 422)
        self.vecino.assert_not_called()

    def test_un_vecino_caido_no_cuenta_detalles(self):
        self.vecino.side_effect = FallaVecino("asistente", "respondió 500")
        r = self.web.post("/v1/mensajes", headers=PROPIA, json={"texto": "hola"})
        self.assertEqual(r.status_code, 502)
        self.assertNotIn("500", r.text)

    def test_entrega_la_pantalla_y_nada_mas(self):
        self.assertIn("gerente.js", self.web.get("/").text)
        for ajeno in ("/..%2fbackend/levantar.py", "/README.md", "/docs", "/openapi.json", "/consejo.html"):
            self.assertEqual(self.web.get(ajeno).status_code, 404, ajeno)
        for propio in main.ARCHIVOS:
            self.assertEqual(self.web.get(f"/{propio}").status_code, 200, propio)
        self.assertEqual(self.web.get("/").headers["x-frame-options"], "DENY")


if __name__ == "__main__":
    unittest.main()
