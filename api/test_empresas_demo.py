"""Las dos empresas inventadas: cifras, reparto de obras y claves. Necesita Postgres: usa una base aparte con BUNKER_DB."""
import os
import stat
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import datos
import empresas_demo as demo

try:
    import sesiones
except ImportError:  # sin el login no hay empresas que cargar
    sesiones = None


class Cifras(unittest.TestCase):
    def test_el_documento_esta_al_dia(self):
        self.assertIn(demo.tabla(), (demo.RAIZ / "docs" / "dos-empresas.md").read_text(encoding="utf-8"))

    def test_la_misma_pregunta_tiene_respuestas_distintas(self):
        a, b = demo.consejo("rocanorte"), demo.consejo("montelar")
        self.assertEqual([round(x["antes"]["saldo_peor"]) for x in (a, b)], [419, 176])
        self.assertEqual([round(x["sin_actuar"]["saldo_peor"]) for x in (a, b)], [-315, -76])
        self.assertLess(demo.consejo("rocanorte", 60)["sin_actuar"]["saldo_peor"], 0)
        self.assertGreater(demo.consejo("montelar", 60)["sin_actuar"]["saldo_peor"], 0)

    def test_se_niega_a_cargar_en_la_base_de_la_demo(self):
        base = lambda nombre: SimpleNamespace(info=SimpleNamespace(dbname=nombre))  # simulada: no se conecta a ninguna
        self.assertRaises(SystemExit, demo.exigir_otra_base, base("hackcchc"))
        demo.exigir_otra_base(base("bunker_voz"))

    def test_la_salida_recomendada_no_deja_a_nadie_sin_caja(self):
        for empresa in demo.EMPRESAS:
            c = demo.consejo(empresa)
            o = next(o for o in c["opciones"] if o["id"] == c["recomendada"])
            self.assertGreaterEqual(min(o["constructora"]["saldo_peor"], o["contratista"]["saldo_peor"]), 0, empresa)

    def test_el_motor_da_lo_mismo_que_el_modelo(self):
        from edificio import resumen, simular
        from parametros import HOY
        for dias in (30, 75):
            modelo = resumen(simular({"dias_pago": dias}, base={**HOY, **demo.ARRAYAN}), "constructora")["peor"]
            motor = demo.consejo("montelar")["antes" if dias == 30 else "sin_actuar"]["saldo_peor"]
            self.assertAlmostEqual(modelo, motor, delta=0.6)


@unittest.skipUnless(sesiones and datos.DSN, "necesita el login y una base aparte en BUNKER_DB")
@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class Carga(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        antes, demo.CLAVES = demo.CLAVES, Path(carpeta.name) / "usuarios.json"
        self.addCleanup(setattr, demo, "CLAVES", antes)
        with datos.conectar() as con:
            datos.crear_tablas(con)
            demo.cargar(con)

    def test_cada_persona_entra_y_ve_solo_las_obras_de_su_empresa(self):
        for correo, u in demo.claves().items():
            s = sesiones.leer(sesiones.abrir(correo, u["clave"]))
            self.assertEqual((s["persona"], s["rol"], s["empresa"]), (u["persona"], u["rol"], u["empresa"]))
            self.assertEqual({p["id"] for p in s["proyectos"]}, {p["id"] for p in demo.obras()[u["empresa"]]})

    def test_cargar_de_nuevo_deja_todo_como_al_inicio_con_las_mismas_claves(self):
        claves = demo.claves()
        with datos.conectar() as con:
            con.execute("update bunker.cobros set pago_anunciado = '2027-02-14' where proyecto = 'edificio-arrayan-constructora'")
            con.execute("insert into bunker.avisos (proyecto, tipo, mensaje) values ('edificio-arrayan-constructora', 'prueba', 'prueba')")
            demo.cargar(con)
            cobros = con.execute("select proyecto, id, monto, presentado, pago_anunciado, contratista from bunker.cobros "
                                 "where proyecto = any(%s) order by proyecto", (["edificio-arrayan-constructora", "edificio-t3-constructora"],)).fetchall()
            avisos = con.execute("select count(*) as n from bunker.avisos where proyecto like 'edificio-arrayan-%'").fetchone()["n"]
        self.assertEqual(claves, demo.claves())
        self.assertEqual(avisos, 0)
        self.assertEqual([(c["proyecto"], c["id"], round(c["monto"]), c["presentado"], c["pago_anunciado"], c["contratista"]) for c in cobros],
                         [("edificio-arrayan-constructora", "Estado de pago 10", 192, date(2026, 12, 1), None, "edificio-arrayan-contratista"),
                          ("edificio-t3-constructora", "Estado de pago 10", 439, date(2026, 12, 1), None, "edificio-t3-contratista")])

    def test_las_claves_solo_las_lee_quien_las_creo(self):
        self.assertEqual(stat.S_IMODE(os.stat(demo.CLAVES).st_mode), 0o600)
        claves = [u["clave"] for u in demo.claves().values()]
        self.assertEqual(len(set(claves)), 6)
        self.assertTrue(all(len(c) >= 10 for c in claves))


if __name__ == "__main__":
    unittest.main()
