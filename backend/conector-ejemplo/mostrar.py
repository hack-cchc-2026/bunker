"""Un dato del software SIMULADO llega a un agente de Bunker y su aviso cambia. Todo es inventado.

  python backend/conector-ejemplo/mostrar.py

Trabaja sobre una copia temporal, en 127.0.0.1 y con puertos libres. Al terminar apaga todo.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]
from levantar import Backend, _reservar  # noqa: E402  (deja también bunker_shared a mano)
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from conector.traductor import Rechazada  # noqa: E402
from conector.traer import traer  # noqa: E402

EMPRESA, OBRA, OBRA_EXTERNA = "constructora-conector", "edificio-prueba", "OB-417"
SIN = ("caja", "financiamiento", "materiales", "planificacion", "asistente", "puerta")  # aquí basta con el agente de contratos


class ConCasos(Backend):
    """Los servicios de siempre, con los datos de otra carpeta."""

    def __init__(self, casos):
        super().__init__(sin=SIN, empresas=(EMPRESA,))
        self._casos = casos

    def _entorno(self, nombre):
        return super()._entorno(nombre) | ({"BUNKER_CASOS": str(self._casos)} if nombre == "datos" else {})

    def avisos_de_contratos(self):
        if (estado := self.revisar(EMPRESA, OBRA)["agentes"]["contratos"]) != "ok":
            raise RuntimeError(f"El agente de contratos no pudo revisar: {estado}")
        return [a for a in self.avisos(EMPRESA) if a["clave"].startswith("contratos/") and a["estado"] != "resuelto"]


@contextmanager
def software():
    """El software simulado, en su propio proceso. No recibe ninguna llave ni dirección de Bunker."""
    puerto = _reservar()
    url = "http://{}:{}".format(*puerto.getsockname())
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("BUNKER_")} | {"PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "software_simulado.servicio:app", "--fd", str(puerto.fileno()), "--log-level", "warning"],
                         cwd=AQUI, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=[puerto.fileno()])
    puerto.close()
    try:
        _esperar(url, p)
        yield url
    finally:
        p.terminate()
        p.wait(10)


def _esperar(url, proceso, segundos=30):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin and proceso.poll() is None:
        try:
            return llamar("GET", url + "/", "software simulado", espera=1)
        except FallaVecino:
            time.sleep(0.1)
    raise RuntimeError("El software simulado no partió")


@contextmanager
def copia():
    """Los datos del ejemplo en una carpeta temporal: el original no se toca."""
    with tempfile.TemporaryDirectory() as t:
        casos = Path(t) / "casos"
        shutil.copytree(AQUI / "ejemplo", casos)
        yield casos, casos / EMPRESA / OBRA / "contratos.json"


def mostrar_avisos(avisos):
    for a in avisos:
        print(f"   [{a['severidad']}] {a['titulo']}\n   Supervisor: {a['respaldo']}")
    if not avisos:
        print("   Sin avisos de contratos")


def main():
    print("SOFTWARE SIMULADO, OBRA Y DATOS INVENTADOS. No hay ninguna empresa ni programa real conectado.")
    with copia() as (casos, archivo), software() as url, ConCasos(casos) as b:
        print("\n1. Antes: lo que avisa el agente de contratos con los datos del 17-12")
        mostrar_avisos(b.avisos_de_contratos())

        print("\n2. Traer los datos del 18-12 desde el software simulado")
        tema = traer(url, OBRA_EXTERNA, "18/12/2026", archivo)
        for ref, folios in tema["origen"]["documentos"].items():
            if folios:
                print(f"   {ref} ← {', '.join(folios)}")

        print("\n3. Después: el mismo agente, con el dato nuevo")
        mostrar_avisos(b.avisos_de_contratos())

        print("\n4. El 19-12 llega una entrega dudosa")
        try:
            traer(url, OBRA_EXTERNA, "19/12/2026", archivo)
        except Rechazada as e:
            print(f"   Rechazada completa: {e}\n   Los datos del 18-12 quedan como estaban:")
        mostrar_avisos(b.avisos_de_contratos())
    print("\nNada se envió ni se escribió en el software simulado.")


if __name__ == "__main__":
    main()
