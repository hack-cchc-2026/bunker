"""Permisos del servicio de agentes. Necesita Postgres; usa obras INVENTADAS que borra. No llama al modelo."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import servidor  # primero: agrega api/ a la ruta
import datos
import permisos
import redactor
from test_consejero import C, K, constructora, contratista

CONSULTA = {"dias_pago": 60, "dias_pactados": 30}


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestPermisos(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        for p in (patch.dict(os.environ, {"BUNKER_LLAVES": str(Path(carpeta.name) / "llaves.json")}),
                  patch.object(redactor, "pedir", side_effect=TimeoutError("sin modelo"))):
            p.start()
            self.addCleanup(p.stop)
        self.ve, self.propone, self.aprueba, self.ajena = (
            permisos.crear(*x) for x in (("Vera", "ve", [C]), ("Pía", "propone", [C]), ("Ana", "aprueba", [C, K]), ("Luz", "aprueba", [K])))
        with datos.conectar() as con:
            datos.cargar(con, [constructora(), contratista()])
            self.desde = con.execute("select coalesce(max(id), 0) as n from bunker.acciones").fetchone()["n"]
        self.addCleanup(self.limpiar)
        ctx = TestClient(servidor.app)
        self.api = ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)

    def limpiar(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = any(%s)", ([C, K],))
            for id in (C, K):
                datos.olvidar(con, id)

    def post(self, ruta, cuerpo=None, llave=None):
        return self.api.post(ruta, json=cuerpo, headers={permisos.ENCABEZADO: llave} if llave else {})

    def registro(self):
        with datos.conectar() as con:
            return [(f["accion"], f["persona"], f["resultado"]) for f in con.execute(
                "select * from bunker.acciones where id > %s order by id", (self.desde,))]

    def test_sin_llave_no_entra(self):
        for ruta in (f"/proyectos/{C}/vigia", f"/proyectos/{C}/consejero", "/avisos/1/decidir", "/avisos/1/respuesta"):
            self.assertEqual(self.post(ruta).status_code, 401, ruta)
        self.assertEqual(self.api.get("/avisos").status_code, 401)
        self.assertEqual(self.api.get("/estado").json()["permisos"], "activos")
        self.assertEqual(self.registro(), [(a, None, "negado") for a in
                                           ("revisar_vigia", "pedir_consejo", "decidir_aviso", "anotar_respuesta", "avisos")])

    def test_caso_completo_del_consejero(self):
        ruta = f"/proyectos/{C}/consejero"
        self.assertEqual(self.post(ruta, CONSULTA, self.ve).status_code, 403)
        self.assertEqual(self.post(ruta, CONSULTA, self.ajena).status_code, 403)
        self.assertEqual(self.post(ruta, {**CONSULTA, "contratista": K}, self.propone).status_code, 403)  # no puede ver esa caja
        id = self.post(ruta, CONSULTA, self.propone).json()["aviso"]
        decidir, anotar = (f"/avisos/{id}/decidir", {"estado": "aprobado", "persona": "Otra"}), (f"/avisos/{id}/respuesta", {"acepta": True})
        for llave in (self.ve, self.propone, self.ajena):
            self.assertEqual(self.post(*decidir, llave).status_code, 403)
        self.assertEqual(self.post(*decidir, self.aprueba).status_code, 200)
        self.assertEqual(self.post(ruta, CONSULTA, self.propone).status_code, 403)  # anularía lo ya aprobado
        for llave in (self.ve, self.propone, self.ajena):
            self.assertEqual(self.post(*anotar, llave).status_code, 403)
        self.assertEqual(self.post(*anotar, self.aprueba).json()["resultado"], "aplicado")
        self.assertEqual(self.post(*anotar, self.aprueba).status_code, 409)
        a, = [x for x in self.api.get("/avisos", headers={permisos.ENCABEZADO: self.ve}).json() if x["id"] == id]
        self.assertEqual((a["decidido_por"], a["propuesta"]["respuesta"]["persona"]), ("Ana", "Ana"))
        self.assertEqual([r for r in self.registro() if r[2] != "negado"],
                         [("pedir_consejo", "Pía", "hecho"), ("decidir_aviso", "Ana", "hecho"),
                          ("anotar_respuesta", "Ana", "hecho"), ("anotar_respuesta", "Ana", "fallido")])

    def test_un_numero_que_no_existe_es_un_dato_invalido(self):
        r = self.api.post(f"/proyectos/{C}/consejero", content='{"dias_pago":60,"compra_alza_anual_pct":NaN}',
                          headers={permisos.ENCABEZADO: self.propone, "Content-Type": "application/json"})
        self.assertEqual((r.status_code, r.json()["detail"][0]["input"]), (422, "NaN"))

    def test_niega_la_obra_ajena_antes_de_mirar_la_base(self):
        with patch.object(permisos, "registrar"), patch.object(servidor.datos, "conectar", side_effect=AssertionError("miró la base")):
            for llave in (self.ajena, self.ve):
                self.assertEqual(self.post(f"/proyectos/{C}/consejero", CONSULTA, llave).status_code, 403)

    def test_quien_pidio_el_consejo_no_lo_aprueba_si_la_empresa_lo_pide(self):
        beto = permisos.crear("Beto", "aprueba", [C])
        si = {"estado": "aprobado"}
        with patch.dict(os.environ, {"BUNKER_DOS_PERSONAS": "1"}):
            id = self.post(f"/proyectos/{C}/consejero", CONSULTA, self.aprueba).json()["aviso"]
            r = self.post(f"/avisos/{id}/decidir", si, self.aprueba)
            self.assertEqual((r.status_code, "otra persona" in r.json()["detail"]), (403, True))
            self.assertEqual(self.registro()[-1], ("decidir_aviso", "Ana", "negado"))
            self.assertEqual(self.post(f"/avisos/{id}/decidir", si, beto).status_code, 200)
            nuevo = self.post(f"/avisos/{id}/respuesta", {"acepta": False}, beto).json()["aviso_nuevo"]
            self.assertEqual(self.post(f"/avisos/{nuevo}/decidir", si, self.aprueba).status_code, 403)  # sigue siendo su caso
            self.assertEqual(self.post(f"/avisos/{nuevo}/decidir", {"estado": "rechazado", "motivo": "No"}, self.aprueba).status_code, 200)
            # Anotar el cobro atrasado también abre el caso.
            id = self.post(f"/proyectos/{C}/cobros", {"id": "EP 1", "monto": 10, "presentado": "2026-10-01", "pago_anunciado": "2026-11-30"},
                           self.aprueba).json()["aviso"]
            self.assertEqual([self.post(f"/avisos/{id}/decidir", si, k).status_code for k in (self.aprueba, beto)], [403, 200])

    def test_cobros(self):
        ruta, cobro = f"/proyectos/{C}/cobros", {"id": "EP 1", "monto": 10, "presentado": "2026-12-01", "pagado": "2026-12-15"}
        self.assertEqual(self.post(ruta, cobro).status_code, 401)
        for llave in (self.ve, self.ajena):
            self.assertEqual(self.post(ruta, cobro, llave).status_code, 403)
        self.assertEqual(self.post(ruta, {**cobro, "contratista": K}, self.propone).status_code, 403)  # no puede ver esa caja
        self.assertEqual(self.post(ruta, cobro, self.propone).json()["resultado"], "sin_novedad")
        ver = lambda llave: self.api.get(ruta, headers={permisos.ENCABEZADO: llave})
        self.assertEqual([c["id"] for c in ver(self.ve).json()], ["EP 1"])
        self.assertEqual(ver(self.ajena).status_code, 403)
        self.assertIn(("anotar_cobro", "Pía", "hecho"), self.registro())

    def test_avisos_del_vigia(self):
        with datos.conectar() as con:
            con.execute("update bunker.proyectos set caja_inicial = -100 where id = %s", (C,))
        self.assertEqual(self.post(f"/proyectos/{C}/vigia", llave=self.ve).status_code, 403)
        id = self.post(f"/proyectos/{C}/vigia", llave=self.propone).json()["aviso"]
        ruta, cuerpo = f"/avisos/{id}/decidir", {"estado": "aprobado"}
        self.assertEqual(self.post(ruta, cuerpo, self.propone).status_code, 403)
        self.assertEqual(self.post(ruta, cuerpo, self.aprueba).json()["resultado"], "aprobado")
        self.assertEqual(self.post("/avisos/999999999/decidir", cuerpo, self.aprueba).status_code, 404)

    def test_cada_uno_ve_sus_avisos(self):
        self.post(f"/proyectos/{C}/consejero", CONSULTA, self.propone)
        h = {permisos.ENCABEZADO: self.ajena}
        self.assertEqual(self.api.get("/avisos", headers=h).json(), [])
        self.assertEqual(self.api.get(f"/avisos?proyecto={C}", headers=h).status_code, 403)

    def test_la_caja_del_contratista_solo_la_ve_quien_puede(self):
        with datos.conectar() as con:  # cualquier atraso lo deja sin caja: la opción «traspaso» lo dice en sus motivos
            con.execute("update bunker.proyectos set caja_inicial = 0 where id = %s", (K,))
        leer = lambda llave, id: next(x for x in self.api.get(
            f"/avisos?proyecto={C}", headers={permisos.ENCABEZADO: llave} if llave else {}).json() if x["id"] == id)
        id = self.post(f"/proyectos/{C}/consejero", {**CONSULTA, "contratista": K}, self.aprueba).json()["aviso"]
        ana = permisos.crear("Ana", "aprueba", [C])  # pierde al contratista, pero sigue el caso
        self.assertEqual(self.post(f"/avisos/{id}/decidir", {"estado": "aprobado"}, ana).status_code, 200)
        nuevo = self.post(f"/avisos/{id}/respuesta", {"acepta": False}, ana).json()["aviso_nuevo"]
        todo = permisos.crear("Tito", "ve", ["*"])
        for n in (id, nuevo):
            completo = leer(todo, n)["propuesta"]
            self.assertEqual(completo["contratista"], K)
            self.assertTrue(completo["contratista_hoy"]["meses"])
            self.assertTrue(all(o["contratista"] for o in completo["opciones"]))
            self.assertIn("contratista queda sin caja", str(completo["opciones"]))
            for llave in (self.ve, ana):
                visto = leer(llave, n)["propuesta"]
                self.assertIsNone(visto["contratista"])
                self.assertIsNone(visto["contratista_hoy"])
                self.assertIsNone(visto["huella"])
                self.assertTrue(all(o["contratista"] is None for o in visto["opciones"]))
                self.assertNotIn("contratista queda sin caja", str(visto))
                self.assertNotIn(K, str(visto))
                self.assertEqual([o["constructora"] for o in visto["opciones"]], [o["constructora"] for o in completo["opciones"]])
        del os.environ["BUNKER_LLAVES"]
        self.assertEqual(leer(None, id)["propuesta"]["contratista"], K)

    def test_ni_el_texto_ni_los_motivos_ni_los_errores_cuentan_del_contratista(self):
        ver = lambda llave, ruta=f"/avisos?proyecto={C}": self.api.get(ruta, headers={permisos.ENCABEZADO: llave}).json()
        visto = []
        for caja in (-5, 100_000):  # ya estaba sin caja, o le sobra
            with datos.conectar() as con:
                con.execute("update bunker.proyectos set caja_inicial = %s where id = %s", (caja, K))
            self.post(f"/proyectos/{C}/consejero", {**CONSULTA, "contratista": K}, self.aprueba)
            completo, a = ver(self.aprueba)[0], ver(self.ve)[0]
            self.assertEqual("ya estaba sin caja" in completo["mensaje"], caja < 0)
            self.assertTrue(a["mensaje"].endswith("tu llave no permite ver su caja."))
            self.assertIn("desconocido", str(next(o["por_que_no"] for o in a["propuesta"]["opciones"] if o["id"] == "traspaso")))
            visto.append((a["mensaje"], a["propuesta"]["opciones"]))
        self.assertEqual(*visto)  # quien no puede ver esa caja lee lo mismo esté como esté
        cobro = {"id": "EP 1", "monto": 10, "presentado": "2026-12-01", "pagado": "2026-12-15", "contratista": K}
        self.assertEqual(self.post(f"/proyectos/{C}/cobros", cobro, self.aprueba).status_code, 200)
        self.assertEqual([ver(k, f"/proyectos/{C}/cobros")[0]["contratista"] for k in (self.aprueba, self.ve)], [K, None])
        ana = permisos.crear("Ana", "aprueba", [C])  # pierde al contratista, pero sigue el caso
        self.assertEqual(self.post(f"/avisos/{a['id']}/decidir", {"estado": "aprobado"}, ana).status_code, 200)
        with datos.conectar() as con:
            con.execute("update bunker.proyectos set mes_actual = 99 where id = %s", (K,))
        r = self.post(f"/avisos/{a['id']}/respuesta", {"acepta": False}, ana)
        self.assertEqual((r.status_code, K in r.text), (422, False), r.text)

    def test_ninguna_ruta_de_una_obra_atiende_a_otra_empresa(self):
        """Recorre las rutas declaradas: una nueva que pida llave pero olvide revisar la obra falla aquí."""
        rutas = [(r.path, m) for r in servidor.app.routes if r.path.startswith("/proyectos/{id}") for m in r.methods]
        self.assertGreater(len(rutas), 4)
        cuerpo = {**CONSULTA, "id": "EP 1", "monto": 10, "presentado": "2026-12-01", "texto": "Pagaremos el 3 de marzo"}
        for ruta, metodo in rutas:
            with self.subTest(ruta, metodo=metodo):
                r = self.api.request(metodo, ruta.replace("{id}", C), json=cuerpo, headers={permisos.ENCABEZADO: self.ajena})
                self.assertEqual(r.status_code, 403, r.text)

    def test_los_diagramas_tambien_piden_llave(self):
        for ruta in ("/vigia/grafo", "/consejero/grafo"):
            self.assertEqual(self.api.get(ruta).status_code, 401)
            self.assertIn("mermaid", self.api.get(ruta, headers={permisos.ENCABEZADO: self.ve}).json())
        with patch.dict(os.environ, {"BUNKER_LLAVES": "/no/existe"}), self.assertLogs("uvicorn.error", "ERROR"):
            self.assertEqual(self.api.get("/consejero/grafo").status_code, 503)

    def test_demostracion_pide_el_nombre_en_el_pedido(self):
        del os.environ["BUNKER_LLAVES"]
        id = self.post(f"/proyectos/{C}/consejero", CONSULTA).json()["aviso"]
        self.assertEqual(self.post(f"/avisos/{id}/decidir", {"estado": "aprobado"}).status_code, 422)
        self.assertEqual(self.post(f"/avisos/{id}/decidir", {"estado": "aprobado", "persona": "Ana"}).status_code, 200)
        self.assertEqual(self.post(f"/avisos/{id}/respuesta", {"acepta": True}).status_code, 422)

    def test_el_vigia_diario_no_necesita_llave(self):
        for env in (os.environ, {**os.environ, "BUNKER_LLAVES": "/no/existe"}):
            r = subprocess.run([sys.executable, "vigia.py", C], cwd=Path(servidor.__file__).parent, capture_output=True, text=True,
                               env={**env, "BUNKER_LLM_URL": "http://127.0.0.1:9/v1"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("sin_novedad", r.stdout)


if __name__ == "__main__":
    unittest.main()
