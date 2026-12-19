"""Postgres y servicios de Bunker solo para la prueba: puertos libres en 127.0.0.1, y se borran al final.

No usa la base ni los servicios del equipo. Va sin modelo de IA: los mensajes salen de la plantilla.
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


class ConServicios(unittest.TestCase):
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
