"""Usa Postgres con un proyecto propio que se borra al final. No llama al modelo."""
import unittest
from unittest.mock import patch

import vigia
import datos
import memoria
import redactor

ID = "prueba-vigia"


def obra(cobro, dolar_hoy=900):
    f = lambda v: [{"mes": m, "proyectado": v, "real": v if m == 1 else None} for m in (1, 2, 3)]
    return {"id": ID, "nombre": "Obra de prueba", "rol": "constructora", "mes_inicio": "2026-11-01", "mes_actual": 1,
            "caja_inicial": 50, "nota": None,
            "partidas": [{"id": "ep", "nombre": "Estados de pago", "sentido": "ingreso", "tipo": "estado_pago", "flujo": f(cobro)},
                         {"id": "mat", "nombre": "Materiales", "sentido": "egreso", "tipo": "materiales", "flujo": f(100)}],
            "supuestos": [{"id": "dolar", "nombre": "Dólar", "unidad": "CLP", "valor": 900, "fecha": "2026-11-01",
                           "fuente": "prueba", "valor_hoy": dolar_hoy, "fecha_hoy": "2026-12-18", "fuente_hoy": "prueba"}]}


def cargar(**k):
    """Cambia los montos sin borrar los avisos, como haría un cierre."""
    with datos.conectar() as con:
        for p in obra(**k)["partidas"]:
            for c in p["flujo"]:
                con.execute("update bunker.flujo set proyectado=%s, real=%s where proyecto=%s and partida=%s and mes=%s",
                            (c["proyectado"], c["real"], ID, p["id"], c["mes"]))


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestVigia(unittest.TestCase):
    def setUp(self):
        with datos.conectar() as con:
            datos.cargar(con, [obra(70)])  # 50 - 30 por mes: 20, -10, -40
        self.addCleanup(self.limpiar)
        p = patch.object(redactor, "pedir", side_effect=TimeoutError("sin modelo"))
        self.pedir = p.start()
        self.addCleanup(p.stop)
        ctx = memoria.abrir()
        self.grafo = vigia.construir(ctx.__enter__())
        self.addCleanup(ctx.__exit__, None, None, None)

    def limpiar(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = %s", (ID,))
            for t in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                con.execute(f"delete from bunker_grafo.{t} where thread_id like %s", (f"vigia:{ID}:%",))

    def avisos(self):
        with datos.conectar() as con:
            return con.execute("select * from bunker.avisos where proyecto = %s order by id", (ID,)).fetchall()

    def test_detecta_avisa_y_espera(self):
        self.assertEqual(vigia.revisar(self.grafo, ID)["resultado"], "pendiente")
        a, = self.avisos()
        self.assertEqual(a["mensaje"], "En diciembre de 2026 faltan $10,0 millones en la caja de Obra de prueba. "
                         "El peor mes es enero de 2027, con $40,0 millones. La obra gasta más de lo que cobra "
                         "hace 2 meses seguidos. El mayor gasto es materiales.")
        self.assertEqual((a["estado"], a["propuesta"]["redactado_por"]), ("pendiente", "plantilla"))

    def test_la_decision_retoma_desde_otro_proceso(self):
        id = vigia.revisar(self.grafo, ID)["aviso"]
        with memoria.abrir() as m:  # conexión y grafo nuevos, como tras reiniciar el servicio
            self.assertEqual(vigia.decidir(vigia.construir(m), id, "rechazado", "Ana", "ya cobramos")["resultado"], "rechazado")
        a, = self.avisos()
        self.assertEqual((a["estado"], a["decidido_por"], a["motivo"]), ("rechazado", "Ana", "ya cobramos"))
        with self.assertRaises(RuntimeError):
            vigia.decidir(self.grafo, id, "aprobado", "Luis")
        self.assertEqual(vigia.revisar(self.grafo, ID)["resultado"], "ya_avisado")  # no insiste con lo mismo

    def test_no_duplica_y_actualiza(self):
        id = vigia.revisar(self.grafo, ID)["aviso"]
        self.assertEqual(vigia.revisar(self.grafo, ID)["resultado"], "ya_avisado")
        cargar(cobro=60)
        self.assertEqual(vigia.revisar(self.grafo, ID)["resultado"], "actualizado")
        self.assertEqual([a["id"] for a in self.avisos()], [id])
        self.assertIn("$30,0", self.avisos()[0]["mensaje"])
        self.assertEqual(vigia.decidir(self.grafo, id, "aprobado", "Ana")["resultado"], "aprobado")

    def test_sin_novedad_no_avisa(self):
        cargar(cobro=110)
        self.assertEqual(vigia.revisar(self.grafo, ID)["resultado"], "sin_novedad")
        self.assertEqual(self.avisos(), [])

    def test_cierra_lo_resuelto_y_avisa_si_vuelve(self):
        id = vigia.revisar(self.grafo, ID)["aviso"]
        cargar(cobro=110)
        r = vigia.revisar(self.grafo, ID)
        self.assertEqual((r["resultado"], r["cerrados"]), ("sin_novedad", [id]))
        a, = self.avisos()
        self.assertEqual((a["estado"], a["decidido_por"]), ("rechazado", "sistema"))
        self.assertIn("Ya no corresponde", a["motivo"])
        cargar(cobro=70)  # vuelve el mismo problema, con las mismas cifras
        self.assertEqual(vigia.revisar(self.grafo, ID)["resultado"], "pendiente")
        self.assertEqual([a["estado"] for a in self.avisos()], ["rechazado", "pendiente"])

    def test_cierra_falta_de_caja_aunque_quede_un_supuesto(self):
        with datos.conectar() as con:
            datos.cargar(con, [obra(70, dolar_hoy=1000)])
        id = vigia.revisar(self.grafo, ID)["aviso"]
        cargar(cobro=110)
        r = vigia.revisar(self.grafo, ID)
        self.assertEqual((r["tipo"], r["cerrados"]), ("supuesto_cambio", [id]))
        self.assertEqual([a["estado"] for a in self.avisos()], ["rechazado", "pendiente"])

    def test_cierra_aunque_se_haya_cortado_al_avisar(self):
        real = vigia.avisar

        def avisar(e):
            real(e)
            raise KeyboardInterrupt  # el aviso quedó guardado, la pausa no
        with patch.object(vigia, "avisar", avisar):
            cortado = vigia.construir(self.grafo.checkpointer)
        with self.assertRaises(KeyboardInterrupt):
            vigia.revisar(cortado, ID)
        a, = self.avisos()
        cargar(cobro=110)
        self.assertEqual(vigia.revisar(self.grafo, ID)["cerrados"], [a["id"]])
        self.assertEqual([x["estado"] for x in self.avisos()], ["rechazado"])

    def test_con_falta_de_caja_el_aviso_de_supuestos_queda_al_dia(self):
        with datos.conectar() as con:
            datos.cargar(con, [obra(110, dolar_hoy=1000)])
        id = vigia.revisar(self.grafo, ID)["aviso"]
        cargar(cobro=70)
        with datos.conectar() as con:
            con.execute("update bunker.supuestos set valor_hoy = 1100 where proyecto = %s", (ID,))
        self.assertEqual(vigia.revisar(self.grafo, ID)["tipo"], "falta_caja")
        self.assertIn("hoy está en 1100", self.avisos()[0]["mensaje"])
        cargar(cobro=110)  # se resuelve la caja: el de supuestos sigue siendo el mismo, sin repetir
        r = vigia.revisar(self.grafo, ID)
        self.assertEqual((r["resultado"], r["aviso"]), ("ya_avisado", id))
        self.assertEqual(vigia.decidir(self.grafo, id, "aprobado", "Ana")["resultado"], "aprobado")

    def test_cambio_de_supuesto_avisa_sin_falta_de_caja(self):
        with datos.conectar() as con:
            datos.cargar(con, [obra(110, dolar_hoy=1000)])
        self.assertEqual(vigia.revisar(self.grafo, ID)["tipo"], "supuesto_cambio")
        self.assertIn("¿Lo actualizo?", self.avisos()[0]["mensaje"])

    def test_descarta_cifras_que_no_salen_del_motor(self):
        h = {"meses_seguidos_gastando_mas": 2, "mayores_gastos": ["Materiales"]}
        for texto, por in (("Faltan 85 millones.", "plantilla"), ("Sube 2 %.", "plantilla"), ("", "plantilla"),
                           ("Lleva seis meses así.", "plantilla"), ("Faltan mil millones.", "plantilla"),
                           ("Lleva dos meses seguidos así.", "modelo"),
                           ("Lleva 2 meses gastando más de lo que cobra.", "modelo")):
            with patch.object(redactor, "pedir", return_value=texto):
                self.assertEqual(redactor.causa(h)[1], por, texto)

    def test_descarta_motivos_que_no_estan_en_los_datos(self):
        h = {"meses_seguidos_gastando_mas": 2, "mayores_gastos": ["Hormigón y fierro"], "mayores_ingresos": ["Preventas"]}
        for texto, por in (("Se gasta más por una huelga portuaria.", "plantilla"),
                           ("Llevas dos meses gastando más, aunque las preventas están subiendo.", "plantilla"),
                           ("El hormigón subió.", "plantilla"), ("No pagan los estados de pago.", "plantilla"),
                           ("Gastas más en hormigón y fierro que lo que entra por preventas hace dos meses.", "modelo")):
            with patch.object(redactor, "pedir", return_value=texto):
                self.assertEqual(redactor.causa(h)[1], por, texto)

    def test_proyecto_inexistente(self):
        with self.assertRaises(LookupError):
            vigia.revisar(self.grafo, "no-existe")


if __name__ == "__main__":
    unittest.main()
