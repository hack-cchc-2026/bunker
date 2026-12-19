"""La IA redacta la causa en una frase. Si falla o trae una cifra que no salió del motor, va la plantilla."""
import json
import logging
import os
import re

from openai import OpenAI

URL = os.environ.get("BUNKER_LLM_URL", "http://127.0.0.1:11434/v1")
MODELO = os.environ.get("BUNKER_LLM_MODELO", "qwen3.6:27b")
LLAVE = os.environ.get("BUNKER_LLM_LLAVE", "ollama")
CAMPOS = ("rol", "meses_seguidos_gastando_mas", "mayores_gastos", "mayores_ingresos")
INSTRUCCION = (
    "Explicas a un gerente de la construcción, en español de Chile, por qué falta caja. "
    "Usa SOLO los datos entregados: no agregues causas, supuestos, montos ni consejos. "
    'Máximo 30 palabras, frases simples. Responde JSON: {"causa": "..."}')


def plantilla(h):
    n = h["meses_seguidos_gastando_mas"]
    inicio = f"La obra gasta más de lo que cobra hace {n} meses seguidos." if n > 1 else "Ese mes se gasta más de lo que se cobra."
    return inicio + (f" El mayor gasto es {h['mayores_gastos'][0].lower()}." if h["mayores_gastos"] else "")


PALABRAS = {w: n for n, w in enumerate(
    "dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split(), 2)}
CANTIDADES = r"[$%]|\b(?:cien\w*|mil|mill\w+|mitad|doble|triple|tercio|veint\w*|treinta|cuarenta|cincuenta)\b"


def valida(texto, h):
    """La única cifra permitida son los meses seguidos, en número o en palabra."""
    t = texto.lower()
    numeros = set(re.findall(r"\d+(?:[.,]\d+)*", t)) | {str(PALABRAS[w]) for w in re.findall(r"\w+", t) if w in PALABRAS}
    return 0 < len(t) <= 300 and numeros <= {str(h["meses_seguidos_gastando_mas"])} and not re.search(CANTIDADES, t)


def pedir(h):
    r = OpenAI(base_url=URL, api_key=LLAVE, timeout=60, max_retries=0).chat.completions.create(
        model=MODELO, temperature=0, reasoning_effort="none", response_format={"type": "json_object"},
        messages=[{"role": "system", "content": INSTRUCCION},
                  {"role": "user", "content": json.dumps({c: h[c] for c in CAMPOS}, ensure_ascii=False)}])
    return json.loads(r.choices[0].message.content)["causa"].strip()


def causa(h):
    """Devuelve (texto, 'modelo' | 'plantilla')."""
    try:
        texto = pedir(h)
        if valida(texto, h):
            return texto, "modelo"
        logging.warning("Texto del modelo descartado: %r", texto)
    except Exception as e:  # sin IA, el aviso sale igual
        logging.warning("El modelo no respondió bien: %s", e)
    return plantilla(h), "plantilla"
