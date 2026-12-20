"""Dólar, cobre y tasa del Banco Central, leídos solos cada hora. Es información pública: no cambia ninguna cifra de una obra.

Solo se usa lo que pasa el control de `riesgo/curar.py` (rango, fecha, salto y segunda fuente). Si una fuente falla, sigue lo último válido con su fecha.
Apagado salvo con BUNKER_MERCADO=1: entonces nadie sale a internet y las pantallas muestran lo cargado a mano.
"""
from . import sucesos
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RIESGO = Path(__file__).resolve().parents[3] / "riesgo"
CUALES, CADA = ("dolar", "cobre", "tpm", "petroleo"), 3600
PAGINA = {"dolar": "https://mindicador.cl/api/dolar", "cobre": "https://mindicador.cl/api/libra_cobre", "tpm": "https://mindicador.cl/api/tpm"}
_cifras, _estado = {}, {"leido": None}


def _en_chile(valor, decimales):
    return f"{valor:,.{decimales}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def escrito(id, valor):
    return {"petroleo": f"US$ {_en_chile(valor, 2)}/barril", "dolar": f"${_en_chile(valor, 2)}", "cobre": f"US$ {_en_chile(valor, 2)}", "tpm": f"{_en_chile(valor, 2)} %"}[id]


def actualizar(curar=None):
    """Una vuelta por las fuentes. Deja lo anterior si lo nuevo no pasa el control."""
    if curar is None:
        if str(RIESGO) not in sys.path:
            sys.path.append(str(RIESGO))
        import curar
    for id in CUALES:
        i, antes = curar.IND[id], _cifras.get(id)
        uno, dos = curar.leer(i), curar.leer(i, "respaldo")
        valor, fecha = uno or dos or (None, None)
        estado, _ = curar.revisar(i, valor, fecha, anterior=antes and antes["numero"], segunda=dos[0] if uno and dos else None)
        if estado == "valido":
            _cifras[id] = {"id": id, "numero": valor, "valor": escrito(id, valor), "fecha": fecha,
                           "fuente": "Banco Central de Chile" if uno else "mindicador.cl", "url": i["fuente"] if uno else PAGINA[id]}
            _estado["leido"] = datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="minutes")


def ver():
    cifras = dict(_cifras)
    if "petroleo" in cifras:
        hoy = datetime.now(ZoneInfo("America/Santiago")).date()
        if (hoy - datetime.fromisoformat(cifras["petroleo"]["fecha"]).date()).days > 45:
            cifras.pop("petroleo")
    return {**_estado, "cifras": cifras}


def _siempre():
    while True:
        try:
            actualizar()
            _estado["sucesos"] = sucesos.leer()
            _estado["fuente_disponible"] = True
        except Exception as falla:  # noqa: BLE001 - una fuente rara no puede botar el servicio
            _estado.update(sucesos=[], fuente_disponible=False)
            print(f"Mercado: no se pudo leer ({type(falla).__name__})", file=sys.stderr)
        time.sleep(CADA if len(_cifras) == len(CUALES) else 300)


def partir():
    if os.environ.get("BUNKER_MERCADO") == "1":
        threading.Thread(target=_siempre, name="mercado", daemon=True).start()
