import unittest
from edificio import ACTORES, FIN, HASTA, HOY_MES, USUARIOS, caja, fecha, resumen, simular
from parametros import ESCENARIOS, PLAN


class Edificio(unittest.TestCase):
    def test_anticipo_a_mano(self):
        x = sum(p[4] for p in simular()["pagos"] if p[3] == "Anticipo")
        self.assertAlmostEqual(x, 150000 * .10 * 39796.31 / 1e6 * 1.19, 6)  # 710,4

    def test_la_plata_cuadra(self):
        for _, c in ESCENARIOS.values():
            s = simular(c)
            self.assertAlmostEqual(sum(caja(s, a, FIN)[FIN] - s["caja_inicial"][a] for a in ACTORES), 0, 6)

    def test_lo_ocurrido_no_cambia(self):
        base = simular()
        for k, (_, c) in ESCENARIOS.items():
            for a in ACTORES:
                self.assertAlmostEqual(caja(simular(c), a)[HOY_MES], caja(base, a)[HOY_MES], 6, (k, a))

    def test_contrato_completo_aunque_se_atrase(self):
        """Sin reajuste de UF, la constructora cobra el contrato entero más IVA, menos la multa."""
        for atraso in (0, 3):
            plano = {"ipc": 0}
            s = simular({**plano, "atraso_obra": atraso}, base={**PLAN, **plano}, observado=False)
            x = sum(p[4] * (1 if p[2] == "constructora" else -1) for p in s["pagos"] if {p[1], p[2]} == {"inmobiliaria", "constructora"})
            multa = 150000 * 39796.31 / 1e6 * .0005 * 30 * atraso
            self.assertAlmostEqual(x, 150000 * 39796.31 / 1e6 * (1 + .19) - multa, 4)

    def test_direccion_de_los_riesgos(self):
        peor = lambda c, a: resumen(simular(c), a)["peor"]
        self.assertLess(peor({"velocidad": 1.3}, "inmobiliaria"), peor({}, "inmobiliaria"))
        self.assertLess(peor({"dias_pago": 60}, "constructora"), peor({}, "constructora"))
        self.assertLess(peor({"g_cobre": 25}, "contratista"), peor({}, "contratista"))

    def test_cifra_de_la_demo(self):
        """Pago a 75 días sin traspaso, con la factura de diciembre incluida: faltan $315 millones en marzo, bajo cero desde enero."""
        r = resumen(simular(ESCENARIOS["pago_tarde"][1]), "constructora")
        self.assertEqual((round(r["peor"]), fecha(r["peor_mes"]), fecha(r["mes_sin_caja"])), (-315, "mar 2027", "ene 2027"))

    def test_traspasar_el_atraso_quiebra_al_contratista(self):
        s = simular(ESCENARIOS["pago_tarde_traspaso"][1])
        self.assertGreater(resumen(s, "constructora")["peor"], 0)
        self.assertLess(resumen(s, "contratista")["peor"], 0)

    def test_comprar_cables_antes(self):
        """Ahorra si el cable sube, pero gasta caja justo cuando falta."""
        sube, antes = (resumen(simular(ESCENARIOS[k][1]), "contratista") for k in ("cables_suben", "cables_anticipados"))
        self.assertGreater(antes["resultado"], sube["resultado"])
        self.assertLess(antes["peor"], sube["peor"])

    def test_parametro_desconocido(self):
        with self.assertRaises(ValueError):
            simular({"velosidad": 1})


if __name__ == "__main__":
    unittest.main()
