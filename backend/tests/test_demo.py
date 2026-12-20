"""Pasos 1 y 2 de la demo, con los servicios de verdad: llega el correo de la inmobiliaria y los agentes revisan solos."""
import os
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx  # noqa: E402
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from levantar import OBRA, Backend  # noqa: E402

DEL_PAGO = {"caja/falta", "financiamiento/pago/salida"}


class Demo(unittest.TestCase):
    def abiertos(self, b, empresa=None):
        return {a["clave"]: a for a in b.avisos(empresa) if a["estado"] != "resuelto"}

    def color(self, b):
        return next(o for o in b.semaforo() if o["obra_id"] == OBRA)["color"]

    def por_la_puerta(self, b, metodo, ruta):
        return httpx.request(metodo, b.urls["puerta"] + ruta, headers={"X-Bunker-Pantalla": "1"}, trust_env=False, timeout=90)

    def dias_en_cada_tema(self, b):
        """Lo que leen caja y financiamiento, y lo que su respaldo le dice al supervisor."""
        def pedir(agente, ruta, **params):
            c = llamar("POST", b.urls["datos"] + "/v1/corridas", "datos", llave=b._servicio["datos"], cuerpo={"tenant_id": b.empresa, "obra_id": OBRA, "agente": agente})
            return llamar("GET", b.urls["datos"] + ruta, "datos", permiso=c["permiso"], llave=b._hacia_datos[agente], params=params)
        temas = ("caja", "financiamiento")
        return [pedir(t, "/v1/tema")["datos"]["pago"]["dias_avisados"] for t in temas] + \
            [pedir("supervisor", "/v1/respaldo", ref=f"{t}/pago/dias_avisados")["respaldo"]["valor"] for t in temas]

    def test_clear_parte_de_cero_y_solo_en_la_demo(self):
        for mas in ({}, {"demo": True}):  # sin `reinicia`, la ruta no existe
            with Backend(**mas) as b:
                self.assertEqual([self.por_la_puerta(b, m, "/v1/ejemplo/reinicio").status_code for m in ("GET", "POST")], [404, 404])
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            donde = "127.0.0.1:%d" % s.getsockname()[1]
        p = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve().parents[1] / "levantar.py"), "--demo"], env={**os.environ, "BUNKER_PANTALLA": donde}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pedir = lambda metodo, ruta, **mas: httpx.request(metodo, f"http://{donde}{ruta}", headers={"X-Bunker-Pantalla": "1"}, trust_env=False, timeout=90, **mas)

        def lista(otra=None):
            for _ in range(120):
                try:
                    a = pedir("GET", "/v1/ejemplo/reinicio").json()["arranque"]
                    if a != otra and len(pedir("GET", "/v1/semaforo").json()) > 2:
                        return a
                except (httpx.HTTPError, KeyError):
                    pass
                time.sleep(0.5)
            self.fail("la demo no partió")
        try:
            primera = lista()
            self.assertEqual(httpx.post(f"http://{donde}/v1/ejemplo/reinicio", trust_env=False).status_code, 403)
            pedir("POST", "/v1/ejemplo/correo")
            self.assertTrue(pedir("GET", "/v1/conversacion").json()["mensajes"])
            self.assertEqual(pedir("POST", "/v1/ejemplo/reinicio").status_code, 202)
            lista(primera)
            self.assertEqual((pedir("GET", "/v1/conversacion").json()["mensajes"], pedir("GET", "/v1/correos").json()), ([], []))
            self.assertIsNone(p.poll())
        finally:
            p.terminate()
            p.wait(30)

    def test_el_correo_cambia_la_revision(self):
        with Backend() as b:  # la corrida de siempre: ya parte con el aviso de 75 días
            b.revisar()
            normal = self.abiertos(b)
            self.assertEqual(self.por_la_puerta(b, "POST", "/v1/ejemplo/correo").status_code, 404)
            self.assertEqual(self.por_la_puerta(b, "GET", "/v1/correos").json(), [])
        with Backend(demo=True) as b:
            b.revisar()
            b.revisar("constructora-dos")
            antes, otra = self.abiertos(b), b.avisos("constructora-dos")
            self.assertEqual(self.dias_en_cada_tema(b), [30] * 4)
            self.assertEqual(DEL_PAGO & antes.keys(), set())
            self.assertEqual({a["severidad"] for a in antes.values()}, {"media", "baja"})
            self.assertEqual((self.color(b), b.conversacion()), ("amarillo", []))  # sin nada grave, Alba no interrumpe

            r = self.por_la_puerta(b, "POST", "/v1/ejemplo/correo")
            self.assertEqual((r.status_code, r.json()["leido"], r.json()["dias_avisados"]), (201, True, 75))
            self.assertEqual(self.dias_en_cada_tema(b), [75] * 4)
            despues = self.abiertos(b)
            self.assertEqual(despues.keys() - antes.keys(), DEL_PAGO | {"meta/caja"})
            self.assertEqual(self.color(b), "rojo")
            for clave in DEL_PAGO:  # lo mismo que en la corrida de siempre
                self.assertEqual([despues[clave][c] for c in ("titulo", "texto", "severidad")], [normal[clave][c] for c in ("titulo", "texto", "severidad")])
            self.assertIn("56 días", despues["financiamiento/pago/salida"]["titulo"])
            self.assertIn("Calza con: Correo de la inmobiliaria", despues["caja/falta"]["respaldo"])
            self.assertIn("$314.900.000", next(o for o in b.semaforo() if o["obra_id"] == OBRA)["razon"])
            self.assertIn("Te van a faltar $314,9 millones en Edificio T3", b.conversacion()[-1]["texto"])
            m = b.decir("Apruébalo")  # la falta de caja le toca a finanzas; las salidas, al gerente, y todavía no las ve
            self.assertTrue(m["texto"].startswith("Primero mira qué aprobarías."), m["texto"])
            self.assertEqual(m["tarjeta"]["tipo"], "financiamiento")
            self.assertIn("le toca a otra persona: gerente de finanzas", b.decir("Apruebo la falta de caja")["texto"])
            self.assertEqual(self.abiertos(b), despues)
            self.assertEqual(self.por_la_puerta(b, "GET", "/v1/correos").json(), b.correos())

            self.assertFalse(b.correo("Pagaremos 45 días más tarde.")["leido"])
            self.assertEqual(self.dias_en_cada_tema(b), [75] * 4)
            self.assertEqual(self.abiertos(b), despues)
            b.correo("Pagaremos a 80 días.")  # otro plazo se nota como aviso nuevo
            for clave in DEL_PAGO:
                self.assertNotEqual(self.abiertos(b)[clave]["huella"], despues[clave]["huella"])
            mejor = b.correo("Pagaremos a 30 días.")  # una buena noticia sin confirmar no baja la alerta
            self.assertEqual((mejor["leido"], mejor["dias_avisados"]), (False, None))
            self.assertIn("una persona debe confirmarlo", mejor["motivo"])
            self.assertTrue(mejor["por_confirmar"])
            self.assertEqual((self.dias_en_cada_tema(b), self.color(b)), ([80] * 4, "rojo"))

            self.assertEqual((b.correos("constructora-dos"), b.avisos("constructora-dos")), ([], otra))
            with self.assertRaises(FallaVecino) as e:
                b.correo("Pagaremos a 75 días.", empresa="constructora-dos", obra="mall-poniente")
            self.assertEqual(e.exception.codigo, 404)

    def test_otro_plazo_despues_de_aprobar_deja_viejos_los_borradores(self):
        with Backend(demo=True) as b:
            razon = lambda: next(o["razon"] for o in b.semaforo() if o["obra_id"] == OBRA)
            b.revisar()
            b.correo("Pagaremos a 75 días.")
            for frase in ("¿factoring o caja propia?", "apruébalo", "sí"):
                m = b.decir(frase)
            self.assertEqual(m["tarjeta"]["tipo"], "borradores")
            self.assertIn("Ya decidiste", razon())
            b.correo("Pagaremos a 120 días.")
            self.assertNotIn("Ya decidiste", razon())
            m = b.decir("muéstrame los borradores")
            self.assertIn("llegó otro plazo (120 días). Estos borradores quedaron viejos", m["texto"])
            self.assertIsNone(m["tarjeta"])

    def test_no_aprueba_el_calculo_anterior_si_llego_otro_plazo(self):
        """Se cae un servicio y llega otro correo: el dato ya es nuevo, pero el aviso todavía no."""
        dice = "Llegó otro plazo (120 días) y todavía no lo he calculado. No apruebo con el anterior."
        for caido in ("financiamiento", "orquestador"):
            with self.subTest(caido), Backend(demo=True) as b:
                b.revisar()
                b.correo("Pagaremos a 75 días.")
                b.decir("¿factoring o caja propia?")
                self.assertEqual(b.decir("aprueba el factoring")["tarjeta"]["datos"]["confirmar"], "aprobado")
                b.apagar(caido)
                b.correo("Pagaremos a 120 días.")
                self.assertEqual(b.decir("sí")["texto"], dice)  # llegó entre la pregunta y el «sí»
                self.assertEqual(b.decir("aprueba el factoring")["texto"], dice)
                b.decir("sí")
                self.assertEqual([a["clave"] for a in b.avisos() if a["estado"] == "aprobado"], [])

    def test_el_registro_dice_que_se_confirmo(self):
        with Backend(demo=True) as b:
            b.revisar()
            b.correo("Pagaremos a 75 días.")
            b.correo("Pagaremos a 120 días.")  # ya calculado: se puede aprobar
            for frase in ("¿factoring o caja propia?", "aprueba el factoring", "sí"):
                m = b.decir(frase)
            self.assertIn("Quedó aprobado", m["texto"])
            aprobado, = (a for a in b.avisos() if a["estado"] == "aprobado")
            self.assertRegex(aprobado["decision"]["motivo"], r"^Confirma el dato del correo de la inmobiliaria del \d{2}-\d{2}-\d{4}: pago a 120 días$")

    def test_cada_proceso_recibe_solo_sus_llaves(self):
        b = Backend(demo=True)
        for s in b._puertos.values():
            self.addCleanup(s.close)
        con = lambda secreto: {n for n in b.carpetas if any(secreto in v for v in b._entorno(n).values())}
        for n, secreto in b._hacia_datos.items():
            self.assertEqual(con(secreto), {"datos", n})
        self.assertEqual(con(b.llave("constructora-dos")), {"orquestador", "notificaciones", "asistente", "buzon"})
        self.assertFalse(any(s in v for s in b._servicio.values() for v in b._entorno("buzon").values()))
        self.assertEqual([n for n in b.carpetas if b._entorno(n).get("BUNKER_DEMO") == "1"], ["puerta"])


if __name__ == "__main__":
    unittest.main()
