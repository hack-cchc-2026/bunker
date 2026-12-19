"""La vista de avance da las cifras de la demo y cuadra con los pagos del modelo."""
import random
import unittest
import caja


def peor(r, actor):
    return round(min(r["actores"][actor]["caja"][caja.E.DESDE:]))


class Caja(unittest.TestCase):
    def test_cifras_de_la_demo(self):
        self.assertEqual(peor(caja.calcular(), "constructora"), 419)
        self.assertEqual(peor(caja.calcular((("dias_pago", 75.0),)), "constructora"), -315)

    def test_lo_cobrado_no_pasa_de_lo_hecho(self):
        r = caja.calcular()
        self.assertTrue(all(c <= h + 1e-6 for h, c in zip(r["hecho"], r["cobrado"])))
        self.assertTrue(all(e <= f + .01 for f, e in zip(r["firmes"], r["entregados"])))

    def test_mezclas_al_azar_cuadran(self):
        random.seed(1)
        for _ in range(300):
            p = {k: random.randint(0, 4) if k == "atraso_obra" else random.uniform(c[3], c[4]) for k, c in caja.CONTROLES.items() if random.random() < .5}
            caja.calcular(caja.limpiar(p), revisar=True)

    def test_limpia_lo_que_no_sirve(self):
        self.assertEqual(caja.limpiar({"otro": 5, "tpm": 999}), (("tpm", 12.0),))
        with self.assertRaises(ValueError):
            caja.limpiar({"tpm": float("nan")})


if __name__ == "__main__":
    unittest.main()
