import copy
import json
import unittest
from pathlib import Path

from cierre import indicadores, monto
from ventas import PASOS_PRECIO, SUPUESTOS, semaforo, simular, tabla_precio, venta_necesaria


def proyecto(caja=0, mes_actual=0, rol="inmobiliaria", **partidas):
    """Proyecto INVENTADO. Cada partida: (tipo, sentido, {mes: monto})."""
    return {"rol": rol, "mes_actual": mes_actual, "caja_inicial": caja, "partidas": [
        {"id": k, "nombre": k, "tipo": t, "sentido": s,
         "flujo": {m: {"proyectado": v, "real": v if m <= mes_actual else None} for m, v in f.items()}}
        for k, (t, s, f) in partidas.items()]}


def con_credito(**extra):
    """Mes 2 cerrado, entrega en el mes 4: ahí se escritura y se paga el crédito."""
    return proyecto(100, 2, obra=("construccion", "egreso", {1: 100, 2: 100, 3: 100}),
                    ventas=("ventas", "ingreso", {1: 50, 4: 300, 6: 300}),
                    giros=("credito", "ingreso", {1: 100, 2: 100, 3: 100}),
                    pago=("credito", "egreso", {4: 300}),
                    intereses=("gastos_financieros", "egreso", {3: 10, 4: 10, 5: 10, 6: 10}), **extra)


def ejemplo(i=0):
    p = json.loads(Path(__file__).with_name("ejemplo.json").read_text(encoding="utf-8"))[i]
    for x in p["partidas"]:
        x["flujo"] = {c["mes"]: c for c in x["flujo"]}
    return p


def flujo(p, pid):
    x = next(x for x in p["partidas"] if x["id"] == pid)
    return {m: round(monto(c), 6) for m, c in sorted(x["flujo"].items()) if monto(c)}


def total(p, tipo, sentido):
    return sum(monto(c) for x in p["partidas"] if (x["tipo"], x["sentido"]) == (tipo, sentido)
               for c in x["flujo"].values())


class TestSimular(unittest.TestCase):
    def test_precio_a_mano(self):
        r = simular(con_credito(), precio_pct=-10)
        self.assertEqual(flujo(r["proyecto"], "ventas"), {1: 50, 4: 270, 6: 270})  # lo cobrado no cambia
        self.assertEqual((r["antes"]["ingresos"], r["despues"]["ingresos"]), (650, 590))
        # Egresos 300 de obra y 40 de intereses: 650/340 y 590/340
        self.assertEqual((r["antes"]["roi_pct"], r["despues"]["roi_pct"]), (91.2, 73.5))

    def test_mitad_de_velocidad_a_mano(self):
        r = simular(con_credito(), velocidad_pct=-50)
        # Lo del 2.º mes que viene (4) pasa al 3.º y 4.º; lo del 4.º (6), al 7.º y 8.º. El crédito, igual.
        self.assertEqual(flujo(r["proyecto"], "ventas"), {1: 50, 5: 150, 6: 150, 9: 150, 10: 150})
        self.assertEqual(flujo(r["proyecto"], "pago"), {5: 150, 6: 150})
        # Tasa de la proyección: 20 de intereses sobre 200 + 300 de deuda, 4 %. La deuda nueva es 300 en el 5 y 150 en el 6.
        self.assertEqual(flujo(r["proyecto"], "intereses"), {3: 10, 4: 10, 5: 12, 6: 6})
        # 150 al cerrar el mes 2, menos 38 de intereses
        self.assertEqual((r["despues"]["mes_peor"], r["despues"]["saldo_peor"]), (6, 112))

    def test_los_gastos_unicos_o_terminados_no_se_repiten(self):
        p = proyecto(500, 3, obra=("construccion", "egreso", {1: 100, 4: 100}), ventas=("ventas", "ingreso", {5: 300}),
                     pago=("credito", "egreso", {5: 100}), giros=("credito", "ingreso", {1: 100}),
                     comision=("gastos_financieros", "egreso", {1: 50}), cierre=("gastos_financieros", "egreso", {5: 7}),
                     oficina=("gastos_generales", "egreso", {1: 10, 2: 10}),
                     admin=("gastos_generales", "egreso", {3: 10, 4: 10, 5: 10}))
        r = simular(p, velocidad_pct=-50)
        queda = lambda k: flujo(r["proyecto"], k)
        self.assertEqual((queda("comision"), queda("cierre"), queda("oficina")), ({1: 50}, {5: 7}, {1: 10, 2: 10}))
        self.assertEqual(queda("admin"), {m: 10 for m in range(3, 8)})  # la última venta pasa del mes 5 al 7
        self.assertEqual(indicadores(r["proyecto"])["meses"][:3], indicadores(p)["meses"][:3])

    def test_un_gasto_unico_al_final_no_desaparece_al_acelerar(self):
        r = simular(con_credito(cierre=("gastos_financieros", "egreso", {6: 7})), velocidad_pct=100)
        self.assertEqual(flujo(r["proyecto"], "cierre"), {6: 7})

    def test_dos_comisiones_sueltas_no_son_intereses(self):
        # Apertura en el mes 3 y cierre en el 6, en la misma partida
        p = con_credito(comisiones=("gastos_financieros", "egreso", {3: 50, 6: 7}))
        for v in (-50, 10, 100):
            with self.subTest(v):
                n = simular(p, velocidad_pct=v)["proyecto"]
                self.assertEqual(flujo(n, "comisiones"), {3: 50, 6: 7})
                self.assertEqual(flujo(n, "intereses"), flujo(simular(con_credito(), velocidad_pct=v)["proyecto"], "intereses"))

    def trimestral(self, pagos):
        meses = lambda desde, hasta, v: {m: v for m in range(desde, hasta + 1)}
        return proyecto(500, obra=("construccion", "egreso", meses(1, 12, 100)), giros=("credito", "ingreso", meses(1, 12, 80)),
                        ventas=("ventas", "ingreso", meses(13, 18, 400)), pago=("credito", "egreso", meses(13, 18, 160)),
                        intereses=("gastos_financieros", "egreso", pagos))

    def test_los_intereses_cada_tres_meses_tambien_suben_al_vender_lento(self):
        p = self.trimestral({3: 5, 6: 10, 9: 15, 12: 20, 15: 10, 18: 5})
        r = simular(p, velocidad_pct=-50)
        # Tasa: 65 sobre 8.640 de deuda acumulada. Deuda nueva desde el mes 14: 960 * 11 hasta el 24, y 6.240 del 25 al 36
        # Quedan los pagos de los meses 3, 6, 9 y 12 (50), cuya deuda no cambió
        self.assertAlmostEqual(total(r["proyecto"], "gastos_financieros", "egreso"), 50 + 65 / 8640 * (960 * 11 + 6240), places=4)
        self.assertLess(r["despues"]["roi_pct"], r["antes"]["roi_pct"])
        self.assertFalse(any("En este proyecto" in s for s in r["supuestos"]))

    def test_avisa_si_trato_una_partida_como_comisiones(self):
        for pagos in ({3: 5, 12: 20}, {3: 5, 7: 5, 12: 20}, {2: 5, 4: 5, 9: 5, 15: 5}):
            p = self.trimestral(pagos)
            with self.subTest(pagos):
                r = simular(p, velocidad_pct=-50)
                self.assertEqual(flujo(r["proyecto"], "intereses"), pagos)
                aviso = [s for s in r["supuestos"] if "En este proyecto" in s]
                self.assertEqual(len(aviso), 1)
                self.assertIn("«intereses»", aviso[0])
                self.assertIn(aviso[0], venta_necesaria(p, 5)["supuestos"])
                self.assertEqual(simular(p, precio_pct=-5)["supuestos"], list(SUPUESTOS))  # ahí no influye

    def test_la_administracion_posterior_a_la_venta_no_deja_un_hueco(self):
        # Última venta en el mes 6 y administración hasta el 8. Al doble de velocidad se termina de vender en el 4.
        p = con_credito(admin=("gastos_generales", "egreso", {3: 10, 4: 10, 5: 10, 6: 10, 7: 2, 8: 3}))
        self.assertEqual(flujo(simular(p, velocidad_pct=100)["proyecto"], "admin"), {3: 10, 4: 10, 5: 2, 6: 3})

    def test_intereses_siguen_a_la_deuda(self):
        # 1 % mensual sobre la deuda al partir cada mes
        p = proyecto(0, 1, obra=("construccion", "egreso", {1: 100, 2: 100}), giros=("credito", "ingreso", {1: 100, 2: 100}),
                     ventas=("ventas", "ingreso", {3: 200, 5: 100}), pago=("credito", "egreso", {3: 200}),
                     intereses=("gastos_financieros", "egreso", {2: 1, 3: 2}))
        n = simular(p, velocidad_pct=-50)["proyecto"]
        self.assertEqual(flujo(n, "pago"), {4: 100, 5: 100})
        self.assertEqual(flujo(n, "intereses"), {2: 1, 3: 2, 4: 2, 5: 1})  # nada después, aunque se venda hasta el 9

    def test_sin_deuda_los_intereses_siguen_a_su_promedio(self):
        p = proyecto(obra=("construccion", "egreso", {1: 100}), ventas=("ventas", "ingreso", {2: 300}),
                     intereses=("gastos_financieros", "egreso", {1: 4, 2: 6}))
        self.assertEqual(flujo(simular(p, velocidad_pct=-50)["proyecto"], "intereses"), {1: 4, 2: 6, 3: 5, 4: 5})

    def con_iva(self):
        return proyecto(1000, 2, obra=("construccion", "egreso", {3: 100}), ventas=("ventas", "ingreso", {2: 119, 4: 1190, 6: 1190}),
                        iva=("iva", "egreso", {3: 19, 5: 100, 7: 190}))

    def test_iva_se_paga_el_mes_siguiente_a_la_venta(self):
        # El del mes 3 viene de una venta ya cerrada. El del 5 sigue a la venta del 4, que pasa a los meses 5 y 6.
        n = simular(self.con_iva(), velocidad_pct=-50)["proyecto"]
        self.assertEqual(flujo(n, "iva"), {3: 19, 6: 50, 7: 50, 10: 95, 11: 95})
        # Con el doble de velocidad se vende en los meses 3 y 4
        n = simular(self.con_iva(), velocidad_pct=100)["proyecto"]
        self.assertEqual(flujo(n, "ventas"), {2: 119, 3: 1190, 4: 1190})
        self.assertEqual(flujo(n, "iva"), {3: 19, 4: 100, 5: 190})

    def test_iva_cambia_con_el_precio(self):
        # 10 % menos son 238 menos de ventas, de los que 38 eran IVA: de 309 a 271. El 19 ya cerrado no cambia
        n = simular(self.con_iva(), precio_pct=-10)["proyecto"]
        self.assertAlmostEqual(total(n, "iva", "egreso"), 271)
        self.assertEqual(flujo(n, "iva")[3], 19)
        self.assertEqual(flujo(simular(self.con_iva(), precio_pct=-90)["proyecto"], "iva"), {3: 19})  # nunca negativo

    def test_doble_de_velocidad_no_escritura_antes_de_la_entrega(self):
        r = simular(con_credito(avisos=("publicidad", "egreso", {3: 5, 6: 5})), velocidad_pct=100)
        self.assertEqual(flujo(r["proyecto"], "ventas"), {1: 50, 4: 600})
        self.assertEqual(flujo(r["proyecto"], "pago"), {4: 300})
        self.assertEqual(flujo(r["proyecto"], "intereses"), {3: 10, 4: 10})
        self.assertEqual(flujo(r["proyecto"], "avisos"), {3: 5})

    def test_mas_rapido_reparte_entre_meses(self):
        p = proyecto(obra=("construccion", "egreso", {8: 100}), ventas=("ventas", "ingreso", {1: 40, 5: 100}))
        # El 5.º mes pasa a ocupar de 2 a 2,5: todo en el mes 3. Con 25 %, de 3,2 a 4: todo en el 4.
        # Con 60 %, de 2,5 a 3,125: 0,5 de 0,625 en el mes 3 y el resto en el 4.
        for v, queda in ((100, {3: 100}), (25, {4: 100}), (60, {3: 80, 4: 20})):
            self.assertEqual(flujo(simular(p, velocidad_pct=v)["proyecto"], "ventas"), {1: 40, **queda})

    def test_tasa_a_mano(self):
        # Deuda al partir: 200 en el mes 3, 300 en el 4 y 0 después. 12 puntos al año son 1 % al mes.
        r = simular(con_credito(), tasa_puntos=12)
        self.assertEqual(flujo(r["proyecto"], "intereses"), {3: 12, 4: 13, 5: 10, 6: 10})
        # Más lento se debe más tiempo: 300 en los meses 4 y 5, y 150 en el 6
        r = simular(con_credito(), velocidad_pct=-50, tasa_puntos=12)
        self.assertEqual(flujo(r["proyecto"], "intereses"), {3: 12, 4: 13, 5: 15, 6: 7.5})

    def test_tasa_sin_partida_de_intereses_y_sin_bajar_de_cero(self):
        p = con_credito()
        p["partidas"] = [x for x in p["partidas"] if x["id"] != "intereses"]
        self.assertEqual(flujo(simular(p, tasa_puntos=12)["proyecto"], "intereses_tasa"), {3: 2, 4: 3})
        self.assertEqual(flujo(simular(p, tasa_puntos=-12)["proyecto"], "intereses_tasa"), {})
        p = con_credito(); p["partidas"][-1]["flujo"][3]["proyectado"] = 1
        self.assertEqual(flujo(simular(p, tasa_puntos=-12)["proyecto"], "intereses"), {4: 7, 5: 10, 6: 10})

    def test_sin_cambios_no_cambia_nada(self):
        for p in (con_credito(), ejemplo()):
            r = simular(p)
            self.assertEqual(r["proyecto"], p)
            self.assertEqual(r["antes"], r["despues"])

    def test_propiedades_en_el_ejemplo(self):
        p = ejemplo(); copia, hoy = copy.deepcopy(p), p["mes_actual"]
        antes = indicadores(p)
        for v in (-60, -30, -7, 3, 16, 50, 400):
            with self.subTest(velocidad=v):
                n = simular(p, velocidad_pct=v)["proyecto"]
                for tipo, sentido in (("ventas", "ingreso"), ("credito", "ingreso"), ("credito", "egreso"),
                                      ("construccion", "egreso")):
                    self.assertAlmostEqual(total(n, tipo, sentido), total(p, tipo, sentido), places=6)
                n = simular(p, precio_pct=-8, velocidad_pct=v, tasa_puntos=1)["proyecto"]
                self.assertEqual(indicadores(n)["meses"][:hoy], antes["meses"][:hoy])
                # El crédito nunca se paga antes de escriturar
                self.assertGreaterEqual(min(flujo(n, "pago_credito")), min(flujo(n, "escrituras")))
        self.assertEqual(p, copia)

    def test_vender_mas_lento_baja_la_tir_y_mas_rapido_la_sube(self):
        tir = [simular(ejemplo(), velocidad_pct=v)["despues"]["tir_anual_pct"] for v in (-50, -20, 0, 10, 50, 100)]
        self.assertNotIn(None, tir)
        self.assertEqual(tir, sorted(tir))

    def test_entradas_invalidas(self):
        p = con_credito()
        for malo in ({"precio_pct": -100}, {"velocidad_pct": -100}, {"tasa_puntos": float("nan")},
                     {"precio_pct": "5"}, {"precio_pct": True}, {"velocidad_pct": float("inf")}):
            with self.subTest(malo), self.assertRaises(ValueError):
                simular(p, **malo)
        with self.assertRaises(ValueError):
            simular(ejemplo(1))  # constructora
        with self.assertRaisesRegex(ValueError, "No quedan ventas"):
            simular({**p, "mes_actual": 6}, precio_pct=5)
        with self.assertRaisesRegex(ValueError, "entrega"):
            simular(proyecto(v=("ventas", "ingreso", {3: 10})), velocidad_pct=10)


class TestPrecio(unittest.TestCase):
    def test_tabla(self):
        t = tabla_precio(con_credito())
        filas = t["filas"]
        self.assertTrue(t["supuestos"])
        self.assertEqual([f["precio_pct"] for f in filas], list(PASOS_PRECIO))
        self.assertEqual([f["ingresos"] for f in filas], [560, 590, 620, 650, 680, 710, 740])  # 50 + 600 * precio

    def simple(self):
        # -100 en el mes 1. Entrega en el mes 2, pero la venta está prevista para el 13: TIR de 21 % anual.
        return proyecto(100, obra=("construccion", "egreso", {1: 99, 2: 1}), ventas=("ventas", "ingreso", {13: 121}))

    def test_velocidad_necesaria_es_la_minima(self):
        p = self.simple()
        r = venta_necesaria(p, 5)
        self.assertTrue(r["compensa"])
        tir = lambda v: simular(p, precio_pct=-5, velocidad_pct=v)["despues"]["tir_anual_pct"]
        self.assertGreaterEqual(tir(r["velocidad_pct"]), r["hoy"]["tir_anual_pct"])
        self.assertLess(tir(r["velocidad_pct"] - 1), r["hoy"]["tir_anual_pct"])
        # A mano: 121 * 0,95 = 114,95; rinde 1,21 anual en ln(1,1495)/ln(1,21) = 8,8 meses (cerca del mes 9,7)
        self.assertTrue(28 <= r["velocidad_pct"] <= 38, r["velocidad_pct"])

    def test_una_rebaja_chica_no_sale_gratis(self):
        r = venta_necesaria(ejemplo(), 0.01)
        self.assertGreaterEqual(r["velocidad_pct"], 1)
        self.assertIn("más rápido", r["mensaje"])

    def test_responde_con_iva_al_final(self):
        # Vende en el mes 13 y paga IVA en el 14: la caja cambia de signo dos veces, pero la TIR es única
        p = proyecto(100, obra=("construccion", "egreso", {1: 99, 2: 1}), ventas=("ventas", "ingreso", {13: 140}),
                     iva=("iva", "egreso", {14: 10}))
        self.assertIsNotNone(semaforo(p, 0)["tir_anual_pct"])
        self.assertTrue(venta_necesaria(p, 2)["compensa"])

    def test_ninguna_velocidad_compensa(self):
        r = venta_necesaria(self.simple(), 30)  # 84,7 no alcanza a pagar los 100
        self.assertIs(r["compensa"], False)
        self.assertIsNone(r["velocidad_pct"])
        self.assertIn("no conviene", r["mensaje"])
        self.assertIs(venta_necesaria(ejemplo(), 10)["compensa"], False)

    def test_sin_tir_no_responde(self):
        p = proyecto(obra=("construccion", "egreso", {2: 10}), ventas=("ventas", "ingreso", {1: 50, 3: 50}))
        r = venta_necesaria(p, 5)
        self.assertIsNone(r["compensa"])
        self.assertIn("No se puede responder", r["mensaje"])

    def test_rebaja_invalida(self):
        for malo in (0, -5, 100, None):
            with self.subTest(malo), self.assertRaises(ValueError):
                venta_necesaria(self.simple(), malo)


class TestSemaforo(unittest.TestCase):
    def colores(self, p, umbral=10):
        s = semaforo(p, umbral)
        return s["color"], {m["regla"]: m["color"] for m in s["motivos"]}

    def caso(self, venta=150, interes=10, caja=200):
        return proyecto(caja, obra=("construccion", "egreso", {1: 100}), ventas=("ventas", "ingreso", {13: venta}),
                        intereses=("gastos_financieros", "egreso", {2: interes}))

    def test_cada_regla(self):
        self.assertEqual(self.colores(self.caso()), ("verde", {}))  # interés 10 de un margen de 50: 20 %
        self.assertEqual(self.colores(self.caso(caja=105)), ("rojo", {"caja": "rojo"}))
        self.assertEqual(self.colores(self.caso(), 60), ("amarillo", {"tir": "amarillo"}))
        self.assertEqual(self.colores(self.caso(interes=20)), ("amarillo", {"intereses": "amarillo"}))  # 40 %
        self.assertEqual(self.colores(self.caso(venta=105)), ("rojo", {"tir": "rojo", "intereses": "rojo"}))
        self.assertEqual(self.colores(self.caso(venta=90)), ("rojo", {"tir": "rojo", "intereses": "rojo"}))

    def test_borde_de_intereses(self):
        self.assertEqual(self.colores(self.caso(interes=15))[0], "verde")  # 30 % justo no pasa el límite

    def test_tir_none(self):
        p = proyecto(obra=("construccion", "egreso", {2: 10}), ventas=("ventas", "ingreso", {1: 50, 3: 50}))
        self.assertEqual(self.colores(p), ("amarillo", {"tir": "amarillo"}))

    def test_umbral_invalido(self):
        for malo in (None, -1, "10", float("nan")):
            with self.subTest(malo), self.assertRaises(ValueError):
                semaforo(self.caso(), malo)


if __name__ == "__main__":
    unittest.main()
