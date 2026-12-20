"""La carta Gantt como programa del Edificio T3: dónde va cada partida y cómo se corren sus fechas con la obra frenada."""
import json
import unittest
from datetime import date, timedelta

import gantt_3d as g
import simular_obra as s

HOY, PLAN = date(2026, 12, 19), date(2027, 8, 31)


def fila(id, nombre, avance, original, lento=None, mejorado=None, manda=False):
    return {"id": id, "nombre": nombre, "avance": avance, "manda": manda, "original": original, "lento": lento or original, "mejorado": mejorado or original}


PARTIDAS = [fila("a", "Obra gruesa, pisos 1 al 8", 100, ["2026-03-01", "2026-10-04"]),
            fila("b", "Obra gruesa, pisos 9 al 14", 58, ["2026-10-05", "2027-01-29"], ["2026-10-05", "2027-02-20"], ["2026-10-05", "2027-02-04"]),
            fila("c", "Terminaciones, pisos 1 al 14", 0, ["2027-02-10", "2027-08-31"], ["2027-03-01", "2027-10-30"], ["2027-02-05", "2027-07-24"], True)]
CARTA = {"archivo": "Gantt.xlsx", "partidas": PARTIDAS}
TAREAS = g.tareas(PARTIDAS)
programa = lambda ritmo, juego="lento": g.Programa(ritmo, TAREAS, HOY, juego, PLAN)


class Ubicar(unittest.TestCase):
    def test_cada_partida_va_en_su_lugar(self):
        for nombre, partida, pisos in (("Obra gruesa, pisos 9 al 14", "obra_gruesa", [9, 14]), ("Hormigón de losas", "obra_gruesa", [1, 14]), ("Fundaciones", "obra_gruesa", [1, 14]),
                                       ("Instalación eléctrica, pisos 1 al 8", "instalaciones", [1, 8]), ("Ascensores", "instalaciones", [1, 1]), ("Tabiques, piso 3", "terminaciones", [3, 3]),
                                       ("Tabiques, pisos 14 a 9", "terminaciones", [9, 14]), ("Pintura, pisos 10 al 40", "terminaciones", [1, 1]), ("Impermeabilización de cubierta", "terminaciones", [14, 14]),
                                       ("Ventanas y fachada", "terminaciones", [1, 14]), ("Entrega del edificio", "terminaciones", [1, 1])):
            with self.subTest(nombre):
                self.assertEqual((g.partida(nombre), g.pisos(nombre)), (partida, pisos))


class Fechas(unittest.TestCase):
    def test_sin_freno_son_las_fechas_del_archivo(self):
        for juego in ("lento", "mejorado"):
            p = programa(lambda d: 1, juego)
            self.assertEqual(p.fechas, {t["id"]: t[juego] for t in TAREAS.values()})
            self.assertEqual(p.entrega, TAREAS["c"][juego][1])

    def test_el_avance_nunca_baja_y_pasa_por_el_medido(self):
        for ritmo in (lambda d: 1, lambda d: .4, lambda d: 0 if d.month in (2, 3) else 1):
            p = programa(ritmo)
            for t in TAREAS.values():
                camino = [p.avance(t, date(2026, 3, 1) + timedelta(days=n)) for n in range(0, 1100, 3)]
                self.assertEqual(camino, sorted(camino), t["nombre"])
                self.assertTrue(camino[0] >= 0 and camino[-1] == 1)
            self.assertAlmostEqual(p.avance(TAREAS["b"], HOY), .58)

    def test_el_atraso_final_es_la_entrega_menos_el_plan(self):
        for ritmo in (lambda d: 1, lambda d: .5, lambda d: 0 if d.month == 2 else 1):
            p = programa(ritmo)
            self.assertAlmostEqual(p.atraso(p.entrega), (p.entrega - PLAN).days, delta=1)
            self.assertEqual(p.atraso(HOY), 0)
        self.assertEqual(programa(lambda d: 1, "mejorado").atraso(PLAN), 0)  # terminar antes no es atraso

    def test_si_no_termina_lo_dice(self):
        with self.assertRaisesRegex(ValueError, "^Con ese pago"):
            programa(lambda d: 0)


class Simulacion(unittest.TestCase):
    def test_usa_la_carta_y_el_pago(self):
        normal, tarde = (s.simular(n, gantt=CARTA) for n in (30, 90))
        self.assertEqual([t["nombre"] for t in normal["tareas"]], [p["nombre"] for p in PARTIDAS])
        self.assertEqual([normal["fechas"][f"entrega_{k}"] for k in ("plan", "sin_actuar", "rescate")], ["2027-08-31", "2027-10-30", "2027-07-24"])
        self.assertEqual({x["sin_actuar"]["pago"] for x in normal["dias"]}, {"al_dia"})
        self.assertGreater(tarde["fechas"]["entrega_sin_actuar"], normal["fechas"]["entrega_sin_actuar"])
        self.assertIn("Gantt.xlsx", normal["supuestos"][0])

    def test_sin_carta_la_obra_de_siempre_no_cambia(self):
        for dias in s.PLAZOS:
            d = s.simular(dias)
            self.assertEqual(json.loads(s.archivo(dias).read_text(encoding="utf-8")), json.loads(s.texto(d)))
            self.assertNotIn("cierre", d)
        self.assertTrue(s.simular(45)["alcanza"])


if __name__ == "__main__":
    unittest.main()
