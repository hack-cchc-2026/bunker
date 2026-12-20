"""El 3D del caso Colegio dice lo mismo que el caso. Uso: python scripts/test_caso_colegio_3d.py"""
import json
import unittest

import caso_colegio_3d as c

D = json.loads(c.SALIDA.read_text(encoding="utf-8"))


class Caso(unittest.TestCase):
    def test_el_archivo_esta_al_dia(self):
        self.assertEqual(c.SALIDA.read_text(encoding="utf-8"), c.texto())

    def test_las_fechas_son_las_del_simulador(self):
        plan, sin, con, gana = json.loads(c.ORIGEN.read_text(encoding="utf-8"))[c.CASO][:4]
        f = D["fechas"]
        self.assertEqual((f["entrega_plan"], f["entrega_sin_actuar"], f["entrega_rescate"]), (plan, sin, con))
        self.assertEqual((D["dias"][-1]["sin_actuar"]["atraso_dias"], D["dias"][-1]["rescate"]["atraso_dias"], gana), (57, 37, 20))

    def test_la_estructura_va_en_35_y_todo_termina(self):
        hoy = next(x for x in D["dias"] if x["fecha"] == D["fechas"]["hoy"])
        self.assertEqual((hoy["plan"]["estructura"], hoy["sin_actuar"]["avance"]["estructura"]), (1, .35))
        for k in ("sin_actuar", "rescate"):
            self.assertTrue(all(v == 1 for v in D["dias"][-1][k]["avance"].values()))
            for id in hoy["plan"]:
                serie = [x[k]["avance"][id] for x in D["dias"]]
                self.assertEqual(serie, sorted(serie))


if __name__ == "__main__":
    unittest.main()
