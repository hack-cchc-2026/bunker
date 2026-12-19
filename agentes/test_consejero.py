"""Usa Postgres con proyectos propios que se borran al final. No llama al modelo."""
import unittest
from datetime import date
from unittest.mock import patch

import acciones
import cierre
import consejero
import datos
import memoria
import mercado
import redactor

C, K = "prueba-consejero", "prueba-consejero-contratista"
EV = {"dias_pactados": 30, "dias_pago": 60}  # 30 días más: un mes completo, fácil de calcular a mano


def obra(id, rol, caja, partidas):
    return {"id": id, "nombre": "Obra de prueba", "rol": rol, "mes_inicio": "2026-11-01", "mes_actual": 1,
            "caja_inicial": caja, "nota": None, "supuestos": [],
            "partidas": [{"id": i, "nombre": i, "sentido": s, "tipo": t, "flujo": [
                {"mes": m, "proyectado": v, "real": v if m == 1 else None} for m in range(1, 7)]} for i, s, t, v in partidas]}


def constructora():
    # Cierra el mes 1 con 60 + 20 = 80 y gana 20 al mes. Un mes sin cobrar: 80 - 100 = -20.
    return obra(C, "constructora", 60, [("ep", "ingreso", "estado_pago", 120), ("mat", "egreso", "materiales", 60),
                                       ("sueldos", "egreso", "mano_obra", 40)])


def contratista(caja=10):
    # Vive al día: dos semanas sin cobrar lo dejan en 10 - 25 = -15.
    return obra(K, "contratista", caja, [("ep", "ingreso", "estado_pago", 50), ("sueldos", "egreso", "mano_obra", 50)])


def en_memoria(p):
    return {**p, "partidas": [{**x, "flujo": {c["mes"]: dict(c) for c in x["flujo"]}} for x in p["partidas"]]}


class TestAcciones(unittest.TestCase):
    def comparar(self, caja=10, **k):
        r = acciones.comparar(en_memoria(constructora()), EV, en_memoria(contratista(caja)), **k)
        return r, {o["id"]: o for o in r["opciones"]}

    def test_sin_actuar_a_mano(self):
        r, _ = self.comparar()
        self.assertEqual((r["sin_actuar"]["sin_caja"], r["sin_actuar"]["saldo_peor"]), ("diciembre de 2026", -20))

    def test_calendario_es_el_plazo_mas_largo_que_aguanta(self):
        # A 45 días cobra la mitad del mes: 80 + 60 - 100 = 40. A 60 queda en -20.
        r, o = self.comparar()
        self.assertEqual((o["calendario"]["datos"]["dias_pago"], o["calendario"]["constructora"]["saldo_peor"]), (45, 40))
        self.assertEqual(r["recomendada"], "calendario")

    def test_calendario_dice_que_pasa_si_el_pago_llega_entero(self):
        # A 45 días la cuenta reparte el cobro. Entero en el segundo mes, diciembre no cobra nada: 80 - 100 = -20.
        _, o = self.comparar()
        self.assertEqual(o["calendario"]["entero"], {"saldo_peor": -20, "mes_peor": "diciembre de 2026", "sin_caja": "diciembre de 2026"})
        self.assertIsNone(o["linea"]["entero"])
        p = en_memoria(constructora())
        self.assertIsNone(acciones.si_llega_entero(p, EV, 30))  # mes completo: no hay nada repartido
        self.assertIsNone(acciones.si_llega_entero({**p, "caja_inicial": 100}, EV, 45)["sin_caja"])

    def test_traspaso_salva_a_una_y_quiebra_al_otro(self):
        # Una semana de materiales es 15: 80 - 100 + 15 = -5, no alcanza. Con dos: 10, y el contratista 10 - 25 = -15
        _, o = self.comparar()
        t = o["traspaso"]
        self.assertEqual((t["datos"]["semanas"], t["constructora"]["saldo_peor"], t["contratista"]["saldo_peor"]), (2, 10, -15))
        self.assertFalse(t["sirve"])
        self.assertEqual(t["por_que_no"], ["el contratista queda sin caja en diciembre de 2026"])
        self.assertTrue(self.comparar(caja=100)[1]["traspaso"]["sirve"])

    def test_si_ningun_traspaso_alcanza_usa_todo_el_atraso(self):
        # Sin cobrar y sin pagar materiales un mes: 80 - 40 = 40. Con caja inicial 0 parte en 20 y queda en -20.
        p = en_memoria({**constructora(), "caja_inicial": 0})
        t = next(o for o in acciones.comparar(p, EV, en_memoria(contratista(100)))["opciones"] if o["id"] == "traspaso")
        self.assertEqual((t["datos"]["semanas"], t["constructora"]["saldo_peor"]), (4, -20))
        self.assertIn("constructora", t["por_que_no"][0])

    def test_traspaso_sin_datos_del_contratista_no_se_recomienda(self):
        r = acciones.comparar(en_memoria(constructora()), EV, descartadas=["calendario", "linea"])
        self.assertIsNone(r["recomendada"])

    def test_linea_a_mano(self):
        # Gira 20 en el mes 2; el mes 3 paga 0,2 de interés y devuelve 19,8; el 4, 0,002 y lo demás.
        r, o = self.comparar(descartadas=["calendario"], parametros={"tasa_linea_mensual_pct": 1})
        self.assertEqual((o["linea"]["datos"]["monto"], o["linea"]["costo"], o["linea"]["datos"]["deuda_final"]), (20, 0.2, 0))
        self.assertEqual(r["recomendada"], "linea")

    def test_compra_anticipada_ahorra_pero_gasta_caja(self):
        _, o = self.comparar(parametros={"compra_partida": "mat", "compra_alza_anual_pct": 12, "compra_meses": 1})
        x = o["compra"]
        self.assertAlmostEqual(x["datos"]["ahorro"], 60 - 60 / 1.12 ** (1 / 12), delta=.05)
        self.assertLess(x["constructora"]["saldo_peor"], -20)
        self.assertFalse(x["sirve"])

    def test_no_hunde_mas_a_un_contratista_ya_en_rojo(self):
        r, o = self.comparar(caja=-100, descartadas=["calendario"])
        self.assertFalse(o["traspaso"]["sirve"])
        self.assertEqual(r["recomendada"], "linea")

    def test_la_linea_pide_tambien_para_los_intereses(self):
        # Dos meses sin cobrar, 10 % al mes: -20 el mes 2, -120 el 3, más 2 de interés
        ev = {"dias_pactados": 30, "dias_pago": 90}
        o = next(o for o in acciones.comparar(en_memoria(constructora()), ev, parametros={"tasa_linea_mensual_pct": 10})["opciones"]
                 if o["id"] == "linea")
        self.assertEqual(o["datos"]["monto"], 122)

    def test_dos_lineas_no_se_pisan(self):
        p = acciones.con_linea(acciones.atrasar_cobros(en_memoria(constructora()), 4), 1)[0]
        p = acciones.con_linea(acciones.atrasar_cobros(p, 4), 1)[0]
        ids = [x["id"] for x in p["partidas"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("linea_giro_2", ids)

    def test_entradas_malas_avisan(self):
        k = en_memoria(contratista())
        k["mes_actual"] = 6
        for otro, par in ((k, {}), (None, {"compra_partida": "sueldos"}), (None, {"compra_partida": "nada"})):
            with self.assertRaises(ValueError):
                acciones.comparar(en_memoria(constructora()), EV, otro, par)

    def test_no_modifica_el_proyecto(self):
        p = en_memoria(constructora())
        acciones.comparar(p, EV, en_memoria(contratista()), {"compra_partida": "mat"})
        self.assertEqual(p, en_memoria(constructora()))

    def test_advierte_si_el_contratista_ya_estaba_sin_caja(self):
        texto = lambda caja: consejero.resumen({"comparacion": self.comparar(caja)[0], "evento": EV, "descartadas": []}, "la obra")
        self.assertIn("Ojo: el contratista ya estaba sin caja y sigue así desde diciembre de 2026.", texto(-5))
        self.assertNotIn("Ojo", texto(10))

    def test_sin_costo_es_solo_para_cero(self):
        # La línea de 20 cuesta 0,2 (ver test_linea_a_mano): no puede decir que es gratis.
        r, o = self.comparar(descartadas=["calendario"], parametros={"tasa_linea_mensual_pct": 1})
        texto = lambda: consejero.resumen({"comparacion": r, "evento": EV, "descartadas": []}, "la obra")
        for costo, dice in ((o["linea"]["costo"], "Cuesta menos de $1 millón."), (0, "No tiene costo financiero."), (15, "Cuesta $15 millones.")):
            o["linea"]["costo"] = costo
            self.assertIn(dice, texto())


class TestRedactor(unittest.TestCase):
    def test_mensaje_solo_con_casilleros(self):
        base, d = "Pago de {obra} a {dias} días.", {"obra": "Torre 2", "dias": 51}
        for texto, por in (("Por {obra}, proponemos pagar a {dias} días.", "modelo"), ("Por {obra}, a 40 días, {dias}.", "plantilla"),
                           ("Por {obra}, pronto.", "plantilla"), ("{obra} {dias} {otro}", "plantilla"),
                           ("{obra} {dias}: no tenemos caja.", "plantilla"), ("{obra} {dias} o dos semanas", "plantilla"),
                           ("{obra} {dias} o sesenta", "plantilla"), ("{obra} {dias}, menos doscientos", "plantilla"),
                           ("{obra} {dias}, sin plata para sueldos", "plantilla"), ("A {dias} días por {obra}", "plantilla")):
            with patch.object(redactor, "pedir_mensaje", return_value=texto):
                self.assertEqual(redactor.mensaje(base, "x", d)[1], por, texto)


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestConsejero(unittest.TestCase):
    def setUp(self):
        with datos.conectar() as con:
            datos.cargar(con, [constructora(), contratista()])
        self.addCleanup(self.limpiar)
        p = patch.object(redactor, "pedir_mensaje", side_effect=TimeoutError("sin modelo"))
        p.start()
        self.addCleanup(p.stop)
        ctx = memoria.abrir()
        self.grafo = consejero.construir(ctx.__enter__())
        self.addCleanup(ctx.__exit__, None, None, None)

    def limpiar(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id in (%s, %s)", (C, K))
            for t in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                con.execute(f"delete from bunker_grafo.{t} where thread_id like %s", (f"consejero:{C}:%",))

    def aviso(self, id):
        with datos.conectar() as con:
            return con.execute("select * from bunker.avisos where id = %s", (id,)).fetchone()

    def caja(self):
        with datos.conectar() as con:
            return cierre.indicadores(datos.leer(con, C))

    def pedir(self, dias=60):
        return consejero.aconsejar(self.grafo, C, dias, contratista=K)

    def test_aprobar_no_cambia_la_caja_hasta_que_aceptan(self):
        antes, a = self.caja(), self.pedir()
        self.assertEqual((a["resultado"], a["recomendada"]), ("pendiente", "calendario"))
        r = consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        self.assertIn("45 días", r["mensaje"])
        self.assertEqual(self.caja(), antes)
        with memoria.abrir() as m:  # como tras reiniciar el servicio
            self.assertEqual(consejero.responder(consejero.construir(m), a["aviso"], True, "Ana")["resultado"], "aplicado")
        self.assertEqual(self.caja()["saldo_peor"], 40)
        self.assertEqual(self.caja()["saldo_final"], antes["saldo_final"])  # cambia la fecha, no la plata
        self.assertEqual(self.aviso(a["aviso"])["propuesta"]["respuesta"]["persona"], "Ana")
        with self.assertRaises(ValueError):  # 45 ya es el plazo vigente: no se cuenta dos veces
            self.pedir(45)

    def test_si_se_aprueba_un_dolar_nuevo_el_consejo_anterior_ya_no_vale(self):
        hoy = date.today().isoformat()
        with datos.conectar() as con:
            con.execute("insert into bunker.supuestos (proyecto, id, nombre, unidad, valor, fecha, fuente) "
                        "values (%s, 'dolar', 'Dólar', 'CLP', 1000, %s, 'Inventado')", (C, hoy))
        a = self.pedir()
        with patch.object(mercado, "leer_fuentes", lambda: {"dolar": ((1050, hoy), None)}):
            m = mercado.proponer(C)
        with datos.conectar() as con:
            self.assertTrue(consejero.vigente(con, self.aviso(a["aviso"])))  # proponer no cambia la caja
        mercado.decidir(m["id"], "aprobado", "Ana")
        with datos.conectar() as con:
            self.assertFalse(consejero.vigente(con, self.aviso(a["aviso"])))
        with self.assertRaises(consejero.Conflicto):
            consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        b = self.pedir()  # el nuevo parte de los costos al día
        self.assertNotEqual(self.aviso(b["aviso"])["propuesta"]["sin_actuar"], self.aviso(a["aviso"])["propuesta"]["sin_actuar"])

    def test_si_no_aceptan_propone_otra(self):
        a = self.pedir()
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        r = consejero.responder(self.grafo, a["aviso"], False, "Ana", "La inmobiliaria no puede")
        self.assertEqual(r["recomendada"], "linea")
        self.assertIn("No aceptaron", self.aviso(r["aviso_nuevo"])["mensaje"])
        consejero.decidir(self.grafo, r["aviso_nuevo"], "aprobado", "Ana")
        consejero.responder(self.grafo, r["aviso_nuevo"], True, "Ana")
        self.assertIsNone(self.caja()["mes_sin_caja"])

    def test_si_no_aceptan_y_la_caja_ya_alcanza_el_caso_termina(self):
        a = self.pedir()
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        with datos.conectar() as con:
            con.execute("update bunker.proyectos set caja_inicial = caja_inicial + 1000 where id = %s", (C,))
        r = consejero.responder(self.grafo, a["aviso"], False, "Ana")
        self.assertEqual((r["resultado"], r["aviso_nuevo"]), ("sin_problema", None))
        p = self.aviso(a["aviso"])["propuesta"]
        self.assertEqual((p["seguimiento"], p["respuesta"]["acepta"]), ("reemplazado", False))
        with datos.conectar() as con:  # como si se hubiera cortado justo antes de cerrarlo: repetir el «no» lo termina
            con.execute("update bunker.avisos set propuesta = propuesta || '{\"seguimiento\": \"no_aceptado\"}' where id = %s", (a["aviso"],))
        consejero.responder(self.grafo, a["aviso"], False, "Ana")
        self.assertEqual(self.aviso(a["aviso"])["propuesta"]["seguimiento"], "reemplazado")

    def test_una_pantalla_vieja_no_anula_lo_aprobado(self):
        pedir = lambda visto: consejero.aconsejar(self.grafo, C, 60, contratista=K, visto=visto)
        a = pedir("")["aviso"]
        consejero.decidir(self.grafo, a, "aprobado", "Ana")
        for viejo in ("", f"{a} espera_decision"):
            with self.assertRaises(consejero.Conflicto):
                pedir(viejo)
        self.assertEqual(self.aviso(a)["propuesta"]["seguimiento"], "espera_respuesta")
        nuevo = pedir(f"{a} espera_respuesta")["aviso"]
        self.assertNotEqual(nuevo, a)
        consejero.decidir(self.grafo, nuevo, "aprobado", "Ana")
        with datos.conectar() as con:  # el viejo había quedado con un «no» a medias
            con.execute("update bunker.avisos set propuesta = propuesta || '{\"seguimiento\": \"no_aceptado\"}' where id = %s", (a,))
        with self.assertRaisesRegex(consejero.Conflicto, "más nuevo"):
            consejero.responder(self.grafo, a, False, "Ana")
        self.assertEqual(self.aviso(nuevo)["propuesta"]["seguimiento"], "espera_respuesta")

    def test_una_linea_sobre_el_maximo_legal_no_se_puede_aprobar(self):
        with datos.conectar() as con:  # la misma obra, mil veces más grande: la línea pasa de 5.000 UF
            con.execute("update bunker.proyectos set caja_inicial = caja_inicial * 1000 where id = %s", (C,))
            con.execute("update bunker.flujo set proyectado = proyectado * 1000, real = real * 1000 where proyecto = %s", (C,))
        def pedir(tasa):
            return consejero.aconsejar(self.grafo, C, 60, parametros={"tasa_linea_mensual_pct": tasa})
        a = pedir(1.5)
        with self.assertRaisesRegex(ValueError, "máximo legal"):
            consejero.decidir(self.grafo, a["aviso"], "editado", "Ana", opcion="linea")
        self.assertEqual(self.aviso(a["aviso"])["estado"], "pendiente")  # sigue abierto: se puede elegir otra
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        r = consejero.responder(self.grafo, a["aviso"], False, "Ana")
        texto = self.aviso(r["aviso_nuevo"])["mensaje"]
        self.assertIn("a esta tasa supera el máximo legal", texto)
        self.assertNotIn("combinar", texto)
        a = pedir(0.8)
        self.assertEqual(consejero.decidir(self.grafo, a["aviso"], "editado", "Ana", opcion="linea")["opcion"], "linea")

    def test_editar_con_otra_opcion_y_con_otro_mensaje(self):
        a = self.pedir()
        r = consejero.decidir(self.grafo, a["aviso"], "editado", "Ana", opcion="linea")
        self.assertEqual((r["opcion"], "línea de crédito" in r["mensaje"]), ("linea", True))
        a = self.pedir()
        r = consejero.decidir(self.grafo, a["aviso"], "editado", "Ana", mensaje="Hola, conversemos.")
        self.assertEqual((r["opcion"], r["mensaje"], r["redactado_por"]), ("calendario", "Hola, conversemos.", "persona"))

    def test_rechazar_cierra_y_pide_motivo(self):
        a = self.pedir()
        with self.assertRaises(ValueError):
            consejero.decidir(self.grafo, a["aviso"], "rechazado", "Ana")
        consejero.decidir(self.grafo, a["aviso"], "rechazado", "Ana", "Ya lo conversamos")
        with self.assertRaises(consejero.Conflicto):
            consejero.responder(self.grafo, a["aviso"], True, "Ana")

    def test_si_la_caja_cambio_no_se_aprueba(self):
        a = self.pedir()
        with datos.conectar() as con:
            con.execute("update bunker.proyectos set caja_inicial = 61 where id = %s", (C,))
        with self.assertRaises(consejero.Conflicto):
            consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")

    def test_vigente_dice_si_la_caja_cambio(self):
        a = self.pedir()
        with datos.conectar() as con:
            self.assertIs(consejero.vigente(con, self.aviso(a["aviso"])), True)
            con.execute("update bunker.proyectos set caja_inicial = 61 where id = %s", (C,))
            self.assertIs(consejero.vigente(con, self.aviso(a["aviso"])), False)
        consejero.decidir(self.grafo, a["aviso"], "rechazado", "Ana", "No sirve")
        with datos.conectar() as con:  # rechazado, se sigue comparando: la alerta queda a la vista
            self.assertIs(consejero.vigente(con, self.aviso(a["aviso"])), False)

    def test_si_con_otro_plazo_alcanza_el_rechazo_anterior_ya_no_alerta(self):
        a = self.pedir()
        consejero.decidir(self.grafo, a["aviso"], "rechazado", "Ana", "No sirve")
        self.assertEqual(self.pedir(31)["resultado"], "sin_problema")
        a = self.aviso(a["aviso"])
        self.assertEqual((a["propuesta"]["seguimiento"], a["estado"], a["decidido_por"], a["motivo"]), ("reemplazado", "rechazado", "Ana", "No sirve"))
        with datos.conectar() as con:
            self.assertIsNone(consejero.vigente(con, a))

    def test_el_mensaje_reparte_el_plazo_segun_la_ley(self):
        m = self.aviso(self.pedir()["aviso"])["propuesta"]["mensaje"]
        self.assertIn("a 45 días como máximo desde que presentamos cada estado de pago: hasta 15 para aprobarlo y 30 desde", m)
        e = {"evento": {"dias_pago": 60}, "comparacion": {"opciones": [{"id": "calendario", "datos": {"dias_pago": 30}}]}}
        self.assertIn("a 30 días como máximo. ¿Podemos", consejero._escribir(e, "calendario", "Torre")[0])

    def test_una_propuesta_nueva_reemplaza_la_pendiente(self):
        a, b = self.pedir(), self.pedir(75)
        self.assertEqual(self.aviso(a["aviso"])["decidido_por"], "sistema")
        with self.assertRaises(consejero.Conflicto):
            consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        self.assertEqual(self.aviso(b["aviso"])["estado"], "pendiente")

    def test_si_falla_al_aplicar_vale_la_respuesta_nueva(self):
        a, antes = self.pedir(), self.caja()
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        with patch.object(consejero, "_aplicar", side_effect=OSError("se cortó")), self.assertRaises(OSError):
            consejero.responder(self.grafo, a["aviso"], True, "Ana")
        self.assertEqual(consejero.responder(self.grafo, a["aviso"], False, "Ana")["recomendada"], "linea")
        self.assertEqual(self.caja(), antes)

    def test_si_falla_al_anotar_la_decision_se_puede_repetir(self):
        a = self.pedir()
        with patch.object(consejero, "Jsonb", side_effect=OSError("se cortó")), self.assertRaises(OSError):
            consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        consejero.decidir(self.grafo, a["aviso"], "rechazado", "Luis", "Mejor no")
        self.assertEqual((self.aviso(a["aviso"])["estado"], self.aviso(a["aviso"])["decidido_por"]), ("rechazado", "Luis"))

    def test_si_falla_al_proponer_lo_que_sigue_se_puede_repetir(self):
        a = self.pedir()
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        with patch.object(acciones, "comparar", side_effect=OSError("se cortó")), self.assertRaises(OSError):
            consejero.responder(self.grafo, a["aviso"], False, "Ana")
        self.assertEqual(consejero.responder(self.grafo, a["aviso"], False, "Ana")["recomendada"], "linea")

    def test_un_segundo_atraso_da_lo_mismo_que_uno_solo(self):
        directo = self.aviso(self.pedir(60)["aviso"])["propuesta"]["sin_actuar"]["meses"]
        a = self.pedir(60)
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        consejero.responder(self.grafo, a["aviso"], True, "Ana")  # queda a 45
        b = self.aviso(self.pedir(60)["aviso"])
        self.assertIn("en vez de 45", b["mensaje"])
        self.assertEqual(b["propuesta"]["sin_actuar"]["meses"], directo)
        self.assertEqual(b["propuesta"]["antes"]["saldo_peor"], 40)

    def test_lo_guardado_es_lo_que_se_mostro_al_encadenar(self):
        for dias in (60, 90):
            a = self.pedir(dias)
            consejero.decidir(self.grafo, a["aviso"], "editado", "Ana", opcion="linea")
            consejero.responder(self.grafo, a["aviso"], True, "Ana")
            visto = next(o for o in self.aviso(a["aviso"])["propuesta"]["opciones"] if o["id"] == "linea")
            self.assertEqual([m["saldo"] for m in self.caja()["meses"]], [m["saldo"] for m in visto["constructora"]["meses"]])

    def test_un_solo_consejo_vivo(self):
        a = self.pedir()
        consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")
        self.pedir(90)
        self.assertEqual(self.aviso(a["aviso"])["propuesta"]["seguimiento"], "reemplazado")
        with self.assertRaises(consejero.Conflicto):
            consejero.responder(self.grafo, a["aviso"], True, "Ana")

    def test_corregir_el_plazo_cierra_lo_pendiente(self):
        a = self.pedir(60)
        self.pedir(45)
        self.assertEqual(self.aviso(a["aviso"])["estado"], "rechazado")

    def test_si_cambio_el_contratista_no_se_aprueba(self):
        a = self.pedir()
        with datos.conectar() as con:
            con.execute("update bunker.proyectos set caja_inicial = 0 where id = %s", (K,))
        with self.assertRaises(consejero.Conflicto):
            consejero.decidir(self.grafo, a["aviso"], "aprobado", "Ana")

    def test_si_la_caja_aguanta_no_molesta(self):
        self.assertEqual(self.pedir(45), {"proyecto": C, "resultado": "sin_problema", "aviso": None, "recomendada": None})


if __name__ == "__main__":
    unittest.main()
