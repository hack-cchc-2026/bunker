import unittest
from unittest import mock

from bunker_shared import registro
from bunker_shared.agente import crear
from bunker_shared.registro import evento
from fastapi.testclient import TestClient


class Registro(unittest.TestCase):
    def setUp(self):
        registro._eventos.clear()
        self.addCleanup(registro._eventos.clear)

    def test_numera_en_orden_separa_empresas_y_no_crece_sin_fin(self):
        for i in range(registro.ULTIMOS + 20):
            registro.anotar("una", lambda: [evento("caja", "reviso", i)])
        registro.anotar("dos", lambda: [evento("caja", "reviso", "otra")])
        una = registro.listar("una")
        self.assertEqual((len(una), una[-1]["resumen"]), (registro.ULTIMOS, str(registro.ULTIMOS + 19)))
        self.assertEqual([e["numero"] for e in una], sorted({e["numero"] for e in una}))
        self.assertEqual([e["resumen"] for e in registro.listar("dos")], ["otra"])
        self.assertEqual(registro.listar("tres"), [])

    def test_si_falla_no_se_entera_nadie(self):
        def malo():
            raise RuntimeError("secreto")
        with self.assertLogs("bunker", "WARNING") as dicho:
            registro.anotar("una", malo)
        self.assertNotIn("secreto", str(dicho.output))
        with mock.patch.object(registro, "_eventos", None), self.assertLogs("bunker", "WARNING"):
            registro.anotar("una", lambda: [evento("caja", "reviso")])

    def test_el_resumen_es_corto(self):
        self.assertEqual(len(evento("caja", "reviso", "x" * 900)["resumen"]), registro.LARGO)

    def test_la_vuelta_solo_acepta_un_numero_suyo(self):
        app = crear("x")
        registro.activar(app)

        @app.get("/vuelta")
        def cual():
            return registro.vuelta.get()
        web = TestClient(app)
        buena = "a" * 32
        self.assertEqual(web.get("/vuelta", headers={registro.CABECERA: buena}).json(), buena)
        self.assertRegex(web.get("/vuelta", headers={registro.CABECERA: "<script>"}).json(), r"^[0-9a-f]{32}$")
        self.assertNotEqual(web.get("/vuelta").json(), web.get("/vuelta").json())


if __name__ == "__main__":
    unittest.main()
