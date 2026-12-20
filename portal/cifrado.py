"""Cifra los datos personales de la lista de espera (AES-256-GCM). La llave vive en el archivo `llave-datos`, fuera de la base."""
import base64, hashlib, hmac, os
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
_llave = (Path(__file__).parent / "llave-datos").read_bytes()
_de = lambda uso: hmac.new(_llave, uso, hashlib.sha256).digest()
_caja, _marca = AESGCM(_de(b"datos")), _de(b"huella")
def cerrar(t): n = os.urandom(12); return "v1:" + base64.b64encode(n + _caja.encrypt(n, t.encode(), None)).decode()
def abrir(c): d = base64.b64decode(c.removeprefix("v1:")); return _caja.decrypt(d[:12], d[12:], None).decode()
def huella(correo): return hmac.new(_marca, correo.lower().encode(), hashlib.sha256).hexdigest()  # para no repetir inscritos sin guardar el correo a la vista
