import copy
import random
import unittest
from datetime import date, timedelta

import cobranza as c

HOY = date(2027, 1, 18)
E = c.EJEMPLO
PROMESA = {"Constructora A": {"tipo": "fecha", "fecha": "2027-02-05"}}


def a_mano(e, hoy):
    """Otro cálculo: recorre todos los días, uno por uno, sin usar revisar()."""
    saldo, peor, falta = e["caja"], e["caja"], None
    for i in range(400):
        d = hoy + timedelta(days=i)
        for x in e["compromisos"]:
            v = date.fromisoformat(x["vence"])
            if v == d or (i == 0 and v < d):
                saldo -= x["monto"]
        peor = min(peor, saldo)
        if saldo < 0 and not falta:
            falta = d.isoformat()
        saldo += sum(x["monto"] for x in e["cobros"] if date.fromisoformat(x.get("comprometida") or x["vence"]) == d)
    return falta, max(0, -peor), saldo


def al_azar(r):
    dia = lambda a, b: (HOY + timedelta(days=r.randint(a, b))).isoformat()
    return {"caja": r.randint(0, 30), "cobros": [{"id": f"F{i}", "cliente": r.choice("AB"), "monto": r.randint(1, 40), "vence": dia(-20, 60)} for i in range(r.randint(0, 5))],
            "compromisos": [{"id": f"C{i}", "tipo": r.choice(["sueldos", "materiales", "cotizaciones", "otros"]), "monto": r.randint(1, 30), "vence": dia(-5, 60)} for i in range(r.randint(0, 5))]}


class Cobranza(unittest.TestCase):
    def test_avisa_los_sueldos_sin_cubrir(self):
        s = c.revisar(E, HOY)  # 14 de caja - 12 de cables + 9 de B - 21 de sueldos = -10
        self.assertEqual(s["sueldos_en_riesgo"], {"fecha": "2027-01-29", "falta": 10_000_000})
        self.assertEqual(s["vencidas"], ["Factura 101"])
        self.assertEqual(s["mayor_cliente"], {"cliente": "Constructora A", "pct": 87})

    def test_no_pide_datos_de_quien_le_debe(self):
        self.assertEqual(set(E), {"nombre", "caja", "cobros", "compromisos"})
        for id in ("saldo", "rol", "proyecto"):
            self.assertFalse(any(id in x for x in E["cobros"]))

    def test_lo_que_entra_el_mismo_dia_no_cubre_el_pago(self):
        e = {"caja": 0, "cobros": [{"id": "F", "cliente": "A", "monto": 5, "vence": "2027-01-20"}],
             "compromisos": [{"id": "S", "tipo": "sueldos", "monto": 5, "vence": "2027-01-20"}]}
        self.assertEqual(c.revisar(e, HOY)["sueldos_en_riesgo"]["falta"], 5)

    def test_promesa_incumplida_deja_de_contar(self):
        e = copy.deepcopy(E)
        e["cobros"][0]["comprometida"] = "2027-01-15"
        self.assertEqual(c.revisar(e, HOY)["vencidas"], ["Factura 101"])

    def test_adelanta_aunque_rompieran_una_promesa_antes_del_vencimiento(self):
        e = {"nombre": "x", "caja": 1_000_000, "compromisos": [{"id": "S", "tipo": "sueldos", "monto": 10_000_000, "vence": "2027-01-25"}],
             "cobros": [{"id": "F1", "cliente": "A", "monto": 30_000_000, "vence": "2027-02-10", "comprometida": "2027-01-20"}]}
        for hoy in ("2027-01-21", "2027-01-25"):  # antes se caía el día en que ya faltaba caja
            self.assertIn("adelantar", [o["id"] for o in c.comparar(e, hoy)["opciones"] if o["alcanza"]], hoy)

    def test_el_mensaje_no_revela_la_falta_de_caja(self):
        for texto in c.abrir(E, HOY)["mensajes"].values():
            for palabra in ("caja", "sueldo", "10.000.000", "14.000.000"):
                self.assertNotIn(palabra, texto.lower())

    def test_aprobar_no_cambia_la_caja(self):
        caso = c.abrir(E, HOY)
        hecho = c.decidir(caso, "Dueño", "aprobado")
        self.assertEqual((hecho["estado"], hecho["empresa"]), ("espera_respuesta", E))
        self.assertEqual(caso["estado"], "espera_decision")

    def test_si_paga_se_cierra(self):
        caso = c.decidir(c.abrir(E, HOY), "Dueño", "aprobado")
        fin = c.responder(caso, "2027-01-20", "Dueño", {"Constructora A": {"tipo": "pago"}})
        self.assertEqual((fin["estado"], fin["empresa"]["caja"]), ("sin_problema", 42_000_000))

    def test_si_promete_para_despues_de_los_sueldos_pasa_al_plan_b(self):
        caso = c.decidir(c.abrir(E, HOY), "Dueño", "aprobado")
        b = c.responder(caso, "2027-01-19", "Dueño", PROMESA)
        self.assertEqual((b["estado"], b["opcion"]["id"]), ("espera_decision", "adelantar"))
        self.assertEqual(b["opcion"]["datos"]["facturas"], ["Factura 102"])  # la 101 ya venció: no se cede
        self.assertEqual(b["opcion"]["costo"], 396_000)  # 27 millones x 2 % x 22 / 30
        self.assertEqual(len(b["historia"]), 2)

    def test_si_dice_que_no_tambien_hay_plan_b(self):
        caso = c.decidir(c.abrir(E, HOY), "Dueño", "aprobado")
        self.assertEqual(c.responder(caso, "2027-01-19", "Dueño", {"Constructora A": {"tipo": "no"}})["opcion"]["id"], "adelantar")

    def test_la_persona_corrige(self):
        caso = c.abrir(E, HOY)
        self.assertEqual(c.decidir(caso, "Dueño", "editado", mensajes_editados={"Constructora A": "Hola"})["mensajes"], {"Constructora A": "Hola"})
        self.assertIn("Proveedores", c.decidir(caso, "Dueño", "aprobado", opcion="proveedores")["mensajes"])
        for malo in (dict(estado="rechazado"), dict(estado="editado"), dict(estado="aprobado", opcion="x"),
                     dict(estado="editado", mensajes_editados={"Otra empresa": "Hola"})):
            with self.assertRaises(ValueError):
                c.decidir(caso, "Dueño", **malo)
        with self.assertRaises(ValueError):
            c.decidir(caso, " ", "aprobado")

    def test_sin_salida_lo_dice(self):
        e = {"caja": 0, "cobros": [], "compromisos": [{"id": "S", "tipo": "sueldos", "monto": 5, "vence": "2027-01-29"}]}
        self.assertEqual(c.abrir(e, HOY)["estado"], "sin_opciones")

    def test_rechaza_datos_malos(self):
        for cambio in ({"monto": 0}, {"monto": 1.5}, {"vence": "ayer"}, {"id": "Factura 102"}):
            e = copy.deepcopy(E)
            e["cobros"][0].update(cambio)
            with self.assertRaises(ValueError):
                c.revisar(e, HOY)

    def test_tres_mil_empresas_al_azar(self):
        r, con_falta = random.Random(7), 0
        for _ in range(3000):
            e = al_azar(r)
            antes, s = copy.deepcopy(e), c.comparar(e, HOY)
            t = s["situacion"]
            self.assertEqual((t["falta_desde"], t["brecha"], t["saldo_final"]), a_mano(e, HOY))
            self.assertEqual(e, antes)  # comparar no cambia los datos
            con_falta += bool(t["falta_desde"])
            for o in s["opciones"]:
                hecho = c.CALCULO[o["id"]](e, HOY, t, c.PARAMETROS)[0]
                falta, brecha, final = a_mano(hecho, HOY)
                self.assertEqual(o["alcanza"], falta is None)
                fijos = lambda x: [k for k in x["compromisos"] if k["tipo"] != "materiales"]
                self.assertEqual(fijos(hecho), fijos(e))  # nunca atrasa sueldos, cotizaciones ni otros
                extra = t["monto_vencido"] if o["id"] == "cobrar" else 0
                self.assertEqual(final, t["saldo_final"] + extra - o["costo"])  # no se crea ni se pierde plata
                if o["id"] == "adelantar":
                    self.assertFalse(set(o["datos"]["facturas"]) & set(t["vencidas"]))
        self.assertGreater(con_falta, 1000)


if __name__ == "__main__":
    unittest.main()
