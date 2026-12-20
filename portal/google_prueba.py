"""Prueba gratis con cualquier cuenta de Google. Cliente aparte del interno. Solo pide nombre y correo: nada de Gmail ni Drive."""
import base64, hmac, json, re, secrets, time, urllib.request
from pathlib import Path
from urllib.parse import urlencode
ARCHIVO = Path(__file__).parent / "google-prueba.env"
def _datos(): return dict(re.findall(r"^(GOOGLE_BUNKERPRUEBA_\w+)=(\S+)", ARCHIVO.read_text(), re.M))
def lista(): return ARCHIVO.exists()
def partir(vuelta):
    estado = secrets.token_urlsafe(32)
    return estado, "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({"client_id": _datos()["GOOGLE_BUNKERPRUEBA_CLIENT_ID"], "redirect_uri": vuelta, "response_type": "code", "scope": "openid email profile", "state": estado, "nonce": estado, "prompt": "select_account"})
def quien(codigo, estado, vuelta):
    """(correo, nombre), o None si Google no confirma el correo. El token llega directo de Google por HTTPS."""
    g = _datos(); cliente = g["GOOGLE_BUNKERPRUEBA_CLIENT_ID"]
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", urlencode({"code": codigo, "client_id": cliente, "client_secret": g["GOOGLE_BUNKERPRUEBA_CLIENT_SECRET"], "redirect_uri": vuelta, "grant_type": "authorization_code"}).encode(), timeout=15) as r: t = json.load(r)["id_token"].split(".")[1]
    d = json.loads(base64.urlsafe_b64decode(t + "=" * (-len(t) % 4)))
    bien = d.get("aud") == cliente and d.get("iss") in ("https://accounts.google.com", "accounts.google.com") and d.get("exp", 0) > time.time() and hmac.compare_digest(str(d.get("nonce", "")), estado) and d.get("email_verified") is True
    return (str(d["email"])[:160], " ".join(str(d.get("name", "")).split())[:120]) if bien else None
