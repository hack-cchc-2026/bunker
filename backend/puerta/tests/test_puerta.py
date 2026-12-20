import os
import unittest
from unittest import mock

from app import main
from bunker_shared.cliente import FallaVecino
from fastapi.testclient import TestClient

LLAVE = "e" * 32
ENTORNO = {"BUNKER_LLAVE_EMPRESA": LLAVE, "BUNKER_ASISTENTE_URL": "http://asistente", "BUNKER_NOTIFICACIONES_URL": "http://avisos", "BUNKER_BUZON_URL": "http://buzon", "BUNKER_ORQUESTADOR_URL": "http://orquestador"}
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
        for r in (self.web.post("/v1/mensajes", json={"texto": "sí"}), self.web.get("/v1/conversacion"), self.web.get("/v1/semaforo"), self.web.get("/v1/correos"), self.web.get("/v1/eventos")):
            self.assertEqual(r.status_code, 403)
        permiso = self.web.options("/v1/mensajes", headers={"Origin": "http://otra", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-bunker-pantalla"})
        self.assertNotIn("access-control-allow-origin", permiso.headers)
        self.vecino.assert_not_called()

    def test_entrega_cada_simulacion_en_3d(self):
        datos = sorted(x.name for x in main.PANTALLA.glob("obra3d-datos*.json"))
        self.assertTrue({"obra3d-datos.json", "obra3d-datos-60.json", "obra3d-datos-90.json"} <= set(datos))
        for nombre in ("obra3d.html", *datos):
            with self.subTest(nombre):
                self.assertEqual(self.web.get("/" + nombre).status_code, 200)

    def test_un_nombre_ajeno_no_sirve(self):
        self.assertEqual(self.web.get("/v1/conversacion", headers={**PROPIA, "Host": "malo.cl"}).status_code, 400)
        self.vecino.assert_not_called()

    def test_no_pasa_ningun_otro_pedido(self):
        for metodo, ruta in (("POST", "/v1/avisos/decision"), ("POST", "/v1/revisar"), ("GET", "/v1/avisos"), ("POST", "/v1/correos"), ("POST", "/v1/ejemplo/correo"), ("GET", "/v1/ejemplo/correo")):
            self.assertIn(self.web.request(metodo, ruta, headers=PROPIA).status_code, (404, 405))
        self.assertEqual(self.web.post("/v1/mensajes", headers=PROPIA, json={"texto": "hola", "empresa": "otra"}).status_code, 422)
        self.assertEqual(self.web.post("/v1/mensajes", headers=PROPIA, json={"texto": "  "}).status_code, 422)
        self.vecino.assert_not_called()

    def test_el_correo_de_ejemplo_existe_solo_en_la_demo_y_su_texto_es_fijo(self):
        with mock.patch.dict(os.environ, {"BUNKER_DEMO": "1"}):
            self.assertEqual(self.web.post("/v1/ejemplo/correo").status_code, 403)
            self.assertEqual(self.web.get("/v1/ejemplo/correo").status_code, 403)
            self.assertEqual(self.web.get("/v1/ejemplo/correo", headers=PROPIA).json(), {"ofrece": True})
            self.vecino.assert_not_called()
            self.assertEqual(self.web.post("/v1/ejemplo/correo", headers=PROPIA, json={"texto": "otro"}).status_code, 201)
        self.assertEqual(self.vecino.call_args.args[:2], ("POST", "http://buzon/v1/correos"))
        self.assertEqual(self.vecino.call_args.kwargs["llave"], LLAVE)
        self.assertIn("inmobiliaria", self.vecino.call_args.kwargs["cuerpo"]["de"])

    def test_un_correo_real_entra_solo_con_la_llave_de_la_casilla(self):
        correo = {"de": "pagos@inmobiliaria.cl", "asunto": "Edificio T3", "texto": "Pagaremos a 75 días."}
        self.assertEqual(self.web.post("/v1/entrantes", headers=PROPIA, json=correo).status_code, 404)
        with mock.patch.dict(os.environ, {"BUNKER_ENTRANTE_LLAVE": "c" * 32}):
            for llave in ({}, {"X-Bunker-Entrante": "otra"}, PROPIA):
                self.assertEqual(self.web.post("/v1/entrantes", headers=llave, json=correo).status_code, 403)
            self.vecino.assert_not_called()
            self.vecino.side_effect = [{"obra_id": "edificio"}, {"leido": True}]
            r = self.web.post("/v1/entrantes", headers={"X-Bunker-Entrante": "c" * 32}, json=correo)
        self.assertEqual((r.status_code, r.json()), (201, {"leido": True}))
        self.assertEqual(self.vecino.call_args.args[:2], ("POST", "http://buzon/v1/correos"))
        self.assertEqual(self.vecino.call_args.kwargs["cuerpo"], {**correo, "obra_id": "edificio"})

    def test_el_whatsapp_entra_solo_con_su_llave_y_recibe_solo_texto(self):
        ruta, mio = "/v1/hilos/" + "a" * 32, {"X-Bunker-Whatsapp": "w" * 32}
        self.assertEqual(self.web.post(ruta + "/mensajes", headers=mio, json={"texto": "hola"}).status_code, 404)
        with mock.patch.dict(os.environ, {"BUNKER_WHATSAPP_LLAVE": "w" * 32, "BUNKER_ENTRANTE_LLAVE": "c" * 32}):
            for llave in ({}, PROPIA, {"X-Bunker-Whatsapp": "otra"}, {"X-Bunker-Entrante": "c" * 32}):
                self.assertEqual(self.web.post(ruta + "/mensajes", headers=llave, json={"texto": "hola"}).status_code, 403)
                self.assertEqual(self.web.get(ruta, headers=llave).status_code, 403)
            for malo in ("56912345678", "A" * 32, "a" * 31):
                self.assertEqual(self.web.get("/v1/hilos/" + malo, headers=mio).status_code, 422)
            self.assertEqual(self.web.post(ruta + "/mensajes", headers=mio, json={"texto": "hola", "enviar_a": "a@b.cl"}).status_code, 422)
            self.vecino.assert_not_called()
            self.vecino.return_value = {"texto": "Hola", "tarjeta": {"tipo": "aviso"}}
            self.assertEqual(self.web.post(ruta + "/mensajes", headers=mio, json={"texto": "hola"}).json(), {"texto": "Hola"})
            self.assertEqual(self.vecino.call_args.args[:2], ("POST", "http://asistente" + ruta + "/mensajes"))
            self.vecino.return_value = {"mensajes": []}
            self.assertEqual(self.web.get(ruta, headers=mio).json(), {"texto": ""})

    def test_un_correo_real_que_no_nombra_una_obra_no_cambia_nada(self):
        self.vecino.return_value = {"obra_id": None}
        with mock.patch.dict(os.environ, {"BUNKER_ENTRANTE_LLAVE": "c" * 32}):
            r = self.web.post("/v1/entrantes", headers={"X-Bunker-Entrante": "c" * 32}, json={"de": "a@b.cl", "asunto": "", "texto": "Pagaremos a 75 días."})
        self.assertFalse(r.json()["leido"])
        self.vecino.assert_called_once()

    def test_junta_los_eventos_en_orden_aunque_falte_un_servicio(self):
        def responder(metodo, url, servicio, **mas):
            if "asistente" in url:
                raise FallaVecino("asistente", "respondió 500")
            return [{"numero": 2}, {"numero": 4}] if "buzon" in url else [{"numero": 3}]
        self.vecino.side_effect = responder
        self.assertEqual(self.web.get("/v1/eventos", headers=PROPIA).json(), {"eventos": [{"numero": 2}, {"numero": 3}, {"numero": 4}], "sin_respuesta": ["asistente"]})
        self.vecino.side_effect = FallaVecino("todos", "respondió 500")
        self.assertEqual(self.web.get("/v1/eventos", headers=PROPIA).status_code, 502)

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
        self.assertEqual(self.web.get("/").headers["x-frame-options"], "SAMEORIGIN")


if __name__ == "__main__":
    unittest.main()
