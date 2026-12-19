"""Varias obras en una sola conversación, con todos los servicios de verdad: lo de una no se mezcla con lo de otra."""
import re
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from levantar import Backend  # noqa: E402

T3, NORTE = ("edificio", "Edificio T3"), ("edificio-norte", "Edificio Norte")
PROBLEMA = "La que tiene el problema es Edificio T3: en el peor mes faltan $314,9 millones."


def obras_de_la_tarjeta(x):
    """Todos los obra_id que trae una tarjeta, a cualquier profundidad."""
    if isinstance(x, dict):
        return {v for k, v in x.items() if k == "obra_id"} | {o for v in x.values() for o in obras_de_la_tarjeta(v)}
    return {o for v in x for o in obras_de_la_tarjeta(v)} if isinstance(x, list) else set()


class Obras(unittest.TestCase):
    def setUp(self):
        self.b = Backend(demo=True)
        self.b.__enter__()
        self.addCleanup(self.b.__exit__)
        for obra, _ in (T3, NORTE):
            self.b.revisar(obra=obra)
        self.b.correo("Pagaremos a 75 días.")
        self.b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))

    def decir(self, frase):
        return self.b.decir(frase)

    def decididos(self):
        return [(a["obra_id"], a["clave"]) for a in self.b.avisos() if a["decision"]]

    def test_sigue_en_la_obra_y_dice_aparte_cual_tiene_el_problema(self):
        self.assertIn("En Edificio T3 la plata no alcanza", self.decir("¿cuánto me va a faltar?")["texto"])  # sin venir hablando de una: la peor
        self.assertIn("Edificio Norte está en verde", self.decir("¿y Edificio Norte?")["texto"] + self.decir("¿cómo va Edificio Norte?")["texto"])
        m = self.decir("¿cuánto me va a faltar?")
        self.assertTrue(m["texto"].startswith("En Edificio Norte no veo falta de caja."), m["texto"])
        self.assertIn(PROBLEMA, m["texto"])
        self.assertEqual(obras_de_la_tarjeta(m["tarjeta"]), {"edificio-norte"})
        r = self.decir("¿hago factoring o pongo caja propia?")["texto"]
        self.assertTrue(r.startswith("En Edificio Norte, no conviene"), r)
        self.assertIn(PROBLEMA, r)
        r = self.decir("¿qué decisiones tengo que tomar?")["texto"]
        self.assertTrue(r.startswith("En Edificio Norte no tengo decisiones para ti."), r)
        self.assertIn("En Edificio T3:", r)
        m = self.decir("¿cómo van los materiales de la obra?")
        self.assertTrue(m["texto"].startswith("Edificio Norte está en verde"), m["texto"])
        self.assertIn("Aparte, Edificio T3 está en rojo", m["texto"])
        self.assertEqual(obras_de_la_tarjeta(m["tarjeta"]), {"edificio-norte"})
        self.assertIn("En Edificio Norte", self.decir("¿me va a faltar plata?")["texto"])  # no se cambió de obra
        self.assertIn("En Edificio T3", self.decir("¿en qué obra me va a faltar plata?")["texto"])

    def test_una_obra_que_no_es_suya(self):
        for frase in ("¿cómo van los materiales de Bodegas Sur?", "como van los materiales de bodegas sur", "¿cuánto me va a faltar en Bodegas Sur?", "¿por qué está en rojo Bodegas Sur?", "¿cuánto subieron los materiales de Bodegas Sur?",
                      "¿cuánto me retuvieron en Bodegas Sur?", "aprueba el factoring de Bodegas Sur", "¿y Bodegas Sur?"):
            m = self.decir(frase)
            self.assertIn("No tengo Bodegas Sur entre tus obras", re.sub("bodegas sur", "Bodegas Sur", m["texto"]), frase)
            self.assertNotRegex(m["texto"].replace("Edificio T3", ""), r"\d", frase)
            self.assertIsNone(m["tarjeta"], frase)
        self.assertIn("No tengo Torre Inventada", self.decir("¿cómo está la obra Torre Inventada?")["texto"])
        self.decir("¿cómo van mis obras?")
        self.decir("¿qué dice el contrato de Bodegas Sur sobre el pago?")
        self.assertIn("¿Cuál?", self.decir("apruébalo")["texto"])
        self.decir("¿cómo van mis obras?")
        self.decir("¿cómo va Bodegas Sur?")
        self.assertIn("¿Cuál?", self.decir("apruébalo")["texto"])  # no es el aviso que se mostró antes
        for frase in ("¿cómo van los materiales de la obra?", "¿y si la tasa del banco sube a 2 %?", "¿cuánto me retuvieron de más en la obra?", "¿qué dice la Cámara del alza de los materiales?", "¿cómo va la obra gruesa del edificio?",
                      "¿cuánto porcelanato queda en bodega?", "¿cuál es la tasa del Banco Central?"):
            self.assertNotIn("entre tus obras", self.decir(frase)["texto"], frase)

    def test_alternar_dos_obras_no_las_mezcla(self):
        for _ in range(3):
            for (obra, nombre), otra, plata, dias in ((NORTE, T3, "no veo falta de caja", 30), (T3, NORTE, "la plata no alcanza", 75)):
                m = self.decir(f"¿cómo va {nombre}?")
                self.assertIn(nombre, m["texto"])
                self.assertNotIn(otra[1], m["texto"])
                self.assertEqual(obras_de_la_tarjeta(m["tarjeta"]), {obra})
                m = self.decir("¿cuánto me va a faltar?")
                suya, _, aparte = m["texto"].partition("La que tiene el problema es ")
                self.assertTrue(suya.startswith(f"En {nombre} {plata}"), m["texto"])
                self.assertNotIn(otra[1], suya)
                self.assertEqual("$314,9 millones" in suya, obra == "edificio")
                self.assertEqual(aparte.startswith("Edificio T3: "), obra != "edificio")
                self.assertEqual((m["tarjeta"]["datos"]["obra_id"], m["tarjeta"]["datos"]["dias_avisados"]), (obra, dias))
                m = self.decir("¿qué dice el contrato sobre el plazo de pago?")
                self.assertNotIn(otra[1], m["texto"])
                self.assertEqual(obras_de_la_tarjeta(m["tarjeta"]), {obra})
                self.assertEqual("no te lo puedo confirmar" in m["texto"].lower(), obra != "edificio")  # solo a Norte le falta un anexo
                m = self.decir("¿y si me pagan a 60 días?")
                self.assertIn(f"en {nombre}", m["texto"])
                self.assertNotIn(otra[1], m["texto"])
                self.assertEqual((m["tarjeta"]["datos"]["obra_id"], m["tarjeta"]["datos"]["dias_avisados"]), (obra, 60))
                m = self.decir(f"¿cómo va {otra[1]}?")  # los 60 días eran de la anterior
                m = self.decir("¿y si el banco me cobra 2 %?")
                self.assertEqual((m["tarjeta"]["datos"]["obra_id"], m["tarjeta"]["datos"]["dias_avisados"]), (otra[0], 105 - dias))
                self.assertNotIn("60 días", m["texto"])
        self.assertEqual(self.decididos(), [])

    def test_aprueba_despues_de_cambiar_de_obra_no_registra_la_anterior(self):
        for antes in (["¿cómo va Edificio T3?"], ["¿hago factoring en Edificio T3?"], ["¿cómo va Edificio T3?", "apruébalo"], ["¿cómo va Edificio T3?", "recházalo"]):
            for cambio in ("¿y Edificio Norte?", "y edificio norte", "¿cómo va Edificio Norte?"):
                for orden in ("aprueba", "apruébalo", "aprueba el factoring"):
                    for f in (*antes, cambio):
                        self.decir(f)
                    m = self.decir(orden)
                    self.assertIn("¿Cuál?", m["texto"], (antes, cambio, orden))
                    self.assertNotIn("Edificio T3 ", "" if "factoring" in orden else m["texto"])
                    self.decir("sí")
                    self.assertEqual(self.decididos(), [], (antes, cambio, orden))
        self.decir("¿hago factoring en Edificio T3?")  # y la de la obra nombrada sí se registra, en esa obra
        m = self.decir("apruébalo")
        self.assertEqual((m["tarjeta"]["datos"]["obra_id"], "Edificio T3" in m["texto"]), ("edificio", True))
        self.assertIn("Quedó aprobado", self.decir("sí")["texto"])
        self.assertEqual({o for o, _ in self.decididos()}, {"edificio"})
        self.decir("¿cómo va Edificio Norte?")
        self.assertIn("No tengo borradores de Edificio Norte", self.decir("muéstrame los borradores")["texto"])


if __name__ == "__main__":
    unittest.main()
