"""Rutas de empresas, con la tabla inventada dentro de una transacción que no se guarda."""
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

sys.path.append(str(Path(__file__).resolve().parents[1] / "motor"))
import datos  # noqa: E402
import empresas  # noqa: E402
import main  # noqa: E402

TABLA = """create temp table empresas (rut text, razon_social text, segmento text, tipo_proveedor text, tamano text,
    ventas_anuales text, tramo_sii int, trabajadores int, region text, comuna text, direccion_casa_matriz text, actividad text,
    inicio_actividades date, lic_obras_ofertadas int, lic_obras_ganadas int, monto_adjudicado_clp numeric)"""
OBRA = {"id": "x", "partidas": [{"id": "e", "tipo": "estado_pago", "sentido": "ingreso",
                                 "flujo": {1: {"proyectado": 900, "real": None}}}]}


class Rutas(unittest.TestCase):
    def setUp(self):
        self.con = datos.conectar()
        self.addCleanup(self.con.close)
        self.con.execute(TABLA)
        self.con.execute("insert into empresas (rut, razon_social, segmento, tramo_sii, direccion_casa_matriz) "
                         "values ('76123456-0', 'CONSTRUCTORA ÑANDÚ INVENTADA SPA', 'Constructora', 7, 'CALLE 1')")

        @contextmanager
        def misma():
            yield self.con
        for p in (mock.patch.object(main.datos, "conectar", misma), mock.patch.object(main, "proyecto", lambda _: OBRA)):
            p.start()
            self.addCleanup(p.stop)
        self.web = TestClient(main.app, base_url="http://127.0.0.1")

    def test_buscar_sin_tildes_y_en_desorden(self):
        r = self.web.get("/empresas", params={"q": "inventada nandu"})
        self.assertEqual([x["rut"] for x in r.json()], ["76123456-0"])

    def test_ficha_sin_direccion(self):
        r = self.web.get("/empresas/76.123.456-0")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("CALLE", r.text)

    def test_errores(self):
        for ruta, codigo in (("/empresas/76123456-1", 422), ("/empresas/76991882-5", 404), ("/empresas?q=ab", 422)):
            self.assertEqual(self.web.get(ruta).status_code, codigo, ruta)

    def test_peso(self):
        r = self.web.get("/proyectos/x/empresa", params={"rut": "76123456-0"}).json()
        self.assertEqual((r["peso"]["nivel"], r["peso"]["cobro_12_meses"]), ("alto", 900))

    def test_sin_base(self):
        with mock.patch.object(empresas, "_exigir_base", side_effect=empresas.SinBase("no está")):
            self.assertEqual(self.web.get("/empresas/76123456-0").status_code, 503)


if __name__ == "__main__":
    unittest.main()
