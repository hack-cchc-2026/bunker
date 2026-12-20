from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError
from app import main, presupuesto as p


class Presupuesto(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ruta = patch.object(p, "RUTA", Path(tmp.name) / "prueba.sqlite")
        ruta.start()
        self.addCleanup(ruta.stop)
        self.fila = dict(mes="2026-11", partida="Acero", base=125, ajuste=-25, avance=50,
                         precioBase=4, precioReal=5, cantidad=10, gasto=50, comprometido=0,
                         pagado=40, proyeccion=115, decision="Revisar")
        self.datos = dict(version=0, obras=[dict(id="edificio", nombre="Edificio T3", filas=[self.fila])])

    def test_aislamiento_y_conflicto(self):
        self.assertFalse(main.leer_presupuesto("a")["obras"])
        cambio = p.Cartera(**self.datos)
        salida = main.guardar_presupuesto(cambio, "a")
        self.assertEqual(salida, main.leer_presupuesto("a"))
        self.assertEqual(salida["version"], 1)
        self.assertEqual(salida["obras"][0]["filas"][0], self.fila)
        self.assertFalse(salida["obras"][0]["materiales"])
        self.assertFalse(main.leer_presupuesto("b")["obras"])
        with self.assertRaises(HTTPException) as error:
            main.guardar_presupuesto(cambio, "a")
        self.assertEqual(error.exception.status_code, 409)

    def test_materiales_solo_lectura(self):
        demo = p.operar("demo")
        self.assertTrue(demo["obras"][0]["materiales"])
        demo["obras"][0]["materiales"] = []
        self.assertTrue(p.operar("demo", p.Cartera(**demo))["obras"][0]["materiales"])

    def test_limites(self):
        for campo, valor in [("avance", 101), ("ajuste", -130), ("pagado", -1), ("pagado", 51), ("comprometido", 100), ("precioBase", 0), ("mes", "2026-13"),
                             ("gasto", float("inf")), ("decision", "a"*501)]:
            with self.subTest(campo=campo), self.assertRaises(ValidationError):
                p.Fila(**(self.fila | {campo: valor}))
        self.datos["obras"][0]["filas"].append(self.fila)
        with self.assertRaises(ValidationError):
            p.Cartera(**self.datos)
