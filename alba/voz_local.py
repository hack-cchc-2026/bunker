"""Voz de Alba en el propio servidor: modelos abiertos, sin llave y sin enviar textos afuera.

Corre aparte porque usa otras librerías. Escucha en un socket del usuario, no en un puerto.
"""
import base64
import io
import os
import re
import threading
import wave
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MODELOS = Path(os.environ.get("BUNKER_VOZ_MODELOS", Path.home() / ".local/share/bunker-voz"))
VOCES = {"mexicana": "es_MX-claude-high", "argentina": "es_AR-daniela-high", "kokoro": "ef_dora"}
PAUSA = .18
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
cargadas, turno = {}, threading.Lock()


class Pedido(BaseModel):
    texto: str = Field(min_length=1, max_length=1200)
    voz: str = "mexicana"


def frases(texto):
    """Dónde parte cada frase. Juntas dan el texto completo, sin perder letras."""
    return [(m.start(), m.group()) for m in re.finditer(r".+?(?:[.:;?!]+(?=\s|$)\s*|$)", texto, re.S)]


def sonido(voz, texto):
    """Muestras de 16 bits y su frecuencia."""
    if voz == "kokoro":
        if voz not in cargadas:
            from kokoro_onnx import Kokoro
            cargadas[voz] = Kokoro(str(MODELOS / "kokoro-v1.0.onnx"), str(MODELOS / "voices-v1.0.bin"))
        a, hz = cargadas[voz].create(texto, voice=VOCES[voz], lang="es-419")
        return (np.clip(a, -1, 1) * 32767).astype("<i2"), hz
    if voz not in cargadas:
        from piper_tts import PiperVoice
        cargadas[voz] = PiperVoice.load(str(MODELOS / f"{VOCES[voz]}.onnx"))
    partes = list(cargadas[voz].synthesize(texto))
    return np.concatenate([p.audio_int16_array for p in partes]), partes[0].sample_rate


@app.post("/voz")
def voz(p: Pedido):
    """Genera frase por frase: así se sabe cuándo parte cada una y la pantalla cambia a tiempo."""
    if p.voz not in VOCES:
        raise HTTPException(422, "Esa voz no existe")
    audio, tiempos, t, hz = [], [0.0] * len(p.texto), 0.0, 22050
    with turno:
        for en, frase in frases(p.texto):
            if re.search(r"\w", frase):
                a, hz = sonido(p.voz, frase.strip())
                audio += [a, np.zeros(int(PAUSA * hz), "<i2")]
                dura = len(a) / hz
            else:
                dura = 0
            for i in range(len(frase)):
                tiempos[en + i] = round(t + dura * i / len(frase), 3)
            t += dura + (PAUSA if dura else 0)
    if not audio:
        raise HTTPException(422, "No hay nada que decir")
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(hz)
        w.writeframes(np.concatenate(audio).tobytes())
    return {"audio": base64.b64encode(b.getvalue()).decode(), "tiempos": tiempos}
