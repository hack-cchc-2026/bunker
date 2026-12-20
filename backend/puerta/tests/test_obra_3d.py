"""La obra en 3D con los archivos subidos: cada carta Gantt y cada plazo de pago dan su propia simulación."""
import io
import os
import unittest
from unittest import mock

from app import gantt, main
from ejemplos.crear_gantt import CARTAS, excel
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from .test_puerta import ENTORNO, PROPIA


def con_avance(datos, partida, avance):
    """La misma carta con un solo dato distinto."""
    wb = load_workbook(io.BytesIO(datos))
    fila = next(f for f in wb.active.iter_rows() if f[1].value == partida)
    fila[4].value = avance
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


T3 = next(iter(CARTAS.values()))


class ConArchivos(unittest.TestCase):
    def setUp(self):
        entorno = mock.patch.dict(os.environ, ENTORNO)
        entorno.start()
        self.addCleanup(entorno.stop)
        self.web = TestClient(main.app, base_url="http://127.0.0.1")

    def pedir(self, cabeceras=PROPIA, **q):
        return self.web.get("/v1/obra3d/archivos", params=q, headers=cabeceras)

    def test_un_solo_dato_de_la_gantt_cambia_la_obra(self):
        v1 = excel(T3)
        fechas = {"v1": (v1, {30: ("2027-08-31", "2027-07-24"), 45: ("2027-08-31", "2027-07-24"), 90: ("2028-03-14", "2027-08-11")}),
                  "v2": (con_avance(v1, "Instalación eléctrica, pisos 1 al 8", .05), {30: ("2028-05-25", "2027-08-27"), 45: ("2028-05-25", "2027-08-27"), 90: ("2028-12-07", "2027-09-14")})}
        for version, (datos, casos) in fechas.items():
            id = gantt.leer(f"Gantt {version}.xlsx", datos)["id"]
            for dias, (sin, con) in casos.items():
                with self.subTest(version=version, dias=dias):
                    r = self.pedir(dias=dias, gantt=id)
                    d = r.json()
                    self.assertEqual((r.status_code, d["archivo"], d["pago"]["avisado_dias"], len(d["tareas"])), (200, f"Gantt {version}.xlsx", dias, 16))
                    self.assertEqual((d["fechas"]["entrega_sin_actuar"], d["fechas"]["entrega_rescate"]), (sin, con))
                    self.assertFalse(d["alcanza"])

    def test_con_la_carta_de_pago_sola(self):
        r = self.pedir(dias=45)
        self.assertEqual((r.status_code, r.json()["alcanza"], r.json()["carta"]), (200, True, None))
        self.assertNotIn("alcanza", self.pedir(dias=90).json())

    def test_lo_que_no_corresponde_se_rechaza(self):
        self.assertEqual(self.pedir(cabeceras={}, dias=45).status_code, 403)
        for dias in (29, 121, "noventa"):
            self.assertEqual(self.pedir(dias=dias).status_code, 422)
        self.assertEqual(self.pedir().status_code, 422)
        self.assertEqual(self.pedir(dias=45, gantt="no-existe").status_code, 404)
        id = gantt.leer("Gantt.xlsx", excel(T3))["id"]
        with mock.patch.object(gantt, "guardados", {id: (0, None, None)}):
            r = self.pedir(dias=45, gantt=id)
        self.assertEqual((r.status_code, r.json()["detail"]), (404, "Esa carta Gantt ya venció. Súbela de nuevo"))

    def test_si_la_obra_no_termina_lo_dice(self):
        id = gantt.leer("Gantt.xlsx", excel(T3))["id"]
        r = self.pedir(dias=120, gantt=id)
        self.assertEqual(r.status_code, 422)
        self.assertRegex(r.json()["detail"], "^Con ese pago")
        self.assertEqual(self.pedir(dias=120).status_code, 422)
