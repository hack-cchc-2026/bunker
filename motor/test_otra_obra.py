import unittest

from falta_caja import con_choques, escenarios, indicadores
from macro import escenarios as escenarios_macro
from otra_obra import CUARTEL, error_de_cuadratura, proyecto, sensibilidad


class TestOtraObra(unittest.TestCase):
    def test_cuadra_con_lo_declarado(self):
        for o in CUARTEL["ofertas"]:
            for campo, error in error_de_cuadratura(o).items():
                self.assertLess(abs(error), 100_000, (o, campo))  # redondeo: 0,1 millones

    def test_normal_y_hoy_son_el_plan(self):
        for o in CUARTEL["ofertas"]:
            p = proyecto(o)
            for e in (escenarios(p)[0], escenarios_macro(p)[0]):
                self.assertEqual(e["saldo_final"], indicadores(p)["saldo_final"])

    def test_escenarios_de_mejor_a_peor(self):
        for o in CUARTEL["ofertas"]:
            for lista in (escenarios(proyecto(o)), escenarios_macro(proyecto(o))):
                finales = [e["saldo_final"] for e in lista]
                self.assertEqual(finales, sorted(finales, reverse=True))

    def test_atraso_de_pago_no_pierde_plata(self):
        for o in CUARTEL["ofertas"]:
            p = proyecto(o)
            self.assertAlmostEqual(indicadores(con_choques(p, {"pago_atrasado": 7}))["saldo_final"],
                                   indicadores(p)["saldo_final"], delta=0.1)

    def test_el_plazo_de_pago_es_el_supuesto_que_mas_pesa(self):
        for o in CUARTEL["ofertas"]:
            cambios = sensibilidad(o)[1]
            self.assertEqual(min(cambios, key=cambios.get), "Pagan en 2 meses, no en 1")


if __name__ == "__main__":
    unittest.main()
