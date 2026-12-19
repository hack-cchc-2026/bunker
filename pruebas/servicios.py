"""Postgres y servicios de Bunker solo para la prueba: puertos libres en 127.0.0.1, y se borran al final.

No usa la base ni los servicios del equipo, ni el modelo de IA: uno simulado ubica la fecha en el correo, y los
mensajes salen de la plantilla.
"""
import atexit
import glob
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RAIZ = Path(__file__).resolve().parents[1]
OBRA, ELECTRICO = "edificio-t3-constructora", "edificio-t3-contratista"

# Lo que se lee en la demo, palabra por palabra.
AVISO = ("Si la inmobiliaria paga Edificio T3 a 75 días en vez de 30, falta caja desde enero de 2027. El peor mes es marzo de 2027, "
         "con $315 millones menos de lo necesario. ")
AVISO_1 = (AVISO + "Recomiendo: acordar un calendario de pago con la inmobiliaria, a 45 días como máximo. "
           "A fin de mes, la caja no baja de $190 millones. Hay que fijar la fecha de cada pago. No tiene costo financiero.")
AVISO_2 = ("No aceptaron: acordar un calendario de pago con la inmobiliaria. " + AVISO +
           "Recomiendo: usar una línea de crédito. La caja llega justo a cero. Cuesta $15 millones.")
MENSAJE_INMOBILIARIA = ("Nos informaron que los estados de pago de Edificio T3 se pagarán a 75 días. Para mantener el ritmo de la obra, "
                        "les proponemos un calendario con pago a 45 días como máximo desde que presentamos cada estado de pago: hasta 15 para aprobarlo y 30 desde que reciben la factura. ¿Podemos coordinar una reunión para revisarlo?")
# 319 y no 315: la línea también cubre los intereses de los primeros meses.
MENSAJE_BANCO = ("Necesitamos evaluar una línea de crédito de hasta 319 millones de pesos para el capital de trabajo de Edificio T3. "
                 "¿Qué condiciones y antecedentes necesitan para revisarla?")


def programa(nombre):
    return shutil.which(nombre) or next(iter(sorted(glob.glob(f"/usr/lib/postgresql/*/bin/{nombre}"), reverse=True)), None)


def puerto_libre():
    """Al azar entre 20000 y 30000: los que reparte el sistema se los puede llevar otro programa antes de usarlos."""
    while True:
        puerto = random.randrange(20000, 30000)
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", puerto)):
                return puerto


CORREO = "Estimados: por el cierre de año, el estado de pago 10 se pagará el 14 de febrero. Los siguientes se pagarán en el mismo plazo. Saludos."
# Lo que el aviso dice antes, cuando el caso partió con el correo.
ORIGEN = ("Estado de pago 10, presentado el 01-12-2026 a 30 días. La inmobiliaria anunció que lo pagará el 14-02-2027. "
          "Su correo dice: «Estimados: por el cierre de año, el estado de pago 10 se pagará el 14 de febrero». ")


class ModeloSimulado(BaseHTTPRequestHandler):
    """Responde como el modelo al leer un correo: copia la frase y la fecha. Lo demás falla, y va la plantilla."""
    caido = False

    def do_POST(self):
        pregunta = json.loads(json.loads(self.rfile.read(int(self.headers["content-length"])))["messages"][-1]["content"])
        if self.caido or "correo" not in pregunta:
            return self.send_error(500)
        fecha = re.search(r"\d{1,2} de [a-z]+|\d+ días", pregunta["correo"])
        frase = fecha and next(f for f in re.split(r"(?<=[.!?])\s+", pregunta["correo"]) if fecha[0] in f)
        r = {"cobro": pregunta["pendientes"][0], "frase": frase, "fecha": fecha and fecha[0]}
        cuerpo = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "x", "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(r)}}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_):
        pass


class ConServicios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initdb, pg_ctl = programa("initdb"), programa("pg_ctl")
        if not (initdb and pg_ctl):
            raise unittest.SkipTest("Falta PostgreSQL (initdb y pg_ctl) para levantar la base temporal")
        # unittest no limpia si se corta la prueba: con Ctrl+C o TERM, esto igual apaga y borra todo.
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        atexit.register(cls.doClassCleanups)
        for s in (signal.SIGINT, signal.SIGTERM):  # un segundo corte no interrumpe la limpieza; atexit parte por lo último
            atexit.register(signal.signal, s, signal.SIG_IGN)
        os.environ["no_proxy"] = "127.0.0.1"
        # Sin variables PG*: PGHOSTADDR, por ejemplo, llevaría la prueba a otra base.
        cls.entorno = {k: v for k, v in os.environ.items() if not k.startswith("PG") and k != "BUNKER_LLAVES"}  # sin llaves: modo demostración
        cls.carpeta = tempfile.mkdtemp(prefix="prueba-demo-", dir="/tmp")  # corta: el socket de Postgres tiene un largo máximo
        cls.addClassCleanup(shutil.rmtree, cls.carpeta, ignore_errors=True)
        base = f"{cls.carpeta}/base"
        subprocess.run([initdb, "-D", base, "-U", "bunker", "-A", "trust", "-E", "UTF8", "--no-sync"], env=cls.entorno, check=True, capture_output=True)
        cls.addClassCleanup(subprocess.run, [pg_ctl, "-D", base, "-m", "immediate", "stop"], env=cls.entorno, capture_output=True)
        cls.base = lambda orden: subprocess.run(
            [pg_ctl, "-D", base, "-w", "-m", "fast", "-l", f"{cls.carpeta}/base.log", "-o",
             f"-c listen_addresses='' -k {cls.carpeta}", orden], env=cls.entorno, check=True, stdout=subprocess.DEVNULL)
        cls.base("start")

        modelo = ThreadingHTTPServer(("127.0.0.1", 0), ModeloSimulado)
        cls.addClassCleanup(modelo.server_close)
        threading.Thread(target=modelo.serve_forever, daemon=True).start()
        cls.addClassCleanup(modelo.shutdown)
        api, agentes = puerto_libre(), puerto_libre()
        cls.API, cls.AGENTES = f"http://127.0.0.1:{api}", f"http://127.0.0.1:{agentes}"
        cls.entorno.update({"BUNKER_DB": f"host={cls.carpeta} dbname=postgres user=bunker",
                       "BUNKER_AGENTES_URL": cls.AGENTES, "BUNKER_LLM_URL": f"http://127.0.0.1:{modelo.server_port}/v1"})
        cls.reiniciar()
        cls.servicio("api", "main:app", api)
        cls.partir_agentes = lambda: cls.servicio("agentes", "servidor:app", agentes)
        cls.agentes = cls.partir_agentes()

    @classmethod
    def servicio(cls, carpeta, app, puerto):
        registro = Path(cls.carpeta) / f"{carpeta}.log"
        with open(registro, "w") as salida:
            p = subprocess.Popen([sys.executable, "-m", "uvicorn", app, "--host", "127.0.0.1", "--port", str(puerto)],
                                 cwd=RAIZ / carpeta, env=cls.entorno, stdout=salida, stderr=salida)
        cls.addClassCleanup(p.wait, 10)
        cls.addClassCleanup(p.terminate)
        for _ in range(300):
            if "Uvicorn running on" in registro.read_text():  # lo dice él: no basta que alguien responda en ese puerto
                return p
            if p.poll() is not None:
                break
            time.sleep(0.1)
        raise RuntimeError(f"No partió {carpeta}:\n{registro.read_text()[-2000:]}")

    @classmethod
    def reiniciar(cls):
        """El mismo comando que se usa antes de cada ensayo."""
        subprocess.run([sys.executable, "datos.py", "--demo"], cwd=RAIZ / "api", env=cls.entorno, check=True, capture_output=True)

    def setUp(self):
        ModeloSimulado.caido = False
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

    def correo(self, texto=CORREO, espera=200):
        return self.pedir(f"{self.AGENTES}/proyectos/{OBRA}/correos", {"texto": texto}, espera)

    def avisar(self, dias):
        return self.pedir(f"{self.AGENTES}/proyectos/{OBRA}/consejero", {
            "dias_pago": dias, "contratista": ELECTRICO, "compra_partida": "materiales__terminaciones_out"})

    def cerrar_mes(self, menos=0):
        """Cierra el mes que sigue, tal como estaba proyectado, o con `menos` millones en cada ingreso."""
        p = self.pedir(f"{self.API}/proyectos/{OBRA}")
        mes = p["mes_actual"] + 1
        reales = {x["id"]: x["flujo"][str(mes)]["proyectado"] for x in p["partidas"] if str(mes) in x["flujo"]}
        for x in p["partidas"]:
            if x["id"] in reales and x["sentido"] == "ingreso":
                reales[x["id"]] -= menos
        a = self.pedir(f"{self.API}/proyectos/{OBRA}/cierre", {"mes": mes, "reales": reales}, 201)
        self.pedir(f"{self.API}/cierres/{a['id']}/decidir", {"estado": "aprobado", "persona": "Finanzas"})

    def decidir(self, aviso, espera=200, **cuerpo):
        return self.pedir(f"{self.AGENTES}/avisos/{aviso}/decidir", {"persona": "Gerencia", **cuerpo}, espera)

    def responder(self, aviso, acepta, espera=200):
        return self.pedir(f"{self.AGENTES}/avisos/{aviso}/respuesta", {"acepta": acepta, "persona": "Gerencia"}, espera)

    def reiniciar_agentes(self):
        """Como si el servidor se cayera con un caso a medias."""
        cls = type(self)
        cls.agentes.terminate()
        cls.agentes.wait(10)
        cls.agentes = cls.partir_agentes()

    def saldo(self, caja, peor, mes=None):
        self.assertEqual(round(caja["saldo_peor"]), peor)
        if mes:
            self.assertEqual(caja["mes_peor"], mes)
