import unittest
import xml.etree.ElementTree as ET

import grafico


class Lamina(unittest.TestCase):
    def setUp(self):
        self.p = grafico.constructora()

    def test_cifras_de_la_demo(self):
        c = grafico.comparar(self.p, 75)
        self.assertEqual(c["acordado"], 45)
        self.assertAlmostEqual(c["sin"]["saldo_peor"], -314.9, places=1)
        self.assertAlmostEqual(c["con"]["saldo_peor"], 190.2, places=1)
        self.assertEqual(c["sin"]["saldo_final"], c["con"]["saldo_final"])

    def test_la_lamina_guardada_es_la_que_da_el_motor(self):
        dibujo, _ = grafico.svg(self.p, 75)
        self.assertEqual(grafico.SALIDA.read_text(encoding="utf-8"), dibujo, "Corre python3 motor/grafico.py")

    def test_la_imagen_salio_de_esta_lamina(self):
        png = grafico.SALIDA.with_suffix(".png").read_bytes()
        self.assertIn(grafico.huella(grafico.SALIDA).encode(), png, "La imagen quedó vieja: corre python3 motor/grafico.py")

    def test_otros_plazos_dan_un_dibujo_valido(self):
        for dias in (60, 90, 120, 180):
            ET.fromstring(grafico.svg(self.p, dias)[0])

    def test_si_la_caja_alcanza_no_hay_lamina(self):
        with self.assertRaises(ValueError):
            grafico.svg(self.p, 45)
        self.p["caja_inicial"] += 314.7  # faltan 0,2: no se escribe «faltan $0 millones»
        with self.assertRaises(ValueError):
            grafico.svg(self.p, 75)


if __name__ == "__main__":
    unittest.main()
