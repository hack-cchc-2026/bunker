import copy
import json
import unittest
from pathlib import Path

from cierre import alertas, cerrar_mes, indicadores, tir_anual


def chico(**extra):
    f = lambda d: {m: {"proyectado": v, "real": None} for m, v in d.items()}
    return {"mes_actual": 0, "caja_inicial": 100, "partidas": [
        {"id": "obra", "nombre": "Obra", "sentido": "egreso", "tipo": "construccion", "flujo": f({1: 100, 2: 100, 3: 300})},
        {"id": "venta", "nombre": "Venta", "sentido": "ingreso", "tipo": "ventas", "flujo": f({1: 50, 3: 600})}], **extra}


def futuro(r, pid):
    p = next(p for p in r["proyecto"]["partidas"] if p["id"] == pid)
    return {m: round(c["proyectado"], 6) for m, c in p["flujo"].items() if m > r["mes"]}


class TestCierre(unittest.TestCase):
    def test_indicadores_a_mano(self):
        i = indicadores(chico())
        self.assertEqual([m["saldo"] for m in i["meses"]], [50, -50, 250])
        self.assertEqual((i["mes_sin_caja"], i["saldo_peor"], i["roi_pct"]), (2, -50, 30))

    def test_lo_no_gastado_se_reparte_en_proporcion(self):
        r = cerrar_mes(chico(), {"obra": 60, "venta": 50})
        self.assertEqual(futuro(r, "obra"), {2: 110, 3: 330})
        self.assertEqual(r["despues"]["saldo_final"], r["antes"]["saldo_final"])
        self.assertTrue(r["cambios"][0]["preguntar"])

    def test_quitar_y_mes_siguiente(self):
        r = cerrar_mes(chico(), {"obra": 60, "venta": 50}, {"obra": "quitar"})
        self.assertEqual(futuro(r, "obra"), {2: 100, 3: 300})
        self.assertEqual(r["despues"]["saldo_final"], 290)
        self.assertFalse(r["cambios"][0]["preguntar"])
        r = cerrar_mes(chico(), {"obra": 60, "venta": 50}, {"obra": "siguiente"})
        self.assertEqual(futuro(r, "obra"), {2: 140, 3: 300})

    def test_gastar_de_mas_sube_el_total(self):
        r = cerrar_mes(chico(), {"obra": 140, "venta": 50})
        self.assertEqual(r["despues"]["saldo_final"], 210)

    def test_cobrar_de_mas_es_adelanto(self):
        r = cerrar_mes(chico(), {"obra": 100, "venta": 80})
        self.assertEqual(futuro(r, "venta"), {3: 570})

    def test_descontar_no_baja_de_cero(self):
        r = cerrar_mes(chico(), {"obra": 600, "venta": 50}, {"obra": "descontar"})
        self.assertEqual(futuro(r, "obra"), {2: 0, 3: 0})

    def test_no_modifica_el_original(self):
        p = chico(); antes = copy.deepcopy(p)
        cerrar_mes(p, {"obra": 60, "venta": 10})
        self.assertEqual(p, antes)

    def test_errores_claros(self):
        for reales, dec in [({"obra": 1}, {}), ({"obra": 1, "venta": 1, "x": 1}, {}), ({"obra": -1, "venta": 1}, {}),
                            ({"obra": 60, "venta": 50}, {"obra": "sumar"}), ({"obra": 100, "venta": 50}, {"obra": "quitar"})]:
            with self.assertRaises(ValueError):
                cerrar_mes(chico(), reales, dec)

    def test_tir(self):
        self.assertAlmostEqual(tir_anual([-100] + [0] * 11 + [110]), 10, places=1)
        self.assertIsNone(tir_anual([100, 50]))
        self.assertIsNone(tir_anual([-100, 300, -100]))

    def test_tir_unica_con_mas_de_un_cambio_de_signo(self):
        # 115 un año después y 5,5 de IVA al año siguiente. Con x = 1 / (1 + TIR): 5,5x² - 115x + 100 = 0, x = 0,9088
        self.assertAlmostEqual(tir_anual([-100] + [0] * 11 + [115] + [0] * 11 + [-5.5]), 10.0, places=1)
        self.assertIsNone(tir_anual([-100, 230, -132]))  # lo acumulado vuelve a negativo: dos TIR, 10 y 20 % mensual
        self.assertIsNone(tir_anual([50, -10, 50]))

    def test_se_puede_cerrar_hasta_el_final(self):
        p = chico()
        for _ in range(3):
            m = p["mes_actual"] + 1
            p = cerrar_mes(p, {x["id"]: x["flujo"][m]["proyectado"] for x in p["partidas"] if m in x["flujo"]})["proyecto"]
        self.assertIsNone(indicadores(p)["mes_sin_caja"])
        with self.assertRaises(ValueError):
            cerrar_mes(p, {})

    def test_supuesto_que_cambio(self):
        s = {"id": "dolar", "nombre": "Dólar", "unidad": "CLP", "valor": 900, "valor_hoy": 990}
        self.assertEqual([a["tipo"] for a in alertas(chico(supuestos=[s]))], ["falta_caja", "supuesto_cambio"])

    def test_ejemplo_no_tiene_caja_negativa_en_meses_cerrados(self):
        for p in json.loads(Path(__file__).with_name("ejemplo.json").read_text(encoding="utf-8")):
            for x in p["partidas"]:
                x["flujo"] = {c["mes"]: c for c in x["flujo"]}
            self.assertTrue(all(m["saldo"] >= 0 for m in indicadores(p)["meses"] if m["cerrado"]), p["id"])


if __name__ == "__main__":
    unittest.main()
