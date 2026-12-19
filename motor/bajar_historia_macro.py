"""Resume la historia de las variables macro (mindicador.cl, que publica datos del Banco Central).

Imprime, por variable, el valor al partir el proyecto de ejemplo, el último, y cuánto ha cambiado en 12 meses.
  python3 motor/bajar_historia_macro.py 2012 2026
"""
import json
import sys
import time
import urllib.request
from datetime import date, timedelta


def serie(indicador, anio):
    for intento in range(3):
        try:
            with urllib.request.urlopen(f"https://mindicador.cl/api/{indicador}/{anio}", timeout=20) as r:
                return {date.fromisoformat(x["fecha"][:10]): x["valor"] for x in json.load(r)["serie"]}
        except OSError:
            if intento == 2:
                raise
            time.sleep(2)


def en(s, dia):
    """Último valor publicado hasta ese día (máximo 10 días atrás)."""
    return next((s[dia - timedelta(d)] for d in range(11) if dia - timedelta(d) in s), None)


def limpiar(s, indicador):
    """La fuente trae errores sueltos (una UF de $607, una tasa de 0 %): se descartan y se cuentan."""
    buenos, previo = {}, None
    for d in sorted(s):
        salto = indicador != "tpm" and previo and not 0.7 < s[d] / previo < 1.4
        if d > date.today() or s[d] <= 0 or salto:
            continue
        buenos[d] = previo = s[d]
    return buenos, sorted((str(d), s[d]) for d in s if d not in buenos and d <= date.today())


def resumen(indicador, desde, hasta):
    s = {}
    for a in range(desde, hasta + 1):
        s.update(serie(indicador, a))
    s, malos = limpiar(s, indicador)
    en_puntos = indicador == "tpm"
    cambios = []
    for d in sorted(s):
        antes = en(s, d - timedelta(365))
        if antes:
            cambios.append((s[d] - antes if en_puntos else (s[d] / antes - 1) * 100, d))
    orden = sorted(cambios)
    ult = max(s)
    return {"dias": len(s), "desde": str(min(s)), "inicio_proyecto": en(s, date(2026, 3, 2)),
            "ultimo": s[ult], "fecha": str(ult), "unidad_cambio": "puntos" if en_puntos else "%",
            "mediana": round(orden[len(orden) // 2][0], 1), "p90": round(orden[int(len(orden) * 0.9)][0], 1),
            "maximo": round(orden[-1][0], 1), "fecha_maximo": str(orden[-1][1]),
            "minimo": round(orden[0][0], 1), "valor_min_max": [min(s.values()), max(s.values())],
            "descartados": malos}


if __name__ == "__main__":
    desde, hasta = int(sys.argv[1]), int(sys.argv[2])
    for i in ("dolar", "uf", "tpm", "libra_cobre"):
        print(i, json.dumps(resumen(i, desde, hasta)))
