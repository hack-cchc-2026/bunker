"""Cada pregunta se hace en un proceso distinto, como en dos sesiones de Codex."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/"bunker-shared"))
from bunker_shared import motor


class Consola(unittest.TestCase):
    def setUp(self):
        casa = self.enterContext(tempfile.TemporaryDirectory())
        self.casa = Path(casa)
        self.archivo = self.casa/".local/state/bunker-ensayo/local/alba.sqlite"

    def preguntar(self, texto, obra="edificio", sesion="local"):
        r = subprocess.run([sys.executable, str(BASE/"alba_local.py"), "--json", "--sesion",sesion,
                            "--obra", obra, texto], env={**os.environ,"HOME":str(self.casa)},
                           timeout=25, check=True, capture_output=True, text=True)
        return json.loads(r.stdout)

    def test_memoria_y_proyecciones(self):
        proyecto = next(o for o in json.loads((BASE.parent/"datos/edificio-api.json").read_text()) if o["rol"]=="constructora")
        def referencia(plazo, dias, gasto):
            p = motor.preparar(proyecto)
            nuevo = motor.falta_caja.con_choques(p, {"pago_atrasado":(plazo-30)*4/30, "atraso_obra":dias/7})
            if gasto:
                motor.agregar(nuevo,"extra","materiales","egreso",{p["mes_actual"]+1:gasto})
            return [m["saldo_clp"] for m in motor.saldos(nuevo)[:6]]
        for texto, plazo, dias, minimo in (
            ("Si me pagan a 75 días, paramos 10 días y gasto 8 millones extra, ¿qué hago?",75,10,-345100000),
            ("¿Y si paramos 3 semanas?",75,21,-360500000),
            ("¿Y si me pagan a 90 días?",90,21,-611400000)):
            r = self.preguntar(texto)
            self.assertEqual(list(r["revision"]["agentes"].values()),["ok"]*5)
            d = r["tarjeta"]["datos"]
            self.assertEqual(d["supuestos"],{"dias":dias,"pago_dias":plazo,"costo_clp":8000000})
            self.assertEqual([m["antes_clp"] for m in d["meses"]],referencia(30,0,0))
            saldos = [m["despues_clp"] for m in d["meses"]]
            self.assertEqual(saldos,referencia(plazo,dias,8))
            self.assertEqual(min(saldos),minimo)
            self.assertEqual([m["solucion_clp"] for m in d["meses"]],referencia(d["propuesta"]["pago_dias"],dias,8))
            if dias==10:
                self.assertEqual(d["alternativas"][0]["brecha_clp"],88300000)
                self.assertEqual(d["propuesta"]["minimo_clp"],160000000)
        for args in ({"obra":"edificio-norte"},{"sesion":"otra"}):
            self.assertIn("No hay escenarios",self.preguntar("¿Recuerdas el último escenario?",**args)["texto"])
        self.assertIn("$430.900.000",self.preguntar("Volvamos a la base")["texto"])
        self.assertIn("−$611.400.000",self.preguntar("Recupera el último escenario")["texto"])
        con = sqlite3.connect(self.archivo)
        try:
            self.assertEqual(con.execute('pragma integrity_check').fetchone()[0],"ok")
            self.assertEqual(con.execute('select count(*) from revisiones_alba where escenario is not null').fetchone()[0],4)
        finally:
            con.close()

    def test_insumos(self):
        def simular(texto, obra="edificio"):
            r = self.preguntar(texto, obra)
            self.assertNotIn("Precio de venta en la comuna", r["texto"])
            return r["tarjeta"]["datos"]["sensibilidad"]
        pet = simular("hubo guerra en medioriente disparo petroleo a 120")
        self.assertEqual(pet["impacto_clp"],29720413)
        ambos = simular("¿Y si me baja el acero un 17%?")
        self.assertEqual(ambos["impacto_clp"], 9075613)
        self.assertNotIn("umbral_fijo_pct",ambos)
        mitad = simular("¿Y si el 50% del acero está a precio fijo?")
        self.assertEqual(mitad["impacto_clp"],19398013)
        self.assertEqual(simular("Recupera el último escenario"),mitad)
        self.assertEqual(simular("¿Y si el 100% del acero tiene precio fijo?")["impacto_clp"],pet["impacto_clp"])
        self.assertEqual(simular("Si me baja el acero un 17%")["impacto_clp"],-20644800)
        mall = simular("Petróleo a 120, si me baja el acero un 17%", "mall-poniente")
        self.assertEqual(mall["tipo"],"mall")
        self.assertEqual(mall["impacto_clp"],20835232)
        self.assertEqual(simular("Brent de 120 a 120")["impacto_clp"],0)
        for t in ("Brent a 0", "acero baja 110%", "Brent sube 15%", "Brent a 120 y cobre a 5"):
            self.assertFalse(self.preguntar(t).get("tarjeta"), t)

    def test_perfil_y_corte(self):
        from importlib import import_module
        sys.path.insert(0, str(BASE.parent))
        aplicar = import_module("backend.agente-caja.app.sensibilidad").aplicar
        datos = {"proyecto":{"mes_actual":2,"partidas":[
            {"id":"materiales__hormigon_out","sentido":"egreso",
             "flujo":[{"mes":2,"proyectado":30},{"mes":3,"proyectado":100}]}]},
            "sensibilidad":{"brent_base":100,"partidas":{
                "materiales__hormigon_out":{"petroleo":0.2,"fijo_pct":25}}}}
        copia, s = aplicar(datos,"mall",{"brent":120})
        self.assertEqual(s["impacto_clp"],3_000_000)
        self.assertEqual([c["proyectado"] for c in copia["proyecto"]["partidas"][0]["flujo"]],[30,103])
        self.assertEqual(datos["proyecto"]["partidas"][0]["flujo"][1]["proyectado"],100)
        with self.assertRaises(ValueError):
            aplicar(datos,"mall",{"brent":120,"acero":-17})
        with self.assertRaises(ValueError):
            aplicar(datos,"sin perfil",{"brent":120})
