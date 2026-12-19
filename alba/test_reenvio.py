"""El reenvío contra un servidor de mentira que devuelve lo que recibió. Sin base ni internet."""
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import reenvio
import servidor


class Espejo(BaseHTTPRequestHandler):
    def do_GET(self):
        cuerpo = self.rfile.read(int(self.headers.get("content-length", 0)))
        buena = "bunker_sesion=buena" in self.headers.get("cookie", "")
        codigo = {"/sesion": 200 if buena else 401, "/ajena": 403}.get(self.path, 200)
        d = json.dumps({"ruta": self.path, "metodo": self.command, "persona": "Ana", "cuerpo": cuerpo.decode(),
                        "encabezados": {k.lower(): v for k, v in self.headers.items()}}).encode()
        self.send_response(codigo)
        for k, v in (("content-type", "application/json"), ("content-length", str(len(d))), ("server-secreto", "x"),
                     ("set-cookie", "bunker_sesion=nueva; HttpOnly; SameSite=Strict"), ("set-cookie", "otra=1")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(d)
    do_POST = do_GET

    def log_message(self, *a):
        pass


class Reenvio(unittest.TestCase):
    def setUp(self):
        s = ThreadingHTTPServer(("127.0.0.1", 0), Espejo)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        url = f"http://127.0.0.1:{s.server_port}"
        for p in (patch.dict(reenvio.DESTINOS, {"caja": url, "agentes": url}), patch.dict(os.environ, {"BUNKER_LOGIN": "1"})):
            p.start()
            self.addCleanup(p.stop)
        self.web = TestClient(servidor.app)

    def test_pasa_la_ruta_la_consulta_y_el_cuerpo(self):
        r = self.web.post("/api/agentes/proyectos/torre%20%C3%B1/correos?a=1&b=%26", json={"texto": "sí"}).json()
        self.assertEqual((r["ruta"], r["metodo"]), ("/proyectos/torre%20%C3%B1/correos?a=1&b=%26", "POST"))
        self.assertEqual(json.loads(r["cuerpo"]), {"texto": "sí"})

    def test_solo_pasa_la_cookie_de_sesion_y_ningun_encabezado_inventado(self):
        r = self.web.get("/api/caja/proyectos", headers={"cookie": "bunker_sesion=buena; otra=2", "X-Bunker-Llave": "falsa",
                         "X-Forwarded-For": "1.2.3.4", "Authorization": "Bearer x", "X-Persona": "Pedro"}).json()["encabezados"]
        self.assertEqual(r["cookie"], "bunker_sesion=buena")
        self.assertFalse({"x-bunker-llave", "x-forwarded-for", "authorization", "x-persona"} & set(r))

    def test_vuelve_la_cookie_y_se_guarda_el_codigo(self):
        r = self.web.get("/api/caja/ajena")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.headers.get_list("set-cookie"), ["bunker_sesion=nueva; HttpOnly; SameSite=Strict"])
        self.assertNotIn("server-secreto", r.headers)
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_otra_pagina_no_puede_mandar_acciones(self):
        for ruta in ("/api/agentes/avisos/1/decidir", "/api/voz"):
            self.assertEqual(self.web.post(ruta, json={"texto": "a"}, headers={"origin": "http://testserver:19003"}).status_code, 403)
        for malo in ({"origin": "null"}, {"sec-fetch-site": "same-site"}, {"sec-fetch-site": "cross-site"}):
            self.assertEqual(self.web.post("/api/caja/x", json={}, headers=malo).status_code, 403)
        propia = {"origin": "http://testserver", "sec-fetch-site": "same-origin"}
        r = self.web.post("/api/caja/x", json={}, headers=propia)
        self.assertEqual(r.status_code, 200)
        self.assertLessEqual(propia.items(), r.json()["encabezados"].items())

    def test_voz_y_entender_piden_sesion(self):
        with patch.object(servidor, "clasificar", AsyncMock(return_value="estado")) as modelo:
            for cookie in ({}, {"cookie": "bunker_sesion=mala"}):
                for ruta in ("/api/voz", "/api/entender"):
                    self.assertEqual(self.web.post(ruta, json={"texto": "hola"}, headers=cookie).status_code, 401)
            modelo.assert_not_called()
            r = self.web.post("/api/entender", json={"texto": "hola"}, headers={"cookie": "bunker_sesion=buena"})
            self.assertEqual(r.json(), {"accion": "estado"})

    def test_si_la_api_no_esta_avisa_y_no_deja_pasar(self):
        with patch.dict(reenvio.DESTINOS, {"caja": "http://127.0.0.1:1"}):
            self.assertEqual(self.web.get("/api/caja/proyectos").status_code, 503)
            self.assertEqual(self.web.post("/api/voz", json={"texto": "a"}, headers={"cookie": "bunker_sesion=buena"}).status_code, 503)

    def test_destino_desconocido_y_cuerpo_enorme(self):
        self.assertEqual(self.web.get("/api/otro/x").status_code, 404)
        with patch.object(reenvio, "MAXIMO", 10):
            self.assertEqual(self.web.post("/api/caja/planillas", content=b"x" * 11).status_code, 413)


if __name__ == "__main__":
    unittest.main()
