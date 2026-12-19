"""La puerta de la conversación por voz. Nunca sale a la red: la API y ElevenLabs son de mentira."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

import agente_voz
import conversacion
import reenvio

LLAVE, AGENTE, URL = "llave-secreta-de-prueba", "agente-de-prueba", "wss://api.elevenlabs.io/v1/convai/conversation?firma=abc"
ANA = {"persona": "Ana", "rol": "aprueba", "empresa": {"id": "a", "nombre": "Constructora A"}, "proyectos": ["obra-a"]}
Cliente = httpx.AsyncClient


class Voz(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        (Path(d.name) / "e.env").write_text(f'ELEVENLABS_API_KEY="{LLAVE}"\n')
        (Path(d.name) / "a.json").write_text(json.dumps({"agente": AGENTE}))
        self.vistos, self.sesiones = [], {"buena": ANA}
        self.eleven = lambda r: httpx.Response(200, json={"signed_url": URL})
        red = httpx.MockTransport(self.red)
        for p in (patch.object(conversacion, "LLAVES", Path(d.name) / "e.env"), patch.object(conversacion, "AGENTE", Path(d.name) / "a.json"),
                  patch.dict("os.environ", {"BUNKER_LOGIN": "1"}), patch.dict(reenvio.DESTINOS, {"caja": "http://127.0.0.1:19115"}),
                  patch.object(httpx, "AsyncClient", lambda **k: Cliente(transport=red))):
            p.start()
            self.addCleanup(p.stop)
        conversacion.pedidos.clear()
        app = FastAPI()
        app.include_router(conversacion.router)
        self.web = TestClient(app)

    def red(self, r):
        self.vistos.append(r)
        if r.url.host == "api.elevenlabs.io":
            return self.eleven(r)
        quien = self.sesiones.get(r.headers.get("cookie", "").partition("bunker_sesion=")[2])
        return httpx.Response(200, json=quien) if quien else httpx.Response(401, json={"detail": "no"})

    def pedir(self, sesion="buena"):
        self.web.cookies.clear()
        if sesion:
            self.web.cookies.set("bunker_sesion", sesion)
        return self.web.post("/api/voz/sesion")

    def a_eleven(self):
        return [r for r in self.vistos if r.url.host == "api.elevenlabs.io"]

    def test_sin_sesion_no_entra_ni_se_llama_a_nadie(self):
        self.assertEqual(self.pedir(None).status_code, 401)
        self.assertEqual(self.vistos, [])

    def test_sesion_invalida(self):
        self.assertEqual(self.pedir("falsa").status_code, 401)
        self.assertEqual(self.a_eleven(), [])

    def test_sin_login_tampoco_hay_voz(self):
        with patch.dict("os.environ", {"BUNKER_LOGIN": "0"}):
            self.assertEqual(self.pedir().status_code, 401)
        self.assertEqual(self.a_eleven(), [])

    def test_pregunta_la_sesion_a_la_misma_api_que_el_reenvio(self):
        self.assertEqual(self.pedir().status_code, 200)
        self.assertEqual(str(self.vistos[0].url), "http://127.0.0.1:19115/sesion")

    def test_entrega_solo_la_conexion(self):
        r = self.pedir()
        self.assertEqual((r.status_code, r.json(), r.headers["cache-control"]), (200, {"conexion": URL}, "no-store"))
        self.assertEqual(self.a_eleven()[0].headers["xi-api-key"], LLAVE)
        self.assertNotIn("cookie", self.a_eleven()[0].headers)   # la sesión de la persona no sale a ElevenLabs
        self.assertNotIn(LLAVE, r.text + str(r.headers))

    def test_elevenlabs_caido_no_muestra_detalles(self):
        def corta(r):
            raise httpx.ConnectError(f"{LLAVE} {AGENTE}")
        for malo in (corta, lambda r: httpx.Response(401, json={"detail": LLAVE}), lambda r: httpx.Response(200, text="hola"),
                     lambda r: httpx.Response(200, json=[]), lambda r: httpx.Response(200, json={"signed_url": "http://otra"})):
            self.eleven = malo
            conversacion.pedidos.clear()
            with self.assertLogs(level="WARNING") as registro:
                r = self.pedir()
            self.assertEqual((r.status_code, r.json()["detail"]), (503, conversacion.SIN_VOZ))
            for texto in (r.text, " ".join(registro.output)):
                self.assertNotIn(LLAVE, texto)
                self.assertNotIn(AGENTE, texto)

    def test_sin_configurar_avisa(self):
        with patch.object(conversacion, "AGENTE", Path("/no/existe")), self.assertLogs(level="WARNING"):
            self.assertEqual(self.pedir().status_code, 503)

    def test_limite_por_persona_y_no_por_sesion(self):
        self.sesiones |= {"otra-de-ana": ANA, "pedro": {**ANA, "persona": "Pedro", "empresa": {"id": "b"}}}
        for _ in range(conversacion.MAXIMO):
            self.assertEqual(self.pedir().status_code, 200)
        r = self.pedir("otra-de-ana")
        self.assertEqual(r.status_code, 429)
        self.assertGreater(int(r.headers["retry-after"]), 0)
        self.assertEqual(self.pedir("pedro").status_code, 200)


class Agente(unittest.TestCase):
    d = json.loads(agente_voz.DEFINICION.read_text(encoding="utf-8"))

    def test_no_hay_herramienta_para_decidir(self):
        self.assertEqual([h["name"] for h in self.d["herramientas"]], ["ver_obras", "ver_caja", "simular_atraso", "ver_opciones", "mostrar"])

    def test_exige_conexion_firmada_y_no_graba(self):
        p = agente_voz.agente(self.d, [])["platform_settings"]
        self.assertTrue(p["auth"]["enable_auth"])
        self.assertFalse(p["privacy"]["record_voice"])
        self.assertLessEqual(p["privacy"]["retention_days"], 2)

    def test_las_instrucciones_no_traen_cifras(self):
        self.assertNotRegex(" ".join(self.d["instrucciones"]) + self.d["primera_frase"], r"\d")

    def test_pide_decir_que_hay_que_fijar_las_fechas(self):
        regla = next(p for p in " ".join(self.d["instrucciones"]).split(". ") if "fijar la fecha de cada pago" in p)
        self.assertIn("en esa misma respuesta", regla)
        self.assertNotIn("Si piden", regla)  # así estaba, y Alba a veces lo omitía

    def test_repetir_no_duplica_y_el_archivo_queda_cerrado(self):
        llamadas = []

        def red(r):
            llamadas.append((r.method, r.url.path))
            return httpx.Response(200, json={"id": f"t{len(llamadas)}", "agent_id": "a1"})
        with tempfile.TemporaryDirectory() as t, patch.object(conversacion, "AGENTE", Path(t) / "x" / "a.json"), \
                httpx.Client(base_url="https://prueba/v1/convai", transport=httpx.MockTransport(red)) as c:
            self.assertTrue(agente_voz.publicar(c, self.d))
            self.assertEqual(conversacion.AGENTE.stat().st_mode & 0o777, 0o600)
            primero, llamadas[:] = list(llamadas), []
            self.assertFalse(agente_voz.publicar(c, self.d))
        self.assertEqual({m for m, _ in primero}, {"POST"})
        self.assertEqual({m for m, _ in llamadas}, {"PATCH"})


if __name__ == "__main__":
    unittest.main()
