"""Poner al día los valores de mercado. Necesita Postgres; usa obras inventadas y no sale a internet."""
import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import cierre
import datos
import mercado
import permisos
from test_permisos import A, Base

HOY = date.today().isoformat()
IGUALES = {"dolar": ((1000, HOY), (1000, HOY)), "cobre": ((5, HOY), None), "tpm": ((4.75, HOY), None)}
SUBE = {**IGUALES, "dolar": ((1050, HOY), (1050, HOY))}


class Mercado(Base):
    def setUp(self):
        super().setUp()
        self.fuentes(SUBE)
        base = {"fecha": HOY, "fuente": "Inventado", "fecha_hoy": HOY, "fuente_hoy": "Inventado"}
        f = lambda *v: [{"mes": m, "proyectado": x, "real": None} for m, x in enumerate(v, 1)]
        self.obra = {
            "id": A, "nombre": "Obra de ensayo", "rol": "constructora", "mes_inicio": "2026-12-01", "mes_actual": 1, "caja_inicial": 100, "nota": "Inventada",
            "supuestos": [{"id": i, "nombre": n, "unidad": u, "valor": v, "valor_hoy": v, **base} for i, n, u, v in
                          (("dolar", "Dólar", "CLP", 1000), ("libra_cobre", "Cobre", "dólares por libra", 5), ("uf", "UF", "CLP", 41000))],
            "partidas": [{"id": "mat", "nombre": "Materiales", "sentido": "egreso", "tipo": "materiales", "flujo": f(100, 200, 0)},
                         {"id": "ep", "nombre": "Estado de pago", "sentido": "ingreso", "tipo": "estado_pago", "flujo": f(100, 100, 250)}]}
        self.obra["partidas"][0]["flujo"][0]["real"] = 100
        with datos.conectar() as con:
            datos.cargar(con, [self.obra])
        p = patch.dict(os.environ)
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("BUNKER_LLAVES")  # modo demostración, salvo donde se prueba con llaves

    def fuentes(self, x):
        p = patch.object(mercado, "leer_fuentes", lambda: x)
        p.start()
        self.addCleanup(p.stop)

    def leer(self):
        with datos.conectar() as con:
            return datos.leer(con, A)

    def proponer(self, **x):
        return self.pedir(f"/proyectos/{A}/mercado", {"persona": "Pía", **x})

    def test_si_sube_el_dolar_se_ve_antes_y_despues_y_no_guarda(self):
        antes = self.leer()
        r = self.pedir(f"/proyectos/{A}/mercado").json()
        d = r["variables"][0]
        self.assertEqual((d["planificado"], d["valor"], d["fecha"], d["estado"], d["cambia"]), (1000, 1050, HOY, "valido", True))
        self.assertTrue(d["fuente"])
        self.assertEqual(r["usadas"], ["dolar"])
        # 5 % más de dólar, por el 30 % de los materiales: los 200 que faltan suben 3
        self.assertEqual((r["antes"]["saldo_peor"], r["despues"]["saldo_peor"], d["cambio_saldo_peor"]), (0, -3, -3))
        self.assertEqual(r["despues"]["mes_sin_caja"], 2)
        self.assertEqual(self.leer(), antes)

    def test_solo_cambia_al_aprobar_y_no_toca_lo_cerrado_ni_lo_original(self):
        antes = self.leer()
        a = self.proponer().json()
        self.assertIn("Dólar de 1000 a 1050", a["mensaje"])
        self.assertEqual(self.leer(), antes)
        r = self.pedir(f"/mercado/{a['id']}/decidir", {"estado": "aprobado", "persona": "Ana"}).json()
        self.assertEqual((r["estado"], r["decidido_por"], r["vigia"]["revision"]), ("aprobado", "Ana", "pendiente"))
        p = self.leer()
        self.assertEqual(next(x["flujo"] for x in p["partidas"] if x["id"] == "mat"),
                         {1: {"original": 100, "proyectado": 100, "real": 100}, 2: {"original": 200, "proyectado": 203, "real": None},
                          3: {"original": 0, "proyectado": 0, "real": None}})
        dolar = next(s for s in p["supuestos"] if s["id"] == "dolar")
        self.assertEqual((dolar["valor"], dolar["valor_hoy"], str(dolar["fecha"])), (1050, 1050, HOY))
        # Repetirlo no suma la misma alza otra vez
        self.assertEqual(self.proponer().status_code, 422)
        self.assertEqual(self.pedir(f"/mercado/{a['id']}/decidir", {"estado": "aprobado", "persona": "Ana"}).status_code, 409)

    def test_un_dato_dudoso_no_mueve_nada(self):
        viejo = (date.today() - timedelta(days=10)).isoformat()
        for nombre, dolar, estado in (("salto", ((1300, HOY), (1300, HOY)), "dudoso"), ("dos fuentes distintas", ((1050, HOY), (1000, HOY)), "dudoso"),
                                      ("imposible", ((10, HOY), None), "dudoso"), ("viejo", ((1050, viejo), None), "vencido"),
                                      ("sin dato", (None, None), "sin_dato")):
            with self.subTest(nombre):
                self.fuentes({**IGUALES, "dolar": dolar})
                r = self.pedir(f"/proyectos/{A}/mercado").json()
                self.assertEqual((r["variables"][0]["estado"], r["usadas"], r["despues"]), (estado, [], r["antes"]))
                self.assertTrue(r["variables"][0]["motivos"])
                self.assertEqual(self.proponer().status_code, 422)
                self.assertEqual(self.proponer(variables=["dolar"]).status_code, 422)  # ni pidiéndolo por su nombre

    def test_si_la_fuente_falla_vale_el_respaldo_y_lo_dice(self):
        self.fuentes({**IGUALES, "dolar": (None, (1050, HOY))})
        d = self.pedir(f"/proyectos/{A}/mercado").json()["variables"][0]
        self.assertEqual((d["estado"], d["fuente"]), ("valido", "respaldo: mindicador"))

    def test_la_uf_y_lo_que_la_obra_no_usa_quedan_fuera(self):
        r = self.pedir(f"/proyectos/{A}/mercado").json()
        self.assertEqual([v["variable"] for v in r["variables"]], ["dolar", "cobre"])
        for x in ("uf", "tpm", "bitcoin"):
            self.assertEqual(self.proponer(variables=[x]).status_code, 422)

    def test_si_la_caja_cambio_despues_hay_que_proponer_de_nuevo(self):
        a = self.proponer().json()
        with datos.conectar() as con:
            con.execute("update bunker.flujo set proyectado = 150 where proyecto = %s and partida = 'mat' and mes = 2", (A,))
        self.assertEqual(self.pedir(f"/mercado/{a['id']}/decidir", {"estado": "aprobado", "persona": "Ana"}).status_code, 409)

    def test_rechazar_pide_motivo_y_no_cambia_nada(self):
        antes, a = self.leer(), self.proponer().json()
        ruta = f"/mercado/{a['id']}/decidir"
        self.assertEqual(self.pedir(ruta, {"estado": "rechazado", "persona": "Ana"}).status_code, 422)
        self.assertEqual(self.pedir(ruta, {"estado": "rechazado", "persona": "Ana", "motivo": "Precio ya cerrado"}).status_code, 200)
        self.assertEqual(self.leer(), antes)

    def test_una_propuesta_nueva_reemplaza_y_no_se_decide_como_cierre(self):
        a, b = self.proponer().json(), self.proponer().json()
        self.assertEqual(self.pedir(f"/mercado/{a['id']}/decidir", {"estado": "aprobado", "persona": "Ana"}).status_code, 409)
        self.assertEqual(self.pedir(f"/cierres/{b['id']}/decidir", {"estado": "aprobado", "persona": "Ana"}).status_code, 404)

    def test_con_llaves_proponer_no_alcanza_para_aprobar(self):
        os.environ["BUNKER_LLAVES"] = str(self.archivo)
        ve, pia, ana = (permisos.crear(n, r, [A]) for n, r in (("Vera", "ve"), ("Pía", "propone"), ("Ana", "aprueba")))
        self.assertEqual(self.pedir(f"/proyectos/{A}/mercado", {}, ve).status_code, 403)
        a = self.pedir(f"/proyectos/{A}/mercado", {"persona": "Otra"}, pia).json()
        self.assertEqual(a["propuesta"]["propuesto_por"], "Pía")
        self.assertEqual(self.pedir(f"/mercado/{a['id']}/decidir", {"estado": "aprobado"}, pia).status_code, 403)
        self.assertEqual(self.pedir(f"/mercado/{a['id']}/decidir", {"estado": "aprobado"}, ana).status_code, 200)
        self.assertEqual(self.resumen()[-1], ("decidir_mercado", "Ana", A, "hecho"))


class EdificioDeLaDemo(unittest.TestCase):
    def test_con_los_valores_del_18_de_diciembre_no_cambia(self):
        from test_planilla import demo
        f = "2026-12-18"
        r = mercado.simular(demo(), fuentes={"dolar": ((1012.7, f), (1012.7, f)), "cobre": ((5.25, f), None), "tpm": ((4.75, f), None)},
                            hoy=date(2026, 12, 18))
        self.assertEqual((len(r["variables"]), r["usadas"], r["despues"]["saldo_peor"]), (3, [], 419.2))
        self.assertEqual(r["antes"], cierre.indicadores(demo()))

    def test_con_el_dolar_10_por_ciento_mas_alto(self):
        from test_planilla import demo
        f = {"dolar": ((1113.97, "2027-02-01"), (1113.97, "2027-02-01")), "cobre": ((5.25, "2027-02-01"), None), "tpm": ((4.75, "2027-02-01"), None)}
        r = mercado.simular(demo(), fuentes=f, hoy=date(2027, 2, 1))
        self.assertEqual((r["usadas"], r["antes"]["saldo_peor"], r["despues"]["saldo_peor"]), (["dolar"], 419.2, 366.7))
        # De un día para otro, ese mismo salto se trata como un dato dudoso y no mueve nada
        f = {"dolar": ((1113.97, "2026-12-19"), (1113.97, "2026-12-19")), "cobre": ((5.25, "2026-12-19"), None), "tpm": ((4.75, "2026-12-19"), None)}
        r = mercado.simular(demo(), fuentes=f, hoy=date(2026, 12, 19))
        self.assertEqual((r["variables"][0]["estado"], r["usadas"], r["despues"]), ("dudoso", [], r["antes"]))


if __name__ == "__main__":
    unittest.main()
