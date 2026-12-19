"""Revisa datos/macro-cchc.json: cada cifra con informe, página, cita y una variable que existe en Bunker.

  python3 scripts/test_macro_cchc.py                # forma del archivo, sin red
  python3 scripts/test_macro_cchc.py --con-informes # baja los PDF de la CChC y busca cada cita en su página (usa pdftotext)
"""
import json
import subprocess
import sys
import unittest
import urllib.request
from pathlib import Path

R = Path(__file__).resolve().parents[1]
D = json.loads((R / "datos/macro-cchc.json").read_text(encoding="utf-8"))
REFS = [(c["id"], k, c[k]) for c in D["cifras"] for k in ("hoy", "anterior", "promedio") if c[k]]
CON_INFORMES = "--con-informes" in sys.argv


class Macro(unittest.TestCase):
    def test_cada_cifra_tiene_respaldo(self):
        for c in D["cifras"]:
            self.assertIsNotNone(c["hoy"], c["id"])
            self.assertIn(c["tipo"], ("observado", "proyección"))
        for id_, k, r in REFS:
            with self.subTest(cifra=id_, campo=k):
                self.assertIsInstance(r["valor"], (int, float))
                self.assertTrue(r["periodo"] and r["cita"])
                self.assertTrue(1 <= r["pagina"] <= D["informes"][r["informe"]]["paginas"])

    def test_solo_fuente_oficial(self):
        for i in D["informes"].values():
            self.assertTrue(i["url"].startswith("https://contenido-api.cchc.cl/"))

    def test_apunta_a_variables_que_existen(self):
        ids = {v["id"] for v in json.loads((R / "datos/variables.json").read_text(encoding="utf-8"))["variables"]}
        motor = (R / "motor/riesgos.json").read_text(encoding="utf-8")
        for c in D["cifras"]:
            self.assertTrue(c["variables_bunker"])
            self.assertLessEqual(set(c["variables_bunker"]), ids, c["id"])
            if c["parametro_motor"]:
                self.assertIn(f'"{c["parametro_motor"]}"', motor)

    @unittest.skipUnless(CON_INFORMES, "usa la red: --con-informes")
    def test_citas_en_los_informes(self):
        pdf = {}
        for id_, k, r in REFS:
            if r["informe"] not in pdf:
                with urllib.request.urlopen(D["informes"][r["informe"]]["url"], timeout=90) as x:
                    pdf[r["informe"]] = x.read()
            paginas = [" ".join(subprocess.run(["pdftotext", *m, "-f", str(r["pagina"]), "-l", str(r["pagina"]), "-", "-"],
                       input=pdf[r["informe"]], capture_output=True, check=True).stdout.decode().split()) for m in (["-layout"], [])]
            with self.subTest(cifra=id_, campo=k):
                self.assertTrue(any(r["cita"] in p for p in paginas), r["cita"])


if __name__ == "__main__":
    unittest.main(argv=[a for a in sys.argv if a != "--con-informes"])
