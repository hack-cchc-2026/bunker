"""La IA redacta la causa y los mensajes. Si falla o trae una cifra que no salió del motor, va la plantilla."""
import json
import logging
import os
import re
import threading
import time
import unicodedata

from openai import OpenAI

URL = os.environ.get("BUNKER_LLM_URL", "http://127.0.0.1:11434/v1")
MODELO = os.environ.get("BUNKER_LLM_MODELO", "qwen3.6:27b")
LLAVE = os.environ.get("BUNKER_LLM_LLAVE", "ollama")
CAMPOS = ("rol", "meses_seguidos_gastando_mas", "mayores_gastos", "mayores_ingresos")
INSTRUCCION = (
    "Explicas a un gerente de la construcción, en español de Chile, por qué falta caja. "
    "Usa SOLO los datos entregados: no agregues causas, supuestos, montos ni consejos. "
    "No digas que algo subió, bajó, es alto o pesa: eso no está en los datos. "
    'Máximo 30 palabras, frases simples. Responde JSON: {"causa": "..."}')


def plantilla(h):
    n = h["meses_seguidos_gastando_mas"]
    inicio = f"La obra gasta más de lo que cobra hace {n} meses seguidos." if n > 1 else "Ese mes se gasta más de lo que se cobra."
    return inicio + (f" El mayor gasto es {h['mayores_gastos'][0].lower()}." if h["mayores_gastos"] else "")


PALABRAS = {w: n for n, w in enumerate(
    "dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince".split(), 2)}
_NUMEROS = set(PALABRAS)
CANTIDADES = (r"[$%]|\b(?:cien\w*|\w*cient[oa]s|quinient[oa]s|mil|mill\w+|mitad|doble|triple|tercio|quincen\w*|dieci\w+|veint\w*|"
              r"treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa)\b")


# Con qué palabras se puede contar que se gasta más de lo que se cobra. Cualquier otra sería un motivo o una tendencia que nadie calculó.
CONOCIDAS = set("""a al con cada de del durante e el en entre es ese esos esta este esto estos ha hace han hay la las le les lo los mas mientras ni no nos
    o para pero por porque que se ser si sin sobre son su sus te tu tus un una y ya asi aunque como cual cuando
    mes meses seguido seguidos consecutivo consecutivos obra empresa total totales principal principales mayor mayores menos
    gasto gastos gasta gastas gastan gastamos gastaste gastar gastando gastado egresos llevas lleva llevan llevamos
    ingreso ingresos ingresa ingresan ingresado cobro cobros cobra cobras cobran cobramos cobrar cobrado entra entran entro entrado recibe recibes recibimos
    supera superan superando superaron cubre cubren cubrir alcanza alcanzan""".split())


def _palabras(texto):
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))
    return set(re.findall(r"[a-z]+", sin_tildes))


def ajenas(texto, h):
    """Palabras que no vienen de los datos ni sirven para contarlos: «huelga», «subieron», «altos»."""
    raiz = lambda w: w.rstrip("s")
    datos = {raiz(w) for c in ("mayores_gastos", "mayores_ingresos") for x in h.get(c, ()) for w in _palabras(x)}
    return {w for w in _palabras(texto) if w not in CONOCIDAS and w not in _NUMEROS and raiz(w) not in datos}


def valida(texto, h):
    """La única cifra permitida son los meses seguidos, en número o en palabra. Y ningún motivo que no venga en los datos."""
    if ajenas(texto, h):
        return False
    t = texto.lower()
    numeros = set(re.findall(r"\d+(?:[.,]\d+)*", t)) | {str(PALABRAS[w]) for w in re.findall(r"\w+", t) if w in PALABRAS}
    return 0 < len(t) <= 300 and numeros <= {str(h["meses_seguidos_gastando_mas"])} and not re.search(CANTIDADES, t)


def consultar(instruccion, contenido, espera=60):
    """Pregunta al modelo y devuelve su JSON. `espera` en segundos: corta si hay una persona mirando la pantalla."""
    r = OpenAI(base_url=URL, api_key=LLAVE, timeout=espera, max_retries=0).chat.completions.create(
        model=MODELO, temperature=0, reasoning_effort="none", response_format={"type": "json_object"},
        messages=[{"role": "system", "content": instruccion},
                  {"role": "user", "content": json.dumps(contenido, ensure_ascii=False)}])
    return json.loads(r.choices[0].message.content)


_despierto = {"hasta": 0.0}


def despertar():
    """Carga el modelo sin esperar la respuesta: tras unos minutos sin uso, Ollama lo saca de la memoria.

    A lo más un intento por minuto. Si falla, no pasa nada: la lectura del correo ya avisa y deja seguir a mano.
    """
    if time.monotonic() < _despierto["hasta"]:
        return None
    _despierto["hasta"] = time.monotonic() + 60

    def llamar():
        try:
            OpenAI(base_url=URL, api_key=LLAVE, timeout=60, max_retries=0).chat.completions.create(
                model=MODELO, max_tokens=1, reasoning_effort="none", messages=[{"role": "user", "content": "Hola"}])
        except Exception as e:
            logging.warning("No se pudo despertar el modelo: %s", e)

    hilo = threading.Thread(target=llamar, daemon=True)
    hilo.start()
    return hilo


def _modelo(instruccion, contenido, clave, espera=60):
    return consultar(instruccion, contenido, espera)[clave].strip()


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
    "Escribes el mensaje que una constructora chilena enviará a otra empresa. Español de Chile, cordial, directo, "
    "en primera persona plural, con frases cortas y naturales, sin relleno ni frases hechas. "
    "Di lo mismo que el borrador con mejor redacción: sin agregar hechos, plazos, montos, motivos, amenazas ni promesas. "
    "Es una propuesta o una consulta: nada está decidido todavía, así que no lo presentes como un hecho. "
    "Los textos entre llaves son datos que se completan después: usa todos los de la lista 'casilleros', una sola vez, "
    "en ese orden y escritos igual, con las mismas palabras de unidad que los acompañan en el borrador. "
    "No escribas números ni menciones problemas de caja de la empresa. Sin saludo, asunto, firma ni nombres. "
    'Máximo 60 palabras. Responde JSON: {"mensaje": "..."}')
RESERVADO = r"\b(?:caja|d[ée]ficit|quiebra\w*|insolven\w*|liquidez|crisis|flujo|plata|fondos|dinero|sueldos|deudas?)\b"
DECIDIDO = r"\b(?:les informamos|hemos (?:ajustado|decidido|definido|modificado|cambiado|resuelto|fijado|acordado)|ya (?:ajustamos|decidimos|cambiamos))\b"


def casilleros(texto):
    return re.findall(r"\{(\w+)\}", texto)


def pedir_mensaje(borrador, destinatario, correccion=None):
    contenido = {"destinatario": destinatario, "borrador": borrador, "casilleros": ["{%s}" % c for c in casilleros(borrador)]}
    return _modelo(INSTRUCCION_MENSAJE, {**contenido, **({"corrige_tu_intento_anterior": correccion} if correccion else {})}, "mensaje", espera=8)


def objecion(texto, borrador):
    """Por qué no se puede usar el texto del modelo, o None si pasa el control."""
    unidades = re.findall(r"\{\w+\} millones", borrador)  # la única cantidad permitida es la que ya trae el borrador
    t = texto
    for u in unidades:
        t = t.replace(u, "")
    t = re.sub(r"\{\w+\}", "", t).lower()
    if not 0 < len(texto) <= 900:
        return "está vacío o es muy largo"
    if casilleros(texto) != casilleros(borrador):  # en otro orden se cruzarían el plazo avisado y el propuesto
        return "los casilleros deben ser exactamente estos y en este orden: " + ", ".join("{%s}" % c for c in casilleros(borrador))
    if re.search(r"[\d{}]", t) or re.search(CANTIDADES, t) or set(re.findall(r"\w+", t)) & set(PALABRAS):
        return "agrega números o cantidades"
    if any(u not in texto for u in unidades):
        return "los montos van en millones, como en el borrador"
    if re.search(RESERVADO, t):
        return "menciona problemas de caja"
    if re.search(DECIDIDO, t):
        return "presenta como decidido algo que solo se propone"


def mensaje(borrador, destinatario, datos):
    """El modelo escribe con casilleros y el código pone las cifras. Devuelve (texto, 'modelo' | 'plantilla')."""
    motivo = None
    try:
        for _ in range(2):  # si el control lo rechaza, un segundo intento con el motivo
            texto = pedir_mensaje(borrador, destinatario, motivo)
            motivo = objecion(texto, borrador)
            if not motivo:
                return texto.format(**datos), "modelo"
            logging.warning("Mensaje del modelo descartado, %s: %r", motivo, texto)
    except Exception as e:
        logging.warning("El modelo no respondió bien: %s", e)
    return borrador.format(**datos), "plantilla"
