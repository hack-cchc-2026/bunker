"""Pasa a texto los audios que le mandan a Alba, con Whisper en la GPU de este equipo: el audio no sale de aquí ni se guarda."""
import glob, io, os, site, sys, threading, wave
MAXIMO = 120  # segundos
_candado, _modelo = threading.Lock(), None
def preparar():
    """Las bibliotecas de la GPU se buscan al partir el proceso: si faltan en la ruta, se parte de nuevo con ellas."""
    libs = [x for p in site.getsitepackages() for x in glob.glob(os.path.join(p, "nvidia", "*", "lib"))]
    if libs and "BUNKER_GPU" not in os.environ:
        os.environ |= {"BUNKER_GPU": "1", "LD_LIBRARY_PATH": ":".join([*libs, os.environ.get("LD_LIBRARY_PATH", ""), "/usr/lib/wsl/lib"])}
        os.execv(sys.executable, [sys.executable, *sys.argv])
def escuchar(wav):
    """El texto de un WAV, o "" si no se entiende nada."""
    global _modelo
    with wave.open(io.BytesIO(wav)) as w:
        if w.getnframes() / w.getframerate() > MAXIMO: raise ValueError("audio muy largo")
    with _candado:
        if _modelo is None:
            from faster_whisper import WhisperModel
            try: _modelo = WhisperModel("large-v3", device="cuda", compute_type="int8_float16", local_files_only=True)
            except (RuntimeError, ValueError): return _leer(WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=8, local_files_only=True), wav)  # tarjeta ocupada: más simple, y la próxima vez se vuelve a intentar
        try: return _leer(_modelo, wav)
        except RuntimeError:
            _modelo = None; return _leer(WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=8, local_files_only=True), wav)
def _leer(modelo, wav):
    partes, _ = modelo.transcribe(io.BytesIO(wav), language="es", beam_size=3, vad_filter=True, condition_on_previous_text=False, initial_prompt="Preguntas a Alba, de Bunker, sobre la caja de una obra: Edificio T3, Mall Poniente, Edificio Norte, factoring, estados de pago, inmobiliaria.")
    return " ".join(p.text.strip() for p in partes if p.no_speech_prob < .6).strip()
