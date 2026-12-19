"""Lectura del correo con el modelo simulado: aquí se prueba lo que el código acepta y rechaza."""
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import test_consejero
import cobros
import consejero
import correo
import datos
import redactor
import servidor

HOY, P = date(2026, 12, 18), date(2026, 12, 1)
UNO, DOS = {"EP 10": P}, {"EP 9": P, "EP 10": P}


class TestCorreo(unittest.TestCase):
    def leer(self, texto, pendientes=UNO, **r):
        with patch.object(correo, "pedir", return_value={"cobro": "EP 10", "frase": texto, **r}):
            return correo.interpretar(texto, pendientes, HOY)

    def test_fechas(self):
        for t, f in (("14 de febrero", date(2027, 2, 14)), ("30 de diciembre", date(2026, 12, 30)), ("14/02/27", date(2027, 2, 14)),
                     ("1º de marzo del 2027", date(2027, 3, 1)), ("75 días", date(2027, 2, 14)), ("31 de febrero", None),
                     ("febrero", None), ("1 de noviembre", None), ("1 de noviembre de 2027", date(2027, 11, 1)), ("10 días hábiles", None), ("14 de febrero o 1 de marzo", None)):
            self.assertEqual(correo.leer_fecha(t, P, HOY), f, t)

    def test_lee_y_devuelve_la_frase(self):
        self.assertEqual(self.leer("El EP 10 se paga el 14 de febrero.", fecha="14 de febrero"),
                         ("EP 10", date(2027, 2, 14), "El EP 10 se paga el 14 de febrero."))

    def test_rechaza_lo_que_no_esta_en_el_correo(self):
        for r in ({"fecha": "15 de marzo"}, {"fecha": "14 de febrero", "frase": "Pagamos el 14 de febrero"},
                  {"fecha": "14 de febrero", "cobro": "EP 99"}, {"fecha": None}, {"fecha": 14}, {"fecha": "14 de febrero", "frase": None}):
            with self.assertRaises(ValueError, msg=r):
                self.leer("El EP 10 se paga el 14 de febrero.", **r)

    def test_dias_contados_desde_otro_dia_y_condicion_en_otra_oracion(self):
        with self.assertRaises(ValueError):
            self.leer("Pagaremos dentro de 60 días desde hoy.", fecha="60 días")
        with self.assertRaises(ValueError):
            t = "Pagamos el 14 de febrero."
            with patch.object(correo, "pedir", return_value={"cobro": "EP 10", "frase": t, "fecha": "14 de febrero"}):
                correo.interpretar(t + " Todo sujeto a la aprobación del directorio.", UNO, HOY)
        self.assertEqual(self.leer("Sí, pagamos el 14 de febrero.", fecha="14 de febrero")[1], date(2027, 2, 14))

    def test_no_adivina_entre_dos_cobros(self):
        with self.assertRaises(ValueError):
            self.leer("Se paga el 10 de febrero.", DOS, fecha="10 de febrero")
        self.assertEqual(self.leer("El EP10 se paga el 10 de febrero.", DOS, fecha="10 de febrero")[0], "EP 10")

    def test_lo_dudoso_lo_lee_una_persona(self):
        for t in ("No alcanzamos a pagar el 31 de diciembre.", "Pagamos la mitad el 15 de enero.",
                  "Pagamos el 14 de febrero si el banco libera el crédito.", "Retenemos el pago hasta el 14 de febrero.",
                  "Pagamos el 1 de noviembre.", "Calculamos pagar cerca el 20 de enero."):
            with self.assertRaises(ValueError):
                self.leer(t, fecha=t.split(" el ")[1])
        for t, f in (("Pagamos el 14 de febrero si el banco libera el crédito.", "14 de febrero"), ("Retenemos el pago hasta el 14 de febrero.", "14 de febrero"),
                     ("Pagamos cerca del 14 de febrero.", "14 de febrero"), ("Pagaremos el EP 10 dentro de 60 días desde hoy.", "60 días"),
                     ("Pagaremos en 60 días.", "60 días"), ("Pagaremos a 60 días desde la factura.", "60 días")):
            with self.assertRaisesRegex(ValueError, "no deja clara", msg=t):
                self.leer(t, fecha=f)

    def test_ni_promesas_ni_rangos_ni_preguntas(self):
        for t in ("El EP 10 se paga el 14 de febrero, previa aprobación del directorio.",
                  "Una vez que el banco gire, pagamos el 14 de febrero.",
                  "Deberíamos pagar el 14 de febrero.",
                  "Esperamos pagar el 14 de febrero.",
                  "Tan pronto llegue el crédito pagamos, el 14 de febrero.",
                  "Haremos lo posible por pagar el 14 de febrero.",
                  "Pagamos el 14 de febrero, descontando las multas.",
                  "Pagamos entre el 1 y el 14 de febrero.",
                  "¿Les acomoda si pagamos el 14 de febrero?",
                  "¿Pueden confirmar que están de acuerdo? Pagamos el 14 de febrero, ¿bien?",
                  "Esperamos poder pagar el 14 de febrero.", "Esperamos que el pago salga el 14 de febrero.",
                  "El pago lo esperamos para el 14 de febrero.", "Estamos esperando tener los fondos el 14 de febrero.",
                  "Tratamos de pagar el 14 de febrero.", "Trataremos de pagar el 14 de febrero.",
                  "Pagamos el 14 de febrero, previo visto bueno de la gerencia.",
                  "Pagamos el 14 de febrero, con un descuento por multas.",
                  "En principio pagamos el 14 de febrero.", "La idea es pagar el 14 de febrero.",
                  "Ojalá podamos pagar el 14 de febrero.", "Queremos pagar el 14 de febrero.",
                  "Esperando la aprobación del banco, pagamos el 14 de febrero.",
                  "Esperamos el crédito del banco y pagamos el 14 de febrero.",
                  "Esperamos ponernos al día el 14 de febrero.", "Esperamos que les llegue el 14 de febrero.",
                  "Pagamos el 14 de febrero, previa presentación del F30-1.",
                  "Pagamos el 14 de febrero, previo VB de gerencia.",
                  "Pagamos el 14 de febrero, previa\naprobación del directorio.",
                  "Esperando la respuesta del banco, pagamos el 14 de febrero.",
                  "Esperamos su respuesta para pagar el 14 de febrero.",
                  "Pagamos el 14 de febrero, fecha que esperamos cumplir.",
                  "Esperamos su comprensión y la aprobación del banco para pagar el 14 de febrero.",
                  "Esperando su confirmación de recepción conforme, pagamos el 14 de febrero.",
                  "Tratamos que el pago salga el 14 de febrero."):
            with self.assertRaisesRegex(ValueError, "no deja clara", msg=t):
                self.leer(t, fecha="14 de febrero")
        with self.assertRaisesRegex(ValueError, "no deja clara"):  # la duda viene en otra oración
            t = "Pagamos el 14 de febrero."
            with patch.object(correo, "pedir", return_value={"cobro": "EP 10", "frase": t, "fecha": "14 de febrero"}):
                correo.interpretar(t + " El banco aún no confirma los fondos.", UNO, HOY)
        for otra in (" Falta que el banco apruebe el giro.", " El EP 10 todavía no está aprobado.", " Todavía no está aprobado.",
                     " Aún no\nse aprueba el giro.", " El banco aún no libera los fondos, igual que con el EP 9."):
            with self.assertRaisesRegex(ValueError, "no deja clara", msg=otra), \
                    patch.object(correo, "pedir", return_value={"cobro": "EP 10", "frase": t, "fecha": "14 de febrero"}):
                correo.interpretar(t + otra, UNO, HOY)

    def test_la_cortesia_no_es_una_duda(self):
        for t in ("Pagaremos el 14 de febrero, esperamos su comprensión.",
                  "El pago será el 14 de febrero, esperando contar con su comprensión.",
                  "Tal como conversamos en la reunión previa, pagaremos el 14 de febrero.",
                  "Según el correo previo, pagaremos el 14 de febrero.",
                  "Una vez más pedimos disculpas: el pago se hará el 14 de febrero.",
                  "Ya lo tratamos con tesorería y pagamos el 14 de febrero.",
                  "Se paga completo y sin descuentos el 14 de febrero.",
                  "El pago que esperan se hará el 14 de febrero.",
                  "Queremos informarles que pagaremos el 14 de febrero.",
                  "Pagamos el 14 de febrero, ¿me confirman recepción?"):
            self.assertEqual(str(self.leer(t, fecha="14 de febrero")[1]), "2027-02-14", t)

    def test_lo_claro_sigue_pasando(self):
        for t, f in (("Sí, pagamos el 14 de febrero.", "14 de febrero"), ("El pago se posterga hasta el 14 de febrero.", "14 de febrero"),
                     ("Desde ahora pagaremos a 75 días.", "75 días")):
            self.assertEqual(self.leer(t, fecha=f)[1], date(2027, 2, 14), t)


class TestModeloCaido(unittest.TestCase):
    def test_avisa_que_siga_a_mano(self):
        with patch.object(redactor, "consultar", side_effect=TimeoutError), self.assertLogs(level="WARNING"), \
                self.assertRaisesRegex(correo.SinLectura, "a mano"):
            correo.interpretar("El EP 10 se paga el 14 de febrero.", UNO, HOY)


class TestDespertar(unittest.TestCase):
    def setUp(self):
        redactor._despierto["hasta"] = 0.0
        self.addCleanup(redactor._despierto.update, hasta=0.0)

    def test_un_intento_por_minuto(self):
        with patch.object(redactor, "OpenAI") as ia:
            redactor.despertar().join()
            self.assertIsNone(redactor.despertar())
        self.assertEqual(ia.call_count, 1)

    def test_si_falla_no_se_cae(self):
        with patch.object(redactor, "OpenAI", side_effect=OSError("apagado")), self.assertLogs(level="WARNING"):
            redactor.despertar().join()

    def test_abrir_la_obra_lo_despierta_solo_si_espera_un_correo(self):
        cobro = {"pagado": None, "pago_anunciado": None}
        for fila, llamadas in ((cobro, 1), ({**cobro, "pago_anunciado": date(2027, 2, 14)}, 0), ({**cobro, "pagado": date(2026, 12, 15)}, 0)):
            with self.subTest(fila=fila), patch.object(datos, "conectar") as con, patch.object(redactor, "despertar") as d:
                con.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = [fila]
                servidor.ver_cobros("x", servidor.Quien("ver_cobros"))
                self.assertEqual(d.call_count, llamadas)


class TestRecibir(unittest.TestCase):
    setUp, limpiar, aviso = (getattr(test_consejero.TestConsejero, m) for m in ("setUp", "limpiar", "aviso"))

    def recibir(self, texto, fecha):
        with patch.object(correo, "pedir", return_value={"cobro": "EP 2", "frase": texto, "fecha": fecha}):
            return correo.recibir(self.grafo, test_consejero.C, texto, HOY)

    def test_del_correo_al_consejo(self):
        cobros.anotar(test_consejero.C, "EP 2", 120, P, contratista=test_consejero.K)
        r = self.recibir("Pagaremos el 30 de enero.", "30 de enero")
        self.assertEqual((r["resultado"], r["dias_pago"], r["pago_anunciado"]), ("pendiente", 60, "2027-01-30"))
        a = self.aviso(r["aviso"])
        self.assertIn("Su correo dice: «Pagaremos el 30 de enero».", a["mensaje"])
        self.assertEqual(a["propuesta"]["contratista"], test_consejero.K)

    def test_una_fecha_mejor_quita_la_alerta_rechazada(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 30 de enero.", "30 de enero")["aviso"]
        consejero.decidir(self.grafo, a, "rechazado", "Ana", "No sirve")
        # Preguntar «¿y si…?» no quita un atraso que sigue anunciado.
        self.assertEqual(consejero.aconsejar(self.grafo, C, 31)["resultado"], "solo_pregunta")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "cerrado")
        self.assertEqual(self.recibir("Pagaremos el 30 de enero.", "30 de enero")["resultado"], "sin_novedad")
        # La fecha nueva de la inmobiliaria sí la quita, y si vuelve a atrasarse, avisa otra vez.
        self.assertEqual(self.recibir("Pagaremos el 5 de enero.", "5 de enero")["resultado"], "sin_problema")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "reemplazado")
        self.assertEqual(self.recibir("Pagaremos el 30 de enero.", "30 de enero")["resultado"], "pendiente")

    def test_una_fecha_mejor_que_aun_no_alcanza_da_otra_propuesta(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 1 de marzo.", "1 de marzo")["aviso"]
        with patch.object(correo, "pedir", return_value={"cobro": "EP 2", "frase": "Pagaremos el 30 de enero.", "fecha": "30 de enero"}):
            r = correo.recibir(self.grafo, C, "Pagaremos el 30 de enero.", HOY, pedido_por="Ana")
        self.assertEqual((r["resultado"], r["dias_pago"]), ("pendiente", 60))
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "reemplazado")
        self.assertEqual(self.aviso(r["aviso"])["propuesta"]["pedido_por"], "Ana")  # Ana no podrá aprobarla si la empresa lo exige

    def test_si_avisan_que_pagan_a_tiempo_la_alerta_se_va(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        for rechazar in (True, False):
            a = self.recibir("Pagaremos el 30 de enero.", "30 de enero")["aviso"]
            if rechazar:
                consejero.decidir(self.grafo, a, "rechazado", "Ana", "No sirve")
            self.assertEqual(self.recibir("Pagaremos el 24 de diciembre.", "24 de diciembre")["resultado"], "sin_problema")
            self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "reemplazado")

    def test_el_primer_correo_corrige_los_dias_escritos_a_mano(self):
        C = test_consejero.C
        for texto, frase, esperado, dias in (("Pagaremos el 30 de enero.", "30 de enero", "pendiente", 60),
                                             ("Pagaremos el 5 de enero.", "5 de enero", "sin_problema", 45)):
            with self.subTest(frase):
                with datos.conectar() as con:
                    con.execute("delete from bunker.cobros where proyecto = %s", (C,))
                cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
                a = consejero.aconsejar(self.grafo, C, 90, contratista=test_consejero.K)["aviso"]
                r = self.recibir(texto, frase)
                self.assertEqual((r["resultado"], r["dias_pago"]), (esperado, dias))
                self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "reemplazado")

    def test_un_correo_no_anula_lo_que_aprueban_al_mismo_tiempo(self):
        cobros.anotar(test_consejero.C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 30 de enero.", "30 de enero")["aviso"]
        real = consejero.bloquear
        def aprueban_antes(con, proyecto):  # el correo espera su turno, y en ese momento alguien aprueba
            with patch.object(consejero, "bloquear", real):
                consejero.decidir(self.grafo, a, "aprobado", "Ana")
            real(con, proyecto)
        with patch.object(consejero, "bloquear", aprueban_antes):
            self.assertEqual(self.recibir("Pagaremos el 24 de diciembre.", "24 de diciembre")["resultado"], "sin_novedad")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "espera_respuesta")

    def test_una_pregunta_no_cierra_la_propuesta_de_un_atraso_anunciado(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 30 de enero.", "30 de enero")["aviso"]
        consejero.decidir(self.grafo, a, "rechazado", "Ana", "No sirve")
        b = consejero.aconsejar(self.grafo, C, 60)["aviso"]
        self.assertEqual(consejero.aconsejar(self.grafo, C, 31)["resultado"], "solo_pregunta")
        self.assertEqual(self.aviso(b)["propuesta"]["seguimiento"], "espera_decision")

    def test_preguntar_un_plazo_intermedio_no_rebaja_la_alerta(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 1 de marzo.", "1 de marzo")["aviso"]  # 90 días
        for rechazar in (False, True):
            if rechazar:
                consejero.decidir(self.grafo, a, "rechazado", "Ana", "No sirve")
            r = consejero.aconsejar(self.grafo, C, 60, contratista=test_consejero.K)  # a 60 también falta: 80 - 100 = -20
            self.assertEqual((r["resultado"], r["sin_actuar"]["saldo_peor"], r["aviso"]), ("solo_pregunta", -20, None))
            with datos.conectar() as con:
                u = con.execute("select id, propuesta->>'seguimiento' as paso from bunker.avisos where proyecto = %s order by id desc limit 1", (C,)).fetchone()
            self.assertEqual((u["id"], u["paso"]), (a, "cerrado" if rechazar else "espera_decision"))

    def test_una_pregunta_no_reemplaza_un_acuerdo_que_espera_respuesta(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 1 de marzo.", "1 de marzo")["aviso"]
        consejero.decidir(self.grafo, a, "aprobado", "Ana")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "espera_respuesta")
        self.assertEqual(consejero.aconsejar(self.grafo, C, 60, contratista=test_consejero.K)["resultado"], "solo_pregunta")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "espera_respuesta")

    def test_una_pregunta_no_rebaja_un_atraso_que_se_detecto_solo(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = cobros.revisar(self.grafo, C, P + timedelta(80))["aviso"]  # sin correo: se detecta por los días que pasaron
        self.assertEqual(consejero.aconsejar(self.grafo, C, 60, contratista=test_consejero.K)["resultado"], "solo_pregunta")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "espera_decision")

    def test_un_atraso_de_mas_de_un_ano_se_puede_recalcular(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, P + timedelta(400), contratista=test_consejero.K)
        a = cobros.revisar(self.grafo, C, P)["aviso"]
        r = consejero.aconsejar(self.grafo, C, 365, contratista=test_consejero.K)
        self.assertNotEqual(r["resultado"], "solo_pregunta")
        self.assertNotEqual(r["aviso"], a)

    def test_despues_de_un_acuerdo_aplicado_un_atraso_nuevo_avisa(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 2", 120, P, contratista=test_consejero.K)
        a = self.recibir("Pagaremos el 30 de enero.", "30 de enero")["aviso"]
        consejero.decidir(self.grafo, a, "aprobado", "Ana")
        self.assertEqual(consejero.responder(self.grafo, a, True, "Ana")["resultado"], "aplicado")
        self.assertEqual(self.recibir("Pagaremos el 5 de enero.", "5 de enero")["resultado"], "sin_novedad")
        self.assertEqual(self.recibir("Pagaremos el 30 de enero.", "30 de enero")["resultado"], "pendiente")

    def test_con_dos_cobros_la_prueba_es_del_que_mas_tarda(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 1", 120, P, date(2027, 1, 30))
        cobros.anotar(C, "EP 2", 120, P)
        a = self.recibir("El EP 2 se pagará el 1 de marzo.", "1 de marzo")["aviso"]
        consejero.decidir(self.grafo, a, "rechazado", "Ana", "No sirve")
        r = self.recibir("El EP 2 se pagará el 5 de enero.", "5 de enero")
        self.assertEqual(r["dias_pago"], 60)
        self.assertEqual(self.aviso(r["aviso"])["propuesta"]["origen"]["cobro"], "EP 1")

    def test_una_fecha_mejor_no_tapa_otro_cobro_ni_un_acuerdo(self):
        C = test_consejero.C
        cobros.anotar(C, "EP 1", 120, P, date(2027, 1, 30))
        cobros.anotar(C, "EP 2", 120, P)
        a = self.recibir("El EP 2 se pagará el 30 de enero.", "30 de enero")["aviso"]
        consejero.decidir(self.grafo, a, "rechazado", "Ana", "No sirve")
        self.assertEqual(self.recibir("El EP 2 se pagará el 5 de enero.", "5 de enero")["resultado"], "sin_novedad")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "cerrado")
        cobros.anotar(C, "EP 1", 120, P, pagado=date(2026, 12, 15))
        a = self.recibir("El EP 2 se pagará el 1 de marzo.", "1 de marzo")["aviso"]
        consejero.decidir(self.grafo, a, "aprobado", "Ana")
        self.assertEqual(self.recibir("El EP 2 se pagará el 5 de enero.", "5 de enero")["resultado"], "sin_novedad")
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "espera_respuesta")

    def test_si_no_es_claro_no_anota(self):
        cobros.anotar(test_consejero.C, "EP 2", 120, P)
        with self.assertRaises(ValueError):
            self.recibir("Pagaremos pronto.", "pronto")
        with datos.conectar() as con:
            self.assertIsNone(con.execute("select pago_anunciado from bunker.cobros where proyecto = %s",
                                          (test_consejero.C,)).fetchone()["pago_anunciado"])


class TestMensaje(unittest.TestCase):
    BASE = "Pedimos acordar {obra} por {monto} millones."

    def test_segundo_intento_con_el_motivo(self):
        with patch.object(redactor, "pedir_mensaje", side_effect=["Sin monto, {obra}.", self.BASE]) as m:
            self.assertEqual(redactor.mensaje(self.BASE, "x", {"obra": "T", "monto": 5}), ("Pedimos acordar T por 5 millones.", "modelo"))
        self.assertIn("{monto}", m.call_args.args[2])

    def test_no_da_por_decidido_ni_cambia_la_unidad(self):
        for t in ("Les informamos que {obra} va por {monto} millones.", "Hemos ajustado {obra} por {monto} millones.",
                  "Pedimos {obra} por {monto} pesos.", "Pedimos {obra} por {monto} millones y otros millones."):
            self.assertTrue(redactor.objecion(t, self.BASE), t)


if __name__ == "__main__":
    unittest.main()
