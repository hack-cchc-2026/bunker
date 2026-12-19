"""Todos los servicios de verdad, cada uno en su proceso, con datos inventados."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx  # noqa: E402
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from levantar import DEMO, OBRA, Backend  # noqa: E402


class Juntos(unittest.TestCase):
    def test_de_punta_a_punta(self):
        with Backend() as b:
            r = b.revisar()
            caja = next(f for f in r["hallazgos"] if f["hallazgo"]["causa"] == "caja")
            self.assertEqual((caja["hallazgo"]["impacto_clp"], caja["veredicto"]["resultado"], caja["decision"]), (314_900_000, "confirmada", "escalar"))
            self.assertEqual(r["sin_revisar"], {})
            self.assertEqual((r["tipo_obra"], r["escalados"]), ("vivienda", []))
            antes = b.avisos()
            self.assertEqual([a["severidad"] for a in antes], sorted((a["severidad"] for a in antes), key=lambda s: s != "critica"))
            self.assertTrue(all("confianza" in a["orden_por"] for a in antes))
            b.revisar()
            self.assertEqual(b.avisos(), antes)  # repetir no duplica ni cambia
            self.assertEqual(b.avisos("constructora-dos"), [])
            b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))
            b.revisar()
            por_decidir = [a for a in b.avisos() if a["estado"] == "por_decidir"]
            self.assertEqual({a["severidad"] for a in por_decidir if a["escalado_a"]}, {"critica"})
            self.assertTrue(all(a["escalado_a"] for a in por_decidir if a["severidad"] == "critica"))
            self.assertEqual({o["nombre"]: o["color"] for o in b.semaforo()}, {"Edificio T3": "rojo", "Edificio Norte": "sin_revisar", "Mall Poniente": "sin_revisar"})
            b.revisar(obra="edificio-norte")
            b.revisar(obra="mall-poniente")
            self.assertEqual([o["color"] for o in b.semaforo()], ["rojo", "amarillo", "verde"])
            por_la_puerta = lambda ruta, **c: httpx.get(b.urls["puerta"] + ruta, headers=c, trust_env=False)
            self.assertEqual(por_la_puerta("/v1/semaforo", **{"X-Bunker-Pantalla": "1"}).json(), b.semaforo())
            self.assertEqual(por_la_puerta("/v1/semaforo").status_code, 403)
            primero = b.conversacion()
            self.assertEqual([m["de"] for m in primero], ["asistente"])
            self.assertIn("$314,9 millones", primero[0]["texto"])
            self.assertEqual(b.conversacion(), primero)  # abrirla de nuevo no repite
            self.assertIn("al 2 % mensual", b.decir("¿Y si el banco me cobra 2 %?")["texto"])
            b.decir("¿Cómo van mis obras?")
            self.assertEqual(b.decir("apruébalo")["tarjeta"]["datos"]["confirmar"], "aprobado")
            self.assertIn("Quedó aprobado", b.decir("sí")["texto"])
            self.assertEqual([a["decision"]["decidio"] for a in b.avisos() if a["estado"] == "aprobado"], ["Gerente general"])
            self.assertEqual(b.conversacion("constructora-dos"), [])
            b.revisar("constructora-dos")
            self.assertNotIn("caja/falta", [a["clave"] for a in b.avisos("constructora-dos")])
            with self.assertRaises(FallaVecino) as e:
                b.revisar(obra="de-otra-empresa")
            self.assertEqual(e.exception.codigo, 404)
            with self.assertRaises(FallaVecino) as e:  # la llave de la empresa no abre un agente
                llamar("POST", b.urls["caja"] + "/run", "caja", cuerpo={"tenant_id": DEMO, "obra_id": OBRA, "run_id": "x"}, llave=b.llave(DEMO), permiso="x")
            self.assertEqual(e.exception.codigo, 403)
            b.apagar("caja")
            r = b.revisar()
            self.assertIsNone(r["meta"])
            self.assertIn("caja", r["sin_revisar"])
            b.apagar("supervisor")
            self.assertTrue(all(f["decision"] == "escalar" for f in b.revisar()["hallazgos"]))
