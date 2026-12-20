import unittest
from unittest.mock import patch

from app import mercado

CIFRAS = {"dolar": {"id": "dolar", "valor": "$1.012,70", "fecha": "2026-12-18", "fuente": "Banco Central de Chile"}}


class Mercado(unittest.TestCase):
    def test_da_el_valor_con_su_fecha_y_no_proyecta(self):
        with patch("bunker_shared.mercado._cifras", CIFRAS):
            self.assertIn("$1.012,70, valor del 18-12-2026 (Banco Central de Chile)", mercado.contestar("a cuanto esta el dolar"))
            self.assertIn("No proyecto", mercado.contestar("va a subir el dolar"))
            self.assertIsNone(mercado.contestar("cuanto cuesta el cobre"))  # no se leyó: no inventa

    def test_sin_lectura_contesta_como_siempre(self):
        self.assertIsNone(mercado.contestar("a cuanto esta el dolar"))
