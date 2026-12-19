"""Pruebas sin modelo: la IA se reemplaza por respuestas fijas, buenas y malas. La lectura del escaneo sí es real."""
import shutil
import tempfile
import unittest
from pathlib import Path

import contrato as c

PDF = Path(__file__).parent / "ejemplos" / "contrato-ejemplo.pdf"
F45 = "El Mandante pagará cada estado de pago a los 45 (cuarenta y cinco) días corridos contados desde su presentación."
F60 = "el Mandante pagará cada estado de pago a los 60 (sesenta) días corridos contados desde su presentación."


def pagina(texto, certeza=95):
    return {"texto": texto, "palabras": [(c._normal(p), certeza) for p in texto.split()]}


def uno(campo, frase, cifra, certeza=95, texto=None):
    return c.comprobar({"campo": campo, "frase": frase, "cifra": cifra}, pagina(texto or frase, certeza), 1)


@unittest.skipUnless(shutil.which("tesseract") and shutil.which("pdftoppm"), "necesita tesseract con español y poppler-utils")
class Escaneo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paginas = c.ver(PDF)

    def test_lee_las_tres_paginas(self):
        self.assertEqual(len(self.paginas), 3)
        self.assertIn(c._normal(F45), c._normal(self.paginas[1]["texto"]))

    def test_el_anexo_que_cambia_el_plazo_queda_para_revisar(self):
        respuestas = iter([{"hallazgos": []}, {"hallazgos": [{"campo": "dias_pago", "frase": F45, "cifra": "45 (cuarenta y cinco) días"}]},
                           {"hallazgos": [{"campo": "dias_pago", "frase": F60, "cifra": "60 (sesenta) días"}]}])
        plazo = c.resumir(c.ubicar(self.paginas, lambda _: next(respuestas)))[0]
        self.assertEqual((plazo["estado"], plazo["valor"]), ("revisar", None))
        self.assertIn("45 (página 2) y 60 (página 3)", plazo["dudas"][0])

    def test_archivo_que_no_es_pdf(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(b"hola")
            f.flush()
            with self.assertRaises(c.NoSeLee):
                c.ver(f.name)


class Comprobar(unittest.TestCase):
    def test_lo_que_la_ia_inventa_no_pasa(self):
        self.assertIsNone(uno("dias_pago", F60, "60 (sesenta) días", texto=F45))          # frase que no está
        self.assertIsNone(uno("dias_pago", F45, "30 días"))                                # cifra que no está en la frase
        self.assertIsNone(uno("anticipo", F45, "45 (cuarenta y cinco) días"))              # la frase no habla de eso
        for malo in (None, 3, "x", {}, {"campo": "precio", "frase": "a", "cifra": "a"}, {"campo": "anticipo", "frase": 1, "cifra": "a"}):
            self.assertIsNone(c.comprobar(malo, pagina("a"), 1))

    def test_respuesta_rara_de_la_ia(self):
        for r in (None, [], {}, {"hallazgos": None}, {"hallazgos": "x"}, {"hallazgos": [None]}):
            self.assertEqual(c.ubicar([pagina("a")], lambda _: r), [])

    def test_cifra_clara(self):
        self.assertEqual((uno("dias_pago", F45, "45 (cuarenta y cinco) días")["valor"], uno("dias_pago", F45, "45 (cuarenta y cinco) días")["dudas"]), (45, []))

    def test_numero_y_letras_no_coinciden(self):
        f = "El Mandante pagará a los 80 (treinta) días corridos."
        self.assertIn("El número dice 80 y las letras dicen 30", uno("dias_pago", f, "80 (treinta) días")["dudas"])

    def test_cifra_borrosa(self):
        self.assertIn("La cifra se ve borrosa", uno("dias_pago", F45, "45 (cuarenta y cinco) días", certeza=60)["dudas"])

    def test_desde_cuando_corre(self):
        for f, duda in (("Se pagará a los 30 días desde la aprobación.", "Corre desde"), ("Se pagará a 30 días de recibida la factura, contados desde su recepción conforme.", "Corre desde"),
                        ("Se pagará a los 30 días hábiles.", "hábiles"), ("Se pagará a los 30 días, salvo falta de fondos.", "condición")):
            self.assertTrue(any(duda in d for d in uno("dias_pago", f, "30 días")["dudas"]), f)

    def test_unidades(self):
        for t, u, v in (("0,05%", "%", .05), ("0,5 por mil", "%", .05), ("cinco por ciento", "%", 5), ("sesenta días", "días", 60), ("10 %", "%", 10)):
            self.assertEqual(c.leer_cifra(t, u), (v, []), t)
        self.assertTrue(c.leer_cifra("45 meses", "días")[1])
        self.assertIsNone(c.leer_cifra("30 o 45 días", "días")[0])

    def test_cifras_en_letras(self):
        for t, v in (("ciento veinte días", 120), ("ciento cinco días", 105), ("cien días", 100), ("cuarenta y cinco días", 45), ("treinta y un días", 31),
                     ("veintiún días", 21), ("120 (ciento veinte) días", 120), ("noventa días", 90)):
            self.assertEqual(c.leer_cifra(t, "días"), (v, []), t)

    def test_lo_que_no_se_entiende_no_es_una_cifra(self):
        for t, u in (("doscientos diez días", "días"), ("diez y medio por ciento", "%"), ("treinta coma cinco por ciento", "%"), ("6O días", "días"),
                     ("l5 días", "días"), ("dos mil días", "días"), ("treinta o sesenta días", "días")):
            valor, dudas = c.leer_cifra(t, u)
            self.assertIsNone(valor, t)
            self.assertTrue(dudas, t)
        self.assertTrue(c.leer_cifra("2 (tres) por mil", "%")[1])

    def test_dos_cifras_en_la_misma_frase(self):
        f = "El mandante pagará en 30 días los anticipos y en 60 días los estados de pago."
        self.assertTrue(any("otra cifra" in d for d in uno("dias_pago", f, "30 días")["dudas"]))
        doble = "Un anticipo equivalente al 5% (cinco por ciento) del precio, dentro de los 10 días siguientes."
        self.assertEqual([uno("anticipo", doble, x)["dudas"] for x in ("5%", "5% (cinco por ciento)")], [[], []])
        self.assertTrue(uno("dias_pago", "Se pagará a 30 días y no a ciento veinte días.", "30 días")["dudas"])
        self.assertIsNone(uno("dias_pago", "El Mandante pagará a los 45 días.", "5 días"))  # un pedazo de otra cifra

    def test_fuera_de_lo_habitual(self):
        self.assertIn("90 está fuera de lo habitual", uno("anticipo", "Un anticipo de 90% del precio.", "90%")["dudas"])


class Confirmar(unittest.TestCase):
    def filas(self):
        return c.resumir([x for x in (uno("dias_pago", F45, "45 (cuarenta y cinco) días"), uno("dias_pago", F60, "60 (sesenta) días"),
                                      uno("anticipo", "Un anticipo de 5% del precio.", "5%")) if x])

    def test_nada_entra_sin_una_persona(self):
        for d, p in (({"dias_pago": 60, "anticipo": True}, " "), ({"anticipo": True}, "Ana"), ({"dias_pago": True, "anticipo": True}, "Ana"),
                     ({"dias_pago": 900, "anticipo": True}, "Ana"), ({"dias_pago": 60, "anticipo": True, "precio": 1}, "Ana")):
            with self.assertRaises(ValueError):
                c.confirmar(self.filas(), d, p)

    def test_acepta_corrige_y_descarta(self):
        self.assertEqual(c.confirmar(self.filas(), {"dias_pago": 60, "anticipo": True}, "Ana")["condiciones"], {"dias_pago": 60, "anticipo": 5})
        self.assertEqual(c.confirmar(self.filas(), {"dias_pago": None, "anticipo": True}, "Ana")["condiciones"], {"anticipo": 5})

    def test_el_efecto_lo_calcula_el_motor(self):
        e = c.efecto({"dias_pago": 60, "retencion": 5})
        self.assertEqual((round(e["antes"]["peor"]), round(e["despues"]["peor"])), (419, -67))
        self.assertEqual(e["cambios"], {"dias_pago": (30, 60)})
        self.assertEqual(round(c.efecto({"dias_pago": 75, "anticipo": 5})["despues"]["peor"]), -464)  # el anticipo sí cuenta


if __name__ == "__main__":
    unittest.main()
