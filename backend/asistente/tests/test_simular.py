"""Pedir una simulación en 3D desde la conversación, sin robarle preguntas a lo que Alba ya contesta."""
import re
import unittest
from pathlib import Path

from app import relato, simular
from app.conversar import Asistente

from . import test_frases
from .test_asistente import INFORME

PIDEN = ("simula un edificio de 10 pisos si me pagan a 90 días", "muéstrame 24 casas en 3D", "Simula un conjunto de veinticuatro casas", "¿Me muestras cómo quedaría un edificio de departamentos de 12 pisos?",
         "Un edificio de 10 pisos en 3D", "simula si me pagan a 90 días en un edificio de 10 pisos", "quiero ver una torre de 20 pisos", "haz una simulación de 30 casas", "¿puedes simular un edificio de 8 pisos?")
NO_PIDEN = ("¿cómo va el Edificio Norte?", "¿cuánto falta en los pisos 9 al 14?", "¿y si me pagan a 90 días?", "simula factoring al 2 %", "simula que me pagan a 60 días", "simula factoring al 2 % en un edificio de 10 pisos",
            "muéstrame el contrato del edificio de 10 pisos", "muéstrame cuánto falta en el edificio de 10 pisos", "muéstrame los borradores", "muéstrame el Edificio T3 en 3D", "simula que el edificio de 10 pisos paga a 90 días",
            "muéstrame las 24 casas en 3D", "no me simules un edificio de 10 pisos", "¿cómo va el Mall Poniente?", "¿cómo va el Hospital del Sur?", "¿cuántos pisos tiene el edificio?", "muéstrame de dónde sale el plazo",
            "el banco me presta para un edificio de 10 pisos", "apruébalo y muéstrame 24 casas en 3D")


class Simular(unittest.TestCase):
    setUp, empezar, hablar, decidido = (getattr(test_frases.Frases, x) for x in ("setUp", "empezar", "hablar", "decidido"))

    def alba(self):
        return Asistente(self.m, "e", self.v, INFORME)

    def test_entrega_la_frase_sin_cifras(self):
        for frase in PIDEN:
            self.empezar()
            a = self.alba()
            m = a.responder(frase)
            self.assertEqual((m["texto"], m["tarjeta"]), (simular.AVISA, {"tipo": "simulacion", "datos": {"frase": frase}}), frase)
            self.assertNotRegex(m["texto"], r"\d")
            self.assertEqual(a.paso, {"como": "reglas", "tema": "simulacion"})
            self.assertEqual(relato.de_respuesta(a.paso, m, [], 0)[-1]["datos"]["tarjeta"], "simulacion")

    def test_no_consulta_ningun_servicio(self):
        for frase in (*PIDEN, "simula un hospital"):
            self.assertIn("simul", Asistente(self.m, "e", None, INFORME).responder(frase)["texto"], frase)  # sin vecinos a quién preguntar

    def test_no_le_quita_preguntas_a_lo_de_siempre(self):
        doc = (Path(__file__).resolve().parents[3] / "docs" / "preguntas-gerente.md").read_text(encoding="utf-8")
        ensayo = re.findall(r"¿[^?\n]+\?", doc)
        self.assertGreaterEqual(len(ensayo), 15)
        for frase in (*NO_PIDEN, *ensayo):
            self.assertIsNone(simular.pedido(frase), frase)

    def test_dice_lo_que_no_sabe_simular(self):
        for frase in ("simula un hospital", "muéstrame un puente en 3D", "Un colegio en 3D"):
            self.empezar()
            m = self.alba().responder(frase)
            self.assertEqual((m["texto"], m["tarjeta"]), (simular.NO_CUBRE, None), frase)

    def test_la_frase_se_corta_en_160_sin_partir_un_numero(self):
        for relleno in range(90, 130):
            frase = "simula un edificio de 10 pisos " + "x" * relleno + " si me pagan a 90 días y nada más"
            corta = simular.pedido(frase)[1]["datos"]["frase"]
            self.assertLessEqual(len(corta), 160)
            self.assertTrue(f"{frase} ".startswith(f"{corta} "), corta)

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

    def test_la_decision_que_esperaba_un_si_sigue_esperando_y_se_dice(self):
        for pide in ("simula 24 casas", "simula un hospital"):
            self.empezar()
            texto = self.hablar("¿Factoring o caja propia?", "Apruébalo", pide)
            self.assertIn("sigue pendiente: si lo confirmas, dime «sí»", texto)
            self.assertEqual(self.decidido(), [])
            self.hablar("sí")
            self.assertEqual(self.decidido(), [(test_frases.FACTORING, "aprobado")])

    def test_al_rechazar_no_toma_la_simulacion_como_motivo(self):
        self.assertIn("por qué lo rechazas", self.hablar("¿Factoring o caja propia?", "Recházalo", "simula 24 casas"))
        self.assertEqual(self.decidido(), [])

    def test_un_si_no_revive_lo_que_se_pregunto_en_otra_pagina(self):
        visto = self.alba().responder("¿Factoring o caja propia?")["id"]
        self.hablar("Apruébalo")  # en otra página: aquí no se vio
        m = self.alba().responder("simula 24 casas", visto)
        self.assertEqual(m["texto"], simular.AVISA)
        self.alba().responder("sí", m["id"])
        self.assertEqual(self.decidido(), [])


if __name__ == "__main__":
    unittest.main()
