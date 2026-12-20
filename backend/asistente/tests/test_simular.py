"""Pedir una simulación en 3D desde la conversación, sin robarle preguntas a lo que Alba ya contesta."""
import json
import re
import time
import unittest
from pathlib import Path

from app import propias, relato, simular
from app.conversar import Asistente

from . import test_frases
from .test_asistente import INFORME

TAL_CUAL = """Simula un edificio de 20 pisos a 90 días|Simula 40 casas|simula un edificio de 10 pisos si me pagan a 90 días|muéstrame 24 casas en 3D|Simula un conjunto de veinticuatro casas|¿Me muestras cómo quedaría un edificio de departamentos de 12 pisos?|Un edificio de 10 pisos en 3D
simula si me pagan a 90 días en un edificio de 10 pisos|quiero ver una torre de 20 pisos|haz una simulación de 30 casas|¿puedes simular un edificio de 8 pisos?|simula una casa|muéstrame un condominio|simula un edificio
simula departamentos en Ñuñoa de veinte pisos|muéstrame una torre de oficinas|edificio de oficinas de 12 pisos a dos meses|¿y si fuera un edificio de 20 pisos?|¿cómo sería con 40 casas?|quiero probar con 15 casas|¿cómo sería de 20 pisos?|Departamentos en Ñuñoa en 3D
simula un edificio de 10 pisos con factoring|simula la construcción de una torre de 16 pisos|muéstrame un rascacielos|SIMULA UN EDIFICIO DE 10 PISOS|simula viviendas sociales en Temuco|imagina una cabaña en Pucón|hazme un edificio de 5 pisos
¿qué tal un condominio de 18 casas?|quiero construir un edificio de 8 pisos|simula un edificio en La Florida, me pagan a 60 días|muéstrame dos torres de 12 pisos|simula un edificio frente a un hospital
quiero un edificio de 10 pisos|¿qué pasa si construyo un edificio de 12 pisos?|¿qué pasaría con un conjunto de 30 casas si me pagan a 90 días?|edificio de 10 pisos|¿qué pasa si me pagan a 90 días en un edificio de 10 pisos?
¿cuánto me faltaría con un edificio de 10 pisos?|simula una casa con piscina|¿puedes mostrarme una casa de dos pisos?|¿y si tuviera 20 pisos?|oye, muéstrame cómo sería un condominio de 20 casas""".replace("\n", "|").split("|")
PARECIDAS = """¿se puede con un hotel?|¿y si fuera un mall?|muéstrame una carretera|simula un iglú|simula un estadio para 40.000 personas
simula una planta solar|¿cómo sería un jardín infantil?|un observatorio en 3D|simula un centro comercial de 3 pisos|¿puedes simular un aeropuerto?|simula una piscina
¿y si mi obra fuera un hotel de 8 pisos?|simula una línea de metro|¿me puedes simular una obra vial?|simula una bodega para un banco""".replace("\n", "|").split("|")
COMPARTIDAS = json.loads((Path(__file__).resolve().parents[3] / "pruebas" / "frases-obras.json").read_text(encoding="utf-8"))  # las mismas que prueba el 3D
PROPIAS = "¿Y si fuera un hospital?|simula un hospital|un colegio en 3D|simula un galpón|quiero probar con un colegio|y para un colegio?|un hospital|simula una clínica a 60 días|¿y si fuera una escuela?".split("|")
EJEMPLOS = "¿cómo va el edificio de seis pisos?|¿cómo van las 24 casas?|¿Cómo está el conjunto de 24 casas?|muéstrame las 24 casas en 3D|muéstrame el edificio de seis pisos|¿qué pasa con el edificio de 10 pisos?".split("|")
NO_PIDEN = """¿cómo va el Edificio Norte?|muéstrame el Edificio Norte|muéstrame el edificio norte en 3D|¿cuánto falta en los pisos 9 al 14?|¿y si me pagan a 90 días?|¿y a 60 días?|simula factoring al 2 %|simula que me pagan a 60 días|simula el banco al 2 %
simula factoring al 2 % en un edificio de 10 pisos|muéstrame el contrato|muéstrame el contrato del edificio de 10 pisos|muéstrame cuánto falta en el edificio de 10 pisos|muéstrame los borradores|muéstrame el Edificio T3 en 3D|muéstrame el T3
no me simules un edificio de 10 pisos|¿cómo va el Mall Poniente?|simula el Mall Poniente a 90 días|muéstrame el mall|¿cómo va el Hospital del Sur?|¿cuántos pisos tiene el edificio?|muéstrame de dónde sale el plazo|¿cómo va el edificio de 14 pisos?
el banco me presta para un edificio de 10 pisos|apruébalo y muéstrame 24 casas en 3D|simula un atraso de 30 días|simula un escenario peor|simula una alza del fierro|simula un préstamo|¿qué dice la Cámara de las ventas de viviendas?|muéstrame cómo van mis obras
¿cómo van las ventas de casas?|¿se puede pagar con factoring?|¿y si no me pagan?|quiero ver los correos|¿cómo sería con el banco al 2 %?|¿puedes con el factoring?|prueba con el banco al 1,5 %|¿y en el Edificio Norte?|¿y si el banco me sube la tasa al 1,5 %?
¿cuánto subieron los materiales?|¿cómo va la obra?|quiero ver la caja|¿qué tal va el Mall Poniente?|¿y si la obra se atrasa 30 días?|muéstrame la obra Los Aromos|apruébalo|sí|dale|no|hola
¿y si la inmobiliaria paga a 90 días el edificio?|¿cómo quedaría el Edificio T3 a 90 días?|simula el mall a 90 días|muéstrame la torre|simula que suben los materiales|quiero hacer factoring|¿cómo sería con caja propia?|muéstrame un informe en 3D|quiero ver un resumen
¿se puede aprobar?|¿y si pido un crédito puente?|quiero saber cuánto falta|¿cuánto falta en el edificio?|necesito plata para la obra""".replace("\n", "|").split("|")


class Simular(unittest.TestCase):
    setUp, empezar, hablar, decidido = (getattr(test_frases.Frases, x) for x in ("setUp", "empezar", "hablar", "decidido"))

    def alba(self):
        return Asistente(self.m, "e", self.v, INFORME)

    def frase(self):
        """Con qué se abriría el 3D según lo último que dijo Alba, o None."""
        t = self.m.mensajes("e")[-1]["tarjeta"] or {}
        return t["datos"]["frase"] if t.get("tipo") == "simulacion" else None

    def test_cualquier_obra_nueva_abre_la_simulacion_sin_cifras_ni_consultas(self):
        for frases, dice in ((TAL_CUAL, simular.AVISA), (PARECIDAS, f"{simular.AVISA} {simular.PARECIDO}"), (EJEMPLOS, simular.EJEMPLO)):
            self.assertNotRegex(dice, r"\d")
            for frase in frases:
                with self.subTest(frase):
                    self.empezar()
                    a = Asistente(self.m, "e", None, INFORME)  # sin vecinos a quién preguntar
                    m = a.responder(frase)
                    self.assertEqual((m["texto"], m["tarjeta"]), (dice, {"tipo": "simulacion", "datos": {"frase": frase}}))
                    self.assertEqual(a.paso, {"como": "reglas", "tema": "simulacion"})
                    self.assertEqual(relato.de_respuesta(a.paso, m, [], 0)[-1]["datos"]["tarjeta"], "simulacion")

    def test_abre_el_ejemplo_propio_solo_si_lo_piden(self):
        for x in (*COMPARTIDAS, *({"frase": f, "alba": "propia"} for f in PROPIAS)):
            with self.subTest(x["frase"]):
                r = simular.pedido(x["frase"])
                if x["alba"] is None:
                    self.assertIsNone(r)
                    continue
                c = propias.cual(x["frase"])
                dice = {"abre": simular.AVISA, "parecido": f"{simular.AVISA} {simular.PARECIDO}"}.get(x["alba"])
                if x["alba"] == "propia":
                    dice = f"{simular.AVISA} {simular.PROPIA[c['obra']]}" + (simular.PARECIDA if x.get("clase") else "") + (f" Dejé fuera {x['fuera']}." if "fuera" in x else "")
                elif x["alba"] == "ese":
                    dice = propias.no_simulo(c)
                    self.assertRegex(dice, r"^No simulo es[ea] \w+\. Te muestro un ejemplo inventado: un ")
                self.assertNotRegex(dice, r"\d")
                self.assertEqual(r, (dice, {"tipo": "simulacion", "datos": {"frase": x["frase"]}}))
                self.assertEqual(x["alba"] == "propia", "El ejemplo es" in r[0])

    def test_no_le_quita_preguntas_a_lo_de_siempre(self):
        doc = (Path(__file__).resolve().parents[3] / "docs" / "preguntas-gerente.md").read_text(encoding="utf-8")
        ensayo = re.findall(r"¿[^?\n]+\?", doc)
        self.assertGreaterEqual(len(ensayo), 15)
        for frase in (*NO_PIDEN, *ensayo):
            with self.subTest(frase):
                self.assertIsNone(simular.pedido(frase))

    def test_justo_despues_cambia_solo_lo_nuevo(self):
        base = "simula un edificio de 10 pisos si me pagan a 90 días"
        for antes, ahora, queda in ((base, "¿y a 60 días?", "simula un edificio de 10 pisos si me pagan a 60 días"), (base, "ahora de 12 pisos", "simula un edificio de 12 pisos si me pagan a 90 días"),
                                    (base, "¿y si me pagan a 75 días?", "simula un edificio de 10 pisos si me pagan a 75 días"), (base, "¿y a sesenta?", "simula un edificio de 10 pisos si me pagan a sesenta días"),
                                    (base, "ahora de 12 pisos y a 60 días", "simula un edificio de 12 pisos si me pagan a 60 días"), ("Simula una torre de dieciséis pisos", "mejor de 8 pisos", "Simula una torre de 8 pisos"),
                                    ("¿cómo sería con 40 casas?", "¿y a 60 días?", "cómo sería con 40 casas, con pago a 60 días"), ("simula un edificio en Ñuñoa", "ahora de 12 pisos", "simula un edificio en Ñuñoa de 12 pisos"),
                                    (base, "¿y si fuera un hospital?", "y si fuera un hospital, con pago a 90 días"), (base, "ahora con 40 casas", "ahora con 40 casas, con pago a 90 días"), (base, "simula 24 casas", "simula 24 casas"), (base, "¿y si el edificio fuera de 20 pisos?", "simula un edificio de 20 pisos si me pagan a 90 días")):
            with self.subTest(ahora):
                self.empezar()
                self.hablar(antes, ahora)
                self.assertEqual(self.frase(), queda)
        self.empezar()
        self.hablar(base, "¿y a 60 días?", "ahora de 12 pisos")
        self.assertEqual(self.frase(), "simula un edificio de 12 pisos si me pagan a 60 días")

    def test_una_frase_rara_no_demora(self):
        for parte in ("un ", "muestrame un ", "y un casa ", "un puente de ", "me pagan a un puente con ", "a 90 dias de un hospital ", "y mil ","de un nuevo ", "en 3d ", "y a 60 dias ", "treinta y un "):
            for antes in (None, "simula 24 casas"):
                inicio = time.monotonic()
                simular.pedido("simula " + parte * 80 + "zzz", antes)
                self.assertLess(time.monotonic() - inicio, 1, parte)

    def test_una_frase_larga_no_congela_a_alba(self):
        partes = json.loads((Path(__file__).resolve().parents[3] / "pruebas" / "frases-largas.json").read_text(encoding="utf-8"))  # las mismas que prueba el 3D
        for parte in partes:
            for inicio in ("", "simula "):
                for fin in ("", " xx un puente"):
                    frase = inicio + (parte * 80)[:simular.LARGO - len(inicio) - len(fin)] + fin
                    for antes in (None, "simula 24 casas"):
                        antes_de = time.perf_counter()
                        simular.pedido(frase, antes)
                        self.assertLess(time.perf_counter() - antes_de, .2, frase)

    def test_si_pregunta_por_su_obra_se_acabo_la_simulacion(self):
        for frases in (("¿cómo va el T3?",), ("¿y a 60 días en mi obra?",), ("¿y en el Edificio Norte?",), ("¿Factoring o caja propia?",), ("¿Factoring o caja propia?", "¿y a 60 días?"), ("¿cómo va el T3?", "¿y si me pagan a 60 días?")):
            with self.subTest(frases):
                self.empezar()
                self.hablar("simula 24 casas", *frases)
                self.assertIsNone(self.frase())

    def test_en_otra_pagina_no_sigue_una_simulacion_que_no_se_vio(self):
        visto = self.alba().responder("¿Factoring o caja propia?")["id"]
        self.hablar("simula 24 casas")
        self.alba().responder("¿y a 60 días?", visto)
        self.assertIsNone(self.frase())

    def test_la_frase_se_corta_en_160_sin_partir_un_numero(self):
        for relleno in range(90, 130):
            frase = "simula un edificio de 10 pisos " + "x" * relleno + " si me pagan a 90 días y nada más"
            corta = simular.pedido(frase)[1]["datos"]["frase"]
            self.assertLessEqual(len(corta), 160)
            self.assertTrue(f"{frase} ".startswith(f"{corta} "), corta)
            junta = simular.pedido("¿y a 60 días?", corta)[1]["datos"]["frase"]
            self.assertLessEqual(len(junta), 160)
            self.assertIn("60 días", junta)

    def test_sigue_hablando_de_la_misma_obra_y_de_lo_mismo(self):
        for frases in (("¿Factoring o caja propia?", "Apruébalo"), ("¿Cómo va el Edificio Norte?", "¿Cuánta plata falta ahí?"), ("¿Cómo va el T3?", "¿y en el Edificio Norte?"), ("¿Cómo van mis obras?", "¿por qué?")):
            self.empezar()
            igual = self.hablar(*frases)
            self.empezar()
            self.hablar(frases[0])
            antes = dict(self.m.estado("e"))
            self.hablar("simula 24 casas")
            self.assertEqual(self.m.estado("e"), antes)
            self.assertEqual(self.hablar(frases[1]), igual, frases)

    def test_simular_suelta_la_decision_que_esperaba_un_si_y_lo_dice(self):
        self.assertTrue(self.hablar("¿Factoring o caja propia?", "Apruébalo", "simula 24 casas").startswith("No registré nada de lo anterior. Te abro"))
        self.assertIsNotNone(self.frase())
        self.assertIn("No hay nada esperando", self.hablar("sí"))
        self.assertEqual(self.decidido(), [])

    def test_al_rechazar_no_toma_la_simulacion_como_motivo(self):
        self.assertIn("No registré nada", self.hablar("¿Factoring o caja propia?", "Recházalo", "simula 24 casas"))
        self.assertEqual(self.decidido(), [])

    def test_un_si_no_revive_lo_que_se_pregunto_en_otra_pagina(self):
        visto = self.alba().responder("¿Factoring o caja propia?")["id"]
        self.hablar("Apruébalo")  # en otra página: aquí no se vio
        m = self.alba().responder("simula 24 casas", visto)
        self.assertIn(simular.AVISA, m["texto"])
        self.alba().responder("sí", m["id"])
        self.assertEqual(self.decidido(), [])


if __name__ == "__main__":
    unittest.main()
