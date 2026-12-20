"""El alza de la TPM con todos los servicios de verdad: la cifra sale del agente, y el registro cuenta los pasos en orden."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx  # noqa: E402
from bunker_shared.cliente import llamar  # noqa: E402
from bunker_shared.contratos import en_palabras  # noqa: E402
from levantar import Backend  # noqa: E402

PREGUNTA = "¿Cómo me afecta el alza de la TPM?"


class Tpm(unittest.TestCase):
    def test_de_punta_a_punta(self):
        with Backend(demo=True) as b:
            for obra in ("edificio", "edificio-norte"):
                b.revisar(obra=obra)
            b.correo("Pagaremos a 75 días.")
            pedir = lambda **c: llamar("GET", b.urls["orquestador"] + "/v1/financiamiento", "orquestador", llave=b.llave(), params={"obra_id": "edificio", **c}, espera=30)
            costo = lambda f: next(o["costo_clp"] for o in f["opciones"] if o["id"] == f["recomendada"])
            hoy = pedir()
            con = pedir(tasa_linea_pct=hoy["tasa_linea_pct"] + 0.25 / 12)
            self.assertEqual((hoy["tasa_linea_pct"], hoy["recomendada"], con["recomendada"]), (0.8, "mixta", "mixta"))
            antes = b.avisos()
            m = b.decir(PREGUNTA)
            self.assertEqual(m["texto"], f"El Banco Central subió la TPM de 4,50 % a 4,75 % anual, desde el 16-12-2026 (dato cargado a mano el 19-12-2026). Si tu banco traspasara toda el alza a la línea, en Edificio T3 "
                             f"combinar la línea del banco y factoring costaría {en_palabras(costo(con) - costo(hoy))} más en 10 meses, sobre {en_palabras(costo(hoy))}, y la recomendación no cambia; es un supuesto, y una línea pactada a tasa fija no cambia. "
                             "El efecto es chico y el problema es el plazo de pago, no la TPM: con el pago a 75 días, en el peor mes te faltan $314,9 millones.")
            sin_tiempo = lambda f: {**f, "agentes": [a["agente"] for a in f["agentes"]]}  # cuánto tardó cambia en cada llamada
            self.assertEqual((m["tarjeta"]["tipo"], sin_tiempo(m["tarjeta"]["datos"]["hoy"]), sin_tiempo(m["tarjeta"]["datos"]["con_el_cambio"])), ("tpm", sin_tiempo(hoy), sin_tiempo(con)))
            self.assertEqual(b.avisos(), antes)  # no decide ni cambia nada

            es = httpx.get(b.urls["puerta"] + "/v1/eventos", headers={"X-Bunker-Pantalla": "1"}, trust_env=False).json()["eventos"]
            es = [e for e in es if e["vuelta"] == es[-1]["vuelta"]]
            self.assertEqual([(e["quien"], e["que"]) for e in es][:4], [("alba", "recibio"), ("economia", "consulto"), ("financiamiento", "comparo"), ("financiamiento", "comparo")])
            self.assertEqual((es[-1]["quien"], es[-1]["que"]), ("alba", "fin"))
            self.assertEqual((es[1]["estado"], es[1]["resumen"]), ("ok", "TPM: 4,50 % → 4,75 %, desde el 16-12"))
            self.assertEqual(es[1]["datos"], {"indicador": "TPM", "antes_pct": 4.5, "ahora_pct": 4.75, "fecha": "2026-12-16", "ejemplo": False})
            self.assertIn("la línea al 0,82 % mensual", es[3]["resumen"])
            self.assertNotIn("mensual", es[2]["resumen"])

            self.assertEqual(b.decir("sí")["texto"], "No hay nada esperando tu confirmación.")  # no ofrece las ventas
            m = b.decir("¿Cómo afecta la TPM a las ventas?")
            self.assertTrue(m["texto"].startswith("Con el alza sola no puedo pronosticar una baja."), m["texto"])
            self.assertIn("crecerían unos 4 puntos menos al año, entre 2 y 6", m["texto"])
            self.assertEqual(b.avisos(), antes)
            b.decir(PREGUNTA)
            self.assertIn("Se cargó a mano".lower(), b.decir("¿De dónde salió ese dato?")["texto"].lower())
            self.assertIn("En Edificio Norte no te cambia la cuenta", b.decir("¿y en el Edificio Norte?")["texto"])
            self.assertIn("La que tiene el problema es Edificio T3", b.decir("¿y si sube el interés?")["texto"])

    def test_sin_datos_de_la_linea_no_da_una_cifra(self):
        with Backend() as b:
            self.assertIn("Todavía no tengo una revisión", b.decir(PREGUNTA, "constructora-dos")["texto"])
            b.revisar("constructora-dos")
            m = b.decir(PREGUNTA, "constructora-dos")
            self.assertIn("No tengo los datos de la línea del banco de", m["texto"])
            self.assertNotIn("$", m["texto"])
            self.assertIsNone(m["tarjeta"])
            b.revisar()
            b.apagar("financiamiento")
            self.assertIn("No te doy una cifra sin comprobarla", b.decir(PREGUNTA)["texto"])


if __name__ == "__main__":
    unittest.main()
