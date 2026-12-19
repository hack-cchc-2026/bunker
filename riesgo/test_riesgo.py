import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import curar
import gestor
import proyeccion

HOY = date(2026, 12, 18)
DOLAR = curar.IND["dolar"]


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.h = curar.Historia(Path(t.name) / "h.jsonl")


class Calidad(Base):
    def estado(self, valor, fecha="2026-12-18", **k):
        return curar.revisar(DOLAR, valor, fecha, HOY, **k)[0]

    def test_estados(self):
        self.assertEqual(self.estado(1012.7, anterior=1009.8, segunda=1012.7), "valido")
        self.assertEqual(self.estado(None), "sin_dato")
        self.assertEqual(self.estado(1012.7, "2026-12-01"), "vencido")
        for malo in (10.127, float("nan"), True, "1012"):
            self.assertEqual(self.estado(malo), "dudoso", malo)
        self.assertEqual(self.estado(1012.7, "2026-12-25"), "dudoso")
        self.assertEqual(self.estado(1012.7, "18/12/2026"), "dudoso")
        self.assertEqual(self.estado(1150, anterior=1012.7), "dudoso")
        self.assertEqual(self.estado(1012.7, segunda=900), "dudoso")

    def test_cuarentena_y_aceptacion(self):
        curar.registrar(self.h, "dolar", 1012.7, "2026-12-18", HOY)
        curar.registrar(self.h, "dolar", 1200, "2026-12-18", HOY)
        d = curar.usar(self.h, "dolar", HOY)
        self.assertEqual(d["valor"], 1012.7)
        self.assertIn("cuarentena", d["aviso"])
        with self.assertRaises(ValueError):
            curar.aceptar(self.h, "dolar", " ", "ok")
        curar.aceptar(self.h, "dolar", "Gerente", "Confirmado con el banco")
        self.assertEqual(curar.usar(self.h, "dolar", HOY)["valor"], 1200)
        with self.assertRaises(LookupError):
            curar.aceptar(self.h, "dolar", "Gerente", "otra vez")

    def test_que_se_sabia_en_una_fecha(self):
        uno = curar.registrar(self.h, "dolar", 1000, "2026-12-17", HOY)
        curar.registrar(self.h, "dolar", 1010, "2026-12-18", HOY)
        self.assertEqual(self.h.ultimo_valido("dolar", uno["leido"])["valor"], 1000)

    def test_si_la_fuente_falla_se_avisa_y_se_usa_el_ultimo(self):
        curar.registrar(self.h, "dolar", 1000, "2026-12-17", HOY)
        with mock.patch.object(curar, "_bajar", side_effect=OSError):
            filas = curar.poner_al_dia(self.h, "macro", HOY)
        self.assertEqual({f["estado"] for f in filas}, {"sin_dato"})
        self.assertEqual(curar.usar(self.h, "dolar", HOY)["valor"], 1000)

    def test_tabla_del_banco_central(self):
        t = ('<tr><th class="a">Serie</th><th>17.Dic.2026</th><th>18.Dic.2026</th></tr>'
             '<tr data-x="1"><td><input data-serie="F1"/></td><td class="ar col">1.009,79</td><td class="ar col">1.012,70</td></tr>')
        self.assertEqual(curar.tabla_bcch(t, "F1"), [(date(2026, 12, 17), 1009.79), (date(2026, 12, 18), 1012.7)])
        self.assertEqual(curar._fecha_bcch("Dic.2026"), date(2026, 12, 31))
        with self.assertRaises(curar.FALLAS):
            curar.tabla_bcch(t, "OTRA")
        with self.assertRaises(ValueError):
            curar.tabla_bcch(t.replace("<th>17.Dic.2026</th>", ""), "F1")


class Fuentes(unittest.TestCase):
    """Sin red: las páginas del Banco Central se reemplazan por un trozo con la misma forma."""
    TABLA = ('<span id="gr_ctl02_Noviembre">6,61</span><span id="gr_ctl19_Diciembre">5,25</span>'
             '<span id="gr_ctl20_Diciembre"></span><span id="gr_ctl23_Diciembre">9,99</span>')

    def test_cobre_diario_toma_el_ultimo_dia_publicado(self):
        self.assertEqual(curar.tabla_diaria(self.TABLA, 2026)[1], (date(2026, 12, 18), 5.25))
        paginas = [b'<a href="Serie.aspx?gcode=LIBRA_COBRE&amp;param=x">', self.TABLA.encode()]
        with mock.patch.object(curar, "_bajar", side_effect=paginas), mock.patch.object(curar, "date", wraps=date) as d:
            d.today.return_value = date(2026, 12, 19)  # el 22 todavía no llega
            self.assertEqual(curar._bcch_diario("LIBRA_COBRE"), (5.25, "2026-12-18"))

    def test_si_cambia_la_pagina_no_inventa(self):
        for pagina in (b"", b'<a href="Serie.aspx?gcode=ONZA_ORO&amp;param=x">'):
            with mock.patch.object(curar, "_bajar", return_value=pagina):
                self.assertIsNone(curar.leer(curar.IND["cobre"]))

    def test_encuesta_del_mes_en_curso(self):
        filas = [(date(2026, 11, 30), 3.5), (date(2026, 12, 31), 3.3), (date(2027, 1, 31), 9)]
        with mock.patch.object(curar, "_bajar", return_value=b""), mock.patch.object(curar, "tabla_bcch", return_value=filas), \
                mock.patch.object(curar, "date", wraps=date) as d:
            d.today.return_value = date(2026, 12, 19)
            self.assertEqual(curar._bcch_mes(["", ""]), (3.3, "2026-12-19"))

    def test_las_expectativas_no_entran_solas_al_calculo(self):
        self.assertFalse({i["id"] for i in curar.REGISTRO["expectativas"]} & set(curar.IND))

    def test_cada_fuente_diaria_que_mueve_la_caja_tiene_respaldo(self):
        for i in curar.IND.values():
            if i.get("lector") and i["cada_dias"] == 1 and i["parametro"]:
                self.assertTrue(i.get("respaldo"), i["id"])


class Proyeccion(unittest.TestCase):
    def test_el_peso_lo_gana_quien_acierta(self):
        meses = [proyeccion.mas("2020-01", n) for n in range(40)]
        real = {m: float(n) for n, m in enumerate(meses)}
        aciertan = {m: real[proyeccion.mas(m, 11)] for m in meses if proyeccion.mas(m, 11) in real}
        self.assertEqual(proyeccion.medir(proyeccion.casos(aciertan, real), False)["peso_expertos"], 1)
        fallan = {m: v - 100 for m, v in aciertan.items()}  # yerran hacia el mismo lado que «sigue igual», pero más
        self.assertEqual(proyeccion.medir(proyeccion.casos(fallan, real), False)["peso_expertos"], 0)

    def test_no_mira_el_futuro(self):
        """«Sigue igual» usa el mes anterior a la encuesta, no el mes en curso."""
        self.assertEqual(proyeccion.casos({"2020-02": 5}, {"2020-01": 1, "2020-02": 2, "2021-01": 9}), [("2020-02", 9, 5, 1)])

    def test_mezcla_y_rango(self):
        pesos = {"g_dolar": {"peso_expertos": .5, "bajo": -10, "alto": 20, "error_en": "%"}}
        p = proyeccion.proyectar({"g_dolar": 1000}, {"g_dolar": 900}, pesos)
        self.assertEqual((p["g_dolar"]["esperado"], p["g_dolar"]["bajo"], p["g_dolar"]["alto"]), (950, 855, 1140))
        self.assertEqual(proyeccion.parametros(p, "alto"), {"g_dolar": 14})

    def test_con_un_dato_malo_no_proyecta(self):
        with mock.patch.object(curar, "leer", return_value=None), self.assertRaises(LookupError):
            proyeccion.leer()


class Gestor(Base):
    def setUp(self):
        super().setUp()
        gestor.cargar_ejemplo(self.h)

    def senal(self, agente, ind):
        return next(s for s in gestor.revisar(agente, self.h, HOY) if s["indicador"] == ind)

    def test_registro_completo(self):
        for i in curar.IND.values():
            self.assertIn(i["agente"], gestor.AGENTES)
            self.assertTrue(i["accion"] and i["como_afecta"] and i["fuente"], i["id"])
            self.assertTrue(i.get("parametro") in gestor.HOY if i.get("parametro") else i.get("umbral"), i["id"])
            if i.get("adverso") is not None:
                self.assertTrue(i["rango"][0] <= i["adverso"] <= i["rango"][1] and i["adverso_porque"], i["id"])

    def test_la_demo(self):
        """El mandante pasa de 30 a 75 días: rojo para la constructora, lo decide el gerente general."""
        self.assertEqual(self.senal("local", "dias_pago")["nivel"], "verde")
        curar.registrar(self.h, "dias_pago", 75, "2026-12-18", HOY)
        s = self.senal("local", "dias_pago")
        self.assertEqual((s["nivel"], round(s["efecto"]["constructora"]["peor"])), ("rojo", -315))
        self.assertEqual(s["decide"], "gerente general")
        self.assertEqual(gestor.revisar("local", self.h, HOY)[0]["indicador"], "dias_pago")

    def test_punto_de_quiebre(self):
        i = curar.IND["dias_pago"]
        q = gestor.punto_de_quiebre(i, "constructora")
        self.assertTrue(56 < q < 57, q)
        self.assertGreaterEqual(gestor.cajas({"dias_pago": 56})["constructora"]["peor"], 0)
        self.assertLess(gestor.cajas({"dias_pago": 57})["constructora"]["peor"], 0)
        self.assertIsNone(gestor.punto_de_quiebre(curar.IND["tpm"], "constructora"))

    def test_el_dolar_golpea_al_que_cerro_precio(self):
        ad = self.senal("macro", "dolar")["efecto_adverso"]
        self.assertEqual(ad["inmobiliaria"]["cambio"], 0)
        self.assertLess(ad["contratista"]["cambio"], 0)

    def test_dudoso_no_mueve_la_caja(self):
        antes = gestor.conjunto(self.h, HOY)
        curar.registrar(self.h, "dolar", 5000, "2026-12-18", HOY)
        self.assertEqual(gestor.conjunto(self.h, HOY), antes)

    def test_sin_dato_no_es_verde(self):
        vacia = curar.Historia(self.h.ruta.with_name("vacia.jsonl"))
        self.assertEqual({s["nivel"] for s in gestor.revisar("macro", vacia, HOY)}, {"sin_dato"})

    def test_aprender_de_las_compras(self):
        self.assertEqual(gestor.ajustar_peso(.7, .2, [])["peso"], .7)
        pocas, muchas = gestor.ajustar_peso(.7, .2, [(10, 4)]), gestor.ajustar_peso(.7, .2, [(10, 4)] * 30)
        self.assertTrue(.4 < pocas["peso"] < .7)
        self.assertAlmostEqual(muchas["peso"], .4, 1)
        self.assertLess(muchas["error"], pocas["error"])

    def test_contraste(self):
        self.assertFalse(gestor.contraste([100, 100, 100], [102, 99, 101])["revisar"])
        x = gestor.contraste([100, 100, 100], [105, 106, 104])
        self.assertEqual((x["meses_seguidos"], x["revisar"]), (3, True))

    def test_deuda_sin_cubrir_al_cierre_avisa_aunque_no_baje_el_peor_mes(self):
        e = gestor.efecto({"meses_recepcion": 6})["inmobiliaria"]
        self.assertGreater(e["cambio"], 0)  # el peor mes del año hasta mejora: por eso no bastaba con mirarlo
        self.assertGreater(e["deuda_cierre"], e["caja_cierre"])
        self.assertEqual(e["nivel"], "amarillo")
        self.assertEqual(gestor.efecto({"dias_pago": 45})["inmobiliaria"]["nivel"], "verde")


if __name__ == "__main__":
    unittest.main()
