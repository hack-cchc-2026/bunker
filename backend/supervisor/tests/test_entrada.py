import json
import unittest

from app.entrada import NoSeLee, duda_de_carpeta, leer_archivo, nombre_simple, sin_leer

FICHA = {"tipo": "gantt", "contenido": {"datos": {}}, "confianza": 0.9, "fuente": "Oficina", "fecha": "2026-12-01"}


class Leer(unittest.TestCase):
    def test_el_nombre_del_archivo_es_el_del_documento(self):
        self.assertEqual(nombre_simple("Gantt Edificio Ñuñoa (2).JSON"), "gantt-edificio-nunoa-2-.json")
        self.assertEqual(leer_archivo("Gantt Uno.json", json.dumps(FICHA).encode()).nombre, "gantt-uno.json")

    def test_lo_que_no_sabe_leer_lo_dice_y_no_inventa(self):
        for nombre, contenido, frase in (("plano.DWG", b"x", "archivos .dwg"), ("sin", b"x", "sin extensión"), ("a.json", b"%PDF", "no se puede leer"), ("a.json", b"\xff", "no se puede leer"), ("a.json", b"[1]", "no se puede leer"),
                                         ("a.json", b'{"tipo": "gantt", "contenido": {"a": NaN}}', "no se puede leer"), ("a.json", b"[" * 100_000, "no se puede leer"), ("a.json", b'{"tipo": "gantt"}', "incompleta"),
                                         ("a.json", json.dumps(FICHA | {"tipo": "pronostico"}).encode(), "incompleta")):
            with self.subTest(nombre), self.assertRaisesRegex(NoSeLee, frase):
                leer_archivo(nombre, contenido)

    def test_queda_esperando_a_una_persona(self):
        r = sin_leer({"nombre": "Plano.dwg", "marca": "m", "fecha": "2026-12-01"}, None, "No sé", {"vigentes": [], "por_revisar": [{"id": 4, "tipo": "sin_leer", "nombre": "plano.dwg"}]})
        self.assertEqual((r["tipo"], r["estado"], r["confianza"], r["reemplaza_a"]), ("sin_leer", "a_revisar", 0, [4]))

    def test_la_carpeta_es_una_pista_no_una_confirmacion(self):
        d = leer_archivo("a.json", json.dumps(FICHA).encode())
        self.assertIsNone(duda_de_carpeta({"tipos": None, "carpeta": None}, d))
        self.assertIsNone(duda_de_carpeta({"tipos": ["gantt"], "carpeta": "4-programa"}, d))
        self.assertIn("Está en 1-contratos, pero lo leído es un documento de tipo gantt", duda_de_carpeta({"tipos": ["contrato"], "carpeta": "1-contratos"}, d))

    def test_con_el_mismo_nombre_en_dos_carpetas_esperan_los_dos(self):
        a = {"nombre": "X.pdf", "fecha": "2026-12-01"}
        una = sin_leer(a | {"carpeta": "1-contratos", "marca": "1-contratos/m"}, None, "No sé", {"vigentes": [], "por_revisar": []}, True)
        self.assertEqual((una["nombre"], una["contenido"]["carpeta"]), ("1-contratos-x.pdf", "1-contratos"))
        leido = {"vigentes": [], "por_revisar": [una | {"id": 4}]}
        self.assertEqual(sin_leer(a | {"carpeta": "4-programa", "marca": "4-programa/otra"}, None, "No sé", leido)["reemplaza_a"], [])
        self.assertEqual(sin_leer(a | {"carpeta": "4-programa", "marca": "4-programa/m"}, None, "No sé", leido)["reemplaza_a"], [4])  # es el mismo, movido


if __name__ == "__main__":
    unittest.main()
