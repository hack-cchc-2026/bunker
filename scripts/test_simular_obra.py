import copy
import json
import unittest
from datetime import date

import simular_obra as s

D = json.loads(s.SALIDA.read_text(encoding="utf-8"))
F, DIAS, CASOS = D["fechas"], D["dias"], ("sin_actuar", "rescate")
P = s.motor.preparar(s.caso()["proyecto"])


class Simulacion(unittest.TestCase):
    def test_el_archivo_esta_al_dia(self):
        self.assertEqual(s.SALIDA.read_text(encoding="utf-8"), s.texto(s.simular()), "Corre python scripts/simular_obra.py")

    def test_con_pago_a_30_dias_la_obra_no_se_frena_y_la_plata_cuadra(self):
        corrida, motor = s.frenar(P, 0), s.cierres(P)
        self.assertTrue(all(abs(m["ritmo"] - 1) < 1e-9 for m in corrida))
        for m in corrida:
            if m["mes"] in motor:
                self.assertAlmostEqual(m["caja"], motor[m["mes"]], delta=0.06)  # el motor redondea a $100.000

    def test_el_freno_corre_la_plata_pero_no_la_pierde(self):
        """Al final solo cambian los gastos generales de los meses de más."""
        normal, frenada = s.frenar(P, 0), s.frenar(P, 45)
        generales = next(x for x in P["partidas"] if x["tipo"] == "gastos_generales")["flujo"][18]["proyectado"]
        meses = sum(1 for a, b in zip([{"hecho": 10}] + frenada, frenada) if b["mes"] > 18 and a["hecho"] < 19 - 1e-9)
        self.assertGreater(meses, 0)
        self.assertAlmostEqual(normal[-1]["caja"] - frenada[-1]["caja"], meses * generales, delta=0.1)
        self.assertGreaterEqual(min(m["caja"] for m in frenada), -0.1)

    def test_mas_dias_de_pago_frenan_mas(self):
        atrasos = [sum(1 - m["ritmo"] for m in s.frenar(P, d)) for d in (0, 26, 45, 60)]
        self.assertEqual(atrasos[:2], [0, 0])  # 56 días es lo que aguanta
        self.assertTrue(0 < atrasos[2] < atrasos[3])

    def test_las_cifras_calzan_con_lo_que_dice_alba(self):
        c = s.agente("agente-financiamiento").comparar(s.caso())
        mejor = next(o for o in c["opciones"] if o["id"] == c["recomendada"])
        self.assertEqual((c["equilibrio_dias"], c["recomendada"]), (56, "mixta"))
        self.assertEqual(max(x["sin_actuar"]["caja_falta_clp"] for x in DIAS), 314_900_000)
        self.assertEqual(-c["opciones"][0]["caja_minima_clp"], 314_900_000)
        self.assertEqual(D["rescate"]["costo_clp"], mejor["costo_clp"])
        self.assertEqual(round(mejor["costo_clp"] / 1e6, 1), 39.4)
        self.assertEqual(min(x["rescate"]["caja_clp"] for x in DIAS), mejor["caja_minima_clp"])

    def test_fechas_en_orden(self):
        self.assertTrue(F["inicio"] < F["aviso"] <= F["hoy"] < F["entrega_plan"] < F["entrega_rescate"] < F["entrega_sin_actuar"] <= F["fin"])
        fechas = [x["fecha"] for x in DIAS]
        self.assertEqual((fechas, fechas[0], fechas[-1]), (sorted(set(fechas)), F["inicio"], F["fin"]))
        for t in D["tareas"]:
            for k in ("plan", *CASOS):
                self.assertLess(*t[k])
            self.assertTrue(t["plan"][1] <= t["rescate"][1] <= t["sin_actuar"][1], t["id"])
        for k in ("plan", *CASOS):
            self.assertEqual(max(t[k][1] for t in D["tareas"]), F[f"entrega_{k}"])

    def test_el_avance_no_retrocede_y_termina(self):
        for leer in (lambda x: x["plan"], lambda x: x["sin_actuar"]["avance"], lambda x: x["rescate"]["avance"]):
            for id in leer(DIAS[0]):
                v = [leer(x)[id] for x in DIAS]
                self.assertEqual((v, v[0], v[-1]), (sorted(v), 0, 1), id)

    def test_el_plan_va_adelante(self):
        for x in DIAS:
            for id, a in x["sin_actuar"]["avance"].items():
                self.assertLessEqual(a, x["rescate"]["avance"][id])
                # los tabiques van hoy dos puntos sobre el programa: es un dato del caso
                self.assertLessEqual(a, x["plan"][id] + (0.021 if id == "tabiques" else 0))

    def test_hoy_calza_con_la_planificacion(self):
        hoy = next(x for x in DIAS if x["fecha"] == F["hoy"])
        for t in s.leer("planificacion")["partidas"]:
            self.assertAlmostEqual(hoy["plan"][t["id"]], t["avance_programado_pct"] / 100)
            for k in CASOS:
                self.assertAlmostEqual(hoy[k]["avance"][t["id"]], t["avance_pct"] / 100)
        self.assertEqual(hoy["sin_actuar"]["atraso_dias"], 7)

    def test_los_14_pisos_en_las_tres_partidas(self):
        for partida in set(s.PARTIDA.values()):
            pisos = {n for t in D["tareas"] if t["partida"] == partida for n in range(t["pisos"][0], t["pisos"][1] + 1)}
            self.assertEqual(pisos, set(range(1, 15)))

    def test_la_multa(self):
        self.assertEqual(D["multa"], {"uf_dia": 75, "tope_uf": 7500, "por_confirmar": True})
        entrega = date.fromisoformat(F["entrega_plan"])
        for k in CASOS:
            for x in DIAS:
                corre = (min(date.fromisoformat(x["fecha"]), date.fromisoformat(F[f"entrega_{k}"])) - entrega).days
                self.assertEqual(x[k]["multa_uf"], min(7500, 75 * max(0, corre)))
        r = D["rescate"]
        self.assertEqual(DIAS[-1]["rescate"]["multa_uf"], r["multa_sin_uf"])  # nadie ha aceptado todavía
        self.assertEqual(r["multa_con_uf"], 75 * 7)  # el atraso propio no se borra

    def test_el_flujo_calza_con_lo_que_entra_a_la_caja(self):
        plan, frenada = s.flujo(P, s.COBRO, "ingreso"), s.frenar(P, 45)
        for m in frenada:
            for x in DIAS:
                if x["fecha"] >= F["hoy"] and x["fecha"][:7] == s.motor.fecha_de(P, m["mes"]).isoformat()[:7] and m["mes"] in plan:
                    self.assertAlmostEqual(x["sin_actuar"]["flujo"], min(1, m["cobro"] / plan[m["mes"]]), delta=1e-4)
            if s.motor.fecha_de(P, m["mes"]).isoformat() <= F["fin"]:  # «atrasado»: siempre ha cobrado menos que en el plan
                self.assertLess(sum(y["cobro"] for y in frenada if y["mes"] <= m["mes"]), sum(v for k, v in plan.items() if 9 < k <= m["mes"]))
        for x in DIAS:
            for k in CASOS:
                tarde = x["fecha"] >= F["hoy"]
                self.assertEqual(x[k]["pago"], "atrasado" if tarde else "al_dia")
                self.assertTrue(0 <= x[k]["flujo"] <= 1 and (tarde or x[k]["flujo"] == 1))

    def test_el_rescate_parte_cuando_llega_la_plata(self):
        plata = s.dia(date.fromisoformat(F["hoy"]), s.DIAS_TRAMITE).isoformat()
        for x in DIAS:
            a, b = x["sin_actuar"], x["rescate"]
            if x["fecha"] < plata:
                self.assertEqual((a["caja_clp"], a["caja_falta_clp"], 0), (b["caja_clp"], b["caja_falta_clp"], b["linea_disponible_clp"]))
            else:
                self.assertEqual(b["caja_falta_clp"], 0)
                self.assertGreater(b["linea_disponible_clp"], 0)
        mixta = next(o for o in s.agente("agente-financiamiento").comparar(s.caso())["opciones"] if o["id"] == "mixta")
        self.assertAlmostEqual(min(x["rescate"]["linea_disponible_clp"] for x in DIAS if x["fecha"] >= plata), 200_000_000 - mixta["deuda_clp"], delta=2)

    def test_la_carta_no_cuenta_la_caja_ni_cita_leyes(self):
        c = D["carta"]["texto"]
        dias = (D["rescate"]["multa_sin_uf"] - D["rescate"]["multa_con_uf"]) // 75
        self.assertIn(f"aumento de plazo de {dias} días", c)
        for x in ("$", "caja", "banco", "factoring", "financiamiento", "ley", "cláusula", "artículo"):
            self.assertNotIn(x, c.lower())

    def test_los_supuestos_se_leen_sin_nombres_de_campos(self):
        for x in D["supuestos"]:
            self.assertNotRegex(x, r"`|\w_\w")

    def test_cada_plazo_calza_con_el_agente_de_financiamiento(self):
        for dias, salida, cuesta in ((60, "linea", 2_005_479), (75, "mixta", 39_381_782), (90, "mixta", 60_727_691)):
            with self.subTest(dias=dias):
                d = json.loads(s.archivo(dias).read_text(encoding="utf-8"))
                self.assertEqual(s.archivo(dias).read_text(encoding="utf-8"), s.texto(s.simular(dias)), "Corre python scripts/simular_obra.py")
                c = s.agente("agente-financiamiento").comparar(s.caso(dias))
                mejor = next(o for o in c["opciones"] if o["id"] == c["recomendada"])
                self.assertEqual((c["dias_avisados"], c["recomendada"], mejor["costo_clp"]), (dias, salida, cuesta))
                self.assertEqual((d["pago"]["avisado_dias"], d["rescate"]["costo_clp"]), (dias, cuesta))
                self.assertEqual(max(x["sin_actuar"]["caja_falta_clp"] for x in d["dias"]), -c["opciones"][0]["caja_minima_clp"])
                plata = s.dia(date.fromisoformat(d["fechas"]["hoy"]), s.DIAS_TRAMITE).isoformat()
                self.assertEqual(min(x["rescate"]["caja_clp"] for x in d["dias"] if x["fecha"][:7] > plata[:7]), mejor["caja_minima_clp"])
                espera = -min(x["rescate"]["caja_clp"] for x in d["dias"])
                self.assertEqual("mientras llega la plata" in " ".join(d["supuestos"]), espera > 5e5)  # si falta plata en la espera, se dice
                libre = min(x["rescate"]["linea_disponible_clp"] for x in d["dias"] if x["fecha"] >= plata)
                self.assertAlmostEqual(libre, 200_000_000 - mejor.get("deuda_clp", mejor["recibe_clp"]), delta=2)
                # solo se nombra al factoring si de verdad se ceden facturas
                dicho = " ".join([d["rescate"]["titulo"], *d["supuestos"]]).lower()
                self.assertEqual("factoring" in dicho, bool(mejor.get("facturas")))
                self.assertIn(f"pagarán a {dias} días", d["carta"]["texto"])
                self.assertEqual((set(d), set(d["rescate"]), set(d["dias"][0]["rescate"])), (set(D), set(D["rescate"]), set(DIAS[0]["rescate"])))

    def test_el_atraso_y_la_multa_se_dicen_como_son_en_cada_plazo(self):
        esperado = {60: ("unos 17 días", "cerca de 1.280 UF"), 75: ("unos 3 meses", "cerca de 7.000 UF"), 90: ("unos 7 meses", "llega al tope de 7.500 UF")}
        antes = 0
        for dias in s.PLAZOS:
            d = json.loads(s.archivo(dias).read_text(encoding="utf-8"))
            tarde = (date.fromisoformat(d["fechas"]["entrega_sin_actuar"]) - date.fromisoformat(d["fechas"]["entrega_plan"])).days
            self.assertGreater(tarde, antes)
            antes = tarde
            self.assertIn(esperado[dias][0], d["textos"]["atraso"])
            self.assertIn(esperado[dias][1], d["textos"]["multa"])
            self.assertEqual(max(x["sin_actuar"]["multa_uf"] for x in d["dias"]), min(7500, 75 * tarde))

    def test_no_cambia_el_caso(self):
        antes = copy.deepcopy(P)
        s.frenar(P, 45)
        self.assertEqual(P, antes)


if __name__ == "__main__":
    unittest.main()
