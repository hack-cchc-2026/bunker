import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.obra_descrita import revisar  # noqa: E402

CAJA = {"forma": "caja", "x": 0, "z": 0, "ancho": 22, "fondo": 16, "desde": 1, "hasta": 12}


class Revisar(unittest.TestCase):
    def test_pasa_lo_posible_y_descarta_entero_lo_imposible(self):
        bien = {"es_edificio": True, "resumen": "un edificio de 12 pisos.", "volumenes": [CAJA]}
        self.assertEqual(revisar(bien), {"resumen": "un edificio de 12 pisos", "volumenes": [CAJA]})
        malas = [{**CAJA, "ancho": 900}, {**CAJA, "hasta": 400}, {**CAJA, "desde": 9, "hasta": 3}, {**CAJA, "forma": "<b>"}, {**CAJA, "x": "0"}, {**CAJA, "fondo": True}, None]
        for mala in malas:
            self.assertIsNone(revisar({**bien, "volumenes": [CAJA, mala]}), mala)
        for otra in (None, [], {}, {**bien, "es_edificio": False}, {**bien, "volumenes": []}, {**bien, "volumenes": [CAJA] * 9}):
            self.assertIsNone(revisar(otra))


if __name__ == "__main__":
    unittest.main()
