"""Señales internacionales públicas. Un titular nunca determina un precio."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import re
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

FUENTE = "https://news.un.org/feed/subscribe/es/news/all/rss.xml"
TEMAS = {
    "Energía y transporte": r"petróleo|petroler|ormuz|mar rojo|canal de suez|combustible|fletes|bloqueo marítimo",
    "Abastecimiento de acero": r"acero|mineral de hierro|siderúrgic",
    "Conflicto internacional": r"guerra|oriente medio|medio oriente|ataques? aéreos?|sanciones económicas",
}


def detectar(xml, ahora):
    if len(xml) > 2_000_000 or b"<!DOCTYPE" in xml.upper():
        raise ValueError("Fuente inválida")
    vistos = {}
    for item in ET.fromstring(xml).iter("item"):
        titulo = " ".join((item.findtext("title") or "").split())[:250]
        url = (item.findtext("link") or "").strip()
        try:
            fecha = parsedate_to_datetime(item.findtext("pubDate") or "")
            if not timedelta() <= ahora-fecha <= timedelta(days=3):
                continue
            if urlsplit(url).hostname != "news.un.org" or not url.startswith("https://news.un.org/"):
                continue
        except (TypeError, ValueError, OverflowError):
            continue
        tema = next((k for k,v in TEMAS.items() if re.search(v,titulo,re.I)), None)
        if tema:
            vistos[url] = dict(titulo=titulo, url=url, tema=tema, fecha=fecha.astimezone(timezone.utc).isoformat())
    return sorted(vistos.values(), key=lambda x:x["fecha"], reverse=True)[:3]


def leer():
    with urllib.request.urlopen(FUENTE, timeout=8) as r:
        return detectar(r.read(2_000_001), datetime.now(timezone.utc))
