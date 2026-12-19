import sys
import unittest
from copy import deepcopy
from pathlib import Path

from cadena import ROLES, simular
from ejemplo_cadena import ejemplo
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agentes"))
from transmision import Transmision

M = 10**6
I, C, T = ROLES
ATRASO = {"EP1": "2027-01-20"}


class Cadena(unittest.TestCase):
    def test_absorcion_y_traspaso(self):
        for rol, absorbe, traslada in [(I, 0, 0), (C, 50, 0), (T, 0, 40)]:
            agente = Transmision(ejemplo, rol)
            self.assertEqual(agente.revisar(ATRASO)["cambio_brecha_clp"], absorbe*M)
            r = agente.revisar(ATRASO, [C])
            self.assertEqual(r["cambio_brecha_clp"], traslada*M)
            self.assertEqual(r["proyeccion"]["rol"], rol)
        self.assertEqual(r["proyeccion"]["primer_deficit"], "2027-01-10")
        self.assertEqual([p["monto_clp"] for p in r["proyeccion"]["pagos"]], [10*M, 50*M])
        self.assertNotIn("EP1", str(r))
        self.assertEqual(r["proyeccion"]["serie"][9]["vencido_cobrar_clp"], 50*M)

    def test_conservacion_diaria(self):
        d = ejemplo()
        d["obligaciones"][0]["prevista"] = ATRASO["EP1"]
        for limites in [[], [C], [I, C]]:
            v = simular(d, limites)
            for i in range(31):
                total = sum(x["serie"][i]["saldo_clp"] for x in v.values())
                esperado = 130 - 10*(i >= 4) - 60*(i >= 9) + 100*(i >= 19)
                self.assertEqual(total, esperado*M)
                pagos = [p for x in v.values() for p in x["pagos"] if p["fecha"] == v[I]["serie"][i]["fecha"]]
                self.assertEqual(sum(p["monto_clp"] for p in pagos), 0)

    def test_abono_real_y_saldos_fuera_del_horizonte(self):
        d = ejemplo()
        d["obligaciones"][0].update(prevista="2027-02-01", liquidado_clp=30*M)
        v = simular(d, [C])
        self.assertEqual(v[I]["por_pagar_vencido_clp"], 70*M)
        self.assertEqual(v[C]["por_cobrar_clp"], 70*M)
        self.assertEqual(v[T]["por_cobrar_vencido_clp"], 50*M)

    def test_reemplazo_sin_acumular(self):
        d = ejemplo()
        original = deepcopy(d)
        agente = Transmision(lambda: d, C)
        agente.revisar(ATRASO)
        self.assertEqual(d, original)
        d["actores"][C]["banco"]["saldo_disponible_clp"] += 50*M
        with self.assertRaises(ValueError):
            agente.revisar()
        d["version"] = "v2"
        r = agente.revisar(ATRASO)
        self.assertEqual(r["version_anterior"], original["version"])
        self.assertEqual(r["proyeccion"]["brecha_clp"], 0)
        self.assertEqual(agente.revisar()["proyeccion"], r["base"])

    def test_controles(self):
        for cambio in [dict(id="EP2"), dict(id="obra"), dict(a=T), dict(liquidado_clp=101*M),
                       dict(prevista="2027-01-01")]:
            d = ejemplo()
            d["obligaciones"][0].update(cambio)
            with self.assertRaises(ValueError):
                simular(d)
        with self.assertRaises(ValueError):
            Transmision(ejemplo, T).revisar({"inexistente": "2027-02-01"})

    def test_venta_posterga_dos_pagos(self):
        d = ejemplo()
        d["actores"][I]["banco"]["saldo_disponible_clp"] = 0
        v = simular(d, [I, C])
        self.assertEqual(v[I]["pagos"][0]["fecha"], "2027-01-20")
        self.assertEqual(v[T]["brecha_clp"], 40*M)
        d["actores"][I]["erp"]["documentos"][0]["fecha_prevista"] = "2027-01-05"
        self.assertEqual(simular(d, [I, C])[T]["brecha_clp"], 0)
