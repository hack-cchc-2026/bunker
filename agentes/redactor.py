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
CANTIDADES = (r"[$%]|\b(?:cien\w*|\w*cient[oa]s|quinient[oa]s|mil|mill\w+|mitad|doble|triple|tercio|quincen\w*|dieci\w+|veint\w*|"
              r"treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa)\b")


def valida(texto, h):
    """La única cifra permitida son los meses seguidos, en número o en palabra."""
    t = texto.lower()
    numeros = set(re.findall(r"\d+(?:[.,]\d+)*", t)) | {str(PALABRAS[w]) for w in re.findall(r"\w+", t) if w in PALABRAS}
    return 0 < len(t) <= 300 and numeros <= {str(h["meses_seguidos_gastando_mas"])} and not re.search(CANTIDADES, t)


def _modelo(instruccion, contenido, clave):
    r = OpenAI(base_url=URL, api_key=LLAVE, timeout=60, max_retries=0).chat.completions.create(
        model=MODELO, temperature=0, reasoning_effort="none", response_format={"type": "json_object"},
        messages=[{"role": "system", "content": instruccion},
                  {"role": "user", "content": json.dumps(contenido, ensure_ascii=False)}])
    return json.loads(r.choices[0].message.content)[clave].strip()


def pedir(h):
    return _modelo(INSTRUCCION, {c: h[c] for c in CAMPOS}, "causa")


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


# --- Mensajes que una persona revisa y envía ---
INSTRUCCION_MENSAJE = (
    "Redactas un mensaje breve de una constructora chilena, en español de Chile, cordial, directo y en primera persona plural. "
    "Reescribe el borrador con tus palabras, sin agregar hechos, plazos, montos, amenazas ni promesas. "
    "Conserva EXACTOS todos los textos entre llaves, como {obra}: son datos que se completan después. "
    "No escribas números ni menciones problemas de caja de la empresa. Sin asunto, firma ni nombres. "
    'Máximo 90 palabras. Responde JSON: {"mensaje": "..."}')
RESERVADO = r"\b(?:caja|d[ée]ficit|quiebra\w*|insolven\w*|liquidez|crisis|flujo|plata|fondos|dinero|sueldos|deudas?)\b"


def pedir_mensaje(borrador, destinatario):
    return _modelo(INSTRUCCION_MENSAJE, {"destinatario": destinatario, "borrador": borrador}, "mensaje")


def mensaje(borrador, destinatario, datos):
    """El modelo escribe con casilleros y el código pone las cifras. Devuelve (texto, 'modelo' | 'plantilla')."""
    try:
        texto = pedir_mensaje(borrador, destinatario)
        sin_casillas = re.sub(r"\{\w+\}", "", texto)
        t = sin_casillas.lower()
        # Mismos casilleros y en el mismo orden: así no se cruzan el plazo avisado y el propuesto.
        mismas = re.findall(r"\{(\w+)\}", texto) == re.findall(r"\{(\w+)\}", borrador)
        limpio = not (re.search(r"[\d{}]", t) or re.search(CANTIDADES, t) or re.search(RESERVADO, t)
                      or set(re.findall(r"\w+", t)) & set(PALABRAS))
        if mismas and limpio and 0 < len(texto) <= 900:
            return texto.format(**datos), "modelo"
        logging.warning("Mensaje del modelo descartado: %r", texto)
    except Exception as e:
        logging.warning("El modelo no respondió bien: %s", e)
    return borrador.format(**datos), "plantilla"
