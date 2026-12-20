"""El correo de un aviso aprobado, con Resend simulado. Ninguna prueba sale a internet."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from app import correo, main
from app.bandeja import Bandeja
from fastapi.testclient import TestClient

S, A = "s" * 32, "a" * 32
AVISO = {"clave": "caja/falta", "tenant_id": "uno", "obra_id": "o", "severidad": "critica", "para": "Gerente general",
         "titulo": "Falta caja en marzo", "texto": "Pedir un calendario de pago <hoy> & avisar", "respaldo": "Faltan $314,9 millones", "requiere_decision": True}
PARA = "prueba@example.com"


class Correo(unittest.TestCase):
    def setUp(self):
        self.carpeta = self.enterContext(tempfile.TemporaryDirectory())
        self.llave = Path(self.carpeta, "resend.env")
        self.llave.write_text("# RESEND_ALBA_API_KEY=otra\nRESEND_ALBA_API_KEY=llave-secreta\nRESEND_ALBA_FROM=alba@example.com\n", encoding="utf-8")
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": f"orquestador:{S}", "BUNKER_LLAVES_EMPRESA": f"uno:{A}", "BUNKER_CORREO": "1",
                                                  "BUNKER_CORREO_LLAVE_ARCHIVO": str(self.llave), "BUNKER_DATOS_INVENTADOS": "1"}))
        self.enterContext(patch.object(main, "bandeja", Bandeja()))
        self.post = self.enterContext(patch.object(correo.httpx, "post", return_value=httpx.Response(200, json={"id": "re_1"})))
        self.web = TestClient(main.app)
        self.guardar()

    def guardar(self, **mas):
        self.web.post("/v1/avisos", json={**AVISO, **mas}, headers={"X-Bunker-Llave": S})

    def ver(self):
        return self.web.get("/v1/avisos", headers={"X-Bunker-Llave": A}).json()[0]

    def decidir(self, huella=None, **mas):
        return self.web.post("/v1/avisos/decision", headers={"X-Bunker-Llave": A}, json={
            "obra_id": "o", "clave": "caja/falta", "decision": "aprobado", "cargo": "Gerente general", "huella": huella or self.ver()["huella"], "enviar_a": PARA, **mas})

    def test_aprobado_envia_una_vez_lo_que_se_aprobo(self):
        r = self.decidir().json()
        self.assertEqual((r["estado"], r["enviado"], r["correo"]["estado"], r["correo"]["id"]), ("aprobado", True, "enviado", "re_1"))
        self.assertEqual(self.post.call_count, 1)
        (url,), pedido = self.post.call_args
        self.assertEqual(url, "https://api.resend.com/emails")
        self.assertEqual(pedido["headers"]["Authorization"], "Bearer llave-secreta")
        self.assertEqual((pedido["json"]["from"], pedido["json"]["to"]), ("Alba <alba@example.com>", [PARA]))
        self.assertIn("Pedir un calendario de pago &lt;hoy&gt; &amp; avisar", pedido["json"]["html"])
        for x in (AVISO["texto"], AVISO["titulo"], AVISO["respaldo"], "Gerente general", "inventados"):
            self.assertIn(x, pedido["json"]["text"])
        self.assertEqual((self.ver()["enviado"], self.ver()["correo"]["para"]), (True, PARA))

    def test_repetir_no_reenvia_ni_al_reiniciar(self):
        ruta = str(Path(self.carpeta, "bandeja.sqlite"))
        with patch.object(main, "bandeja", Bandeja(ruta)):
            self.guardar()
            leida = self.ver()["huella"]
            self.assertEqual([self.decidir(leida).status_code, self.decidir(leida).status_code], [200, 409])
        with patch.object(main, "bandeja", Bandeja(ruta)):
            self.assertEqual(self.decidir(leida).status_code, 409)
            self.assertTrue(self.ver()["enviado"])
            # Cambió y volvió a decir lo mismo: se decide de nuevo, pero ese correo ya salió.
            self.guardar(texto="otro")
            self.guardar()
            r = self.decidir(leida, enviar_a="otra@example.com").json()
        self.assertEqual((r["correo"]["para"], self.post.call_count), (PARA, 1))

    def test_la_clave_de_idempotencia_es_la_misma_al_reabrir_y_otra_en_una_bandeja_nueva(self):
        ruta, claves = str(Path(self.carpeta, "b.sqlite")), []
        self.post.return_value = httpx.Response(500)
        for donde in (ruta, ruta, ":memory:"):
            with patch.object(main, "bandeja", Bandeja(donde)):
                self.guardar(texto="otro")
                self.guardar()
                self.decidir()
                claves.append(self.post.call_args.kwargs["headers"]["Idempotency-Key"])
        self.assertEqual(claves[0], claves[1])
        self.assertNotEqual(claves[0], claves[2])
        self.assertLessEqual(len(claves[0]), 256)

    def test_rechazado_o_pendiente_no_envia(self):
        self.assertFalse(self.ver()["enviado"])
        r = self.decidir(decision="rechazado", motivo="el monto está malo")
        self.assertEqual((r.status_code, r.json()["enviado"]), (200, False))
        self.post.assert_not_called()

    def test_huella_vieja_no_envia(self):
        vieja = self.ver()["huella"]
        self.guardar(texto="cambió")
        self.assertEqual(self.decidir(vieja).status_code, 409)
        self.post.assert_not_called()

    def test_sin_direccion_o_apagado_aprueba_sin_enviar(self):
        r = self.decidir(enviar_a=None)
        self.assertEqual((r.json()["estado"], r.json()["enviado"]), ("aprobado", False))
        self.guardar(texto="otro")
        with patch.dict(os.environ, {"BUNKER_CORREO": "0"}):
            self.assertNotIn("correo_disponible", self.ver())
            r = self.decidir().json()
        self.assertEqual((r["estado"], r["correo"]["estado"]), ("aprobado", "fallido"))
        self.post.assert_not_called()

    def test_una_sola_direccion_y_bien_escrita(self):
        for mala in ("a@b", "a@example.com,b@example.com", "a@example.com\nBcc: b@example.com", "Ana <a@example.com>", "", "a b@example.com", "x" * 250 + "@example.com"):
            with self.subTest(mala):
                self.assertEqual(self.decidir(enviar_a=mala).status_code, 422)
        self.assertEqual(self.ver()["estado"], "por_decidir")
        self.post.assert_not_called()

    def test_si_resend_falla_la_aprobacion_queda_y_no_dice_enviado(self):
        casos = [(httpx.Response(401, json={"message": "llave-secreta"}), 1), (httpx.Response(422), 1), (httpx.Response(503), 2), (httpx.Response(200, text="no es json"), 1), (httpx.Response(200, json={}), 1),
                 (httpx.ConnectTimeout("x"), 2), (ValueError("raro"), 1)]
        for n, (falla, veces) in enumerate(casos):
            with self.subTest(str(falla)):
                self.guardar(texto=f"caso {n}")
                self.post.reset_mock()
                self.post.side_effect = [falla] * 2
                r = self.decidir()
                self.assertEqual((r.status_code, r.json()["estado"], r.json()["enviado"], r.json()["correo"]["estado"]), (200, "aprobado", False, "fallido"))
                self.assertTrue(r.json()["correo"]["motivo"])
                self.assertNotIn("llave-secreta", r.text)
                self.assertEqual((self.ver()["estado"], self.ver()["enviado"], self.post.call_count), ("aprobado", False, veces))

    def test_un_segundo_intento_usa_la_misma_clave(self):
        self.post.side_effect = [httpx.ReadTimeout("x"), httpx.Response(200, json={"id": "re_2"})]
        self.assertEqual(self.decidir().json()["correo"]["id"], "re_2")
        a, b = (x.kwargs for x in self.post.call_args_list)
        self.assertEqual((a["headers"], a["json"]), (b["headers"], b["json"]))

    def test_sin_llave_aprueba_y_lo_dice(self):
        for escrito in (None, "", "RESEND_ALBA_API_KEY=\nRESEND_ALBA_FROM=x", "RESEND_ALBA_API_KEY=ñandú\nRESEND_ALBA_FROM=x"):
            with self.subTest(escrito):
                self.llave.unlink(missing_ok=True)
                if escrito is not None:
                    self.llave.write_text(escrito, encoding="utf-8")
                self.guardar(texto=f"caso {escrito}")
                r = self.decidir().json()
                self.assertEqual((r["estado"], r["correo"]["estado"]), ("aprobado", "fallido"))
                self.assertIn("llave", r["correo"]["motivo"])
        self.post.assert_not_called()

    def test_si_se_apaga_a_mitad_no_dice_enviado(self):
        ruta = str(Path(self.carpeta, "c.sqlite"))
        b = Bandeja(ruta)
        with patch.object(main, "bandeja", b):
            self.guardar()
            leida = self.ver()["huella"]
            b.decidir("uno", "o", "caja/falta", leida, "aprobado", "Gerente general", "")
            b.apartar_envio("uno", "o", "caja/falta", leida, PARA)
        with patch.object(main, "bandeja", Bandeja(ruta)):
            self.assertEqual((self.ver()["enviado"], self.ver()["correo"]["estado"]), (False, "fallido"))

    def test_un_borrador_sale_solo_a_direcciones_autorizadas(self):
        mandar = lambda para: self.web.post("/v1/borrador", headers={"X-Bunker-Llave": A}, json={"para": para, "asunto": "Cobro <T3>", "cuerpo": "Estimados:\n\nFalta <b>pagar</b>.", "pedido": "0" * 16})
        self.assertFalse(mandar(PARA).json()["enviado"])  # sin lista, apagado aunque BUNKER_CORREO=1
        with patch.dict(os.environ, {"BUNKER_CORREO_DESTINOS": PARA}), patch.object(main, "_salidas", []):
            self.assertFalse(mandar("otra@example.com").json()["enviado"])
            self.post.assert_not_called()
            self.assertEqual(mandar(PARA).json(), {"enviado": True})
            cuerpo = self.post.call_args.kwargs["json"]
            self.assertEqual((cuerpo["to"], cuerpo["subject"]), ([PARA], "Cobro <T3>"))
            self.assertIn("&lt;b&gt;pagar", cuerpo["html"])
            with patch.object(main, "TOPE", 1):
                self.assertFalse(mandar(PARA).json()["enviado"])


if __name__ == "__main__":
    unittest.main()
