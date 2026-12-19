"""Necesita Postgres. Empresas, personas y obras INVENTADAS que borra al final."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import datos
import main
import permisos
import planilla
import sesiones
from test_permisos import A, B, CIERRE, obra

sys.path.append(str(Path(__file__).resolve().parents[1] / "agentes"))
import servidor  # noqa: E402

CLAVE, OTRA = "clave-inventada-1", "clave-inventada-2"
NUEVA = "obra-inventada-de-sesiones"
EMPRESAS = ["prueba-sesion-a", "prueba-sesion-b"]
SIN = {"detail": permisos.SIN_SESION}
AJENA = {"detail": "No tienes acceso a esa obra"}


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestSesiones(unittest.TestCase):
    def setUp(self):
        p = patch.dict(os.environ, {"BUNKER_LOGIN": "1"})
        p.start()
        self.addCleanup(p.stop)
        for k in ("BUNKER_LLAVES", "BUNKER_DOS_PERSONAS", "BUNKER_HTTPS"):
            os.environ.pop(k, None)
        p = patch.object(main, "AGENTES", "")
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.limpiar)
        with datos.conectar() as con:
            datos.cargar(con, [obra(A), obra(B)])
            for e in EMPRESAS:
                sesiones.crear_empresa(con, e, f"Empresa {e[-1]}")
            for correo, persona, rol, e in (("ana@prueba.invalid", "Ana", "aprueba", 0), ("vera@prueba.invalid", "Vera", "ve", 0),
                                            ("pedro@prueba.invalid", "Pedro", "aprueba", 1)):
                sesiones.crear_usuario(con, correo, CLAVE, persona, rol, EMPRESAS[e])
            sesiones.asignar(con, A, EMPRESAS[0])
            sesiones.asignar(con, B, EMPRESAS[1])
        self.ana, self.vera, self.pedro = map(self.entrar, ("ana", "vera", "pedro"))

    def limpiar(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = any(%s) or empresa = any(%s)", ([A, B], EMPRESAS))
            con.execute("delete from bunker.usuarios where empresa = any(%s)", (EMPRESAS,))
            con.execute("delete from bunker.empresas where id = any(%s)", (EMPRESAS,))
            con.execute("delete from bunker.intentos where correo like '%%@prueba.invalid'")

    def entrar(self, quien):
        api = TestClient(main.app)
        r = self.abrir(api, quien)
        self.assertEqual(r.status_code, 200, r.text)
        return api

    def abrir(self, api, quien, clave=CLAVE):
        return api.post("/sesion", json={"correo": f"{quien}@prueba.invalid", "clave": clave})

    def agentes(self, api):
        return TestClient(servidor.app, cookies={sesiones.COOKIE: api.cookies[sesiones.COOKIE]})

    def test_entra_ve_su_empresa_y_sale(self):
        r = self.abrir(TestClient(main.app), " ANA")
        self.assertEqual(r.status_code, 200)
        galleta = r.headers["set-cookie"].lower()
        for x in ("httponly", "samesite=strict", "path=/", "max-age=28800"):
            self.assertIn(x, galleta)
        f = self.ana.get("/sesion").json()
        self.assertEqual((f["persona"], f["rol"], f["empresa"]), ("Ana", "aprueba", {"id": EMPRESAS[0], "nombre": "Empresa a"}))
        self.assertEqual([p["id"] for p in f["proyectos"]], [A])
        self.assertEqual([p["id"] for p in self.ana.get("/proyectos").json()], [A])
        token = self.ana.cookies[sesiones.COOKIE]
        self.assertEqual(self.ana.post("/sesion/salir").status_code, 200)
        r = TestClient(main.app, cookies={sesiones.COOKIE: token}).get("/sesion")  # una copia de la cookie tampoco sirve
        self.assertEqual((r.status_code, r.json()), (401, SIN))
        self.assertEqual(self.ana.post("/sesion/salir").status_code, 200)

    def test_la_base_no_guarda_ni_la_clave_ni_el_token(self):
        with datos.conectar() as con:
            filas = str(con.execute("select * from bunker.usuarios").fetchall() + con.execute("select * from bunker.sesiones").fetchall())
        self.assertNotIn(CLAVE, filas)
        self.assertNotIn(self.ana.cookies[sesiones.COOKIE], filas)
        self.assertNotEqual(sesiones.cifrar(CLAVE), sesiones.cifrar(CLAVE))

    def test_clave_mala_y_correo_inexistente_responden_igual_y_se_bloquean(self):
        for quien in ("vera", "nadie"):
            api = TestClient(main.app)
            for _ in range(sesiones.INTENTOS):
                r = self.abrir(api, quien, OTRA)
                self.assertEqual((r.status_code, r.json()), (401, {"detail": sesiones.MALA}))
            self.assertEqual(self.abrir(api, quien).status_code, 429)
        self.assertEqual(self.abrir(TestClient(main.app), "ana").status_code, 200)  # el bloqueo es por correo
        with datos.conectar() as con:
            con.execute("update bunker.intentos set cuando = cuando - interval '6 minutes' where correo = 'vera@prueba.invalid'")
        self.assertEqual(self.abrir(TestClient(main.app), "vera").status_code, 200)

    def test_sin_sesion_vencida_o_inventada_no_entra_a_ninguna_ruta(self):
        with datos.conectar() as con:
            con.execute("update bunker.sesiones set vence = now() where correo = 'ana@prueba.invalid'")
        vencida = self.ana.cookies[sesiones.COOKIE]
        for app in (main.app, servidor.app):
            rutas = [(r, m) for r, ms in app.openapi()["paths"].items() for m in ms if r not in ("/estado", "/sesion/salir") and (r, m) != ("/sesion", "post")]
            self.assertGreater(len(rutas), 8)
            for ruta, metodo in rutas:
                for c in ({}, {sesiones.COOKIE: "inventada"}, {sesiones.COOKIE: vencida}):
                    with self.subTest(ruta, c=bool(c)):
                        r = TestClient(app, cookies=c).request(metodo, ruta.replace("{id}", "1" if "avisos" in ruta else A).replace("{aviso}", "1"),
                                                               headers={permisos.ENCABEZADO: "x"})
                        self.assertEqual((r.status_code, r.json()), (401, SIN))
            for ruta in ("/docs", "/redoc", "/openapi.json"):
                self.assertEqual(TestClient(app).get(ruta).status_code, 404)

    def test_obra_ajena_e_inexistente_responden_igual(self):
        for api, rutas in ((self.pedro, ("", "/caja", "/alertas", "/escenarios", "/cierres", "/mercado", "/planilla")), (self.agentes(self.pedro), ("/cobros",))):
            for ruta in rutas:
                for id in (A, "no-existe"):
                    with self.subTest(ruta, id=id):
                        r = api.get(f"/proyectos/{id}{ruta}")
                        self.assertEqual((r.status_code, r.json()), (403, AJENA))
        r = self.agentes(self.pedro).post(f"/proyectos/{B}/consejero", json={"dias_pago": 75, "contratista": A})
        self.assertEqual((r.status_code, r.json()), (403, AJENA))

    def test_aviso_ajeno_no_se_lista_ni_se_decide(self):
        aviso = self.ana.post(f"/proyectos/{A}/cierre", json=CIERRE).json()["id"]
        agentes = self.agentes(self.pedro)
        self.assertEqual(agentes.get("/avisos").json(), [])
        for n in (aviso, 2**40):
            for api, ruta, cuerpo in ((self.pedro, f"/cierres/{n}/decidir", {"estado": "aprobado"}), (self.pedro, f"/mercado/{n}/decidir", {"estado": "aprobado"}),
                                      (agentes, f"/avisos/{n}/decidir", {"estado": "aprobado"}), (agentes, f"/avisos/{n}/respuesta", {"acepta": True})):
                with self.subTest(ruta):
                    r = api.post(ruta, json=cuerpo)
                    self.assertEqual((r.status_code, r.json()), (403, AJENA))
        self.assertEqual(self.vera.post(f"/cierres/{aviso}/decidir", json={"estado": "aprobado"}).status_code, 403)
        # Ni con un rol que no alcanza: el texto no puede depender de lo que pasa en la obra ajena.
        with datos.conectar() as con:
            con.execute("update bunker.usuarios set rol = 've' where correo = 'pedro@prueba.invalid'")
            con.execute("insert into bunker.avisos (proyecto, tipo, mensaje, propuesta) values (%s, 'consejo', 'Inventado', "
                        "'{\"agente\": \"consejero\", \"seguimiento\": \"espera_respuesta\"}')", (A,))
        for id in (A, "no-existe"):
            r = agentes.post(f"/proyectos/{id}/consejero", json={"dias_pago": 75})
            self.assertEqual((r.status_code, r.json()), (403, AJENA))
        # Lo que intentó Pedro queda en el registro de su empresa, sin decirle de qué obra era; en el de Ana no aparece.
        suyas = self.pedro.get("/acciones").json()
        self.assertTrue(suyas)
        self.assertNotIn(A, str(suyas))
        self.assertNotIn("Pedro", str(self.ana.get("/acciones").json()))
        r = self.ana.post(f"/cierres/{aviso}/decidir", json={"estado": "aprobado", "persona": "Pedro"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.ana.get(f"/proyectos/{A}/cierres").json()[0]["decidido_por"], "Ana")

    def test_el_vigia_recibe_la_sesion_de_quien_aprobo(self):
        self.assertEqual(permisos.credencial("abc"), {"Cookie": "bunker_sesion=abc"})
        q = self.agentes(self.ana).post(f"/proyectos/{A}/cobros", json={"id": "EP", "monto": 1, "presentado": "2026-12-01", "contratista": B})
        self.assertEqual(q.status_code, 403)

    def test_planilla_queda_en_la_empresa_de_quien_la_carga(self):
        with datos.conectar() as con:
            p = datos.leer(con, A)
        excel = planilla.exportar({**p, "nombre": NUEVA})
        ids = []
        for api in (self.ana, self.pedro):  # el mismo nombre en dos empresas no choca
            r = api.post("/planillas/revisar", content=excel)
            self.assertEqual((r.status_code, r.json()["lista"]), (200, True), r.text)
            r = api.post("/planillas", content=excel)
            self.assertEqual(r.status_code, 201, r.text)
            ids.append(r.json()["id"])
            self.assertEqual(api.get(f"/proyectos/{ids[-1]}/caja").status_code, 200)
        self.assertEqual(self.ana.get(f"/proyectos/{ids[1]}").status_code, 403)
        self.assertEqual(self.ana.post("/planillas", content=excel).status_code, 409)
        self.assertEqual(self.vera.post("/planillas", content=excel).status_code, 403)

    def test_cambios_rigen_al_instante_y_recargar_no_cambia_de_empresa(self):
        with datos.conectar() as con:
            datos.cargar(con, [obra(A)])
        self.assertEqual(self.ana.get(f"/proyectos/{A}").status_code, 200)
        with datos.conectar() as con:
            con.execute("update bunker.usuarios set rol = 've' where correo = 'ana@prueba.invalid'")
        self.assertEqual(self.ana.post(f"/proyectos/{A}/cierre", json=CIERRE).status_code, 403)
        with datos.conectar() as con:
            sesiones.crear_usuario(con, "ana@prueba.invalid", OTRA, "Ana", "aprueba", EMPRESAS[0])
        self.assertEqual(self.ana.get("/sesion").status_code, 401)

    def test_otra_pagina_del_servidor_no_puede_usar_la_cookie(self):
        r = self.ana.post(f"/proyectos/{A}/cierre", json=CIERRE, headers={"Sec-Fetch-Site": "same-site"})
        self.assertEqual(r.status_code, 403)
        for api in (self.ana, self.agentes(self.ana)):  # por http con una IP, Chrome manda solo Origin
            for origen in ("http://testserver:19003", "null"):
                r = api.post(f"/proyectos/{A}/vigia", headers={"Origin": origen})
                self.assertEqual((r.status_code, r.json()["detail"]), (403, "El pedido viene de otra página"))
        self.assertEqual(self.ana.post("/sesion/salir", headers={"Origin": "http://testserver:19003"}).status_code, 403)
        self.assertEqual(self.ana.get("/sesion").status_code, 200)
        self.assertEqual(self.ana.post(f"/proyectos/{A}/cierre", json=CIERRE, headers={"Origin": "http://testserver"}).status_code, 201)

    def test_detras_del_reenvio_el_origen_ya_viene_revisado(self):
        api = TestClient(main.app, base_url="http://127.0.0.1:19115", cookies={sesiones.COOKIE: self.ana.cookies[sesiones.COOKIE]})
        r = api.post(f"/proyectos/{A}/cierre", json=CIERRE, headers={"Origin": "http://100.65.253.46:19009"})
        self.assertEqual(r.status_code, 201, r.text)

    def test_un_caracter_roto_no_es_un_error_interno(self):
        for cuerpo in ('{"correo": "ana@prueba.invalid", "clave": "\\ud800"}', '{"correo": "\\ud800@prueba.invalid", "clave": "x"}'):
            r = TestClient(main.app, raise_server_exceptions=False).post("/sesion", content=cuerpo, headers={"content-type": "application/json"})
            self.assertIn(r.status_code, (401, 422), r.text)

    def test_sin_login_no_hay_sesiones(self):
        del os.environ["BUNKER_LOGIN"]
        self.assertEqual(TestClient(main.app).get("/sesion").status_code, 404)
        self.assertEqual(self.abrir(TestClient(main.app), "ana").status_code, 404)


if __name__ == "__main__":
    unittest.main()
