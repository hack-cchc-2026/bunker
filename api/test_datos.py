"""Reinicio de la demo. Necesita Postgres; usa obras propias y las borra."""
import copy
import json
import unittest

import datos

IDS = ("prueba-reinicio-a", "prueba-reinicio-b")


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestReinicio(unittest.TestCase):
    def setUp(self):
        base = json.loads((datos.AQUI / "ejemplo.json").read_text(encoding="utf-8"))[0]
        self.obras = [{**copy.deepcopy(base), "id": i} for i in IDS]
        self.con = datos.conectar()
        self.addCleanup(self.con.close)  # sin commit: nada de esto queda en la base
        datos.cargar(self.con, self.obras)
        for i in IDS:
            self.con.execute("insert into bunker.avisos (proyecto, tipo, mensaje) values (%s, 'x', 'x')", (i,))
            self.con.execute("update bunker.proyectos set mes_actual = mes_actual + 3 where id = %s", (i,))

    def test_vuelve_al_inicio_solo_la_obra_pedida(self):
        antes = datos.leer(self.con, IDS[1])
        datos.cargar(self.con, self.obras[:1])
        estado = lambda i: (datos.leer(self.con, i)["mes_actual"],
                            self.con.execute("select count(*) as n from bunker.avisos where proyecto = %s", (i,)).fetchone()["n"])
        self.assertEqual(estado(IDS[0]), (self.obras[0]["mes_actual"], 0))
        self.assertEqual(estado(IDS[1]), (self.obras[1]["mes_actual"] + 3, 1))
        self.assertEqual(datos.leer(self.con, IDS[1]), antes)

    def test_la_demo_existe_en_el_archivo(self):
        obras = json.loads((datos.AQUI.parent / "datos" / "edificio-api.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(datos.DEMO), {p["id"] for p in obras})

    def test_la_demo_parte_con_un_cobro_sin_fecha(self):
        obras = json.loads((datos.AQUI.parent / "datos" / "edificio-api.json").read_text(encoding="utf-8"))
        obra = {**next(p for p in obras if p["id"] == datos.DEMO[0]), "id": IDS[0]}
        for _ in range(2):  # reiniciar dos veces deja lo mismo
            datos.cargar(self.con, [obra])
            datos.anotar_cobro_demo(self.con, obra)
        c, = self.con.execute("select * from bunker.cobros where proyecto = %s", (IDS[0],)).fetchall()
        self.assertEqual((c["id"], float(c["monto"]), c["pago_anunciado"], c["pagado"]), ("Estado de pago 10", 438.9, None, None))


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class TestRecargaEnUso(unittest.TestCase):
    def test_revisar_las_tablas_no_espera_a_quien_las_usa(self):
        """Reiniciar un servicio o recargar una obra, con un pedido en curso, no puede dejar a todos esperando."""
        with datos.conectar() as con:
            datos.crear_tablas(con)
        tablas = "proyectos, partidas, flujo, supuestos, avisos, cobros, acciones, empresas, usuarios, sesiones, intentos".split(", ")
        with datos.conectar() as pedido, datos.conectar() as recarga:
            for t in tablas:
                pedido.execute(f"select 1 from bunker.{t} limit 1")  # lo retiene hasta terminar
            recarga.execute("set local lock_timeout = '2s'")
            datos.crear_tablas(recarga)
            pedido.rollback()


if __name__ == "__main__":
    unittest.main()
