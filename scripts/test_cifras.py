import unittest

import cifras
import grafico


class Cifras(unittest.TestCase):
    def test_el_modelo_y_el_motor_dan_lo_mismo(self):
        motor = cifras.opciones()["sin_actuar"]["saldo_peor"]
        modelo = cifras.sensibilidad()[0][1]
        self.assertAlmostEqual(motor, modelo, delta=0.5)

    def test_el_documento_guardado_esta_al_dia(self):
        self.assertEqual(cifras.DOC.read_text(encoding="utf-8"), cifras.documento(), "Corre python3 scripts/cifras.py")

    def test_la_lamina_guardada_esta_al_dia(self):
        self.assertEqual(cifras.LAMINA.read_text(encoding="utf-8"), cifras.svg(), "Corre python3 scripts/cifras.py")
        self.assertIn(grafico.huella(cifras.LAMINA).encode(), cifras.LAMINA.with_suffix(".png").read_bytes())

    def test_la_recomendada_no_depende_de_la_tasa(self):
        for tasa in cifras.TASAS:
            self.assertEqual(cifras.opciones(tasa_linea_mensual_pct=tasa)["recomendada"], "calendario")

    def test_avisa_que_45_dias_dependen_de_la_fecha(self):
        acuerdo = next(x for x in cifras.opciones()["opciones"] if x["id"] == "calendario")["constructora"]["saldo_peor"]
        self.assertLess(cifras.pago_entero(2), 0)
        self.assertTrue(cifras.pago_entero(2) < acuerdo < cifras.pago_entero(1))

    def test_un_solo_cobro_atrasado_no_deja_sin_caja(self):
        r = cifras.un_cobro()
        self.assertIsNone(r["sin_caja"])
        self.assertEqual(r["mes_peor"], "enero de 2027")
        self.assertAlmostEqual(r["saldo_peor"], 2.0, delta=0.1)  # 440,9 de enero menos los 438,9 del cobro, que llega en febrero

    def test_la_tasa_maxima_depende_del_monto(self):
        self.assertAlmostEqual(cifras.acciones.tasa_maxima(320), 0.8375)  # unas 7.700 UF
        self.assertAlmostEqual(cifras.acciones.tasa_maxima(200), 2.5025)  # unas 4.800 UF


if __name__ == "__main__":
    unittest.main()
