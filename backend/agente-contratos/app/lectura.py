"""Del PDF a las condiciones que revisa el agente. Es un paso aparte: el servicio nunca abre un PDF ni llama a un modelo.

La IA local solo ubica la frase (agentes/contrato.py), el código comprueba la cifra y una persona confirma.

  cd backend/agente-contratos && PYTHONPATH=../bunker-shared python -m app.lectura CONTRATO.pdf 2026-03-02
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agentes"))
import contrato  # noqa: E402


def condiciones(filas, fecha, decisiones=None, cargo=None):
    """fecha: la del contrato, año-mes-día. Sin decisiones, todo queda sin confirmar. Con ellas valen las reglas de contrato.confirmar: cada dato leído necesita la suya.

    Lo que la persona descarta queda sin cifra. Si corrige la cifra, se cita la página solo cuando una frase dice ese valor.
    """
    firmado = contrato.confirmar(filas, decisiones, cargo) if decisiones is not None else None
    salida = {}
    for f in filas:
        campo, valor, quien = f["campo"], f["valor"], None
        if firmado:
            valor = firmado["condiciones"].get(campo)
            quien = firmado["persona"] if valor is not None else None
        cita = next((c for c in f["citas"] if c["valor"] == valor), None) if valor is not None else next(iter(f["citas"]), None)
        salida[campo] = {"valor": valor, "pagina": cita and cita["pagina"], "frase": cita and cita["frase"], "fecha": fecha, "confirmada_por": quien}
    return salida


if __name__ == "__main__":
    print(json.dumps(condiciones(contrato.leer(sys.argv[1]), date.fromisoformat(sys.argv[2]).isoformat()), ensure_ascii=False, indent=2))
