"""Ingreso con Google, solo cuentas techforce.cl. No pide permisos sobre correo ni archivos: solo quién es la persona."""
import base64, hmac, json, re, secrets, time, urllib.request
from pathlib import Path
from urllib.parse import urlencode
_e = dict(re.findall(r"^(GOOGLE_BUNKER_\w+)=(\S+)", (Path(__file__).parent / "google.env").read_text(), re.M))
CLIENTE, SECRETO, EMPRESA = _e["GOOGLE_BUNKER_CLIENT_ID"], _e["GOOGLE_BUNKER_CLIENT_SECRET"], "techforce.cl"
def partir(vuelta):
    estado = secrets.token_urlsafe(32)
    return estado, "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({"client_id": CLIENTE, "redirect_uri": vuelta, "response_type": "code", "scope": "openid email", "state": estado, "nonce": estado, "hd": EMPRESA, "prompt": "select_account"})
def quien(codigo, estado, vuelta):
    """Cambia el código por la identidad. Devuelve el correo solo si la cuenta es de la empresa. El token llega directo de Google por HTTPS."""
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", urlencode({"code": codigo, "client_id": CLIENTE, "client_secret": SECRETO, "redirect_uri": vuelta, "grant_type": "authorization_code"}).encode(), timeout=15) as r: t = json.load(r)["id_token"].split(".")[1]
    d = json.loads(base64.urlsafe_b64decode(t + "=" * (-len(t) % 4)))
    bien = d.get("aud") == CLIENTE and d.get("iss") in ("https://accounts.google.com", "accounts.google.com") and d.get("exp", 0) > time.time() and hmac.compare_digest(str(d.get("nonce", "")), estado) and d.get("email_verified") is True and d.get("hd") == EMPRESA
    return d["email"] if bien else None
