"""Arma pantalla/obras-estado.json con las obras que el Estado adjudicó en Mercado Público.

Uso: python scripts/obras_estado.py filas.json
Cada fila: código, título, mandante, región, monto, fecha de adjudicación, plazo publicado («120 2») y adjudicatario.
Sin RUT ni nombres de personas naturales: llegan como «Persona natural».
"""
import json, re, sys
from collections import Counter
from pathlib import Path

TOPE = {"LE": 100e6, "LP": 200e6, "LQ": 500e6}  # sobre esto, el monto no calza con el tipo de licitación: puede ser un error de digitación y la obra se deja fuera
UNIDAD = {"2": ("día", "días"), "3": ("semana", "semanas"), "4": ("mes", "meses"), "5": ("año", "años")}
SIGLAS = {"JUNJI", "FNDR", "BIP", "SPA", "S.A.", "SA", "EIRL", "E.I.R.L.", "E.I.R.L", "UBB", "GORE", "PDI", "CESFAM", "SAR", "SAPU", "JJVV", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "PMU", "APR", "SSR", "SERVIU", "INDAP", "CECOSF", "DAEM", "JI"}
CHICAS = {"de", "del", "la", "las", "los", "el", "y", "en", "a", "e", "o", "para", "con", "por"}


def nombre(t):
    """De MAYÚSCULAS a Título. Lo que ya viene mezclado no se toca."""
    t = " ".join(t.split())
    if sum(c.isupper() for c in t) < .6 * max(1, sum(c.isalpha() for c in t)): return t
    return " ".join(p if p in SIGLAS or re.search(r"\d", p) else p.lower() if i and p.lower() in CHICAS else p.capitalize() if p[0].isalpha() else p[0] + p[1:].capitalize() for i, p in enumerate(t.split()))


def plazo(t):
    n, u = t.split()
    return f"{n} {UNIDAD[u][n != '1']}" if int(n) > 0 and u in UNIDAD else ""


def region(t):
    t = " ".join(t.split()).replace("´", "'")
    t = re.sub(r"^Región (del Libertador General Bernardo |de la |de los |de Los |del |de |Metropolitana de )?", lambda m: "Los " if "os " in (m[1] or "") else "La " if m[1] == "de la " else "", t)
    return {"Santiago": "Metropolitana", "Aysén General Carlos Ibáñez del Campo": "Aysén", "Aysén del General Carlos Ibáñez del Campo": "Aysén", "Magallanes y de la Antártica": "Magallanes", "La Araucanía": "La Araucanía"}.get(t, t)


def armar(filas):
    obras = []
    for codigo, titulo, mandante, reg, monto, fecha, dura, empresa in filas:
        if monto > TOPE.get(re.sub(r"\d", "", codigo.split("-")[-1]), float("inf")): continue
        mandante = re.sub(r"^(I\.?|Ilustre)\s*(Municipalidad)", "Municipalidad", nombre(mandante), flags=re.I)
        mandante = re.sub(r"^Municipalidad (?!de)", "Municipalidad de ", mandante).replace("de el ", "de El ").replace("de la ", "de La ", 1) if mandante.startswith("Municipalidad") else mandante
        obras.append([codigo, nombre(titulo.strip(" “”\".")), mandante, region(reg), int(monto), fecha, plazo(dura), nombre(empresa)])
    return sorted(obras, key=lambda o: -o[4])


if __name__ == "__main__":
    obras = armar(json.load(open(sys.argv[1], encoding="utf-8")))
    salida = Path(__file__).parents[1] / "pantalla/obras-estado.json"
    salida.write_text('{"fuente":"Mercado Público, datos abiertos de ChileCompra","desde":"%s","hasta":"%s","obras":[\n' % (min(o[5] for o in obras), max(o[5] for o in obras))
                      + ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in obras) + "\n]}\n", encoding="utf-8")
    print(len(obras), sum(o[4] for o in obras), Counter(o[3] for o in obras))
