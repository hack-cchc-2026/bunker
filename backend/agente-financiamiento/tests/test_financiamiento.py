import copy
import json
import unittest
from pathlib import Path

from app import dominio
from bunker_shared import motor

BACKEND = Path(__file__).resolve().parents[2]
CASO = json.loads((BACKEND / "datos/ejemplos/constructora-demo/edificio/financiamiento.json").read_text(encoding="utf-8"))["datos"]
CASO["proyecto"] = next(o for o in json.loads((BACKEND.parent / "datos/edificio-api.json").read_text(encoding="utf-8")) if o["rol"] == "constructora")


def datos(dias=75, cupo=200_000_000, **mas):
    d = copy.deepcopy(CASO)
    d["pago"]["dias_avisados"], d["linea"]["cupo_clp"] = dias, cupo
    return {**d, **mas}


def opciones(d):
    return {o["id"]: o for o in dominio.comparar(d)["opciones"]}


class Financiamiento(unittest.TestCase):
    def test_calza_con_la_demo(self):
        c = dominio.comparar(datos())
        self.assertEqual((c["equilibrio_dias"], c["opciones"][0]["caja_minima_clp"]), (56, -314_900_000))

    def test_el_equilibrio_es_el_ultimo_dia_que_aguanta(self):
        self.assertEqual(dominio.comparar(datos(56))["recomendada"], "caja_propia")
        self.assertEqual(dominio.revisar(datos(56)), [])
        self.assertFalse(opciones(datos(57))["caja_propia"]["alcanza"])

    def test_el_costo_del_factoring_a_mano(self):
        p = motor.preparar(CASO["proyecto"])
        # 90 % de anticipo, 1,5 % al mes y 0,3 % de comisión
        _, costo, recibe = dominio.con_factoring(p, datos(), {11})  # 477,53 millones, cedida al presentarla: 75 días hasta que pagan
        self.assertEqual((recibe, costo), (429_777_000, round(429_777_000 * 0.015 * 2.5 + 477_530_000 * 0.003)))
        _, costo, _ = dominio.con_factoring(p, datos(), {10})  # 438,9 millones, ya presentada: se cede el mes que viene y quedan 45 días
        self.assertEqual(costo, round(395_010_000 * 0.015 * 1.5 + 438_900_000 * 0.003))

    def test_calza_con_un_calculo_hecho_aparte(self):
        """Cifras de la revisión de Mauricio (T199), escritas sin ver este código."""
        p = motor.preparar(CASO["proyecto"])
        _, costo, _ = dominio.con_factoring(p, datos(), {11, 12})
        self.assertAlmostEqual(costo / 1e6, 36.43, delta=0.01)

    def test_ceder_no_crea_ni_pierde_plata(self):
        p = motor.preparar(CASO["proyecto"])
        final = lambda x: motor.saldos(x)[-1]["saldo_clp"]
        con, costo, _ = dominio.con_factoring(p, datos(), {10, 12})
        self.assertAlmostEqual(final(motor.atrasar(p, 45)) - final(con), costo, delta=200_000)  # el motor redondea a $100.000

    def test_recomienda_lo_mas_barato_que_alcanza(self):
        o = opciones(datos())
        self.assertFalse(o["linea"]["alcanza"])
        self.assertIn("cupo", o["linea"]["por_que_no"])
        self.assertLess(o["mixta"]["costo_clp"], o["factoring"]["costo_clp"])
        self.assertLessEqual(o["mixta"]["deuda_clp"], 200_000_000)
        self.assertEqual(dominio.comparar(datos())["recomendada"], "mixta")
        self.assertEqual(dominio.comparar(datos(cupo=10**9))["recomendada"], "linea")
        self.assertEqual(dominio.comparar(datos(cupo=0))["recomendada"], "factoring")

    def test_la_combinacion_se_sostiene_hasta_pagar_la_deuda(self):
        """Con 6 meses recomendaba ceder los meses 11 y 14: un mes después la línea pasaba el cupo."""
        p, usar = motor.preparar(CASO["proyecto"]), lambda ceder, meses: motor.con_linea(dominio.con_factoring(p, datos(), ceder)[0], 0.8, 0, meses)
        self.assertLess(usar({11, 14}, 6)[1], 200_000_000)
        self.assertGreater(usar({11, 14}, 7)[1], 265_000_000)
        mixta = opciones(datos())["mixta"]
        self.assertEqual((mixta["facturas"], mixta["deuda_final_clp"]), (2, 0))
        self.assertAlmostEqual(mixta["costo_clp"] / 1e6, 39.38, delta=0.01)
        _, deuda, _, final = usar({12, 15}, 12)  # hasta el último mes de la obra
        self.assertEqual((deuda, final), (mixta["deuda_clp"], 0))

    def test_dice_que_facturas_se_ceden(self):
        for meses in (6, 10):
            for cupo in (0, 200_000_000):
                for id, o in opciones(datos(cupo=cupo, horizonte_meses=meses)).items():
                    if id not in ("factoring", "mixta"):
                        self.assertNotIn("ceder", o)
                        continue
                    filas = o["ceder"]
                    self.assertEqual((len(filas), filas), (o["facturas"], sorted(filas, key=lambda x: x["mes"])))
                    self.assertEqual(sum(x["adelanto_clp"] for x in filas), o["recibe_clp"] - o.get("deuda_clp", 0))

    def test_una_factura_por_presentar_se_distingue(self):
        p = motor.preparar(CASO["proyecto"])  # la obra va en noviembre de 2026, mes 9
        ya, falta = dominio.facturas_a_ceder(p, datos(), {11, 10})
        self.assertEqual(ya, {"partida": "estados_de_pago_in", "nombre": "Estados de pago", "mes": "2026-12-01", "monto_clp": 438_900_000,
                              "adelanto_clp": 395_010_000, "presentacion": "2026-11-01", "presentada": True})
        self.assertEqual((falta["mes"], falta["presentacion"], falta["presentada"]), ("2027-01-01", "2026-12-01", False))

    def test_los_supuestos_dicen_lo_que_puede_mover_la_cuenta(self):
        dice = lambda dias: " ".join(dominio._supuestos(dominio.con_cambios(datos(), dias_avisados=dias)))
        self.assertIn("reparte cada pago entre dos meses", dice(75))
        self.assertNotIn("entre dos meses", dice(90))  # 60 días después son dos meses justos
        self.assertIn("Falta leer el contrato de la línea", dice(75))

    def test_dos_facturas_el_mismo_mes_son_dos_filas(self):
        d = datos()
        pago = next(x for x in d["proyecto"]["partidas"] if x["id"] == "estados_de_pago_in")
        d["proyecto"]["partidas"].append({**copy.deepcopy(pago), "id": "otro_pago"})
        filas = dominio.facturas_a_ceder(motor.preparar(d["proyecto"]), d, {11})
        self.assertEqual([x["partida"] for x in filas], ["estados_de_pago_in", "otro_pago"])
        self.assertEqual(dominio.con_factoring(motor.preparar(d["proyecto"]), d, {11})[2], sum(x["adelanto_clp"] for x in filas))

    def test_toda_salida_recomendada_respeta_la_linea_roja(self):
        for dias in (57, 60, 75, 90, 120):
            for roja in (0, 100_000_000):
                c = dominio.comparar(datos(dias, linea_roja_clp=roja))
                elegida = next((o for o in c["opciones"] if o["id"] == c["recomendada"]), None)
                if elegida:
                    self.assertGreaterEqual(elegida["caja_minima_clp"], roja - 100_000)

    def test_mas_dias_nunca_sale_mas_barato(self):
        costos = [opciones(datos(d, cupo=0))["factoring"]["costo_clp"] for d in (60, 75, 90, 120)]
        self.assertEqual(costos, sorted(costos))

    def test_la_tasa_que_empata(self):
        tasa = dominio.comparar(datos())["tasa_equilibrio_pct"]
        tarde = motor.atrasar(motor.preparar(CASO["proyecto"]), 45)
        self.assertAlmostEqual(motor.con_linea(tarde, tasa, 0, CASO["horizonte_meses"])[2] / opciones(datos())["factoring"]["costo_clp"], 1, delta=0.01)

    def test_si_nada_alcanza_lo_dice(self):
        h, = dominio.revisar(datos(linea_roja_clp=5_000_000_000))
        self.assertIn("gerencia", h.accion_recomendada)
        self.assertIsNone(h.impacto_clp)

    def test_el_aviso(self):
        h, = dominio.revisar(datos())
        self.assertEqual(h.titulo, "¿Factoring o caja propia? Tu caja aguanta hasta 56 días y avisan 75")
        self.assertIn("Si el cliente no paga, hay que devolver el adelanto", h.accion_recomendada)
        self.assertEqual((h.efecto_caja.costo_clp, h.efecto_caja.dias_atraso_max), (0, 0))  # es una salida, no otro problema
        self.assertEqual([h.id], [x.id for x in dominio.revisar(datos())])

    def test_datos_que_no_se_pueden_usar(self):
        for cambio in ({"anticipo_pct": 130}, {"descuento_mensual_pct": -1}, {"con_responsabilidad": "sí"}, {"comision_pct": None}):
            d = datos()
            d["factoring"].update(cambio)
            with self.assertRaises(ValueError):
                dominio.comparar(d)
        with self.assertRaises(ValueError):
            dominio.comparar(datos(horizonte_meses=40))
        d = datos()
        del d["linea"]
        with self.assertRaises(KeyError):
            dominio.revisar(d)

    def test_muestra_las_condiciones_usadas(self):
        s = " ".join(dominio.comparar(datos())["supuestos"])
        for x in ("90 %", "1,5 %", "0,3 %", "0,8 %", "$200.000.000", "75 días", "devolver el adelanto"):
            self.assertIn(x, s)

    def test_con_otro_supuesto(self):
        d = datos()
        self.assertEqual(dominio.comparar(dominio.con_cambios(d, dias_avisados=90))["opciones"], dominio.comparar(datos(90))["opciones"])
        self.assertGreater(opciones(dominio.con_cambios(d, tasa_linea_pct=2))["linea"]["costo_clp"], opciones(d)["linea"]["costo_clp"])
        self.assertGreater(opciones(dominio.con_cambios(d, descuento_factoring_pct=3))["factoring"]["costo_clp"], opciones(d)["factoring"]["costo_clp"])
        self.assertEqual(dominio.comparar(dominio.con_cambios(d, dias_avisados=10))["recomendada"], "caja_propia")

    def test_no_cambia_lo_que_recibe(self):
        d = datos()
        antes = copy.deepcopy(d)
        dominio.revisar(d)
        self.assertEqual(d, antes)
