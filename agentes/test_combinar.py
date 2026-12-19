"""Tasa legal de la línea y combinaciones de medidas. Solo cálculo: no usa base ni modelo."""
import json
import unittest
from pathlib import Path

import acciones
import combinar

EV = {"dias_pactados": 30, "dias_pago": 75}
OBRAS = json.loads((Path(__file__).resolve().parents[1] / "datos" / "edificio-api.json").read_text(encoding="utf-8"))


def obra(rol, **cambios):
    p = next(p for p in OBRAS if p["rol"] == rol)
    return {**p, **cambios, "partidas": [{**x, "flujo": {c["mes"]: dict(c) for c in x["flujo"]}} for x in p["partidas"]]}


class TestTasaLegal(unittest.TestCase):
    def linea(self, tasa):
        r = acciones.comparar(obra("constructora"), EV, obra("contratista"), {"tasa_linea_mensual_pct": tasa}, ["calendario"])
        return r["recomendada"], next(o for o in r["opciones"] if o["id"] == "linea")

    def test_avisa_con_limite_fecha_y_fuente(self):
        recomendada, o = self.linea(1.5)
        self.assertEqual((recomendada, round(o["datos"]["monto"])), (None, 323))
        for parte in ("1,5 % mensual", "máximo legal", "10,05 % anual", "0,8375 % mensual", "15-12-2026", "CMF"):
            self.assertIn(parte, o["por_que_no"][0])

    def test_la_tasa_de_la_demo_no_avisa(self):
        recomendada, o = self.linea(acciones.PARAMETROS["tasa_linea_mensual_pct"])
        self.assertEqual((recomendada, o["por_que_no"], round(o["costo"])), ("linea", [], 15))

    def test_el_limite_depende_del_monto_y_de_la_uf(self):
        # 5.000 UF a 41.574,08 son 207,87 millones. El límite exacto todavía se permite.
        for tasa, monto, uf, avisa in ((1.5, 207.8, None, False), (1.5, 207.9, None, True), (2.6, 100, None, True), (2.6, 8, None, False),
                                       (1.5, 207.9, 50000, False), (10.05 / 12, 300, None, False), (99, 0, None, False)):
            self.assertEqual(bool(acciones.exceso_de_tasa(tasa, monto, uf)), avisa, (tasa, monto, uf))


class TestCombinar(unittest.TestCase):
    def combinar(self, ev=EV, **k):
        return combinar.combinar(obra("constructora"), ev, obra("contratista"), **k)

    def cifras(self, combinaciones):
        return [(c["datos"]["dias_pago"], c["datos"]["semanas"], round(c["datos"]["monto"]), round(c["constructora"]["saldo_peor"]),
                 round(c["contratista"]["saldo_peor"]), round(c["costo"])) for c in combinaciones]

    def test_las_que_cierran_en_el_edificio_de_la_demo(self):
        # Plazo, semanas de traspaso, línea; peor mes de constructora y contratista; costo.
        self.assertEqual(self.cifras(self.combinar()), [(60, 1, 0, 27, 7, 0), (60, 0, 67, 0, 21, 2), (75, 1, 224, 0, 7, 10)])

    def test_dos_semanas_dejan_sin_caja_al_contratista(self):
        otro = acciones.resumen(acciones.atrasar_cobros(obra("contratista"), 2))
        self.assertEqual(round(otro["saldo_peor"]), -7)
        self.assertTrue(all(c["datos"]["semanas"] < 2 for c in self.combinar()))

    def test_ninguna_deja_a_alguien_sin_caja_ni_usa_una_tasa_ilegal(self):
        for dias in (60, 70, 75, 90, 120, 180):
            for tasa in (0.8, 1.5):
                for c in self.combinar({**EV, "dias_pago": dias}, parametros={"tasa_linea_mensual_pct": tasa}):
                    self.assertGreater(len(c["medidas"]), 1)
                    self.assertFalse(c["constructora"]["sin_caja"] or c["contratista"]["sin_caja"], (dias, c["datos"]))
                    self.assertFalse(c["datos"].get("deuda_final"))
                    self.assertIsNone(acciones.exceso_de_tasa(tasa, c["datos"]["monto"]))

    def test_sin_datos_del_contratista_no_propone_traspasar(self):
        r = combinar.combinar(obra("constructora"), EV)
        self.assertEqual([c["medidas"] for c in r], [["calendario", "linea"]])

    def test_si_nada_cierra_devuelve_una_lista_vacia(self):
        self.assertEqual(combinar.combinar(obra("constructora", caja_inicial=-3000), EV, obra("contratista")), [])

    def test_no_modifica_las_obras_y_rechaza_lo_que_no_corresponde(self):
        p, k = obra("constructora"), obra("contratista")
        combinar.combinar(p, EV, k)
        self.assertEqual((p, k), (obra("constructora"), obra("contratista")))
        for malo, ev in ((k, EV), (p, {"dias_pactados": 30, "dias_pago": 30})):
            with self.assertRaises(ValueError):
                combinar.combinar(malo, ev)

    def test_no_agrega_una_medida_que_no_mejora_nada(self):
        # Al final de la obra el plazo ya no mueve cobros: la línea sola pide lo mismo que combinada.
        p = obra("constructora", mes_actual=20, caja_inicial=-365)
        k = obra("contratista", mes_actual=20)
        self.assertEqual(combinar.combinar(p, EV, k), [])

    def test_en_palabras(self):
        self.assertEqual(combinar.en_palabras(self.combinar()[0], EV),
                         "la inmobiliaria acepta pagar a 60 días en vez de 75 + contratistas y proveedores cobran 1 semana más tarde. "
                         "Peor mes: constructora 27, contratista 7. Costo para la constructora: 0")


if __name__ == "__main__":
    unittest.main()
