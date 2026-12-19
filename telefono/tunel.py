"""Publica solo la puerta de Alba con un túnel temporal de Cloudflare y le avisa a ElevenLabs la dirección nueva."""
import re
import subprocess
import sys
import time

import llamar

PUERTA = "http://127.0.0.1:19011"


def main():
    p = subprocess.Popen(["cloudflared", "tunnel", "--no-autoupdate", "--url", PUERTA], stderr=subprocess.PIPE, text=True)
    url, lista = None, False
    for linea in p.stderr:
        if not url and (m := re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", linea)):
            url = m.group(0)
        if url and not lista and "Registered tunnel connection" in linea:
            lista = True
            time.sleep(3)
            llamar.estado(url=url)
            llamar.preparar()
            print("Túnel abierto y Alba al día.", flush=True)
    return p.wait()


if __name__ == "__main__":
    sys.exit(main())
