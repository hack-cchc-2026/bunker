"""Códigos que unen una inscripción aprobada con un WhatsApp. Los crea la puerta pública y los gasta `whatsapp.py`. No guarda teléfonos ni correos."""
import re, secrets, sqlite3, time
from pathlib import Path
from urllib.parse import quote
AQUI = Path(__file__).parent
BASE, AJUSTES, ESPERA = AQUI / "whatsapp.sqlite3", AQUI / "whatsapp.env", AQUI / "espera.sqlite3"
LETRAS, DIAS, TELEFONOS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789", 7, 3  # sin 0, O, 1, I ni L: se confunden al copiarlos
FORMA = re.compile(rf"\bBK-([{LETRAS}]{{6}})\b", re.I)
def base():
    b = sqlite3.connect(BASE, timeout=10)
    b.executescript("""CREATE TABLE IF NOT EXISTS codigo (codigo TEXT PRIMARY KEY, creado TEXT DEFAULT (datetime('now')), inscripcion INTEGER NOT NULL, hilo TEXT);
        CREATE TABLE IF NOT EXISTS persona (hilo TEXT PRIMARY KEY, desde TEXT DEFAULT (datetime('now')), inscripcion INTEGER, salio INTEGER NOT NULL DEFAULT 0, dia TEXT, mensajes INTEGER NOT NULL DEFAULT 0, fallidos INTEGER NOT NULL DEFAULT 0, avisada TEXT);
        CREATE TABLE IF NOT EXISTS visto (id TEXT PRIMARY KEY, cuando TEXT DEFAULT (datetime('now')));""")
    return b
def ajustes():
    """Sin whatsapp.env completo no hay WhatsApp: la página no muestra el botón."""
    try: d = dict(x.split("=", 1) for x in AJUSTES.read_text().split("\n") if "=" in x and not x.startswith("#"))
    except OSError: return None
    return d if all(d.get("BUNKER_WHATSAPP_" + k) for k in ("NUMERO", "INSTANCIA", "MOTOR_URL", "MOTOR_LLAVE", "SECRETO", "LLAVE")) else None
def vigente(inscripcion):
    """Se mira en cada mensaje: al vencer los 30 días o quitar el acceso, Alba deja de contestar."""
    if inscripcion is None: return False
    b = sqlite3.connect(f"file:{ESPERA}?mode=ro", uri=True, timeout=10)
    try: x = b.execute("SELECT estado, hasta FROM espera WHERE id = ?", (inscripcion,)).fetchone()
    finally: b.close()
    return bool(x) and x[0] == "aprobada" and (x[1] or 0) > time.time()
def crear(inscripcion):
    """El código sin usar de esa inscripción, o uno nuevo. None si ya la usan 3 teléfonos."""
    b = base()
    try:
        with b:
            if x := b.execute("SELECT codigo FROM codigo WHERE inscripcion = ? AND hilo IS NULL AND creado > datetime('now', '-1 day')", (inscripcion,)).fetchone(): return x[0]
            if b.execute("SELECT count(DISTINCT hilo) FROM codigo WHERE inscripcion = ?", (inscripcion,)).fetchone()[0] >= TELEFONOS: return None
            c = "".join(secrets.choice(LETRAS) for _ in range(6)); b.execute("INSERT INTO codigo (codigo, inscripcion) VALUES (?, ?)", (c, inscripcion)); return c
    finally: b.close()
def enlace(codigo):
    """La dirección que abre WhatsApp con el mensaje escrito, o None si está apagado o el código no tiene la forma."""
    a = ajustes()
    if not a or not re.fullmatch(rf"[{LETRAS}]{{6}}", codigo or ""): return None
    return f"https://wa.me/{re.sub(r'[^0-9]', '', a['BUNKER_WHATSAPP_NUMERO'])}?text=" + quote(f"Hola Alba, mi código es BK-{codigo}")
def gastar(codigo, hilo):
    """La inscripción del código, o None. Sirve para un solo teléfono y por pocos días; repetirlo desde el mismo no molesta."""
    b = base()
    try:
        with b: x = b.execute("UPDATE codigo SET hilo = ? WHERE codigo = ? AND (hilo = ? OR hilo IS NULL AND creado > datetime('now', ?)) RETURNING inscripcion", (hilo, codigo.upper(), hilo, f"-{DIAS} days")).fetchone()
    finally: b.close()
    return x[0] if x and vigente(x[0]) else None
