import copy
import json
import unittest
from pathlib import Path

from falta_caja import con_choques, con_riesgos, diagnostico, escenarios, fecha
from cierre import indicadores, monto
from riesgos import CATALOGO

VARIABLES = {r["id"]: r["variable_ejemplo"] for r in CATALOGO["riesgos"]}


def proyectos():
    crudo = json.loads((Path(__file__).resolve().parents[1] / "api" / "ejemplo.json").read_text(encoding="utf-8"))
    for p in crudo:
        for x in p["partidas"]:
            x["flujo"] = {c["mes"]: c for c in x["flujo"]}
    return {p["rol"]: p for p in crudo}


def total(p, pid):
    return sum(monto(c) for x in p["partidas"] if x["id"] == pid for c in x["flujo"].values())


class TestFaltaCaja(unittest.TestCase):
    def setUp(self):
        self.ps = proyectos()
        self.c = self.ps["constructora"]

    def test_sin_cambios_da_lo_mismo_que_el_motor(self):
        iguales = {k: {"supuesto": v["supuesto"], "actual": v["supuesto"]} for k, v in VARIABLES.items()}
        for p in self.ps.values():
            self.assertEqual(indicadores(con_riesgos(p, iguales)), indicadores(p))

    def test_no_modifica_el_proyecto(self):
        antes = copy.deepcopy(self.c)
        diagnostico(self.c, VARIABLES)
        self.assertEqual(self.c, antes)

    def test_cuatro_semanas_mueven_el_cobro_un_mes(self):
        n = con_riesgos(self.c, {"pago_atrasado": {"supuesto": 30, "actual": 60}})
        viejo, nuevo = (next(x for x in p["partidas"] if x["id"] == "estados_pago")["flujo"] for p in (self.c, n))
        self.assertNotIn(10, nuevo)
        for m in range(11, 23):
            self.assertAlmostEqual(nuevo[m]["proyectado"], monto(viejo[m - 1]))

    def test_dos_semanas_parten_el_cobro_en_dos_meses(self):
        n = con_riesgos(self.c, {"pago_atrasado": {"supuesto": 30, "actual": 45}})
        viejo, nuevo = (next(x for x in p["partidas"] if x["id"] == "estados_pago")["flujo"] for p in (self.c, n))
        self.assertAlmostEqual(nuevo[10]["proyectado"], monto(viejo[10]) / 2)

    def test_atrasar_cobros_no_pierde_plata(self):
        n = con_riesgos(self.c, {"pago_atrasado": {"supuesto": 30, "actual": 52}})
        self.assertAlmostEqual(total(n, "estados_pago"), total(self.c, "estados_pago"))

    def test_lo_cerrado_no_cambia(self):
        for p in self.ps.values():
            a, b = indicadores(p)["meses"], indicadores(con_riesgos(p, VARIABLES))["meses"]
            self.assertEqual(a[:p["mes_actual"]], b[:p["mes_actual"]])

    def test_alza_de_costos_a_mano(self):
        d = diagnostico(self.c, {"alza_costos": {"supuesto": 100, "actual": 110}})
        por_comprar = sum(monto(c) for x in self.c["partidas"] if x["id"] in ("materiales", "subcontratos")
                          for m, c in x["flujo"].items() if m > 9)
        self.assertAlmostEqual(d["hoy"]["saldo_final"], d["proyectado"]["saldo_final"] - por_comprar * 0.1, delta=0.2)

    def test_causa_principal_es_la_que_mas_empeora(self):
        d = diagnostico(self.c, VARIABLES)
        self.assertEqual(d["causa_principal"], max(d["causas"], key=lambda c: c["empeora_en"])["riesgo"])

    def test_inmobiliaria_paga_el_credito_cuando_escritura(self):
        p = self.ps["inmobiliaria"]
        n = con_riesgos(p, {"venta_lenta": {"supuesto": 40, "actual": 28}})
        flujo = {x["id"]: x["flujo"] for x in n["partidas"]}
        self.assertEqual(min(flujo["pago_credito"]), min(flujo["escrituras"]))
        self.assertAlmostEqual(total(n, "pago_credito"), total(p, "pago_credito"))

    def test_vender_lento_cuesta_intereses_y_administracion_a_mano(self):
        p = self.ps["inmobiliaria"]
        d = diagnostico(p, {"venta_lenta": {"supuesto": 40, "actual": 28}})
        # Última venta: semana 96 -> 36 + 60/0,7 = 122 (hacia arriba): 26 semanas más.
        # Cada semana: 26/4 de intereses + 15/4 de administración = 10,25
        self.assertAlmostEqual(d["hoy"]["saldo_final"] - d["proyectado"]["saldo_final"], -26 * 10.25, delta=0.2)

    def test_escenarios_van_de_mejor_a_peor(self):
        for p in self.ps.values():
            e = escenarios(p)
            self.assertEqual(e[0]["saldo_final"], indicadores(p)["saldo_final"])
            for campo in ("saldo_peor", "saldo_final"):
                valores = [x[campo] for x in e]
                self.assertEqual(valores, sorted(valores, reverse=True), (p["rol"], campo))

    def test_escenarios_no_tocan_ventas(self):
        for p in self.ps.values():
            for e in escenarios(p):
                self.assertNotIn("venta_lenta", [c["riesgo"] for c in e["causas"]])
        self.assertNotIn("pago_atrasado", [c["riesgo"] for c in escenarios(self.ps["inmobiliaria"])[2]["causas"]])

    def test_con_choques_equivale_a_variables(self):
        self.assertEqual(con_choques(self.c, {"pago_atrasado": 4}),
                         con_riesgos(self.c, {"pago_atrasado": {"supuesto": 30, "actual": 60}}))

    def test_fecha(self):
        self.assertEqual(fecha({"mes_inicio": "2026-03-01"}, 10), "diciembre de 2026")
        self.assertEqual(fecha({"mes_inicio": "2026-03-01"}, 11), "enero de 2027")


if __name__ == "__main__":
    unittest.main()
