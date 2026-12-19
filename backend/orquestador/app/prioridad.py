"""En qué orden se muestran los avisos: probabilidad por impacto en pesos, con un peso por tipo de obra.

Ordena, no decide: ningún aviso se pierde ni baja de severidad por quedar más abajo.
"""
import json
from pathlib import Path

from bunker_shared.contratos import pesos

# Lo que no tiene cifra se ordena con el mínimo de su severidad, los mismos cortes de severidad_por_monto. No se muestra como impacto.
MINIMO = {"critica": 20_000_000, "media": 5_000_000, "baja": 0}


def leer(ruta):
    c = json.loads(Path(ruta).read_text(encoding="utf-8"))
    temas = set(c["tema_de_cada_agente"].values())
    for tipo, p in c["pesos"].items():
        if set(p) != temas or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 < x <= 10 for x in p.values()):
            raise ValueError(f"prioridad.json: los pesos de {tipo} no están completos o no son válidos")
    return c


CONFIG = leer(Path(__file__).resolve().parent.parent / "prioridad.json")


def _num(x):
    return f"{x:g}".replace(".", ",")


def puntaje(causa, severidad, confianza, impacto, tipo_obra, config=CONFIG):
    """(puntaje en pesos ponderados, cómo se calculó). `impacto` vacío es «no se sabe»."""
    tema = config["tema_de_cada_agente"].get(causa)
    peso = config["pesos"].get(tipo_obra, {}).get(tema, 1)
    base = MINIMO[severidad] if impacto is None else impacto
    cuenta = f"{_num(round(confianza * 100))} % de confianza × {pesos(base)}"
    if impacto is None:
        cuenta += " (no tiene cifra: se usa el mínimo de su severidad)"
    cuenta += f" × peso {_num(peso)}" + (f" ({tema} en {tipo_obra})" if tema and tipo_obra in config["pesos"] else "")
    return round(confianza * base * peso), cuenta


def clave_de_orden(severidad, prioridad, clave):
    """Lo crítico va siempre primero. Después manda el puntaje."""
    return severidad != "critica", -prioridad, clave
