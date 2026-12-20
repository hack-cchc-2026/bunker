"""Dólar y cobre del día, y lo que sobrevive a un reinicio. Sin internet."""
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "backend"), str(RAIZ / "backend" / "bunker-shared"), str(RAIZ / "riesgo")]
import curar  # noqa: E402
import levantar  # noqa: E402
from bunker_shared import mercado  # noqa: E402


class Mercado(unittest.TestCase):
    def setUp(self):
        mercado._cifras.clear()
        self.addCleanup(mercado._cifras.clear)

    def leer(self, valores):
        with patch.object(curar, "leer", lambda i, cual="lector": valores.get(i["id"])):
            mercado.actualizar(curar)
        return mercado.ver()["cifras"]

    def test_un_dato_malo_no_reemplaza_al_bueno(self):
        hoy = date.today().isoformat()
        self.assertEqual(self.leer({"dolar": (1012.7, hoy)})["dolar"]["valor"], "$1.012,70")
        self.assertEqual(self.leer({"dolar": (99999, hoy)})["dolar"]["numero"], 1012.7)
        self.assertEqual(self.leer({})["dolar"]["numero"], 1012.7)


class Memoria(unittest.TestCase):
    def test_apagada_no_guarda_y_olvidar_borra_solo_lo_suyo(self):
        with patch.dict(os.environ):
            os.environ.pop("BUNKER_GUARDAR", None)
            self.assertEqual(levantar.preparar_memoria(), {})
            with tempfile.TemporaryDirectory() as c:
                os.environ["BUNKER_GUARDAR"] = c
                rutas = [Path(v) for d in levantar.preparar_memoria().values() for v in d.values()]
                for r in (*rutas, Path(c) / "ajeno"):
                    sqlite3.connect(r).close() if r.suffix == ".sqlite" else r.write_text("{}")
                levantar.olvidar()
                self.assertEqual([x.name for x in Path(c).iterdir()], ["ajeno"])


if __name__ == "__main__":
    unittest.main()
