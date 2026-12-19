import os
import unittest
from unittest import mock

from app import entender, relato


class Relato(unittest.TestCase):
    def test_dice_quien_eligio_el_tema(self):
        modelo = lambda url: mock.patch.dict(os.environ, {"BUNKER_LLM_URL": url})
        self.assertEqual(entender.como("¿factoring?", "financiamiento"), "reglas")
        self.assertEqual(entender.como("blablá", None), "nadie")
        with modelo("http://127.0.0.1:9/v1"):
            self.assertEqual((entender.como("blablá", "obra"), entender.como("blablá", None)), ("ia_local", "nadie_ni_ia"))
        with modelo("https://modelo.ejemplo/v1"):
            self.assertEqual(entender.como("blablá", "obra"), "ia")

    def test_junta_las_consultas_y_no_esconde_la_que_fallo(self):
        c = lambda estado, i: {"quien": "notificaciones", "que": "consulto", "estado": estado, "inicio": i, "fin": i + 1}
        es = relato.de_respuesta({"como": "reglas", "tema": "obra"}, {"texto": "respuesta", "tarjeta": None}, [c("falla", 1.0), c("ok", 3.0)], 0.5)
        self.assertEqual([(e["que"], e["estado"]) for e in es], [("entendio", "ok"), ("consulto", "falla"), ("fin", "ok")])
        self.assertEqual(es[1]["ms"], 3000)
        self.assertNotIn("respuesta", str(es))


if __name__ == "__main__":
    unittest.main()
