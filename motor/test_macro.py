import copy
import json
import unittest
from pathlib import Path
from unittest import mock

import macro
from cierre import indicadores, monto
from macro import VARIABLES, aplicar, escenarios, leer_hoy, reajuste, supuestos
from test_falta_caja import proyectos


def futuro(p, tipo):
    return sum(monto(c) for x in p["partidas"] if x["tipo"] == tipo
               for m, c in x["flujo"].items() if m > p["mes_actual"])


class TestMacro(unittest.TestCase):
    def setUp(self):
        self.ps = proyectos()
        self.c, self.i = self.ps["constructora"], self.ps["inmobiliaria"]

    def test_sin_cambio_no_se_mueve_nada(self):
        for p in self.ps.values():
            self.assertEqual(indicadores(aplicar(p, supuestos(p))), indicadores(p))

    def test_dolar_a_mano(self):
        # Dólar +10 %: materiales +3 % y subcontratos +1 %
        n = aplicar(self.c, {"dolar": supuestos(self.c)["dolar"] * 1.1})
        self.assertAlmostEqual(futuro(n, "materiales"), futuro(self.c, "materiales") * 1.03)
        self.assertAlmostEqual(futuro(n, "subcontratos"), futuro(self.c, "subcontratos") * 1.01)
        self.assertAlmostEqual(futuro(n, "mano_obra"), futuro(self.c, "mano_obra"))

    def test_tasa_a_mano(self):
        # De 4,5 % a 6 % con 3 puntos de margen: el crédito pasa de 7,5 % a 9 %, +20 % de intereses
        n = aplicar(self.i, {"tpm": 6})
        self.assertEqual(supuestos(self.i)["tpm"], 4.5)
        self.assertAlmostEqual(futuro(n, "gastos_financieros"), futuro(self.i, "gastos_financieros") * 1.2)

    def test_contrato_en_uf_protege_a_la_constructora(self):
        alza = {"uf": supuestos(self.c)["uf"] * 1.08}
        pesos, uf = (indicadores(aplicar(self.c, alza, x))["saldo_final"] for x in (False, True))
        self.assertLess(pesos, indicadores(self.c)["saldo_final"])
        self.assertGreater(uf, pesos)

    def test_lo_cerrado_y_el_original_no_cambian(self):
        for p in self.ps.values():
            antes = copy.deepcopy(p)
            n = reajuste(p)["proyecto"]
            self.assertEqual(p, antes)
            self.assertEqual(indicadores(n)["meses"][:9], indicadores(p)["meses"][:9])

    def test_solo_se_aplica_lo_aceptado(self):
        r = reajuste(self.c, aceptadas=[])
        self.assertEqual(r["antes"], r["despues"])
        self.assertEqual(reajuste(self.c, aceptadas=["dolar"])["despues"]["saldo_final"],
                         next(f for f in r["variables"] if f["variable"] == "dolar")["saldo_final"])

    def test_escenarios_de_mejor_a_peor(self):
        for p in self.ps.values():
            finales = [e["saldo_final"] for e in escenarios(p)]
            self.assertEqual(finales, sorted(finales, reverse=True))

    def test_no_toca_ventas(self):
        for v in VARIABLES.values():
            for pesos in (v["mueve"], v.get("si_contrato_en_uf", {})):
                for tipos in pesos.values():
                    self.assertNotIn("ventas", tipos)

    def test_si_la_fuente_falla_usa_la_copia_con_fecha(self):
        macro._CACHE.update(hasta=0, datos=None)
        self.addCleanup(macro._CACHE.update, hasta=0, datos=None)
        with mock.patch.object(macro.urllib.request, "urlopen", side_effect=OSError):
            hoy = leer_hoy()
        self.assertEqual(hoy["dolar"], macro.copia()["dolar"])

    def test_variable_desconocida_falla(self):
        with self.assertRaises(ValueError):
            aplicar(self.c, {"bitcoin": 1})

    def test_edificio_t3_no_cuenta_dos_veces_la_misma_alza(self):
        """Su proyección ya trae los precios del 18-12-2026: reajustar con esos valores no mueve la caja."""
        ruta = Path(macro.__file__).resolve().parents[1] / "datos" / "edificio-api.json"
        obras = json.loads(ruta.read_text(encoding="utf-8"))
        peor = {"inmobiliaria": 356.4, "constructora": 419.2, "contratista": 21.4}
        self.assertEqual({p["rol"] for p in obras}, set(peor))
        for p in obras:
            for x in p["partidas"]:
                x["flujo"] = {c["mes"]: c for c in x["flujo"]}
            for en_uf in (False, True):
                with self.subTest(obra=p["id"], en_uf=en_uf):
                    r = reajuste(p, macro.copia(), contrato_en_uf=en_uf)
                    self.assertEqual(r["antes"], r["despues"])
                    self.assertEqual(r["despues"]["saldo_peor"], peor[p["rol"]])


if __name__ == "__main__":
    unittest.main()
