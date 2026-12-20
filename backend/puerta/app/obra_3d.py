"""La simulación en 3D del Edificio T3 con los archivos que subió la persona: el plazo de la carta de pago y las partidas de la carta Gantt.

El cálculo es el de scripts/simular_obra.py, el mismo que dibuja la obra de siempre. Corre aparte, con tope de tiempo, y no usa ningún modelo de IA.
"""
import json
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

CALCULO = Path(__file__).resolve().parents[3] / "scripts" / "simular_obra.py"
cupo = threading.BoundedSemaphore(2)


@lru_cache(maxsize=32)
def _calcular(pedido):
    if not cupo.acquire(timeout=15):
        raise HTTPException(429, "Estoy preparando otras simulaciones. Intenta en un momento")
    try:
        r = subprocess.run([sys.executable, "-B", str(CALCULO), "--archivos"], input=pedido, capture_output=True, text=True, encoding="utf-8", timeout=40)
    except subprocess.TimeoutExpired as e:
        raise HTTPException(504, "La simulación tardó mucho. Intenta de nuevo") from e
    finally:
        cupo.release()
    if r.returncode:
        dicho = r.stderr.strip().splitlines()[-1:] or [""]
        raise HTTPException(422, dicho[0] if dicho[0].startswith("Con ese") else "No pude simular la obra con ese archivo")
    return r.stdout


def simular(dias, gantt):
    return _calcular(json.dumps({"dias": dias, "gantt": gantt}, ensure_ascii=False, sort_keys=True))
