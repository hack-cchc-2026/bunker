import json
import tempfile
import unittest
from pathlib import Path

from app.dominio import revisar_obra
from app.prioridad import CONFIG, leer, puntaje
from bunker_shared.cliente import FallaVecino

from .test_orquestador import Falsos, hallazgo

MM = 1_000_000


def orden(vecinos):
    return [f["hallazgo"].id for f in revisar_obra(vecinos)["hallazgos"]]


class Prioridad(unittest.TestCase):
    def test_probabilidad_por_impacto_por_peso(self):
        self.assertEqual(puntaje("caja", "media", 0.5, 10 * MM, "vivienda")[0], round(0.5 * 10 * MM * CONFIG["pesos"]["vivienda"]["caja"]))
        self.assertEqual(puntaje("caja", "media", 0.5, 10 * MM, None)[0], 5 * MM)  # sin tipo de obra no hay peso
        self.assertEqual(puntaje("materiales", "media", 1, 10 * MM, "mall")[0], 10 * MM)  # sin tema tampoco

    def test_el_tipo_de_obra_cambia_el_orden(self):
        for tipo, esperado in (("vivienda", ["caja/1", "planificacion/1"]), ("mall", ["planificacion/1", "caja/1"])):
            v = Falsos({"planificacion": [hallazgo("planificacion", severidad="media", impacto=10 * MM)], "caja": [hallazgo("caja", severidad="media", impacto=10 * MM)]})
            v.tipo_obra = tipo
            self.assertEqual(orden(v), esperado)

    def test_lo_critico_sin_cifra_va_antes_que_todo_lo_que_no_es_critico(self):
        v = Falsos({"a": [hallazgo("a", id="caro", severidad="media", impacto=900 * MM), hallazgo("a", id="accidente", severidad="critica")]})
        self.assertEqual(orden(v), ["a/accidente", "a/caro"])
        self.assertIn("no tiene cifra", v.avisos["a/accidente"].orden_por)
        self.assertIsNone(revisar_obra(v)["hallazgos"][0]["hallazgo"].impacto_clp)  # ordenar no inventa el impacto

    def test_grave_y_poco_probable_tambien_sube(self):
        raro, comun = hallazgo("a", id="raro", severidad="media", impacto=100 * MM), hallazgo("a", id="comun", severidad="media", impacto=6 * MM)
        raro.confianza = 0.1
        self.assertEqual(orden(Falsos({"a": [comun, raro]})), ["a/raro", "a/comun"])

    def test_si_notificaciones_no_escala_la_revision_termina(self):
        class Caido(Falsos):
            def escalar(self, ahora):
                raise FallaVecino("notificaciones", "no respondió a tiempo")
        self.assertEqual(revisar_obra(Caido({"a": []}))["escalados"], [])

    def test_una_configuracion_mala_no_parte(self):
        for pesos in ({"caja": 1}, {"caja": 1, "plazo": 0}, {"caja": 1, "plazo": "2"}, {"caja": True, "plazo": 1}):
            with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
                (Path(d) / "p.json").write_text(json.dumps({**CONFIG, "pesos": {"mall": pesos}}))
                leer(Path(d) / "p.json")
