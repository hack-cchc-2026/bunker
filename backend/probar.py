"""Corre las pruebas de cada servicio por separado, y después las de todos juntos.

  python backend/probar.py                   todo
  python backend/probar.py agente-caja       un solo servicio
"""
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def main(pedidos):
    todos = sorted(p.parent.name for p in AQUI.glob("*/tests") if any(p.glob("test_*.py")))
    if malos := set(pedidos) - set(todos) - {"juntos"}:
        sys.exit(f"No hay pruebas de: {', '.join(sorted(malos))}")
    rojos = []
    for nombre in pedidos or [*todos, "juntos"]:
        carpeta = AQUI if nombre == "juntos" else AQUI / nombre
        print(f"\n== {nombre}", flush=True)
        entorno = {**{k: v for k, v in os.environ.items() if not k.startswith("BUNKER_")}, "PYTHONPATH": str(AQUI / "bunker-shared")}
        if subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=carpeta, env=entorno).returncode:
            rojos.append(nombre)
    print("\n" + ("FALLA: " + ", ".join(rojos) if rojos else "Todo en verde"))
    return bool(rojos)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
