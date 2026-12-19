"""Otras obras y otros problemas: cada fila de docs/casos-ficticios.md es una comprobación."""
import unittest

from casos import RAIZ, casos, informe


class Casos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = list(casos())

    def test_cada_caso(self):
        for obra, actor, situacion, espera, ok, salio in self.filas:
            with self.subTest(obra=obra, actor=actor, situacion=situacion):
                self.assertTrue(ok, f"Se esperaba: {espera}. Salió: {salio}")

    def test_el_informe_esta_al_dia(self):
        self.assertEqual((RAIZ / "docs" / "casos-ficticios.md").read_text(encoding="utf-8"), informe(self.filas), "Corre python casos/casos.py")


if __name__ == "__main__":
    unittest.main()
