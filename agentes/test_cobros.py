"""Detección de cobros atrasados. Usa Postgres con la obra de test_consejero y la borra al final."""
import unittest
from datetime import date
from unittest.mock import patch

import cobros
import consejero
import datos
from test_consejero import C, K, TestConsejero as _Base

PRESENTADO = date(2026, 12, 1)


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestCobros(unittest.TestCase):
    setUp, limpiar, aviso, caja = _Base.setUp, _Base.limpiar, _Base.aviso, _Base.caja

    def anotar(self, **k):
        cobros.anotar(C, "EP 2", **{"monto": 120, "presentado": PRESENTADO, "contratista": K, **k})

    def revisar(self, hoy=date(2026, 12, 18)):
        return cobros.revisar(self.grafo, C, hoy)

    def test_un_pago_anunciado_tarde_activa_el_consejo_solo(self):
        antes = self.caja()
        self.anotar(pago_anunciado=date(2027, 1, 30))  # 60 días
        r = self.revisar()
        self.assertEqual((r["resultado"], r["dias_pago"], r["recomendada"]), ("pendiente", 60, "calendario"))
        a = self.aviso(r["aviso"])
        self.assertEqual(a["propuesta"]["origen"]["cobro"], "EP 2")
        self.assertTrue(a["mensaje"].startswith("EP 2, presentado el 01-12-2026 a 30 días. La inmobiliaria anunció"))
        self.assertEqual(self.caja(), antes)

    def test_dice_que_pasa_si_se_atrasa_solo_este_cobro(self):
        # Parte en 80 y gana 20 al mes. El EP 2, de 120, vence el 31 de diciembre (mes 2) y llega en enero: 80 - 100 = -20.
        # En enero llegan los dos: -20 + 240 - 100 = 120. Como falta un solo mes, es igual de malo que atrasarlos todos.
        self.anotar(pago_anunciado=date(2027, 1, 30))
        solo = lambda: self.aviso(self.revisar()["aviso"])["propuesta"]["origen"]["solo"]
        self.assertEqual(solo(), {"saldo_peor": -20, "mes_peor": "diciembre de 2026", "sin_caja": "diciembre de 2026"})
        self.anotar(monto=50, pago_anunciado=date(2027, 3, 1))  # la mitad del cobro: 80 + 70 - 100 = 50
        self.assertEqual(solo()["saldo_peor"], 50)

    def test_si_el_cobro_no_esta_en_la_proyeccion_no_inventa(self):
        self.anotar(monto=500, pago_anunciado=date(2027, 1, 30))
        self.assertIsNone(self.aviso(self.revisar()["aviso"])["propuesta"]["origen"]["solo"])

    def test_no_repite_el_mismo_atraso(self):
        self.anotar(pago_anunciado=date(2027, 1, 30))
        self.revisar()
        self.assertEqual(self.revisar()["resultado"], "sin_novedad")
        self.anotar(pago_anunciado=date(2027, 1, 30))  # anotarlo de nuevo tampoco
        self.assertEqual(self.revisar()["resultado"], "sin_novedad")

    def test_si_se_atrasa_mas_vuelve_a_consultar(self):
        self.anotar(pago_anunciado=date(2027, 1, 30))
        self.revisar()
        self.anotar(pago_anunciado=date(2027, 3, 1))
        self.assertEqual(self.revisar()["dias_pago"], 90)

    def test_vencido_sin_anuncio(self):
        self.anotar()
        self.assertEqual(self.revisar(date(2026, 12, 31))["resultado"], "sin_novedad")  # día 30: aún a tiempo
        self.assertEqual(self.revisar(date(2027, 1, 1))["dias_pago"], 45)
        r = self.revisar(date(2027, 1, 16))  # día 46
        self.assertEqual((r["dias_pago"], r["resultado"]), (60, "pendiente"))
        self.assertIn("sigue sin pagarse", self.aviso(r["aviso"])["mensaje"])

    def test_pagado_o_a_tiempo_no_molesta(self):
        self.anotar(pago_anunciado=date(2026, 12, 31))
        self.assertEqual(self.revisar()["resultado"], "sin_novedad")
        self.anotar(pago_anunciado=date(2027, 1, 30), pagado=date(2026, 12, 15))
        self.assertEqual(self.revisar()["resultado"], "sin_novedad")

    def test_no_pisa_un_consejo_vivo_por_el_mismo_plazo(self):
        a = consejero.aconsejar(self.grafo, C, 60, contratista=K)
        self.anotar(pago_anunciado=date(2027, 1, 30))
        r = self.revisar()
        self.assertEqual((r["resultado"], r["aviso"]), ("ya_consultado", a["aviso"]))
        self.assertEqual(self.aviso(a["aviso"])["estado"], "pendiente")

    def test_si_falla_el_consejo_se_intenta_de_nuevo(self):
        self.anotar(pago_anunciado=date(2027, 1, 30))
        with patch.object(consejero, "aconsejar", side_effect=OSError("se cortó")), self.assertRaises(OSError):
            self.revisar()
        self.assertEqual(self.revisar()["resultado"], "pendiente")

    def test_el_origen_sigue_en_la_segunda_propuesta(self):
        self.anotar(pago_anunciado=date(2027, 1, 30))
        r = self.revisar()
        consejero.decidir(self.grafo, r["aviso"], "aprobado", "Ana")
        b = consejero.responder(self.grafo, r["aviso"], False, "Ana")
        self.assertEqual(self.aviso(b["aviso_nuevo"])["propuesta"]["origen"]["cobro"], "EP 2")

    def test_no_anula_un_acuerdo_aprobado_que_espera_respuesta(self):
        self.anotar()
        a = self.revisar(date(2027, 1, 16))["aviso"]  # 60 días
        consejero.decidir(self.grafo, a, "aprobado", "Ana")
        r = self.revisar(date(2027, 1, 31))  # ya son 75
        self.assertEqual((r["resultado"], r["aviso"]), ("espera_respuesta", a))
        self.assertEqual(self.aviso(a)["propuesta"]["atraso_mayor"]["dias"], 75)
        self.assertEqual(consejero.responder(self.grafo, a, True, "Ana")["resultado"], "aplicado")
        self.assertEqual(self.revisar(date(2027, 1, 31))["dias_pago"], 75)  # respondieron: ahora sí lo consulta

    def test_datos_malos(self):
        with self.assertRaises(ValueError):
            self.anotar(pago_anunciado=date(2026, 11, 1))
        with self.assertRaises(LookupError):
            cobros.anotar("no-existe", "EP 2", 120, PRESENTADO)
        with self.assertRaises(ValueError):
            cobros.anotar(K, "EP 2", 120, PRESENTADO)


del _Base

if __name__ == "__main__":
    unittest.main()
