"""La obra de ejemplo con historia, por la puerta de la demo y con los servicios de verdad."""
import json
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import httpx

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))
from levantar import HISTORIA, Backend  # noqa: E402

PROPIA = {"X-Bunker-Pantalla": "1"}


def pedir(b, metodo="GET", cabeceras=PROPIA, **mas):
    return httpx.request(metodo, b.urls["puerta"] + "/v1/ejemplo/historia", headers=cabeceras, timeout=60, trust_env=False, **mas)


def prender(b, nombre):
    """El mismo servicio, en el mismo puerto, después de apagarlo."""
    b._procesos[nombre] = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", b.urls[nombre].rsplit(":", 1)[1], "--log-level", "warning"],
                                           cwd=AQUI / b.carpetas[nombre], env=b._entorno(nombre), stdout=b._salida, stderr=b._salida)
    b._esperar(nombre)


def gerente(b):
    """Lo que ve el gerente de la demo: semáforo, obras, avisos, bandeja y lo que dice Alba."""
    por = lambda ruta: httpx.get(b.urls["puerta"] + ruta, headers=PROPIA, timeout=60, trust_env=False).json()
    return [por("/v1/semaforo"), [{k: v for k, v in a.items() if k != "id"} for a in b.avisos()], b.decir("¿Cómo van las obras?")["texto"]]


class Historia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = Backend(demo=True)
        cls.b.__enter__()
        cls.addClassCleanup(lambda: cls.b.__exit__())

    def test_a_llega_una_vez_y_espera_a_una_persona(self):
        b = self.b
        h = pedir(b).json()
        self.assertEqual((h["rotulo"], h["ultimo"], [p["hecho"] for p in h["pasos"]]), ("Obra de ejemplo, datos inventados", None, [False, False]))
        self.assertEqual([(v["version"], v["estado"], v["medido_el"]) for v in h["linea"]],
                         [(1, "reemplazado", "2026-10-16"), (2, "reemplazado", "2026-11-20"), (3, "vigente", "2026-12-04")])
        self.assertEqual([v["de_version"] for v in h["linea"]], [None, 1, 2])
        self.assertTrue(all(v["decidio"] and v["motivo"] for v in h["linea"]))  # ninguna se publicó sola: las aprobaciones son de ejemplo
        self.assertLess(h["linea"][0]["desvio_dias"]["max"], h["linea"][-1]["desvio_dias"]["max"])

        antes = gerente(b)
        self.assertEqual(pedir(b, "POST", json={"paso": "no_calza"}).status_code, 409)  # primero la medición
        with ThreadPoolExecutor(5) as p:  # cinco clics a la vez: llega una sola
            rs = [r.json() for r in p.map(lambda _: pedir(b, "POST", json={"paso": "medicion"}), range(5))]
        self.assertEqual(sorted(r["repetido"] for r in rs), [False, True, True, True, True])
        r = rs[0]
        self.assertEqual((r["resultado"], len(r["linea"]), r["linea"][-1]["estado"], r["linea"][-2]["estado"]), ("a_revisar", 4, "a_revisar", "vigente"))
        self.assertTrue(r["motivo"])
        self.assertIsNone(r["linea"][-1]["decidio"])  # nadie la aprobó
        self.assertTrue(r["ms"] > 0 and r["anotados"] > 0)
        self.assertEqual([(d["version"], d["antes"]) for d in r["documentos"]], [(4, 3)] * 3)
        self.assertEqual(r["alertas"], [])

        r = pedir(b, "POST", json={"paso": "no_calza"}).json()
        self.assertEqual((r["resultado"], len(r["linea"])), ("sin_version", 4))  # no calcula con documentos que no calzan
        self.assertTrue(r["alertas"])
        self.assertEqual(r["linea"][-2]["estado"], "vigente")
        self.assertEqual(pedir(b).json()["ultimo"]["paso"], "no_calza")
        self.assertEqual(gerente(b), antes)  # la obra de ejemplo no mueve nada del gerente
        self.assertNotIn("Mirador", json.dumps(antes, ensure_ascii=False))

    def test_nadie_pasa_otra_obra_ni_un_documento(self):
        for cuerpo in ({"paso": "otro"}, {}, {"paso": "medicion", "obra_id": "edificio"}, {"paso": "medicion", "documentos": []}):
            self.assertEqual(pedir(self.b, "POST", json=cuerpo).status_code, 422, cuerpo)
        self.assertEqual(pedir(self.b, cabeceras={}).status_code, 403)
        self.assertEqual(pedir(self.b, "POST", cabeceras={}, json={"paso": "medicion"}).status_code, 403)

    def test_la_llave_de_la_persona_no_llega_a_la_puerta(self):
        b = self.b
        for n in b.carpetas:
            if n not in ("datos", "supervisor"):
                self.assertFalse(any(llave in v for llave in b._persona.values() for v in b._entorno(n).values()), n)
        dicho = pedir(b).text
        self.assertFalse(any(s in dicho for s in (*b._persona.values(), b.llave(HISTORIA["empresa"]), str(b._temporal.name))))


class Partida(unittest.TestCase):
    def test_cada_demo_parte_igual_y_no_deja_archivos(self):
        with patch.dict(os.environ, {"BUNKER_DRIVE_LLAVE": "a-medias"}):  # la demo no mira Drive, ni aunque esté a medio configurar
            for _ in range(2):
                with Backend(demo=True) as b:
                    carpeta = Path(b._temporal.name)
                    self.assertTrue(carpeta.exists())
                    self.assertFalse(any(k.startswith("BUNKER_DRIVE_") for k in b._entorno("datos")))
                    self.assertEqual(len(pedir(b).json()["linea"]), 3)
                    pedir(b, "POST", json={"paso": "medicion"})
                self.assertFalse(carpeta.exists())

    def test_sin_el_historico_la_demo_sigue(self):
        with Backend(demo=True, sin=("historico",)) as b:
            self.assertEqual(pedir(b).status_code, 404)
            self.assertIn("obra", b.decir("¿Cómo van las obras?")["texto"].lower())

    def test_si_se_cae_a_mitad_se_dice(self):
        with Backend(demo=True) as b, redirect_stderr(StringIO()):
            b.apagar("datos")
            r = pedir(b, "POST", json={"paso": "medicion"})
            self.assertEqual((r.status_code, r.json()["detail"]), (502, "No pudimos leer la obra de ejemplo. Intenta de nuevo"))

    def test_si_falla_una_fuente_se_puede_reintentar(self):
        with Backend(demo=True) as b:
            b.apagar("economia")
            r = pedir(b, "POST", json={"paso": "medicion"}).json()
            self.assertEqual((r["resultado"], r["alertas"], r["hecho"], r["repetido"], len(r["linea"])), ("sin_version", [], False, False, 3))
            h = pedir(b).json()
            self.assertEqual((h["ultimo"], [p["hecho"] for p in h["pasos"]]), (None, [False, False]))
            prender(b, "economia")
            r = pedir(b, "POST", json={"paso": "medicion"}).json()  # los mismos documentos no se duplican
            self.assertEqual((r["resultado"], r["hecho"], r["repetido"], [v["version"] for v in r["linea"]]), ("a_revisar", True, False, [1, 2, 3, 4]))
            b.apagar("puerta")
            prender(b, "puerta")
            r = pedir(b, "POST", json={"paso": "medicion"}).json()  # la puerta olvidó, el registro no
            self.assertEqual((r["hecho"], r["repetido"], len(r["linea"])), (True, True, 4))

    def test_si_no_se_entregan_los_avisos_lo_dice(self):
        with Backend(demo=True) as b:
            b.apagar("notificaciones")
            r = pedir(b, "POST", json={"paso": "medicion"}).json()
            self.assertEqual((r["resultado"], r["hecho"]), ("a_revisar", True))
            self.assertIn("entrega de avisos", r["falto"])

    def test_sin_demo_no_existe(self):
        with Backend() as b:
            self.assertEqual(pedir(b, "GET").status_code, 404)


if __name__ == "__main__":
    unittest.main()
