"""El guion del pitch, de punta a punta y por HTTP, con las mismas llamadas que hace la pantalla.

  python -m unittest discover -s pruebas

Si una cifra de aquí cambia, hay que cambiarla también en el guion y en las láminas.
"""
import unittest

from servicios import (AVISO_1, AVISO_2, ELECTRICO, MENSAJE_BANCO, MENSAJE_INMOBILIARIA, OBRA, ORIGEN, RAIZ, ConServicios,
                       ModeloSimulado)


class Demo(ConServicios):
    # --- El guion ---
    def test_el_guion_completo(self):
        # «Con pago a 30 días, la caja de la constructora nunca baja de 419 millones.»
        inicio = self.caja()
        self.saldo(inicio, 419)
        self.assertIsNone(inicio["mes_sin_caja"])

        # «Falta caja desde enero, y en marzo faltan 315 millones.»
        r = self.correo()  # presentado el 1 de diciembre y pagado el 14 de febrero: 75 días
        self.assertEqual((r["resultado"], r["recomendada"]), ("pendiente", "calendario"))
        self.assertEqual((r["cobro"], r["pago_anunciado"], r["dias_pago"]), ("Estado de pago 10", "2027-02-14", 75))
        a = self.ultimo()
        p = a["propuesta"]
        self.assertEqual((a["id"], a["estado"], p["seguimiento"]), (r["aviso"], "pendiente", "espera_decision"))
        self.saldo(p["sin_actuar"], -315, "marzo de 2027")
        self.assertEqual(p["sin_actuar"]["sin_caja"], "enero de 2027")
        self.assertEqual(a["mensaje"], ORIGEN + AVISO_1)

        # «La constructora se salva. Pero el contratista eléctrico queda sin caja en enero.»
        o = {x["id"]: x for x in p["opciones"]}
        self.assertEqual(set(o), {"calendario", "traspaso", "compra", "linea"})
        self.saldo(o["traspaso"]["constructora"], 60)
        self.saldo(o["traspaso"]["contratista"], -36)
        self.assertEqual(o["traspaso"]["contratista"]["sin_caja"], "enero de 2027")
        self.assertFalse(o["traspaso"]["sirve"])
        self.saldo(o["compra"]["constructora"], -474)
        self.assertFalse(o["compra"]["sirve"])

        # «Un pago a 45 días como máximo. Nadie queda sin caja y no tiene costo financiero.»
        self.assertEqual(o["calendario"]["datos"]["dias_pago"], 45)
        self.saldo(o["calendario"]["constructora"], 190)
        self.assertIsNone(o["calendario"]["contratista"]["sin_caja"])
        self.assertEqual(o["calendario"]["costo"], 0)

        # «El mensaje ya está escrito. El gerente lo corrige, pone su nombre y aprueba.» No cambia la caja.
        self.assertEqual(p["mensaje"], MENSAJE_INMOBILIARIA)
        texto = p["mensaje"] + " Quedamos atentos."
        self.decidir(a["id"], estado="editado", mensaje=texto)
        a = self.ultimo()
        self.assertEqual((a["estado"], a["decidido_por"], a["propuesta"]["mensaje"], a["propuesta"]["seguimiento"]),
                         ("editado", "Gerencia", texto, "espera_respuesta"))
        self.assertTrue(a["decidido"], "Falta cuándo se decidió")
        self.assertEqual(self.caja(), inicio)

        # «¿Y si la inmobiliaria dice que no? Propone la siguiente, una línea de crédito que cuesta 15 millones.»
        self.reiniciar_agentes()  # «Puede esperar días una respuesta y seguir donde quedó.»
        self.responder(a["id"], False)
        previo = next(x for x in self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}") if x["id"] == a["id"])["propuesta"]["respuesta"]
        self.assertEqual((previo["acepta"], previo["persona"]), (False, "Gerencia"))
        self.assertTrue(previo["fecha"])
        b = self.ultimo()
        p = b["propuesta"]
        self.assertGreater(b["id"], a["id"])
        self.assertEqual((b["estado"], p["opcion"], p["seguimiento"]), ("pendiente", "linea", "espera_decision"))
        self.assertEqual((b["mensaje"], p["mensaje"]), (ORIGEN + AVISO_2, MENSAJE_BANCO))
        self.assertNotIn("calendario", [x["id"] for x in p["opciones"]])
        self.assertEqual(round(next(x for x in p["opciones"] if x["id"] == "linea")["costo"]), 15)
        self.assertEqual(self.caja(), inicio)

        # El banco acepta: recién ahora cambia la proyección, que llega justo a cero y paga los 15.
        self.decidir(b["id"], estado="aprobado")
        self.responder(b["id"], True)
        final = self.caja()
        self.saldo(final, 0)
        self.assertIsNone(final["mes_sin_caja"])
        self.assertEqual(round(inicio["saldo_final"] - final["saldo_final"]), 15)
        self.assertEqual(self.ultimo()["propuesta"]["seguimiento"], "aplicado")

    def test_el_correo_y_los_dias_a_mano_llegan_a_lo_mismo(self):
        self.correo()
        con_correo = self.ultimo()["propuesta"]
        self.reiniciar()
        ModeloSimulado.caido = True
        self.correo(espera=503)  # el respaldo del pitch: si el modelo se cae, se escriben los días
        self.assertEqual(self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}"), [])
        self.avisar(75)
        a = self.ultimo()
        self.assertEqual(a["mensaje"], AVISO_1)
        for k in ("sin_actuar", "opciones", "opcion", "mensaje"):
            self.assertEqual(a["propuesta"][k], con_correo[k], k)

    def test_un_plazo_en_dias_corre_desde_la_presentacion(self):
        r = self.correo("El estado de pago 10 se pagará a 75 días.")
        self.assertEqual((r["pago_anunciado"], r["dias_pago"]), ("2027-02-14", 75))

    def test_un_correo_dudoso_no_mueve_nada(self):
        inicio = self.caja()
        for texto in ("Les confirmaremos pronto.", "No alcanzamos a pagar el 14 de febrero.", "Pagaremos la mitad el 14 de febrero."):
            self.correo(texto, espera=422)
        self.assertEqual(self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}"), [])
        self.assertEqual(self.caja(), inicio)
        self.assertEqual([c["pago_anunciado"] for c in self.pedir(f"{self.AGENTES}/proyectos/{OBRA}/cobros")], [None])
        self.assertEqual(self.correo()["dias_pago"], 75)  # y el correo bueno igual se lee después

    def test_si_la_inmobiliaria_acepta_la_curva_cambia(self):
        inicio = self.caja()
        a = self.avisar(75)["aviso"]
        self.decidir(a, estado="aprobado")
        self.assertEqual(self.caja(), inicio)
        self.responder(a, True)
        final = self.caja()
        self.saldo(final, 190)
        self.assertEqual(final["saldo_final"], inicio["saldo_final"])

    def test_la_lamina_dice_lo_mismo_que_la_demo(self):
        self.avisar(75)
        p = self.ultimo()["propuesta"]
        lamina = (RAIZ / "docs" / "img" / "caja-con-y-sin-bunker.svg").read_text(encoding="utf-8")
        con = next(o for o in p["opciones"] if o["id"] == "calendario")["constructora"]
        for texto in (f"${-round(p['sin_actuar']['saldo_peor'])} millones en {p['sin_actuar']['mes_peor']}",
                      f"${round(con['saldo_peor'])} millones", f"${round(con['saldo_final'])} millones"):
            self.assertIn(texto, lamina)

    def test_la_caja_aguanta_hasta_56_dias(self):
        self.assertEqual(self.avisar(56)["resultado"], "sin_problema")
        self.assertEqual(self.avisar(57)["recomendada"], "calendario")

    def test_la_respuesta_no_se_salta_la_decision(self):
        a = self.avisar(75)["aviso"]
        self.responder(a, True, espera=409)  # nadie aprobó
        self.decidir(a, espera=422, estado="rechazado")  # falta el motivo
        self.decidir(a, estado="aprobado")
        self.decidir(a, espera=409, estado="aprobado")  # dos veces
        self.responder(a, True)
        self.responder(a, True, espera=409)
        self.saldo(self.caja(), 190)  # se aplicó una sola vez

    def test_si_se_reinicia_la_base_la_primera_accion_funciona(self):
        self.avisar(75)
        a = self.ultimo()["id"]
        type(self).base("restart")  # corta las conexiones que los agentes tenían abiertas
        self.decidir(a, estado="aprobado")
        self.responder(a, True)
        self.assertEqual(self.ultimo()["propuesta"]["seguimiento"], "aplicado")

    def test_reiniciar_deja_la_demo_como_al_inicio(self):
        inicio, electrico = self.caja(), self.caja(ELECTRICO)
        a = self.avisar(75)["aviso"]
        self.decidir(a, estado="aprobado")
        self.responder(a, True)
        self.avisar(90)  # queda un caso a medias
        self.reiniciar()
        self.assertEqual((self.caja(), self.caja(ELECTRICO)), (inicio, electrico))
        self.assertEqual(self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}"), [])
        self.assertEqual(self.avisar(75)["recomendada"], "calendario")


if __name__ == "__main__":
    unittest.main()
