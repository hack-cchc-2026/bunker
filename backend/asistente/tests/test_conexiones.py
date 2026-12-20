import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from app import entender, main
from bunker_shared import conexiones
from fastapi.testclient import TestClient

A, B, LLAVE = "a" * 32, "b" * 32, "sk-prueba-" + "x" * 30
DOMINIOS = {"data": [{"name": "uno.cl", "status": "verified", "capabilities": {"sending": "enabled", "receiving": "disabled"}},
                     {"name": "correo.uno.cl", "status": "verified", "capabilities": {"sending": "disabled", "receiving": "enabled"}}]}


def responde(codigo, cuerpo):
    return httpx.Response(codigo, json=cuerpo, request=httpx.Request("GET", "http://x"))


class Conexiones(unittest.TestCase):
    def setUp(self):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (d / "llave").write_text(base64.b64encode(os.urandom(32)).decode())
        self.base = d / "conexiones.sqlite3"
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES_EMPRESA": f"uno:{A},dos:{B}", "BUNKER_CONEXIONES": str(self.base), "BUNKER_CONEXIONES_LLAVE_ARCHIVO": str(d / "llave"), "BUNKER_LLM_URL": ""}))
        self.red = self.enterContext(patch.object(conexiones.httpx, "request", return_value=responde(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})))
        self.web = TestClient(main.app)

    def pedir(self, metodo, ruta="", llave=A, **mas):
        return self.web.request(metodo, "/v1/conexiones" + ruta, headers={"X-Bunker-Llave": llave}, **mas)

    def test_guarda_cifrado_y_no_muestra_la_llave(self):
        r = self.pedir("PUT", "/openai", json={"llave": LLAVE, "modelo": "uno"})
        self.assertEqual((r.status_code, r.json()["openai"]["llave_termina_en"]), (200, "xxxx"))
        self.assertNotIn(LLAVE, r.text)
        self.assertNotIn(LLAVE.encode(), self.base.read_bytes())
        self.assertEqual(self.base.stat().st_mode & 0o777, 0o600)

    def test_cada_empresa_usa_la_suya(self):
        self.pedir("PUT", "/openai", json={"llave": LLAVE, "modelo": "uno"})
        self.assertFalse(self.pedir("GET", llave=B).json()["openai"]["conectado"])
        for quien, espera in (("uno", LLAVE), ("dos", None)):
            t = conexiones.empresa_actual.set(quien)
            self.assertEqual((conexiones.modelo() or (0, None))[1], espera)
            conexiones.empresa_actual.reset(t)
        with conexiones._abrir() as con:
            con.execute("update conexiones set tenant_id = 'dos'")
        with self.assertRaises(Exception):  # una fila copiada a otra empresa no se abre
            conexiones.leer("dos", "openai")

    def test_alba_le_pregunta_al_modelo_de_la_empresa(self):
        self.pedir("PUT", "/openai", json={"llave": LLAVE, "modelo": "uno"})
        conexiones.empresa_actual.set("uno")
        with patch.object(entender.httpx, "post", return_value=responde(200, {"choices": [{"message": {"content": '{"tema": "ninguno"}'}}]})) as post:
            entender._con_modelo("algo raro")
        self.assertEqual(post.call_args.args[0], "https://api.openai.com/v1/chat/completions")
        self.assertEqual((post.call_args.kwargs["headers"]["Authorization"], post.call_args.kwargs["json"]["model"]), (f"Bearer {LLAVE}", "uno"))

    def test_una_llave_mala_no_se_guarda(self):
        self.red.return_value = responde(401, {})
        r = self.pedir("PUT", "/openai", json={"llave": LLAVE, "modelo": "uno"})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, "OpenAI no aceptó la llave"))
        self.assertFalse(self.pedir("GET").json()["openai"]["conectado"])

    def test_muestra_el_prompt_que_de_verdad_manda(self):
        ver = lambda: self.web.get("/v1/cerebro", headers={"X-Bunker-Llave": A})
        self.assertEqual((ver().json()["modelo"], any(p["activo"] for p in ver().json()["prompts"])), (None, False))
        self.pedir("PUT", "/openai", json={"llave": LLAVE, "modelo": "uno"})
        r = ver()
        self.assertEqual((r.json()["modelo"], r.json()["propio"]), ("uno", True))
        self.assertNotIn("xxxx", r.text)
        conexiones.empresa_actual.set("uno")
        with patch.object(entender.httpx, "post", return_value=responde(200, {"choices": [{"message": {"content": '{"tema": "ninguno"}'}}]})) as post:
            entender._con_modelo("algo raro")
        self.assertEqual(post.call_args.kwargs["json"]["messages"][0]["content"], r.json()["prompts"][0]["texto"])
        self.assertEqual(conexiones.prueba_quedan("uno"), conexiones.prueba_total())  # mirar no gasta mensajes

    def test_resend_revisa_los_dominios(self):
        self.red.return_value = responde(200, DOMINIOS)
        datos = {"llave": "re_" + "x" * 20, "remitente": "alba@uno.cl", "recibe_en": "alba@correo.uno.cl", "autorizados": ["Pagos@Cliente.cl"]}
        self.assertEqual(self.pedir("PUT", "/resend", json=datos).json()["resend"]["autorizados"], ["pagos@cliente.cl"])
        for malo in ({"remitente": "alba@otro.cl"}, {"recibe_en": "alba@uno.cl"}, {"autorizados": []}):
            self.assertEqual(self.pedir("PUT", "/resend", json={**datos, **malo}).status_code, 409)
        self.assertFalse(self.pedir("DELETE", "/resend").json()["resend"]["conectado"])

    def test_cada_empresa_parte_con_mensajes_de_prueba(self):
        quedan = lambda llave: self.pedir("GET", llave=llave).json()["openai"]["prueba"]["quedan"]
        with patch.dict(os.environ, {"BUNKER_LLM_URL": "http://bunker/v1", "BUNKER_PRUEBA_MENSAJES": "2"}):
            for va, espera in ((1, True), (2, True), (3, False)):
                conexiones.atender("uno")
                self.assertEqual([bool(conexiones.modelo()), bool(conexiones.modelo())], [espera, espera], va)  # dos usos, un solo mensaje
            self.assertEqual((quedan(A), quedan(B)), (0, 2))
            self.pedir("PUT", "/openai", json={"llave": LLAVE, "modelo": "uno"})
            conexiones.atender("uno")
            self.assertEqual(conexiones.modelo()[1], LLAVE)
            conexiones.atender("dos")
            self.assertEqual(conexiones.modelo()[0], "http://bunker/v1")
            self.assertEqual((quedan(A), quedan(B)), (0, 1))

    def test_cada_cuenta_registrada_tiene_lo_suyo(self):
        una, otra = {"X-Bunker-Llave": A, "X-Bunker-Cuenta": "1" * 32}, {"X-Bunker-Llave": A, "X-Bunker-Cuenta": "2" * 32}
        self.assertEqual(self.web.put("/v1/conexiones/openai", headers=una, json={"llave": LLAVE, "modelo": "uno"}).status_code, 200)
        ve = lambda h: self.web.get("/v1/conexiones", headers=h).json()["openai"]["conectado"]
        self.assertEqual((ve(una), ve(otra), ve({"X-Bunker-Llave": A})), (True, False, False))
        with patch.dict(os.environ, {"BUNKER_NOTIFICACIONES_URL": "http://x", "BUNKER_ORQUESTADOR_URL": "http://x"}), patch.object(main.Vecinos, "_llamar", side_effect=main.FallaVecino("x", "apagado")):
            self.web.post("/v1/mensajes", headers=una, json={"texto": "hola, secreto"})
            lee = lambda h: self.web.get("/v1/conversacion", headers=h).text
            self.assertIn("secreto", lee(una))
            self.assertNotIn("secreto", lee(otra) + lee({"X-Bunker-Llave": A}))
        self.assertRaises(main.FallaVecino, main.Mirones(A, "uno").decidir, {"decision": "aprobado"})

    def test_apagado_no_existe(self):
        with patch.dict(os.environ, {"BUNKER_CONEXIONES": ""}):
            self.assertEqual(self.pedir("GET").status_code, 404)
