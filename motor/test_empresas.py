import unittest

import empresas as e

UF = 40000


class Filas(list):
    def fetchone(self):
        return self[0] if self else None

    def fetchall(self):
        return list(self)


class Base:
    """Responde como PostgreSQL con una sola empresa inventada."""
    def __init__(self, cargada=True, fila=None):
        self.cargada, self.fila, self.pedidos = cargada, fila, []

    def execute(self, sql, datos=()):
        if "to_regclass" in sql:
            return Filas([{"t": "empresas" if self.cargada else None}])
        self.pedidos.append((sql, datos))
        return Filas([self.fila] if self.fila else [])


def empresa(tramo):
    return {"rut": "76123456-0", "razon_social": "INVENTADA SPA", "tramo_sii": tramo, "monto_adjudicado_clp": 2500000}


def obra(mensual, meses=12, tipo="estado_pago", sentido="ingreso"):
    return {"partidas": [{"id": "x", "tipo": tipo, "sentido": sentido,
                          "flujo": {m: {"proyectado": mensual, "real": None} for m in range(1, meses + 1)}}]}


def peso(tramo, mensual, **k):
    return e.peso_obra(e.ficha(Base(fila=empresa(tramo)), "76123456-0", UF), obra(mensual, **k))


class Rut(unittest.TestCase):
    def test_formatos(self):
        for t in ("76.123.456-0", "761234560", " 76123456-0 ", "076123456-0"):
            self.assertEqual(e.limpiar_rut(t), "76123456-0")
        self.assertEqual(e.limpiar_rut("1.000.005-k"), "1000005-K")

    def test_malos(self):
        for t in ("76123456-1", "", "abc", "-", "0-0", "1234567890-1"):
            with self.assertRaises(ValueError, msg=t):
                e.limpiar_rut(t)


class Ficha(unittest.TestCase):
    def test_ventas_en_millones(self):
        f = e.ficha(Base(fila=empresa(8)), "76.123.456-0", UF)
        self.assertEqual((f["ventas_desde"], f["ventas_hasta"]), (1000, 2000))
        self.assertEqual(f["adjudicado_mercado_publico"], 2.5)

    def test_no_entrega_direccion(self):
        self.assertNotIn("direccion", e.CAMPOS)

    def test_no_esta(self):
        with self.assertRaises(LookupError):
            e.ficha(Base(), "76123456-0")

    def test_sin_base(self):
        with self.assertRaises(e.SinBase):
            e.ficha(Base(cargada=False), "76123456-0")


class Buscar(unittest.TestCase):
    def test_nombre_va_como_dato(self):
        b = Base()
        e.buscar(b, "Ñuñoa' or 1=1 --")
        sql, datos = b.pedidos[0]
        self.assertNotIn("1=1", sql)
        self.assertEqual(datos, ("%NUNOA%", "%OR%", "%1%", "%1%", 10))

    def test_por_rut(self):
        b = Base()
        e.buscar(b, "76.123.456-0")
        self.assertEqual(b.pedidos[0][1], ("76123456-0", 10))

    def test_muy_corto(self):
        for t in ("", "ab", "%%%%"):
            with self.assertRaises(ValueError):
                e.buscar(Base(), t)


class Peso(unittest.TestCase):
    def test_alto(self):  # 1.200 de cobro contra ventas de 1.000 a 2.000
        r = peso(8, 100)
        self.assertEqual((r["nivel"], r["parte_desde"], r["parte_hasta"]), ("alto", 0.6, 1.2))

    def test_mas_que_todo(self):
        self.assertIn("más que todo", peso(8, 200)["mensaje"])

    def test_medio_y_bajo(self):
        self.assertEqual(peso(8, 50)["nivel"], "medio")
        self.assertEqual(peso(8, 10)["nivel"], "bajo")

    def test_extremos_de_la_tabla(self):
        self.assertEqual(peso(1, 10)["nivel"], "sin_dato")
        self.assertIsNone(peso(2, 1)["parte_hasta"])
        self.assertEqual(peso(13, 100)["nivel"], "bajo")  # 1.200 contra 40.000 o más
        self.assertEqual(peso(13, 100000)["nivel"], "medio")  # sin techo, no se puede afirmar que es alto

    def test_solo_el_mejor_anio(self):
        self.assertEqual(peso(8, 100, meses=30)["cobro_12_meses"], 1200)

    def test_lo_real_manda(self):
        p = obra(100, meses=2)
        p["partidas"][0]["flujo"][1]["real"] = 0
        self.assertEqual(e.cobro_anual(p), 100)

    def test_sin_contrato(self):
        for k in ({"tipo": "ventas"}, {"sentido": "egreso"}):
            with self.assertRaises(ValueError):
                e.cobro_anual(obra(100, **k))


if __name__ == "__main__":
    unittest.main()
