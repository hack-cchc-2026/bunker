"""Cargar una obra desde Excel. Necesita Postgres; usa obras inventadas y las borra."""
import io
import json
import os
import unittest
from datetime import date
from unittest.mock import patch

from openpyxl import load_workbook

import cierre
import datos
import permisos
import planilla
from main import falta_caja
from test_permisos import Base

NOMBRE, ID = "Prueba Planilla", "prueba-planilla-constructora"


def demo():
    """La obra de la demo, como la entrega datos.leer."""
    o = next(p for p in json.loads((datos.AQUI.parent / "datos" / "edificio-api.json").read_text(encoding="utf-8")) if p["id"] == datos.DEMO[0])
    return {**o, "nombre": NOMBRE, "mes_inicio": date.fromisoformat(o["mes_inicio"]),
            "partidas": [{**x, "flujo": {c["mes"]: c for c in x["flujo"]}} for x in o["partidas"]]}


def cambiar(contenido, f):
    wb = load_workbook(io.BytesIO(contenido))
    f(wb)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


class Lectura(unittest.TestCase):
    def setUp(self):
        self.buena = planilla.exportar(demo())

    def errores(self, f):
        obra, errores, _ = planilla.leer(cambiar(self.buena, f))
        self.assertIsNone(obra)
        return [(e["hoja"], e["celda"], e["mensaje"]) for e in errores]

    def uno(self, f, hoja, celda, trozo):
        e = self.errores(f)
        self.assertEqual([x[:2] for x in e], [(hoja, celda)], e)
        self.assertIn(trozo, e[0][2])

    def test_ida_y_vuelta_da_las_cifras_de_la_demo(self):
        obra, errores, avisos = planilla.leer(self.buena)
        self.assertEqual((errores, avisos), ([], []))
        self.assertEqual((obra["id"], obra["mes_actual"], obra["mes_inicio"]), (ID, 9, "2026-03-01"))
        p = {**obra, "partidas": [{**x, "flujo": {c["mes"]: c for c in x["flujo"]}} for x in obra["partidas"]]}
        self.assertEqual(cierre.indicadores(p), cierre.indicadores(demo()))
        self.assertEqual(round(cierre.indicadores(p)["saldo_peor"]), 419)
        self.assertEqual({x["id"]: x["tipo"] for x in p["partidas"]}, {x["id"]: x["tipo"] for x in demo()["partidas"]})
        cambio = {"pago_atrasado": {"supuesto": 30, "actual": 75}}
        self.assertEqual(falta_caja.diagnostico(p, cambio), falta_caja.diagnostico(demo(), cambio))

    def test_una_celda_vacia_no_es_cero(self):
        def vaciar(wb): wb["Proyectado"]["F3"] = None
        self.uno(vaciar, "Proyectado", "F3", "está vacío")

    def test_texto_negativo_y_tipo_dicen_que_celda_corregir(self):
        def texto(wb): wb["Proyectado"]["E4"] = "mucho"
        def negativo(wb): wb["Real"]["E4"] = -5
        def tipo(wb): wb["Proyectado"]["B4"] = "Cosas"
        self.uno(texto, "Proyectado", "E4", "no es un número")
        self.uno(negativo, "Real", "E4", "negativo")
        self.assertIn(("Proyectado", "B4"), [x[:2] for x in self.errores(tipo)])

    def test_meses_salteados_y_mes_cerrado_que_no_calza(self):
        def salto(wb): wb["Proyectado"]["F1"] = date(2027, 12, 1)
        def cerrado(wb): wb["Obra"]["B4"] = "2026-10"
        self.assertEqual(self.errores(salto)[0][:2], ("Proyectado", "F1"))
        self.uno(cerrado, "Real", "D1", "meses cerrados")

    def test_partida_repetida_y_partida_que_falta_en_real(self):
        def repetida(wb):
            for h in ("Proyectado", "Real"):
                wb[h]["A5"], wb[h]["C5"] = wb[h]["A4"].value, wb[h]["C4"].value
        def falta(wb): wb["Real"].delete_rows(4)
        self.assertIn("ya está en la fila 4", self.errores(repetida)[0][2])
        self.assertIn("Falta la partida", self.errores(falta)[0][2])

    def test_datos_de_la_obra(self):
        def sin_datos(wb):
            for c in ("B2", "B3", "B5"):
                wb["Obra"][c] = None
        self.assertEqual([x[1] for x in self.errores(sin_datos)], ["B2", "B3", "B5"])

    def test_montos_en_pesos_avisan(self):
        def pesos(wb): wb["Proyectado"]["E4"] = 45_000_000
        obra, errores, avisos = planilla.leer(cambiar(self.buena, pesos))
        self.assertEqual(errores, [])
        self.assertIn("en pesos", avisos[0])

    def test_la_plantilla_sin_llenar_pide_datos_y_llena_sirve(self):
        vacia = planilla.plantilla(date(2027, 1, 15))
        self.assertIsNone(planilla.leer(vacia)[0])
        def llenar(wb):
            wb["Obra"]["B2"], wb["Obra"]["B5"] = NOMBRE, 100
            for fila in wb["Proyectado"].iter_rows(min_row=2, min_col=4, max_col=15):
                for c in fila:
                    c.value = 10
        obra, errores, _ = planilla.leer(cambiar(vacia, llenar))
        self.assertEqual((errores, obra["mes_actual"], obra["mes_inicio"]), ([], 0, "2027-01-01"))

    def test_lo_que_no_es_excel_se_explica(self):
        for x in (b"", b"hola", b"PK\x03\x04roto", b"x" * (planilla.MAX_BYTES + 1)):
            obra, errores, _ = planilla.leer(x)
            self.assertIsNone(obra)
            self.assertEqual(len(errores), 1)

    def test_un_nombre_no_se_exporta_como_formula(self):
        o = demo()
        o["partidas"][0]["nombre"] = "=1+1"
        self.assertNotEqual(load_workbook(io.BytesIO(planilla.exportar(o)))["Proyectado"]["A2"].data_type, "f")


class Api(Base):
    def setUp(self):
        super().setUp()
        self.buena = planilla.exportar(demo())

    def limpiar(self):
        super().limpiar()
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = %s", (ID,))

    def subir(self, ruta, contenido, llave=None):
        return self.api.post(ruta, content=contenido, headers={permisos.ENCABEZADO: llave} if llave else {})

    def test_revisar_no_guarda_cargar_crea_y_no_pisa(self):
        with patch.dict(os.environ):
            del os.environ["BUNKER_LLAVES"]
            r = self.subir("/planillas/revisar", self.buena).json()
            self.assertTrue(r["lista"])
            self.assertEqual((round(r["caja"]["saldo_peor"]), r["obra"]["mes_final"][:7]), (419, "2027-11"))
            self.assertEqual(self.pedir(f"/proyectos/{ID}").status_code, 404)
            self.assertEqual(self.subir("/planillas", self.buena).status_code, 422)  # sin nombre
            self.assertEqual(self.subir("/planillas?persona=Ana", self.buena).status_code, 201)
            self.assertEqual(round(self.pedir(f"/proyectos/{ID}/caja").json()["saldo_peor"]), 419)
            self.assertEqual(self.subir("/planillas?persona=Ana", self.buena).status_code, 409)
            self.assertFalse(self.subir("/planillas/revisar", self.buena).json()["lista"])
            bajada = self.pedir(f"/proyectos/{ID}/planilla").content
            partidas = lambda x: sorted(planilla.leer(x)[0]["partidas"], key=lambda p: p["id"])
            self.assertEqual(partidas(bajada), partidas(self.buena))
            mala = self.subir("/planillas?persona=Ana", b"hola")
            self.assertEqual((mala.status_code, mala.json()["detail"][0]["hoja"]), (422, ""))
            self.assertEqual(self.subir("/planillas/revisar", b"x" * (planilla.MAX_BYTES + 1)).status_code, 413)
        self.assertEqual([x[0] + ":" + x[3] for x in self.resumen()],
                         ["cargar_planilla:fallido", "cargar_planilla:hecho", "cargar_planilla:fallido", "cargar_planilla:fallido"])

    def test_con_llaves_solo_crea_quien_aprueba_todas_las_obras(self):
        otra, propone, todas = (permisos.crear(*x) for x in (("Ana", "aprueba", ["otra"]), ("Beto", "propone", ["*"]), ("Carla", "aprueba", ["*"])))
        self.assertEqual(self.subir("/planillas/revisar", self.buena).status_code, 401)
        self.assertEqual([self.subir("/planillas", self.buena, k).status_code for k in (None, otra, propone, todas)], [401, 403, 403, 201])


if __name__ == "__main__":
    unittest.main()
