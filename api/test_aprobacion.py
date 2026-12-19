"""Necesita Postgres. Usa un proyecto propio y lo borra al terminar."""
import unittest

import aprobacion
import datos
from cierre import indicadores

ID = "prueba-aprobacion"


def flujo(d):
    return [{"mes": m, "proyectado": v, "real": None} for m, v in d.items()]


PROYECTO = {"id": ID, "nombre": "Prueba", "rol": "constructora", "mes_inicio": "2026-12-01", "mes_actual": 0,
            "caja_inicial": 100, "nota": "Prueba automática", "supuestos": [], "partidas": [
                {"id": "obra", "nombre": "Obra", "sentido": "egreso", "tipo": "materiales", "flujo": flujo({1: 100, 2: 100, 3: 300})},
                {"id": "cobro", "nombre": "Cobro", "sentido": "ingreso", "tipo": "estado_pago", "flujo": flujo({1: 50, 3: 600})}]}
REALES = {"obra": 60, "cobro": 50}


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestAprobacion(unittest.TestCase):
    def setUp(self):
        with datos.conectar() as con:
            datos.cargar(con, [PROYECTO])

    def tearDown(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = %s", (ID,))

    def leer(self):
        with datos.conectar() as con:
            return datos.leer(con, ID)

    def obra(self):
        return {m: c["proyectado"] for m, c in next(x for x in self.leer()["partidas"] if x["id"] == "obra")["flujo"].items()}

    def test_proponer_no_cambia_la_proyeccion(self):
        antes = self.leer()
        self.assertEqual(aprobacion.proponer(ID, REALES)["estado"], "pendiente")
        self.assertEqual(self.leer(), antes)

    def test_aprobar_guarda_el_mes_y_lo_mostrado(self):
        a = aprobacion.proponer(ID, REALES)
        r = aprobacion.decidir(a["id"], "aprobado", "Ana")
        p = self.leer()
        self.assertEqual((p["mes_actual"], r["decidido_por"]), (1, "Ana"))
        self.assertEqual(self.obra(), {1: 100, 2: 110, 3: 330})
        self.assertEqual(aprobacion._plano(indicadores(p)), a["propuesta"]["despues"])
        self.assertEqual([x["flujo"][2]["original"] for x in p["partidas"] if x["id"] == "obra"], [100])

    def test_editar_usa_la_regla_de_la_persona(self):
        a = aprobacion.proponer(ID, REALES)
        aprobacion.decidir(a["id"], "editado", "Ana", "Es un ahorro", {"obra": "quitar"})
        self.assertEqual(self.obra(), {1: 100, 2: 100, 3: 300})

    def test_rechazar_exige_motivo_y_no_cambia_nada(self):
        a, antes = aprobacion.proponer(ID, REALES), self.leer()
        with self.assertRaises(ValueError):
            aprobacion.decidir(a["id"], "rechazado", "Ana")
        aprobacion.decidir(a["id"], "rechazado", "Ana", "Faltan facturas")
        self.assertEqual(self.leer(), antes)

    def test_no_se_decide_dos_veces(self):
        a = aprobacion.proponer(ID, REALES)
        aprobacion.decidir(a["id"], "aprobado", "Ana")
        with self.assertRaises(aprobacion.Conflicto):
            aprobacion.decidir(a["id"], "aprobado", "Beto")
        self.assertEqual(self.leer()["mes_actual"], 1)

    def test_propuesta_reemplazada_no_se_puede_aprobar(self):
        vieja = aprobacion.proponer(ID, REALES)
        aprobacion.proponer(ID, {"obra": 90, "cobro": 50})
        with self.assertRaises(aprobacion.Conflicto):
            aprobacion.decidir(vieja["id"], "aprobado", "Ana")

    def test_si_cambio_la_proyeccion_hay_que_proponer_de_nuevo(self):
        a = aprobacion.proponer(ID, REALES)
        with datos.conectar() as con:
            con.execute("update bunker.flujo set proyectado = 500 where proyecto = %s and partida = 'obra' and mes = 3", (ID,))
        with self.assertRaises(aprobacion.Conflicto):
            aprobacion.decidir(a["id"], "aprobado", "Ana")
        self.assertEqual(self.leer()["mes_actual"], 0)

    def test_tres_cierres_seguidos(self):
        for reales in (REALES, {"obra": 110}, {"obra": 330, "cobro": 600}):
            aprobacion.decidir(aprobacion.proponer(ID, reales)["id"], "aprobado", "Ana")
        self.assertEqual(indicadores(self.leer())["saldo_final"], 250)
        self.assertEqual(len(aprobacion.historial(ID)), 3)


if __name__ == "__main__":
    unittest.main()
