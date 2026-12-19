"""El guion del pitch, de punta a punta y por HTTP, con las mismas llamadas que hace la pantalla.

  python -m unittest discover -s pruebas

Levanta un Postgres y los dos servicios solo para la prueba, en 127.0.0.1 y con puertos libres, y los borra al final.
No usa la base ni los servicios del equipo. Va sin modelo de IA: los mensajes salen de la plantilla.
Si una cifra de aquí cambia, hay que cambiarla también en el guion y en las láminas.
"""
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RAIZ = Path(__file__).resolve().parents[1]
OBRA, ELECTRICO = "edificio-t3-constructora", "edificio-t3-contratista"


def programa(nombre):
    return shutil.which(nombre) or next(iter(sorted(glob.glob(f"/usr/lib/postgresql/*/bin/{nombre}"), reverse=True)), None)


def puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Demo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initdb, pg_ctl = programa("initdb"), programa("pg_ctl")
        if not (initdb and pg_ctl):
            raise unittest.SkipTest("Falta PostgreSQL (initdb y pg_ctl) para levantar la base temporal")
        cls.carpeta = tempfile.mkdtemp(prefix="bunker-", dir="/tmp")  # corta: el socket de Postgres tiene un largo máximo
        cls.addClassCleanup(shutil.rmtree, cls.carpeta, ignore_errors=True)
        base = f"{cls.carpeta}/base"
        subprocess.run([initdb, "-D", base, "-U", "bunker", "-A", "trust", "-E", "UTF8", "--no-sync"], check=True, capture_output=True)
        subprocess.run([pg_ctl, "-D", base, "-w", "-l", f"{cls.carpeta}/base.log", "-o",
                        f"-c listen_addresses='' -k {cls.carpeta}", "start"], check=True, stdout=subprocess.DEVNULL)
        cls.addClassCleanup(subprocess.run, [pg_ctl, "-D", base, "-m", "immediate", "stop"], stdout=subprocess.DEVNULL)

        api, agentes = puerto_libre(), puerto_libre()
        cls.API, cls.AGENTES = f"http://127.0.0.1:{api}", f"http://127.0.0.1:{agentes}"
        cls.entorno = {**os.environ, "BUNKER_DB": f"host={cls.carpeta} dbname=postgres user=bunker",
                       "BUNKER_AGENTES_URL": cls.AGENTES, "BUNKER_LLM_URL": "http://127.0.0.1:9/v1"}
        cls.reiniciar()
        cls.servicio("api", "main:app", api, "/proyectos")
        cls.servicio("agentes", "servidor:app", agentes, "/consejero/grafo")

    @classmethod
    def servicio(cls, carpeta, app, puerto, ruta):
        registro = open(f"{cls.carpeta}/{carpeta}.log", "w+")
        cls.addClassCleanup(registro.close)
        p = subprocess.Popen([sys.executable, "-m", "uvicorn", app, "--host", "127.0.0.1", "--port", str(puerto),
                              "--log-level", "warning"], cwd=RAIZ / carpeta, env=cls.entorno, stdout=registro, stderr=registro)
        cls.addClassCleanup(p.wait, 10)
        cls.addClassCleanup(p.terminate)
        for _ in range(150):
            if p.poll() is not None:
                break
            try:
                return urlopen(f"http://127.0.0.1:{puerto}{ruta}", timeout=2).close()
            except OSError:
                time.sleep(0.2)
        registro.seek(0)
        raise RuntimeError(f"No partió {carpeta}:\n{registro.read()[-2000:]}")

    @classmethod
    def reiniciar(cls):
        """El mismo comando que se usa antes de cada ensayo."""
        subprocess.run([sys.executable, "datos.py", "--demo"], cwd=RAIZ / "api", env=cls.entorno, check=True, capture_output=True)

    def setUp(self):
        self.reiniciar()

    # --- Lo que hace la pantalla ---
    def pedir(self, url, cuerpo=None, espera=200):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        try:
            with urlopen(Request(url, datos, {"content-type": "application/json"}), timeout=60) as r:
                estado, texto = r.status, r.read()
        except HTTPError as e:
            with e:
                estado, texto = e.code, e.read()
        self.assertEqual(estado, espera, texto[:500])
        return json.loads(texto)

    def caja(self, obra=OBRA):
        return self.pedir(f"{self.API}/proyectos/{obra}/caja")

    def ultimo(self):
        return next(a for a in self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}") if a["propuesta"].get("agente") == "consejero")

    def avisar(self, dias):
        return self.pedir(f"{self.AGENTES}/proyectos/{OBRA}/consejero", {
            "dias_pago": dias, "contratista": ELECTRICO, "compra_partida": "materiales__terminaciones_out"})

    def decidir(self, aviso, espera=200, **cuerpo):
        return self.pedir(f"{self.AGENTES}/avisos/{aviso}/decidir", {"persona": "Gerencia", **cuerpo}, espera)

    def responder(self, aviso, acepta, espera=200):
        return self.pedir(f"{self.AGENTES}/avisos/{aviso}/respuesta", {"acepta": acepta, "persona": "Gerencia"}, espera)

    def saldo(self, caja, peor, mes=None):
        self.assertEqual(round(caja["saldo_peor"]), peor)
        if mes:
            self.assertEqual(caja["mes_peor"], mes)

    # --- El guion ---
    def test_el_guion_completo(self):
        # «Con pago a 30 días, la caja de la constructora nunca baja de 419 millones.»
        inicio = self.caja()
        self.saldo(inicio, 419)
        self.assertIsNone(inicio["mes_sin_caja"])

        # «Falta caja desde enero, y en marzo faltan 315 millones.»
        r = self.avisar(75)
        self.assertEqual((r["resultado"], r["recomendada"]), ("pendiente", "calendario"))
        a = self.ultimo()
        p = a["propuesta"]
        self.assertEqual((a["id"], a["estado"], p["seguimiento"]), (r["aviso"], "pendiente", "espera_decision"))
        self.saldo(p["sin_actuar"], -315, "marzo de 2027")
        self.assertEqual(p["sin_actuar"]["sin_caja"], "enero de 2027")
        self.assertIn("$315 millones", a["mensaje"])

        # «La constructora se salva. Pero el contratista eléctrico queda sin caja en enero.»
        o = {x["id"]: x for x in p["opciones"]}
        self.assertEqual(set(o), {"calendario", "traspaso", "compra", "linea"})
        self.saldo(o["traspaso"]["constructora"], 60)
        self.saldo(o["traspaso"]["contratista"], -36)
        self.assertEqual(o["traspaso"]["contratista"]["sin_caja"], "enero de 2027")
        self.assertFalse(o["traspaso"]["sirve"])
        self.saldo(o["compra"]["constructora"], -474)
        self.assertFalse(o["compra"]["sirve"])

        # «Un pago a 45 días como máximo. Nadie queda sin caja y no tiene costo financiero.»
        self.assertEqual(o["calendario"]["datos"]["dias_pago"], 45)
        self.saldo(o["calendario"]["constructora"], 190)
        self.assertIsNone(o["calendario"]["contratista"]["sin_caja"])
        self.assertEqual(o["calendario"]["costo"], 0)

        # «El mensaje ya está escrito. El gerente lo corrige, pone su nombre y aprueba.» No cambia la caja.
        self.assertIn("45 días", p["mensaje"])
        texto = p["mensaje"] + " Quedamos atentos."
        self.decidir(a["id"], estado="editado", mensaje=texto)
        a = self.ultimo()
        self.assertEqual((a["estado"], a["decidido_por"], a["propuesta"]["mensaje"], a["propuesta"]["seguimiento"]),
                         ("editado", "Gerencia", texto, "espera_respuesta"))
        self.assertEqual(self.caja(), inicio)

        # «¿Y si la inmobiliaria dice que no? Propone la siguiente, una línea de crédito que cuesta 29 millones.»
        self.responder(a["id"], False)
        b = self.ultimo()
        p = b["propuesta"]
        self.assertGreater(b["id"], a["id"])
        self.assertEqual((b["estado"], p["opcion"], p["seguimiento"]), ("pendiente", "linea", "espera_decision"))
        self.assertNotIn("calendario", [x["id"] for x in p["opciones"]])
        self.assertEqual(round(next(x for x in p["opciones"] if x["id"] == "linea")["costo"]), 29)
        self.assertEqual(self.caja(), inicio)

        # El banco acepta: recién ahora cambia la proyección, que llega justo a cero y paga los 29.
        self.decidir(b["id"], estado="aprobado")
        self.responder(b["id"], True)
        final = self.caja()
        self.saldo(final, 0)
        self.assertIsNone(final["mes_sin_caja"])
        self.assertEqual(round(inicio["saldo_final"] - final["saldo_final"]), 29)
        self.assertEqual(self.ultimo()["propuesta"]["seguimiento"], "aplicado")

    def test_si_la_inmobiliaria_acepta_la_curva_cambia(self):
        inicio = self.caja()
        a = self.avisar(75)["aviso"]
        self.decidir(a, estado="aprobado")
        self.assertEqual(self.caja(), inicio)
        self.responder(a, True)
        final = self.caja()
        self.saldo(final, 190)
        self.assertEqual(final["saldo_final"], inicio["saldo_final"])

    def test_la_lamina_dice_lo_mismo_que_la_demo(self):
        self.avisar(75)
        p = self.ultimo()["propuesta"]
        lamina = (RAIZ / "docs" / "img" / "caja-con-y-sin-bunker.svg").read_text(encoding="utf-8")
        con = next(o for o in p["opciones"] if o["id"] == "calendario")["constructora"]
        for texto in (f"${-round(p['sin_actuar']['saldo_peor'])} millones en {p['sin_actuar']['mes_peor']}",
                      f"${round(con['saldo_peor'])} millones", f"${round(con['saldo_final'])} millones"):
            self.assertIn(texto, lamina)

    def test_la_respuesta_no_se_salta_la_decision(self):
        a = self.avisar(75)["aviso"]
        self.responder(a, True, espera=409)  # nadie aprobó
        self.decidir(a, espera=422, estado="rechazado")  # falta el motivo
        self.decidir(a, estado="aprobado")
        self.decidir(a, espera=409, estado="aprobado")  # dos veces
        self.responder(a, True)
        self.responder(a, True, espera=409)
        self.saldo(self.caja(), 190)  # se aplicó una sola vez

    def test_reiniciar_deja_la_demo_como_al_inicio(self):
        inicio, electrico = self.caja(), self.caja(ELECTRICO)
        a = self.avisar(75)["aviso"]
        self.decidir(a, estado="aprobado")
        self.responder(a, True)
        self.avisar(90)  # queda un caso a medias
        self.reiniciar()
        self.assertEqual((self.caja(), self.caja(ELECTRICO)), (inicio, electrico))
        self.assertEqual(self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}"), [])
        self.assertEqual(self.avisar(75)["recomendada"], "calendario")


if __name__ == "__main__":
    unittest.main()
