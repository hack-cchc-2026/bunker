import unittest
from riesgos import CATALOGO, aplicar, obra_prueba, resumen


class TestRiesgos(unittest.TestCase):
    def setUp(self):
        self.obra = obra_prueba()
        self.base = resumen(self.obra)

    def final(self, **choques):
        return round(resumen(self.obra, choques)["saldo_final"] - self.base["saldo_final"], 1)

    def test_sin_riesgos_no_cambia_nada(self):
        self.assertEqual(aplicar(self.obra, {}), self.obra["movimientos"])

    def test_base_cuadra_a_mano(self):
        # 100 de caja + 3600 de contrato - 92 % de costos
        self.assertEqual(self.base["saldo_final"], 388)

    def test_atraso_de_cobro_mueve_fecha_no_plata(self):
        self.assertEqual(self.final(pago_atrasado=8), 0)
        self.assertLess(resumen(self.obra, {"pago_atrasado": 8})["saldo_peor"], self.base["saldo_peor"])

    def test_alza_de_costos_a_mano(self):
        # Materiales y subcontratos posteriores a la semana 16: meses 4 a 12 = 9 x 300 x 60 % = 1620
        self.assertEqual(self.final(alza_costos=10), -162)

    def test_atraso_de_obra_a_mano(self):
        # Gastos generales 360/48 x 6 = 45; multa 42 días x 0,05 % x 3600 = 75,6
        self.assertEqual(self.final(atraso_obra=6), -120.6)

    def test_garantia_a_mano(self):
        # 5 % de 3600 cobrado + 180 de retención que no vuelve
        self.assertEqual(self.final(garantia_cobrada=5), -360)

    def test_venta_lenta_y_pago_atrasado_no_se_suman(self):
        self.assertEqual(aplicar(self.obra, {"venta_lenta": 50, "pago_atrasado": 8}),
                         aplicar(self.obra, {"pago_atrasado": 8}))

    def test_el_pasado_no_cambia(self):
        choques = {r["id"]: r["niveles"]["grave"] for r in CATALOGO["riesgos"]}
        pasado = lambda ms: [m for m in ms if m["semana"] <= self.obra["semana_actual"]]
        self.assertEqual(pasado(aplicar(self.obra, choques)), pasado(self.obra["movimientos"]))

    def test_mas_grave_nunca_es_mejor(self):
        for r in CATALOGO["riesgos"]:
            peores = [resumen(self.obra, {r["id"]: v})["saldo_peor"] for v in r["niveles"].values()]
            self.assertEqual(peores, sorted(peores, reverse=True), r["id"])

    def test_riesgo_desconocido_falla(self):
        with self.assertRaises(ValueError):
            aplicar(self.obra, {"terremoto": 1})


if __name__ == "__main__":
    unittest.main()
