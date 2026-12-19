import copy
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

import cobrador as k
import cobranza
import datos

ID = "prueba-cobrador"
D = lambda n: date(2027, 1, n)
CABEZA = "id;fecha;glosa;monto\n"
CABLES = "m1;2027-01-22;PAGO PROVEEDOR Cables de enero;-12000000\n"
B87 = "m2;2027-01-25;TRANSF Constructora B factura 87;9000000\n"
ABONO = "m3;2027-01-28;TRANSF Constructora A Factura 101 abono;6000000\n"


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class Cobrador(unittest.TestCase):
    def setUp(self):
        self.con = datos.conectar()
        self.addCleanup(self.con.close)  # sin commit: no queda nada en la base
        k.preparar(self.con)
        self.con.execute(f"delete from {k.B}.empresas where id like 'prueba-cobrador%%'")
        k.cargar(self.con, ID, cobranza.EJEMPLO)
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def cartola(self, *filas, hoy):
        f = Path(self.dir.name) / "c.csv"
        f.write_text(CABEZA + "".join(filas), encoding="utf-8")
        return k.importar(self.con, ID, f, hoy)

    def avisos(self):
        return self.con.execute(f"select * from {k.B}.avisos where empresa = %s order by id", (ID,)).fetchall()

    def hasta_la_promesa(self):
        a = k.revisar(self.con, ID, D(18))
        k.decidir(self.con, a["id"], "Dueño", "aprobado", D(18))
        k.prometer(self.con, ID, "Factura 101", "2027-01-28", "Dueño", D(19))

    def test_avisa_solo_y_no_repite(self):
        a = k.revisar(self.con, ID, D(18))
        self.assertEqual((a["resumen"]["brecha"], a["resumen"]["opcion"]), (10_000_000, "cobrar"))
        self.assertIsNone(k.revisar(self.con, ID, D(18)))
        self.assertIsNone(k.revisar(self.con, ID, D(19)))
        self.assertEqual(len(self.avisos()), 1)

    def test_una_promesa_no_cambia_la_caja(self):
        antes = k.leer(self.con, ID)[0]["caja"]
        self.hasta_la_promesa()
        self.assertEqual(k.leer(self.con, ID)[0]["caja"], antes)
        self.assertIsNone(k.revisar(self.con, ID, D(19)))  # alcanza si cumple: solo vigila

    def test_abono_parcial_el_dia_prometido_activa_el_plan_b(self):
        self.hasta_la_promesa()
        self.cartola(CABLES, B87, ABONO, hoy=D(28))
        a = k.revisar(self.con, ID, D(28))  # un día antes de los sueldos, no el mismo día
        self.assertEqual((a["resumen"]["brecha"], a["resumen"]["opcion"]), (4_000_000, "adelantar"))
        self.assertIn("faltan $22.000.000", a["mensaje"])
        self.assertEqual(a["caso"]["opcion"]["datos"]["facturas"], ["Factura 102"])
        self.assertIsNone(k.revisar(self.con, ID, D(28)))

    def test_lo_vencido_no_avisa_de_nuevo_cada_dia(self):
        self.hasta_la_promesa()
        self.cartola(CABLES, B87, ABONO, hoy=D(28))
        k.revisar(self.con, ID, D(28))
        for dia in range(29, 32):
            self.assertIsNone(k.revisar(self.con, ID, D(dia)), dia)
        self.assertIn("sueldos del 29-01-2027", self.avisos()[-1]["mensaje"])
        self.cartola("m4;2027-01-31;Factura 101;1000000\n", hoy=D(31))  # cambió algo: sí avisa, con la fecha original
        a = k.revisar(self.con, ID, D(31))
        self.assertIn("Faltan $3.000.000 para los sueldos del 29-01-2027", a["mensaje"])

    def test_si_paga_todo_no_molesta(self):
        self.hasta_la_promesa()
        self.cartola(CABLES, B87, ABONO.replace("6000000", "28000000"), hoy=D(28))
        self.assertIsNone(k.revisar(self.con, ID, D(28)))
        self.assertEqual(k.leer(self.con, ID)[0]["caja"], 39_000_000)

    def test_abono_antes_de_la_fecha_mantiene_la_promesa(self):
        self.hasta_la_promesa()
        self.cartola(ABONO.replace("01-28", "01-20"), hoy=D(20))
        self.assertIsNone(k.revisar(self.con, ID, D(20)))

    def test_si_no_contestan_pasa_a_otra_salida(self):
        a = k.revisar(self.con, ID, D(18))
        k.decidir(self.con, a["id"], "Dueño", "aprobado", D(18))
        self.assertIsNone(k.revisar(self.con, ID, D(19)))
        self.assertEqual(k.revisar(self.con, ID, D(20))["resumen"]["opcion"], "adelantar")
        self.assertIsNone(k.revisar(self.con, ID, D(21)))

    def test_si_se_arregla_cierra_su_aviso(self):
        k.revisar(self.con, ID, D(18))
        self.cartola("m9;2027-01-19;Factura 101;28000000\n", hoy=D(19))
        self.assertIsNone(k.revisar(self.con, ID, D(19)))
        self.assertEqual((self.avisos()[0]["estado"], self.avisos()[0]["decidido_por"]), ("cerrado", "cobrador"))

    def test_cartola_repetida_no_duplica(self):
        self.assertEqual(self.cartola(CABLES, B87, hoy=D(28)), 2)
        self.assertEqual(self.cartola(CABLES, B87, ABONO, hoy=D(28)), 1)
        self.assertEqual(k.leer(self.con, ID)[0]["caja"], 17_000_000)

    def test_lo_que_no_calza_queda_por_identificar(self):
        self.cartola("x1;2027-01-18;TRANSF sin detalle;1000000\n", "x2;2027-01-18;Factura 1011;1000000\n",
                     "x3;2027-01-18;Factura 101 y Factura 102;1000000\n", "x4;2027-01-18;Factura 87;9000001\n", hoy=D(18))
        m = self.con.execute(f"select documento from {k.B}.movimientos where empresa = %s", (ID,)).fetchall()
        self.assertEqual([x["documento"] for x in m], [None] * 4)
        self.assertEqual(k.leer(self.con, ID)[0]["caja"], 26_000_001)

    def test_plata_sin_identificar_no_se_cuenta_dos_veces(self):
        self.con.execute(f"update {k.B}.compromisos set monto = 40000000 where empresa = %s and tipo = 'sueldos'", (ID,))
        k.prometer(self.con, ID, "Factura 101", "2027-01-28", "Dueño", D(18))
        self.cartola("t1;2027-01-18;Transferencia cliente;28000000\n", hoy=D(18))
        a = k.revisar(self.con, ID, D(18))
        self.assertEqual(a["resumen"]["brecha"], 1_000_000)
        self.assertIn("1 movimiento por identificar", a["mensaje"])
        self.assertIsNone(k.revisar(self.con, ID, D(18)))  # no repite
        k.identificar(self.con, ID, "t1", "Factura 101", "Dueño", D(18))
        self.assertEqual(k.revisar(self.con, ID, D(18))["resumen"]["brecha"], 1_000_000)  # igual que si la glosa la nombrara
        self.assertNotIn("Factura 101", [c["id"] for c in k.leer(self.con, ID)[0]["cobros"]])

    def test_avisa_lo_suelto_aunque_haya_una_promesa(self):
        self.hasta_la_promesa()
        self.cartola("t1;2027-01-19;TRANSF sin detalle;1000000\n", hoy=D(19))
        self.assertIn("por identificar", k.revisar(self.con, ID, D(19))["mensaje"])

    def test_lo_suelto_nunca_esconde_una_falta(self):
        """Sea de la factura que sea, la falta que se informa no es menor que la verdadera."""
        for n, monto in enumerate((1_000_000, 9_000_000, 28_000_000)):
            for m, (doc, total) in enumerate((("Factura 101", 28_000_000), ("Factura 87", 9_000_000), ("Factura 102", 30_000_000))):
                if monto > total:
                    continue
                id = f"{ID}-{n}{m}"
                k.cargar(self.con, id, cobranza.EJEMPLO)
                k.prometer(self.con, id, "Factura 101", "2027-01-28", "Dueño", D(18))
                f = Path(self.dir.name) / "s.csv"
                f.write_text(CABEZA + f"t;2027-01-18;TRANSF;{monto}\n", encoding="utf-8")
                k.importar(self.con, id, f, D(18))
                brecha = lambda: k._situacion(*[k.leer(self.con, id)[0], D(18), [], False])["resumen"]["brecha"]
                antes = brecha()
                k.identificar(self.con, id, "t", doc, "Dueño", D(18))
                self.assertGreaterEqual(antes, brecha(), (monto, doc))

    def test_promesa_incumplida_y_abono_suelto(self):
        """El abono no se descuenta de una promesa incumplida: ahí se perdería y la falta no se vería."""
        e = {"nombre": "x", "caja": 0, "cobros": [{"id": "Factura 1", "cliente": "A", "monto": 30_000_000, "vence": "2027-01-13"}, {"id": "Factura 2", "cliente": "B", "monto": 20_000_000, "vence": "2027-01-23"}],
             "compromisos": [{"id": "S", "tipo": "sueldos", "monto": 45_000_000, "vence": "2027-01-28"}]}
        self.con.execute(f"delete from {k.B}.empresas where id = %s", (ID,))
        k.cargar(self.con, ID, e)
        k.prometer(self.con, ID, "Factura 1", "2027-01-18", "Dueño", D(18))
        self.cartola("1;2027-01-18;Pago Factura 1;10000000\n", "2;2027-01-18;Transferencia;20000000\n", hoy=D(18))
        self.assertEqual(k.revisar(self.con, ID, D(18))["resumen"]["brecha"], 15_000_000)
        k.identificar(self.con, ID, "2", "Factura 2", "Dueño", D(18))
        self.assertEqual(k.revisar(self.con, ID, D(18))["resumen"]["brecha"], 15_000_000)

    def test_no_cobra_una_factura_que_quizas_ya_pagaron(self):
        e = {"nombre": "x", "caja": 0, "cobros": [{"id": "Factura 1", "cliente": "A", "monto": 28_000_000, "vence": "2027-01-13"}],
             "compromisos": [{"id": "S", "tipo": "sueldos", "monto": 50_000_000, "vence": "2027-01-28"}]}
        self.con.execute(f"delete from {k.B}.empresas where id = %s", (ID,))
        k.cargar(self.con, ID, e)
        self.cartola("1;2027-01-18;Transferencia;28000000\n", hoy=D(18))
        a = k.revisar(self.con, ID, D(18))
        self.assertIsNone(a["caso"]["opcion"])
        self.assertIn("Antes de elegir una salida", a["mensaje"])
        k.identificar(self.con, ID, "1", k.OTRO, "Dueño", D(18))  # era un aporte: ahora sí se puede cobrar
        a = k.revisar(self.con, ID, D(18))
        self.assertEqual((a["caso"]["opcion"]["id"], a["resumen"]["brecha"]), ("cobrar", 22_000_000))
        self.assertNotIn("identificar", a["mensaje"])

    def test_identificar(self):
        self.cartola("t1;2027-01-18;TRANSF;30000000\n", "t2;2027-01-18;Factura 101;28000000\n", "t3;2027-01-18;Rechazo Factura 101;-28000000\n", hoy=D(18))
        for mov, doc, quien, error in (("t1", "Factura 101", "Dueño", ValueError), ("t1", "Factura 102", " ", ValueError), ("t1", "No existe", "Dueño", LookupError),
                                       ("no", "Factura 102", "Dueño", LookupError), ("t2", "Factura 102", "Dueño", RuntimeError), ("t3", "Factura 102", "Dueño", ValueError)):
            with self.assertRaises(error, msg=(mov, doc)):
                k.identificar(self.con, ID, mov, doc, quien, D(18))
        k.identificar(self.con, ID, "t3", "Factura 101", "Dueño", D(18))  # el banco rechazó el pago: la factura se vuelve a cobrar
        self.assertEqual({c["id"]: c["monto"] for c in k.leer(self.con, ID)[0]["cobros"]}["Factura 101"], 28_000_000)

    def test_cartola_mala(self):
        for fila in ("a;2027-01-30;futura;1\n", "a;ayer;x;1\n", "a;2027-01-18;x;0\n", "a;2027-01-18;x;1,5\n", "a;2027-01-18\n"):
            with self.assertRaises(ValueError):
                self.cartola(fila, hoy=D(18))
        self.cartola(CABLES, hoy=D(22))
        with self.assertRaises(ValueError):
            self.cartola(CABLES.replace("12000000", "13000000"), hoy=D(22))

    def test_no_se_decide_con_cifras_viejas(self):
        a = k.revisar(self.con, ID, D(18))
        self.cartola("m9;2027-01-18;Factura 101;3000000\n", hoy=D(18))
        with self.assertRaises(RuntimeError):
            k.decidir(self.con, a["id"], "Dueño", "aprobado", D(18))

    def test_no_se_decide_dos_veces(self):
        a = k.revisar(self.con, ID, D(18))
        k.decidir(self.con, a["id"], "Dueño", "rechazado", D(18), motivo="Ya hablé con ellos")
        with self.assertRaises(RuntimeError):
            k.decidir(self.con, a["id"], "Dueño", "aprobado", D(18))
        self.assertIsNone(k.revisar(self.con, ID, D(18)))  # rechazado y nada cambió: no insiste

    def test_no_mezcla_empresas(self):
        otra = copy.deepcopy(cobranza.EJEMPLO)
        k.cargar(self.con, ID + "-2", otra)
        self.cartola(CABLES, B87, ABONO, hoy=D(28))
        self.assertEqual(k.leer(self.con, ID + "-2")[0]["caja"], 14_000_000)


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class ConReloj(unittest.TestCase):
    """El proceso real: nadie lo llama. Se deja la cartola en la carpeta y él la encuentra."""
    def test_lo_hace_solo(self):
        id = "prueba-cobrador-reloj"
        with datos.conectar() as con:
            k.preparar(con)
            con.execute(f"delete from {k.B}.empresas where id = %s", (id,))
            e = copy.deepcopy(cobranza.EJEMPLO)
            e["cobros"][0]["comprometida"] = "2027-01-28"
            k.cargar(con, id, e)
        ver = lambda: self.leer(id)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / id).mkdir()
            p = subprocess.Popen([sys.executable, "cobrador.py", d, "--cada", "0.4", "--ensayo-desde", "2027-01-26"],
                                 cwd=Path(k.__file__).parent, env=os.environ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                (Path(d) / id / "enero.tmp").write_text(CABEZA + CABLES + B87 + ABONO, encoding="utf-8")
                (Path(d) / id / "enero.tmp").rename(Path(d) / id / "enero.csv")
                limite = time.time() + 20
                while time.time() < limite and not any(a["resumen"]["opcion"] == "adelantar" for a in ver()):
                    time.sleep(0.2)
            finally:
                p.terminate()
                p.communicate()
        avisos = ver()
        with datos.conectar() as con:
            con.execute(f"delete from {k.B}.empresas where id = %s", (id,))
        self.assertTrue(any(a["dia"] == D(28) and a["resumen"]["brecha"] == 4_000_000 and a["resumen"]["opcion"] == "adelantar" for a in avisos), avisos)

    def leer(self, id):
        with datos.conectar() as con:
            return con.execute(f"select dia, resumen from {k.B}.avisos where empresa = %s order by id", (id,)).fetchall()


if __name__ == "__main__":
    unittest.main()
