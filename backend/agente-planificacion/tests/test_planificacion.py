import copy
import json
import unittest
from datetime import date
from pathlib import Path

from app import dominio

EJEMPLO = Path(__file__).resolve().parents[2] / "datos" / "ejemplos" / "constructora-demo" / "edificio" / "planificacion.json"


def partida(**mas):
    """100 días de plazo, del 1 de enero al 10 de abril. Al 10 de febrero van 40 días: debería llevar 40 %."""
    return {"id": "muros", "nombre": "Muros", "inicio": "2027-01-01", "termino": "2027-04-10", "avance_pct": 40, "critica": True, **mas}


def revisar(*partidas, fecha="2027-02-10", medido=None, gasto=1_000_000):
    return dominio.revisar({"fecha": fecha, "fecha_avance": medido or fecha, "gasto_general_dia_clp": gasto, "partidas": list(partidas)})


def rango(h):
    return h.efecto_caja.dias_atraso_min, h.efecto_caja.dias_atraso_max


class Planificacion(unittest.TestCase):
    def test_a_mano(self):
        # Lleva 32 de 40: perdió 8 días. A ese ritmo, 40 días por cada 32 %, termina en 125 en vez de 100.
        h, = revisar(partida(avance_pct=32))
        self.assertEqual((h.id, rango(h), h.impacto_clp, h.severidad), ("planificacion/muros/atraso", (8, 25), 25_000_000, "critica"))
        self.assertIn("entre 8 y 25 días", h.titulo)
        self.assertEqual((h.evidencia[0].ref, h.evidencia[0].valor), ("planificacion/muros/avance_pct", 32))
        self.assertEqual(h.efecto_caja.costo_clp, 0)  # la plata la pone el motor: aquí sería contarla dos veces

    def test_no_avisa_si_va_al_dia(self):
        for caso in ({}, {"avance_pct": 55}, {"avance_pct": 39.5}, {"avance_pct": 100}, {"inicio": "2027-02-10", "avance_pct": 0}, {"inicio": "2027-03-01", "avance_pct": 0}):
            with self.subTest(caso):
                self.assertEqual(revisar(partida(**caso)), [])

    def test_si_no_es_critica_no_mueve_la_obra(self):
        h, = revisar(partida(avance_pct=32, critica=False))
        self.assertEqual((h.severidad, h.impacto_clp, rango(h), h.efecto_caja.costo_clp), ("baja", None, (0, 0), 0))
        self.assertIn("no la marca como crítica", h.titulo)

    def test_usa_el_avance_programado_de_la_obra(self):
        # Al día 20 de 100 el programa pide solo 10 %, porque la partida parte lento: no es un atraso.
        self.assertEqual(revisar(partida(avance_programado_pct=10, avance_pct=10), fecha="2027-01-21"), [])
        self.assertEqual(len(revisar(partida(avance_pct=10), fecha="2027-01-21")), 1)  # sin programa, se supone parejo
        h, = revisar(partida(avance_programado_pct=50, avance_pct=40))
        self.assertEqual(rango(h), (10, 25))  # perdió 10 puntos de 100 días; a ese ritmo toma 50/40 del plazo

    def test_cuenta_hasta_que_se_midio(self):
        h, = revisar(partida(avance_pct=32), fecha="2027-03-01", medido="2027-02-10")
        self.assertEqual((rango(h), h.fecha, h.evidencia[0].fecha), ((8, 25), date(2027, 3, 1), date(2027, 2, 10)))

    def test_con_poco_avance_dice_al_menos(self):
        # Bajo 10 % el máximo se calcula como si llevara 10 %: avanzar menos nunca se ve mejor.
        for avance in (0, 5, 9.99):
            h, = revisar(partida(avance_pct=avance))
            self.assertEqual(rango(h), (int(40 - avance), 300))
            self.assertIn("días de atraso, y 300 o más si no mejora el ritmo", h.titulo)
            self.assertIn("al menos", h.titulo)
            self.assertEqual(h.confianza, 0.5)

        h, = revisar(partida(avance_programado_pct=8, avance_pct=0))
        self.assertEqual(rango(h), (8, 8))
        h, = revisar(partida(avance_programado_pct=8, avance_pct=3))  # el máximo nunca baja del mínimo
        self.assertEqual(rango(h), (5, 5))

    def test_plazo_vencido(self):
        for mas in ({}, {"avance_programado_pct": 90}):  # vencido, el programa entregado ya no manda
            h, = revisar(partida(avance_pct=97, **mas), fecha="2027-04-20")
            self.assertEqual(rango(h), (12, 13))
        self.assertEqual(len(revisar(partida(avance_pct=60, avance_programado_pct=60), fecha="2027-04-10")), 1)  # último día
        # Al 20 de abril van 109 días y lleva 90 %: perdió 19. Al ritmo real termina en 121,1.
        h, = revisar(partida(avance_pct=90), fecha="2027-04-20")
        self.assertEqual((rango(h), h.fecha_impacto), ((19, 22), date(2027, 4, 20)))

    def test_un_atraso_enorme_no_rompe_el_contrato(self):
        h, = revisar(partida(avance_pct=10), fecha="2030-01-01")
        self.assertEqual(rango(h), (730, 730))
        self.assertEqual(h.confianza, 0.5)
        self.assertIn("al menos 730", h.titulo)

    def test_sin_gasto_general_avisa_los_dias_y_no_la_plata(self):
        h, = revisar(partida(avance_pct=32), gasto=None)
        self.assertEqual((h.impacto_clp, h.severidad, rango(h)), (None, "media", (8, 25)))

    def test_una_critica_nunca_queda_escondida(self):
        h, = revisar(partida(avance_pct=32), gasto=0)
        self.assertEqual((h.impacto_clp, h.severidad), (0, "media"))

    def test_bordes(self):
        self.assertEqual(revisar(partida(avance_pct=100), fecha="2027-06-01"), [])  # terminada, con el plazo vencido
        h, = revisar(partida(avance_pct=39), gasto=1_000_000)
        self.assertEqual((rango(h), h.severidad), ((1, 3), "media"))  # un día justo ya se avisa
        h, = revisar(partida(inicio="2027-02-01", termino="2027-02-01", avance_pct=50))  # partida de un solo día
        self.assertEqual(rango(h), (8, 17))
        with self.assertRaises(ValueError):
            revisar(partida(inicio="2027-02-02", termino="2027-02-01"))
        h, = revisar(partida(avance_pct=32.5))
        self.assertEqual((h.evidencia[0].valor, h.fecha, h.fecha_impacto, h.confianza, h.decide),
                         (32.5, date(2027, 2, 10), date(2027, 4, 10), 0.8, "Administrador de obra"))
        self.assertEqual([revisar(partida(avance_pct=x))[0].confianza for x in (9.9, 10)], [0.5, 0.8])

    def test_datos_que_no_se_pueden_usar(self):
        malas = [{"avance_pct": x} for x in (None, "32", True, -1, 101, float("nan"))]
        malas += [{"critica": None}, {"id": ""}, {"id": "a/b"}, {"id": "muros "}, {"id": "Muros"}, {"id": 7}, {"nombre": None}, {"nombre": " "}, {"nombre": "x" * 81}, {"avance_programado_pct": 120}, {"avance_programado_pct": "40"}, {"avance_programado_pct": 30, "inicio": "2027-03-01"}, {"termino": "2026-12-01"}, {"termino": "pronto"}, {"inicio": None}]
        for mala in malas:
            with self.subTest(mala), self.assertRaises((ValueError, KeyError, TypeError)):
                revisar(partida(**mala))
        with self.assertRaises(ValueError):
            revisar(partida(), partida())
        with self.assertRaises(ValueError):
            revisar()
        with self.assertRaises(ValueError):
            revisar(partida(), medido="2027-02-11")
        self.assertEqual(revisar(partida(), fecha="2027-03-13", medido="2027-02-10"), [])
        with self.assertRaises(ValueError):  # más de un mes: no se sabe si va al día
            revisar(partida(), fecha="2027-03-14", medido="2027-02-10")
        for gasto in (-1, "1000000", float("nan"), float("inf"), 1e308, 10 ** 400):
            with self.subTest(gasto), self.assertRaises(ValueError):
                revisar(partida(), gasto=gasto)
        sin_avance = partida()
        del sin_avance["avance_pct"]
        with self.assertRaises(KeyError):
            revisar(sin_avance)

    def test_al_repetir_da_el_mismo_id_aunque_cambie_el_avance(self):
        antes, despues = revisar(partida(avance_pct=32)), revisar(partida(avance_pct=35), fecha="2027-02-12")
        self.assertEqual(antes[0].id, despues[0].id)

    def test_el_ejemplo(self):
        caso = json.loads(EJEMPLO.read_text(encoding="utf-8"))
        original = copy.deepcopy(caso["datos"])
        gruesa, electrica = dominio.revisar(caso["datos"])
        self.assertEqual((gruesa.partida, rango(gruesa), gruesa.impacto_clp, gruesa.severidad), ("obra_gruesa", (7, 13), 13_520_000, "media"))
        self.assertEqual((electrica.partida, electrica.severidad), ("instalacion_electrica", "baja"))
        self.assertEqual(caso["datos"], original)
        self.assertEqual(set(caso["respaldos"]), {f"planificacion/{x['id']}/avance_pct" for x in original["partidas"]})
