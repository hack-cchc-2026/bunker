import unittest
from datetime import date
from unittest.mock import patch

from app import vigencia
from app.conversar import Asistente
from app.memoria import Memoria

from . import test_frases
from .test_asistente import INFORME

HOY = date(2026, 12, 19)
AL_DIA, VIEJO = "2026-12-19T09:00:00-03:00", "2026-10-10T09:00:00-03:00"


class Vigencia(unittest.TestCase):
    """Con las tres obras inventadas de test_frases y la fecha fija."""

    def setUp(self):
        for p in (patch.object(vigencia, "hoy", lambda: HOY), patch.dict("os.environ", {"BUNKER_DATOS_VIGENTES_DIAS": ""})):
            p.start()
            self.addCleanup(p.stop)

    def preguntar(self, frases, **fechas):
        """La última respuesta. `fechas`: {obra: {tema: fecha}}; lo demás, de hoy."""
        test_frases.Frases.empezar(self)
        filas = [{**o, "datos_por_tema": {**dict.fromkeys((*vigencia.VENCE, "contratos"), AL_DIA), **fechas.get(o["obra_id"], {})}} for o in self.v.semaforo()]
        self.v.semaforo = lambda: filas
        for f in frases if isinstance(frases, tuple) else (frases,):
            m = Asistente(self.m, "e", self.v, INFORME).responder(f)
        return m["texto"]

    def test_dice_el_tema_que_uso_y_solo_ese(self):
        ojo = "Ojo: los datos de materiales de Edificio T3 son del 10-10-2026, hace 70 días. Confírmalos antes de decidir."
        viejo = {"edificio": {"materiales": VIEJO}}
        for f in ("cuánta silicona queda", "¿estamos perdiendo material?", "¿cómo va el Edificio T3?", "¿cómo van mis obras?"):
            self.assertTrue(self.preguntar(f, **viejo).endswith(ojo), f)
        for f in ("¿hago factoring o pongo caja propia?", "¿cuánto me retuvieron?", "¿cómo va el Edificio Norte?", "¿qué dice la Cámara?", "¿a cuánto está el dólar?", "hola"):
            self.assertNotIn("Ojo: los datos", self.preguntar(f, **viejo), f)

    def test_tambien_si_no_encontro_avisos(self):
        self.assertIn("No tengo avisos de atrasos de obra", r := self.preguntar("¿vamos atrasados en el Edificio Norte?", norte={"planificacion": VIEJO}))
        self.assertIn("los datos de planificación de Edificio Norte son del 10-10-2026, hace 70 días", r)

    def test_al_dia_no_dice_nada(self):
        for f in ("cuánta silicona queda", "¿cómo van mis obras?", "¿hago factoring o pongo caja propia?", "¿vamos atrasados en el Edificio Norte?"):
            r = self.preguntar(f)
            self.assertNotIn("Ojo: los datos", r, f)
            self.assertNotIn("al día", r, f)

    def test_cada_tema_vence_a_su_plazo(self):
        for tema, dias in (("materiales", 7), ("planificacion", 7), ("caja", 1), ("financiamiento", 7)):
            for pasados, avisa in ((dias, False), (dias + 1, True)):
                r = self.preguntar("¿cómo va el Edificio T3?", edificio={tema: date.fromordinal(HOY.toordinal() - pasados).isoformat() + "T09:00:00-03:00"})
                self.assertEqual(f"hace {pasados} días" in r, avisa, (tema, pasados))

    def test_un_contrato_no_vence_por_antiguo(self):
        viejo = {"edificio": {"contratos": "2024-01-10T09:00:00-03:00"}}
        for plazo in ("", "3"):  # tampoco con un solo plazo para todos
            with patch.dict("os.environ", {"BUNKER_DATOS_VIGENTES_DIAS": plazo}):
                for f in ("¿cuánto me retuvieron?", "¿cómo va el Edificio T3?", "¿cómo van mis obras?"):
                    self.assertNotIn("Ojo: los datos", self.preguntar(f, **viejo), f)

    def test_la_cifra_no_cambia_y_la_pregunta_queda_al_final(self):
        viejo = {"edificio": {"caja": VIEJO, "financiamiento": VIEJO}}
        for f in ("¿cuánta plata me va a faltar?", ("¿factoring o caja propia?", "apruébalo")):
            sin, con = self.preguntar(f), self.preguntar(f, **viejo)
            nota = "Ojo: los datos de financiamiento de Edificio T3 son del 10-10-2026, hace 70 días. Confírmalos antes de decidir. "
            self.assertIn(nota, con)
            self.assertEqual(con.replace(nota, ""), sin)
            self.assertTrue(con.endswith("?"), con)

    def test_junta_lo_de_una_fecha_y_no_se_alarga(self):
        r = self.preguntar("¿cómo van mis obras?", edificio={"caja": VIEJO, "materiales": VIEJO}, norte={"caja": "2026-11-01T09:00:00-03:00"})
        self.assertIn("Ojo: los datos de caja y materiales de Edificio T3 son del 10-10-2026, hace 70 días; los datos de caja de Edificio Norte son del 01-11-2026, hace 48 días. Confírmalos", r)
        viejos = [(date(2026, 1, d), "T3", ["caja"]) for d in range(1, 6)]
        self.assertEqual(vigencia.nota(viejos, HOY).count("son del"), vigencia.MAXIMO)
        self.assertIn("y hay más datos viejos", vigencia.nota(viejos, HOY))
        self.assertEqual(vigencia.nota([(date(2026, 10, 10), "T3", ["materiales"])], HOY, con_obra=False), "Ojo: los datos de materiales son del 10-10-2026, hace 70 días. Confírmalos antes de decidir.")


if __name__ == "__main__":
    unittest.main()
