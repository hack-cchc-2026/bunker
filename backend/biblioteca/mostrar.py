"""Un ejemplo desde la terminal, con documentos inventados y los dos servicios de verdad: `datos` y `biblioteca`.

  python backend/biblioteca/mostrar.py        ¿en qué documento dice que pagarán a 75 días?
  python backend/biblioteca/mostrar.py 60     lo mismo con otro plazo

Muestra la lectura de un agente; en la demo los agentes no la usan, salvo que se encienda. Escucha en 127.0.0.1 y se apaga al terminar.
"""
import os
import re
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "bunker-shared"))
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402

OBRA = ("constructora-piloto", "edificio")


class Biblioteca:
    """with Biblioteca() as b: b.pedir("caja", "constructora-piloto", "edificio", "GET", "/v1/secciones")"""

    def __init__(self, agentes=("caja", "financiamiento", "contratos", "materiales", "planificacion", "supervisor")):
        llave = lambda: secrets.token_urlsafe(32)
        self._orquestador, propia, self.llaves = llave(), llave(), {a: llave() for a in agentes}  # la llave de cada agente hacia la biblioteca
        self._enchufes = {n: socket.create_server(("127.0.0.1", 0)) for n in ("datos", "biblioteca")}
        self.urls = {n: f"http://127.0.0.1:{s.getsockname()[1]}" for n, s in self._enchufes.items()}
        self._entornos = {
            "datos": {"BUNKER_LLAVES": f"orquestador:{self._orquestador},biblioteca:{propia}"},
            "biblioteca": {"BUNKER_LLAVES": ",".join(f"{a}:{x}" for a, x in self.llaves.items()), "BUNKER_DATOS_URL": self.urls["datos"], "BUNKER_DATOS_LLAVE": propia}}
        self._procesos = []

    def __enter__(self):
        base = {k: v for k, v in os.environ.items() if not k.startswith("BUNKER_")} | {"PYTHONPATH": str(BACKEND / "bunker-shared"), "PYTHONDONTWRITEBYTECODE": "1"}
        for n, s in self._enchufes.items():
            self._procesos.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--fd", str(s.fileno()), "--log-level", "warning"],
                                                   cwd=BACKEND / n, env=base | self._entornos[n], pass_fds=[s.fileno()]))
            s.close()
        try:
            for n, url in self.urls.items():
                for intento in range(100):
                    try:
                        llamar("GET", url + "/health", n, espera=1)
                        break
                    except FallaVecino:
                        if intento == 99:
                            raise
                        time.sleep(0.1)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        for p in self._procesos:
            p.terminate()
            p.wait(10)

    def permiso(self, agente, empresa, obra):
        return llamar("POST", self.urls["datos"] + "/v1/corridas", "datos", llave=self._orquestador, cuerpo={"tenant_id": empresa, "obra_id": obra, "agente": agente})["permiso"]

    def pedir(self, agente, empresa, obra, metodo, ruta, cuerpo=None, permiso=None):
        return llamar(metodo, self.urls["biblioteca"] + ruta, "biblioteca", cuerpo=cuerpo, llave=self.llaves[agente], permiso=permiso or self.permiso(agente, empresa, obra))


def donde_dice(b, agente, lugar, dias):
    """El agente abre lo suyo, sección por sección, y se queda con las que nombran ese plazo. No busca ni interpreta."""
    mias = b.pedir(agente, *lugar, "GET", "/v1/secciones")["secciones"]
    abiertas = [b.pedir(agente, *lugar, "POST", "/v1/abrir", {"documento": s["documento"], "seccion": s["seccion"]}) for s in mias]
    return [s for s in abiertas if re.search(rf"\b{dias}\b[^.]{{0,12}}\bdías", s["cita"])]


def main(dias):
    with Biblioteca() as b:
        print(f"Edificio T3, datos inventados. ¿En qué documento dice que pagarán a {dias} días?")
        citas = donde_dice(b, "caja", OBRA, dias)
        for c in citas:
            print(f"  {c['titulo']}, {c['fecha']}, página {c['pagina']}. Es lo {c['dice']}, {c['estado']}.\n  «{c['cita']}»")
        if not citas:
            print("  No lo pude confirmar en los documentos. Lo revisa una persona.")
        r = b.pedir("caja", *OBRA, "GET", "/v1/lectura-completa")
        print(f"\nAntes de recomendar, caja lee enteras {len(r['secciones'])} cláusulas del contrato y sus anexos. Está {r['estado']}: {'; '.join(r['faltan']) or 'no falta nada'}.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 75)
