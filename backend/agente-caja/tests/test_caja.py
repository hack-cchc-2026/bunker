import copy
import json
import unittest
from pathlib import Path

from app import dominio
from app.costos import leer_costos
from bunker_shared import motor

RAIZ = Path(__file__).resolve().parents[3]
OBRAS = {o["rol"]: o for o in json.loads((RAIZ / "datos" / "edificio-api.json").read_text(encoding="utf-8"))}


def datos(avisados=75, **mas):
    return {"fecha": "2026-12-19", "proyecto": OBRAS["constructora"], "contratista": OBRAS["contratista"],
            "pago": {"fecha_aviso": "2026-12-18", "dias_pactados": 30, "dias_avisados": avisados}, "linea_roja_clp": 0, "horizonte_meses": 6, **mas}


class Caja(unittest.TestCase):
    def test_calza_con_el_motor_y_el_consejero(self):
        h, = dominio.revisar(datos())
        p = motor.preparar(OBRAS["constructora"])
        directo = motor.falta_caja.diagnostico(p, {"pago_atrasado": {"supuesto": 30, "actual": 75}})["hoy"]
        self.assertEqual(h.impacto_clp, round(directo["falta_maxima"] * 1_000_000))
        self.assertEqual((h.impacto_clp, h.severidad, h.fecha_impacto.isoformat()), (314_900_000, "critica", "2027-01-01"))
        self.assertIn("a 45 días, con fechas fijas", h.accion_recomendada)
        self.assertIn("$66.600.000", h.accion_recomendada)  # el mismo límite que muestra la demo

    def test_si_la_caja_alcanza_no_avisa(self):
        self.assertEqual(dominio.revisar(datos(30)), [])

    def test_avisa_aunque_el_pago_llegue_a_tiempo(self):
        h, = dominio.revisar(datos(30, linea_roja_clp=2_000_000_000))
        self.assertIn("gerencia", h.accion_recomendada)

    def test_costo_y_atraso_empeoran_la_caja(self):
        base, costo = dominio.meta(datos()), dominio.meta(datos(), costo_clp=10_000_000)
        self.assertEqual(base["peor_saldo_clp"] - costo["peor_saldo_clp"], 10_000_000)
        self.assertNotEqual(dominio.meta(datos(), dias_atraso=28), base)

    def test_mas_atraso_nunca_mejora_la_meta(self):
        metas = [dominio.meta(datos(), dias_atraso=n) for n in (0, 13, 60, 120, 140, 160, 196, 300)]
        saldos = [m["peor_saldo_clp"] for m in metas]
        self.assertEqual(saldos, sorted(saldos, reverse=True))
        self.assertFalse(any(m["cumple"] for m in metas))

    def test_horizonte(self):
        self.assertTrue(dominio.meta(datos(horizonte_meses=1))["cumple"])

    def test_no_cambia_los_datos_que_recibe(self):
        d = datos()
        antes = copy.deepcopy(d)
        dominio.revisar(d)
        dominio.meta(d, 5_000_000, 14)
        self.assertEqual(d, antes)

    def test_los_costos_se_leen_aparte_y_solo_se_suman(self):
        x = {"presupuesto_uf": 100, "costo_real_uf": 120, "materiales_por_comprar_uf": 5}
        self.assertEqual(leer_costos({"partidas": [x | {"nombre": "Muros"}, x | {"nombre": "Techo", "costo_real_uf": 10}]}),
                         {"presupuesto_uf": 200, "costo_real_uf": 130, "por_comprar_uf": 10, "partidas_sobre_presupuesto": ["Muros"]})
