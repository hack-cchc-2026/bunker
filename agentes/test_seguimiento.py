from copy import deepcopy
import unittest

import cobranza as c
from seguimiento import controlar


class Seguimiento(unittest.TestCase):
    def setUp(self):
        caso = c.decidir(c.abrir(c.EJEMPLO, c.EJEMPLO_HOY), "Dueño", "aprobado")
        respuesta = {"Constructora A": {"tipo": "fecha", "fecha": "2027-01-28"}}
        self.empresa = c.responder(caso, "2027-01-19", "Dueño", respuesta)["empresa"]

    def test_promesa_no_es_pago(self):
        r = controlar(self.empresa, "2027-01-19")
        self.assertEqual(r["resumen"]["accion"], "vigilar_promesa")
        self.assertFalse(r["avisar"])
        self.assertEqual(self.empresa["caja"], 14_000_000)

    def conciliar(self):
        # Se pagaron cables y entró la 87. Falta la 101.
        self.empresa["caja"] += 9_000_000 - 12_000_000
        self.empresa["compromisos"].pop(0)
        self.empresa["cobros"].pop()

    def test_vencimiento_y_plan_b_sin_repetir(self):
        self.conciliar()
        antes = deepcopy(self.empresa)
        aviso = controlar(self.empresa, "2027-01-28")
        self.assertEqual(aviso["resumen"]["accion"], "conciliar")
        self.assertTrue(aviso["avisar"])
        self.assertFalse(controlar(self.empresa, "2027-01-28", aviso)["avisar"])
        b = controlar(self.empresa, "2027-01-29", aviso)
        self.assertTrue(b["avisar"])
        self.assertEqual(b["resumen"]["brecha"], 10_000_000)
        self.assertEqual(b["resumen"]["opcion"], "adelantar")
        self.assertEqual(b["caso"]["estado"], "espera_decision")
        self.assertEqual(antes, self.empresa)

    def test_pago_conciliado(self):
        self.conciliar()
        self.empresa["caja"] += self.empresa["cobros"].pop(0)["monto"]
        r = controlar(self.empresa, "2027-01-29")
        self.assertFalse(r["avisar"])
        self.assertEqual(r["resumen"]["accion"], "sin_alerta")

    def test_promesa_rota_antes_del_vencimiento(self):
        """Prometió pagar antes de que venciera y no cumplió: se avisa la falta, y la factura todavía se puede ceder."""
        e = {"nombre": "x", "caja": 1_000_000, "cobros": [{"id": "F1", "cliente": "A", "monto": 30_000_000, "vence": "2027-02-10", "comprometida": "2027-01-20"}],
             "compromisos": [{"id": "S", "tipo": "sueldos", "monto": 10_000_000, "vence": "2027-01-25"}]}
        for hoy in ("2027-01-21", "2027-01-25"):
            r = controlar(e, hoy)
            self.assertTrue(r["avisar"], hoy)
            self.assertEqual((r["resumen"]["brecha"], r["resumen"]["opcion"]), (9_000_000, "adelantar"), hoy)

    def test_sin_financiamiento(self):
        self.conciliar()
        self.empresa["cobros"].pop()
        r = controlar(self.empresa, "2027-01-29")
        self.assertEqual(r["resumen"]["accion"], "escalar_a_finanzas")
