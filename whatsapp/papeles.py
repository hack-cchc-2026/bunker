"""Lo que Alba manda además de texto: la foto de la obra en 3D y el informe en PDF. Las cifras salen de Bunker; aquí solo se ordenan."""
import base64, glob, html, json, os, re, secrets, shutil, subprocess, tempfile, threading, time, urllib.request
from pathlib import Path
AQUI = Path(__file__).parent
INFORMES, DIAS, SITIO = AQUI / "informes", 7, "https://bunker.techforce.cl"
FICHA = re.compile(r"informe-[a-z2-9]{12}")
_candado = threading.Lock()  # un navegador a la vez
def navegador(*que):
    n = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))[-1]
    with _candado:  # sin --user-data-dir: con una carpeta propia se queda esperando y nunca saca la foto
        subprocess.run([n, "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars", *que], check=True, timeout=60, capture_output=True)
def foto(bunker, dias=75, decidida=False):
    """(PNG, leyenda) del Edificio T3 en el día en que más se nota el atraso. Solo hay simulación a 60, 75 y 90 días."""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "foto.png"
        navegador("--window-size=1280,900", "--virtual-time-budget=15000", f"--screenshot={f}", f"{bunker}/obra3d.html?dias={dias}&momento={'rescate' if decidida else 'sin-actuar'}")
        corte = Path(t) / "corte.png"  # sin el menú lateral ni los bordes vacíos
        subprocess.run([shutil.which("ffmpeg") or os.path.expanduser("~/.local/bin/ffmpeg"), "-loglevel", "error", "-i", f, "-vf", "crop=1216:704:64:104", corte], check=True, timeout=20)
        png = corte.read_bytes()
    return png, f"Simulación del Edificio T3 si la inmobiliaria paga a {dias} días y {'se decide a tiempo' if decidida else 'nadie decide'}. Cuenta demo de Bunker."
def publicar(pdf):
    """Guarda el informe con una dirección corta que no se puede adivinar. Vence a los 7 días."""
    INFORMES.mkdir(mode=0o700, exist_ok=True)
    for x in INFORMES.glob("informe-*.pdf"):
        if x.stat().st_mtime < time.time() - DIAS * 86400: x.unlink(missing_ok=True)
    ficha = "informe-" + "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(12))
    (INFORMES / f"{ficha}.pdf").write_bytes(pdf); return f"{SITIO}/i/{ficha}"
def publicado(ficha):
    """El PDF de esa dirección, o None si no existe o venció."""
    f = INFORMES / f"{ficha}.pdf"
    try: return f.read_bytes() if FICHA.fullmatch(ficha) and f.stat().st_mtime > time.time() - DIAS * 86400 else None
    except OSError: return None
