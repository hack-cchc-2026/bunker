"""Qué preguntas muestran la animación en el chat, y cuáles no."""
import unittest
from types import SimpleNamespace as N

from app import animacion


class Animacion(unittest.TestCase):
    def para(self, texto, *, tarjeta=None, antes=(), tema="obra", pendiente=None, plazo=75):
        alba = N(e={"pendiente": pendiente}, paso={"tema": tema}, v=N(plazo=lambda o: plazo and {"dias_avisados": plazo}))
        return animacion.con(alba, texto, tarjeta, antes)

    def test_cada_caso_muestra_el_suyo(self):
        for nombre, datos in (("Edificio T3", {"caso": "t3", "momento": "sin-actuar", "dias": 75}), ("Colegio", {"caso": "colegio", "momento": "sin-actuar"}), ("Mirador", {"caso": "mirador", "momento": "sin-actuar"})):
            self.assertEqual(self.para(f"¿Cómo va {nombre} y qué me recomiendas hacer?"), {"tipo": "animacion", "datos": datos})

    def test_sigue_el_caso_del_que_se_hablaba(self):
        self.assertEqual(self.para("¿Y qué pasa si no hago nada?", antes=["¿Cómo va Colegio?", "el T3"])["datos"]["caso"], "colegio")
        self.assertEqual(self.para("muéstrame la animación")["datos"]["caso"], "t3")

    def test_usa_el_plazo_de_la_respuesta_y_no_inventa_uno(self):
        f = lambda d: {"tipo": "financiamiento", "datos": {"obra_id": "edificio", "dias_avisados": d}}
        self.assertEqual(self.para("¿factoring o caja propia?", tarjeta=f(90))["animacion"]["dias"], 90)
        self.assertEqual(self.para("¿factoring o caja propia?", tarjeta=f(45)), f(45))
        self.assertIsNone(self.para("En el T3, ¿qué pasa si me pagan a 120 días?"))
        self.assertIsNone(self.para("¿Cómo va el T3?", plazo=45))
        self.assertEqual([self.para("¿Cómo va el T3?", plazo=p)["datos"]["dias"] for p in (None, 30, 90)], [75, 75, 90])

    def test_no_aparece_donde_estorba(self):
        self.assertIsNone(self.para("¿Cómo van mis obras?"))
        self.assertIsNone(self.para("Mirador y Colegio, ¿cuál es peor?"))
        self.assertIsNone(self.para("¿Cómo va el Mall Poniente?"))
        self.assertIsNone(self.para("apruébalo en el T3", pendiente={"x": 1}))
        s = {"tipo": "simulacion", "datos": {"frase": "simula un colegio"}}
        self.assertEqual(self.para("simula un colegio", tarjeta=s, tema="simulacion"), s)


if __name__ == "__main__":
    unittest.main()
