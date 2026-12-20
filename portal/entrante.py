"""Correos que le llegan a Alba por Resend. El aviso viene firmado; el contenido se lee con la llave del PC, que no se copia aquí."""
import base64, hashlib, hmac, json, queue, re, sqlite3, subprocess, sys, threading, time, urllib.request
from pathlib import Path
AQUI = Path(__file__).parent
CASILLA, vistos = "alba@correo.techforce.cl", AQUI / "entrantes.sqlite3"
DESTINO = "http://127.0.0.1:19432/v1/entrantes"
cola = queue.Queue(50)
EN_CASA = (AQUI / "listar_pc.py").exists()  # en Amazon no está la llave que lee la casilla: los correos los trae bestia (bunker-correo)
with sqlite3.connect(vistos) as b: b.execute("CREATE TABLE IF NOT EXISTS visto (id TEXT PRIMARY KEY, cuando TEXT DEFAULT (datetime('now')), resultado TEXT)")
def firmado(cab, cuerpo):
    try:
        i, t, f = cab["svix-id"], cab["svix-timestamp"], cab["svix-signature"]
        if abs(time.time() - int(t)) > 300: return False
        s = base64.b64decode((AQUI / "webhook-resend").read_text().strip().removeprefix("whsec_"))
        bueno = base64.b64encode(hmac.new(s, f"{i}.{t}.".encode() + cuerpo, hashlib.sha256).digest()).decode()
        return any(v == "v1" and hmac.compare_digest(x, bueno) for v, _, x in (p.partition(",") for p in f.split()))
    except (KeyError, TypeError, ValueError, OSError): return False
def permitido(de): return de.strip().lower() in (AQUI / "remitentes").read_text().lower().split()
def recibir(cuerpo):
    """Encola el correo si es para Alba y de alguien autorizado. Devuelve False si no cabe, para que Resend reintente."""
    if not EN_CASA: return True
    e = json.loads(cuerpo); d = e.get("data") or {}; i = d.get("email_id", "")
    if e.get("type") != "email.received" or not re.fullmatch(r"[0-9a-f-]{36}", i) or CASILLA not in [x.lower() for x in d.get("to", [])]: return True
    with sqlite3.connect(vistos) as b:
        if b.execute("SELECT 1 FROM visto WHERE id = ? AND resultado != 'pendiente'", (i,)).fetchone(): return True
        b.execute("INSERT OR REPLACE INTO visto (id, resultado) VALUES (?, ?)", (i, "pendiente" if permitido(d.get("from", "")) else "remitente no autorizado"))
    if permitido(d.get("from", "")):
        try: cola.put_nowait(i)
        except queue.Full: return False
    return True
def leer(i):
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "pc", "python - " + i], input=(AQUI / "leer_pc.py").read_bytes(), capture_output=True, timeout=45)
    return json.loads(r.stdout.decode("utf-8"))
def atender(i):
    c = leer(i); a = c.get("authentication") or {}
    if not permitido(c["from"]): return "remitente no autorizado"
    if "pass" not in (a.get("dkim"), a.get("dmarc")): return "no se pudo comprobar el remitente"
    texto = (c.get("text") or "").strip()[:4800]
    if not texto: return "sin texto"
    llave = (AQUI / "llave-entrante").read_text().strip()
    p = urllib.request.Request(DESTINO, json.dumps({"de": c["from"][:120], "asunto": (c.get("subject") or "")[:200], "texto": texto}).encode(), {"Content-Type": "application/json", "X-Bunker-Entrante": llave})
    with urllib.request.urlopen(p, timeout=110) as r: return "leído" if json.load(r).get("leido") else "a revisión"
def trabajar():
    while True:
        i = cola.get()
        for espera in (0, 10, 40):
            time.sleep(espera)
            try: res = atender(i); break
            except Exception as e: res = f"falló: {type(e).__name__} {getattr(e, 'code', '')}".strip()
        with sqlite3.connect(vistos) as b: b.execute("UPDATE visto SET resultado = ? WHERE id = ?", (res, i))
        print("correo para Alba", i, res, file=sys.stderr, flush=True)
# Lo que quedó a medias en un reinicio se retoma; si pasó más de un día, ya no.
with sqlite3.connect(vistos) as b:
    for (i,) in b.execute("SELECT id FROM visto WHERE resultado = 'pendiente' AND cuando > datetime('now', '-1 day') LIMIT 40").fetchall(): cola.put_nowait(i)
threading.Thread(target=trabajar, daemon=True).start()
def mirar():
    """Consulta la casilla cada 20 segundos: el aviso de Resend puede no llegar. Los ya vistos no se repiten."""
    mal = False
    while True:
        try:
            r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "pc", "python -"], input=(AQUI / "listar_pc.py").read_bytes(), capture_output=True, timeout=40)
            for d in reversed(json.loads(r.stdout.decode("utf-8"))):
                with sqlite3.connect(vistos) as b: ya = b.execute("SELECT 1 FROM visto WHERE id = ?", (d["email_id"],)).fetchone()
                if not ya: recibir(json.dumps({"type": "email.received", "data": d}).encode())
            if mal: print("la casilla de Alba volvió a responder", file=sys.stderr, flush=True)
            mal = False
        except Exception as e:
            if not mal: print("no se pudo mirar la casilla de Alba:", type(e).__name__, file=sys.stderr, flush=True)
            mal = True
        time.sleep(20)
if EN_CASA: threading.Thread(target=mirar, daemon=True).start()
