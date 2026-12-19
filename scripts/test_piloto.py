import unittest
from piloto import evaluar


class Piloto(unittest.TestCase):
    fila = dict(periodo="ejemplo", segmento="contratista", precio="99000", implementacion="0",
                minutos_base="60", minutos_piloto="60", valor_hora="20000", costo_base="396000",
                costo_real="0", respaldo="")

    def test_hipotesis_no_es_ahorro(self):
        self.assertEqual(evaluar(self.fila)["neto_estimado"], -99000)

    def test_distingue_multiplo_y_retorno(self):
        r = evaluar(dict(self.fila, respaldo="ficticio"))
        self.assertEqual(r["beneficio_sobre_costo"], 4)
        self.assertEqual(r["retorno_neto_pct"], 300)

    def test_tiempo_adicional_y_precio_cero(self):
        r = evaluar(dict(self.fila, precio="0", minutos_piloto="90"))
        self.assertEqual(r["neto_estimado"], -10000)
        self.assertEqual(r["retorno_neto_pct"], "sin costo")

    def test_datos_incompletos(self):
        with self.assertRaises(ValueError):
            evaluar(dict(self.fila, respaldo="ejemplo", costo_real=""))
