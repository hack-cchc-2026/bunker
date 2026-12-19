import copy
import json
import unittest
from datetime import date
from pathlib import Path

from app.dominio import revisar

CASO = json.loads((Path(__file__).resolve().parents[2] / "datos/ejemplos/constructora-demo/edificio/materiales.json").read_text(encoding="utf-8"))


def datos(**cambios):
    """Obra sin problemas: usó 500 de los 500 que corresponden y le queda para 30 días."""
    m = {"id": "cemento", "nombre": "Cemento", "unidad": "sacos", "partida": "radieres", "avance": 0.5, "presupuesto_total": 1000,
         "despachado": 800, "en_bodega": 300, "precio_clp": 5000, "consumo_diario": 10, "plazo_entrega_dias": 5, "pedido_llega": None}
    return {"fecha": "2026-12-19", "materiales": [{**m, **cambios}]}


class Materiales(unittest.TestCase):
    def test_obra_inventada(self):
        de_mas, falta = revisar(CASO["datos"])
        self.assertEqual((de_mas.id, de_mas.impacto_clp, de_mas.efecto_caja.costo_clp, de_mas.severidad),
                         ("materiales/porcelanato/sobreconsumo", 6_600_000, 6_600_000, "media"))
        self.assertEqual((falta.id, falta.impacto_clp, falta.efecto_caja.costo_clp, falta.severidad, falta.fecha_impacto),
                         ("materiales/silicona/quiebre", None, None, "critica", date(2026, 12, 22)))
        for e in de_mas.evidencia + falta.evidencia:
            self.assertEqual(CASO["respaldos"][e.ref]["valor"], e.valor)

    def test_sin_problemas_no_avisa(self):
        self.assertEqual(revisar(datos()), [])

    def test_lo_que_sigue_en_bodega_no_es_consumo(self):
        self.assertEqual(revisar(datos(despachado=1000, en_bodega=500)), [])

    def test_margen_normal(self):
        self.assertEqual(revisar(datos(despachado=825)), [])
        h, = revisar(datos(despachado=826))
        self.assertEqual(h.impacto_clp, 26 * 5000)  # cuenta toda la diferencia, no solo lo que pasa del margen

    def test_no_acusa(self):
        h, = revisar(datos(despachado=1000))
        self.assertNotRegex((h.titulo + h.accion_recomendada).lower(), "rob|hurt")

    def test_aviso_a_tiempo_y_aviso_tarde(self):
        con = lambda bodega: revisar(datos(despachado=500 + bodega, en_bodega=bodega))
        self.assertEqual(con(90), [])  # quedan 4 días para pedir
        a_tiempo, = con(80)
        self.assertEqual(a_tiempo.severidad, "media")
        self.assertIn("22-12-2026", a_tiempo.accion_recomendada)
        self.assertEqual(con(50)[0].severidad, "media")  # hoy es el último día
        self.assertEqual(con(49)[0].severidad, "critica")
        self.assertEqual(con(0)[0].fecha_impacto, date(2026, 12, 19))

    def test_el_pedido_sirve_solo_si_llega_antes(self):
        con = lambda llega: revisar(datos(despachado=530, en_bodega=30, pedido_llega=llega))
        self.assertEqual(con("2026-12-22"), [])
        self.assertIn("llega después", con("2026-12-23")[0].accion_recomendada)
        self.assertIn("ya debió llegar", con("2026-12-18")[0].accion_recomendada)

    def test_consumo_casi_cero(self):
        self.assertEqual(revisar(datos(avance=0, presupuesto_total=1e9, despachado=1e8, en_bodega=1e8, consumo_diario=0.001)), [])

    def test_si_alcanza_para_terminar_no_avisa(self):
        self.assertEqual(revisar(datos(avance=0.98, despachado=1000, en_bodega=20)), [])

    def test_los_decimales_no_corren_la_fecha(self):
        h, = revisar(datos(despachado=500.3, en_bodega=0.3, consumo_diario=0.1))
        self.assertEqual(h.fecha_impacto, date(2026, 12, 22))

    def test_datos_incompletos_o_imposibles(self):
        sin_precio = datos()
        del sin_precio["materiales"][0]["precio_clp"]
        repetido = datos()
        repetido["materiales"] *= 2
        for malo in (sin_precio, repetido, datos(en_bodega=900), datos(avance=50), datos(precio_clp=None), {"fecha": "2026-12-19", "materiales": []}):
            with self.assertRaises(ValueError):
                revisar(malo)

    def test_repetir_da_lo_mismo_y_no_cambia_los_datos(self):
        d = copy.deepcopy(CASO["datos"])
        self.assertEqual(revisar(d), revisar(d))
        self.assertEqual(d, CASO["datos"])
        d["fecha"] = "2026-12-20"
        self.assertEqual([h.id for h in revisar(d)], [h.id for h in revisar(CASO["datos"])])


if __name__ == "__main__":
    unittest.main()
