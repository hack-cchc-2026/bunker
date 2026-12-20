"""La app del celular (Flutter web) en /app/. Archivos públicos, solo lectura; el código vive en hack-cchc-trabajo/bunker-app."""
from pathlib import Path
RAIZ = Path(__file__).parent / "app-movil"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json", ".wasm": "application/wasm", ".png": "image/png", ".ttf": "font/ttf", ".otf": "font/otf", ".bin": "application/octet-stream", ".txt": "text/plain; charset=utf-8"}
ARCHIVOS = {"/app/" + p.relative_to(RAIZ).as_posix(): p for p in RAIZ.rglob("*") if p.is_file()}  # solo lo que existe al partir: no se arma ninguna ruta con lo que pide el navegador
ARCHIVOS["/app/"] = RAIZ / "index.html"
CSP = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self'; font-src 'self' data:; img-src 'self' data: blob:; manifest-src 'self'; worker-src 'self' blob:; base-uri 'self'; form-action 'none'; frame-ancestors 'none'"
def atender(h, ruta):
    if h.command not in ("GET", "HEAD"): return h.corto(405, "Método no permitido", ("Allow", "GET, HEAD"))
    if ruta == "/app": return h.corto(302, "", ("Location", "/app/"))
    p = ARCHIVOS.get(ruta)
    if not p: return h.corto(404, "No existe")
    d = p.read_bytes(); fijo = p.suffix in (".wasm", ".png", ".ttf", ".otf"); h.send_response(200)
    for k, v in (("Content-Type", TIPOS.get(p.suffix, "application/octet-stream")), ("Content-Length", str(len(d))), ("Cache-Control", "public, max-age=86400" if fijo else "no-cache"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", CSP)): h.send_header(k, v)
    h.end_headers()
    if h.command != "HEAD": h.wfile.write(d)
