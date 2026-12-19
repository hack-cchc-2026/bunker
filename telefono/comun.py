"""Lo que comparten la llamada y la puerta: configuración, la API de la obra y cómo se dicen las cifras."""
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

CONF = Path(os.environ.get("BUNKER_TELEFONO_CONF", Path.home() / ".config/hack"))   # llaves y estado, fuera del repo
API = os.environ.get("BUNKER_API", "http://127.0.0.1:19005")
OBRA = os.environ.get("BUNKER_OBRA", "edificio-t3-constructora")
DIAS_PACTADOS, DIAS_AVISADOS, DIAS_ACUERDO = 30, 75, 45   # la historia de la demo
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")


def llaves(archivo):
    ruta = CONF / archivo
    if not ruta.exists():
        return {}
    return dict(re.findall(r"""^\s*(\w+)\s*=\s*["']?([^"'\n]*)""", ruta.read_text(encoding="utf-8"), re.M))


def pedir(url, cabeceras=None, datos=None, metodo=None):
    """Devuelve el JSON (o el texto) de la respuesta. `datos`: bytes ya listos para enviar."""
    r = urllib.request.Request(url, datos, cabeceras or {}, method=metodo)
    try:
        texto = urllib.request.urlopen(r, timeout=60).read().decode()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Error {e.code}: {e.read().decode()[:400]}") from None
    try:
        return json.loads(texto)
    except ValueError:
        return texto


def obra(ruta="", cuerpo=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    return pedir(f"{API}/proyectos/{OBRA}{ruta}", {"content-type": "application/json"}, datos)


def mes(proyecto, i):
    """'marzo de 2027' para el mes 13 de una obra que partió en marzo de 2026."""
    anio, inicio = map(int, proyecto["mes_inicio"][:7].split("-"))
    total = inicio + i - 2
    return f"{MESES[total % 12]} de {anio + total // 12}"


def plata(millones):
    return f"{abs(millones):,.0f}".replace(",", ".") + " millones de pesos"


def con_plazo(dias_pago, alza_costos_pct=0):
    """Caja si la inmobiliaria paga a `dias_pago` días. Lo calcula `motor/`; no guarda nada."""
    variables = {"pago_atrasado": {"supuesto": DIAS_PACTADOS, "actual": dias_pago}}
    if alza_costos_pct:
        variables["alza_costos"] = {"supuesto": 100, "actual": 100 + alza_costos_pct}
    return obra("/diagnostico", {"variables": variables})["hoy"]
