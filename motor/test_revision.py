"""Casos que encontraron los dos revisores de T24. Cada prueba fallaba antes de la corrección."""
import http.client
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import macro
from cierre import alertas, indicadores
from falta_caja import con_choques, con_riesgos, diagnostico, escenarios
from macro import VARIABLES, leer_hoy, reajuste
from test_falta_caja import proyectos, total


class TestRevision(unittest.TestCase):
    def setUp(self):
        macro._CACHE.update(hasta=0, datos=None)
        self.addCleanup(macro._CACHE.update, hasta=0, datos=None)
        self.ps = proyectos()
        self.c = self.ps["constructora"]

    def test_aprobar_dos_veces_no_suma_dos_veces(self):
        uno = reajuste(self.c)
        dos = reajuste(uno["proyecto"])
        self.assertEqual(dos["despues"]["saldo_final"], uno["despues"]["saldo_final"])
        self.assertTrue(all(f["cambio"] == 0 for f in dos["variables"]))

    def test_con_contrato_en_uf_malo_no_es_mejor_que_hoy(self):
        for p in self.ps.values():
            for en_uf in (False, True):
                e = macro.escenarios(p, en_uf)
                for campo in ("saldo_final", "saldo_peor"):
                    v = [x[campo] for x in e]
                    self.assertEqual(v, sorted(v, reverse=True), (p["rol"], en_uf, campo))

    def test_escenarios_parten_del_valor_que_se_les_da(self):
        hoy = {**macro.copia(), "dolar": {"valor": 1100}}
        self.assertEqual(macro.escenarios(self.c, hoy=hoy)[0]["saldo_final"],
                         reajuste(self.c, hoy)["despues"]["saldo_final"])

    def test_un_mes_cerrado_no_cambia_cerca_del_termino(self):
        for mes in (18, 19, 20, 21):
            p = {**self.c, "mes_actual": mes}
            for choque in ({"garantia_cobrada": 5}, {"atraso_obra": 2}, {"pago_atrasado": 0.5}):
                self.assertEqual(indicadores(con_choques(p, choque))["meses"][:mes], indicadores(p)["meses"][:mes])

    def test_obra_vencida_paga_multa_y_gastos(self):
        # 4 semanas: multa 28 días x 0,05 % x 6400 = 89,6; gastos generales 40
        for mes in (20, 21):
            p = {**self.c, "mes_actual": mes}
            self.assertAlmostEqual(indicadores(con_choques(p, {"atraso_obra": 4}))["saldo_final"], 712.4, places=1)

    def test_treinta_dias_son_un_mes(self):
        treinta = con_riesgos(self.c, {"pago_atrasado": {"supuesto": 30, "actual": 60}})
        self.assertEqual(treinta, con_choques(self.c, {"pago_atrasado": 4}))
        un_dia = diagnostico(self.c, {"pago_atrasado": {"supuesto": 30, "actual": 31}})
        self.assertLess(un_dia["causas"][0]["empeora_en"], 20)

    def test_atraso_de_media_semana_se_nota(self):
        self.assertNotEqual(con_choques(self.c, {"pago_atrasado": 0.5}), self.c)

    def test_contratista_tambien_mueve_subcontratos(self):
        n = con_choques({**self.c, "rol": "contratista"}, {"alza_costos": 8})
        self.assertGreater(total(n, "subcontratos"), total(self.c, "subcontratos"))

    def test_anticipo_cuenta_en_el_contrato(self):
        p = proyectos()["constructora"]
        ep = next(x for x in p["partidas"] if x["id"] == "estados_pago")
        antes = total(p, "estados_pago")
        ep["flujo"] = {m: {"proyectado": (c["proyectado"] if c.get("real") is None else c["real"]) * 0.9, "real": None}
                       for m, c in ep["flujo"].items()}
        p["partidas"].append({"id": "anticipo", "nombre": "Anticipo", "sentido": "ingreso", "tipo": "anticipo",
                              "flujo": {5: {"proyectado": antes * 0.1, "real": None}}})
        self.assertAlmostEqual(total(con_choques(p, {"atraso_obra": 6}), "riesgo_multa"), 134.4)

    def test_entradas_malas_dan_un_mensaje_claro(self):
        nan = float("nan")
        c, fin = self.c, {**self.c, "mes_actual": 24}
        casos = [lambda: diagnostico(c, None), lambda: diagnostico(c, {"pago_atrasado": {"supuesto": 28}}),
                 lambda: diagnostico(c, {"pago_atrasado": {"supuesto": 28, "actual": None}}),
                 lambda: diagnostico(c, {"alza_costos": {"supuesto": 100, "actual": nan}}),
                 lambda: diagnostico({**c, "mes_actual": 4}, {"atraso_obra": {"supuesto": 33, "actual": 27}}),
                 lambda: diagnostico({**c, "partidas": []}, {}), lambda: diagnostico(fin, {}),
                 lambda: escenarios(fin), lambda: macro.escenarios(fin), lambda: reajuste(fin),
                 lambda: reajuste(c, {"euro": {"valor": 1}}), lambda: reajuste(c, {"dolar": {"valor": "mil"}}),
                 lambda: reajuste(c, {"dolar": {"valor": nan}}), lambda: reajuste(c, {"dolar": {}}),
                 lambda: macro.escenarios(c, hoy={"dolar": 5}), lambda: macro.escenarios(c, hoy={"dolar": {}}),
                 lambda: macro.escenarios(c, hoy={"dolar": {"valor": None}}), lambda: reajuste(c, None, [None, "x"]),
                 lambda: reajuste({**c, "rol": "Constructora"}), lambda: escenarios({**c, "rol": "Constructora"})]
        for i, caso in enumerate(casos):
            with self.subTest(i), self.assertRaises(ValueError):
                caso()

    def test_obra_por_empezar_sin_atraso_no_falla(self):
        d = diagnostico({**self.c, "mes_actual": 4}, {"atraso_obra": {"supuesto": 10, "actual": 10}})
        self.assertEqual(d["hoy"], d["proyectado"])

    def test_falta_chica_no_dice_cero(self):
        d = diagnostico({**self.c, "caja_inicial": self.c["caja_inicial"] + 5}, {})
        self.assertIn("faltan $0,4 millones", d["mensaje"])

    def test_respuesta_cortada_o_absurda_usa_la_copia(self):
        def responde(valor):
            r = mock.MagicMock()
            r.__enter__.return_value.read.return_value = json.dumps({"serie": [{"valor": valor, "fecha": "2026-12-20"}]})
            return mock.Mock(return_value=r)
        consultas = mock.Mock(side_effect=OSError)
        with mock.patch.object(macro.urllib.request, "urlopen", consultas), ThreadPoolExecutor(20) as hilos:
            list(hilos.map(lambda _: leer_hoy(), range(40)))
        self.assertEqual(consultas.call_count, 4)  # con la fuente caída tampoco se insiste en cada pantalla
        for falla in (mock.Mock(side_effect=http.client.IncompleteRead(b"x", 10)), responde(475), responde(float("inf"))):
            macro._CACHE.update(hasta=0, datos=None)
            with mock.patch.object(macro.urllib.request, "urlopen", falla):
                self.assertEqual(leer_hoy()["tpm"], macro.copia()["tpm"])

    def test_tras_aprobar_no_se_pide_volver_al_valor_anterior(self):
        hoy = {**macro.copia(), "dolar": {"valor": 1100, "fecha": "2026-12-20"}}
        z = reajuste(self.c, hoy, ["dolar"])["proyecto"]
        self.assertNotIn("dolar", [a.get("supuesto") for a in alertas(z)])
        self.assertEqual(next(s for s in z["supuestos"] if s["id"] == "dolar")["fecha_hoy"], "2026-12-20")

    def test_devolver_retencion_a_un_subcontrato_sigue_siendo_deuda(self):
        p = proyectos()["constructora"]
        p["partidas"].append({"id": "devolucion", "nombre": "Devolución", "sentido": "egreso", "tipo": "retencion",
                              "flujo": {22: {"proyectado": 80, "real": None}}})
        # 842 - 80 de deuda - 320 de garantía (5 % de 6400) - 320 de retención que no vuelve
        self.assertAlmostEqual(indicadores(con_choques(p, {"garantia_cobrada": 5}))["saldo_final"], 122, places=1)

    def test_sin_rol_es_constructora_en_todas_las_funciones(self):
        p = {k: v for k, v in self.c.items() if k != "rol"}
        self.assertEqual(escenarios(p), escenarios(self.c))
        self.assertEqual(macro.escenarios(p, True), macro.escenarios(self.c, True))

    def test_resultados_se_pueden_enviar_como_json(self):
        for p in self.ps.values():
            json.dumps([reajuste(p), macro.escenarios(p), escenarios(p)], allow_nan=False, default=str)


if __name__ == "__main__":
    unittest.main()
