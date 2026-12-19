import unittest

from app.dominio import contrastar
from bunker_shared.contratos import Contraste, Evidencia
from pydantic import ValidationError

RESPALDOS = {"a": {"valor": 100, "documento": "Guía 1"}, "b": {"valor": "Sí", "documento": "Contrato"}}


def ver(*pares):
    return contrastar("h", [Evidencia(tipo="fila", ref=r, valor=v, fecha="2026-12-18") for r, v in pares], RESPALDOS.get).resultado


class Supervisor(unittest.TestCase):
    def test_veredictos(self):
        self.assertEqual(ver(("a", 101), ("b", "sí")), "confirmada")
        self.assertEqual(ver(("a", 120)), "contradicha")
        self.assertEqual(ver(("a", 100), ("c", 1)), "sin_contraste")

    def test_la_contradiccion_pesa_mas_que_lo_que_falta(self):
        self.assertEqual(ver(("c", 1), ("a", 500)), "contradicha")

    def test_no_recibe_lo_que_concluyo_el_agente(self):
        with self.assertRaises(ValidationError):
            Contraste(run_id="r", hallazgo_id="h", evidencia=[Evidencia(tipo="fila", ref="a", valor=1, fecha="2026-12-18")], accion_recomendada="créeme")
