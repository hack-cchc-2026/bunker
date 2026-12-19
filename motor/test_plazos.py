import unittest
from copy import deepcopy
from plazos import caja_diaria, desde_fuentes, edificio, sensibilidad


class PruebaPlazos(unittest.TestCase):
    def test_edificio(self):
        for rol, umbral, brecha in [('constructora', 57, 314.9), ('contratista', 42, 62.2)]:
            p = edificio(rol)
            copia = deepcopy(p)
            r = sensibilidad(p, 30, 90)
            self.assertEqual(p, copia)
            self.assertEqual(r['primer_plazo_con_deficit'], umbral)
            self.assertEqual(len(r['escenarios']), 61)
            self.assertEqual(r['escenarios'][45]['falta_maxima'], brecha)
            self.assertEqual(r['escenarios'][45]['fecha_peor'], 'marzo de 2027')
            self.assertEqual(len({x['saldo_final'] for x in r['escenarios']}), 1)

    def test_limites(self):
        p = edificio('constructora')
        self.assertIsNone(sensibilidad(p, 30, 56)['primer_plazo_con_deficit'])
        p['caja_inicial'] -= 500
        self.assertEqual(sensibilidad(p, 30, 30)['primer_plazo_con_deficit'], 30)
        for args in [(30, 29), (-1, 30), (True, 30), (1.5, 2)]:
            with self.assertRaises(ValueError):
                sensibilidad(p, *args)
        with self.assertRaises(ValueError):
            sensibilidad(edificio('inmobiliaria'), 30, 90)


class PruebaFuentes(unittest.TestCase):
    def setUp(self):
        base = dict(cuenta='demo', corte='2026-12-01', moneda='CLP')
        self.banco = dict(base, saldo_disponible_clp=100)
        self.erp = dict(base, documentos=[
            dict(id='1', sentido='egreso', total_clp=150, liquidado_clp=0, fecha_prevista='2026-12-05'),
            dict(id='2', sentido='ingreso', total_clp=200, liquidado_clp=80, fecha_prevista='2026-12-20'),
            dict(id='3', sentido='ingreso', total_clp=50, liquidado_clp=50)])

    def calcular(self):
        return desde_fuentes(self.banco, self.erp, '2026-12-31')

    def test_deficit_oculto_por_cierre(self):
        r = self.calcular()
        self.assertEqual((r['primer_deficit'], r['brecha_clp'], r['saldo_final_clp']),
                         ('2026-12-05', 50, 70))
        self.assertEqual(len(r['serie']), 31)

    def test_fuentes_incompatibles(self):
        for k in ('cuenta', 'corte', 'moneda'):
            with self.assertRaises(ValueError):
                desde_fuentes(self.banco, dict(self.erp, **{k: 'otro'}), '2026-12-31')

    def test_duplicado(self):
        self.erp['documentos'].append(self.erp['documentos'][0])
        with self.assertRaises(ValueError):
            self.calcular()

    def test_pendientes_invalidos(self):

        for cambio in [dict(fecha_prevista='2026-11-30'), dict(liquidado_clp=151), dict(total_clp=1.2)]:
            self.setUp()
            self.erp['documentos'][0].update(cambio)
            with self.assertRaises(ValueError):
                self.calcular()

    def test_saldo_inicial_y_horizonte(self):
        r = caja_diaria('2026-12-01', -10, '2026-12-02',
                        [dict(id='x', fecha='2026-12-03', monto_clp=20)])
        self.assertEqual((r['primer_deficit'], r['saldo_final_clp']), ('2026-12-01', -10))
