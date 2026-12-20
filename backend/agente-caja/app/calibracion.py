"""Ajuste por tipo de obra y partida con precios mensuales comparables."""
import math
from datetime import date


def estimar(filas, tipo, partida, corte, supuesto):
    serie = {}
    try:
        unidad = None
        for f in filas:
            if f["tipo"] != tipo or f["partida"] != partida:
                continue
            mes = date.fromisoformat(f["mes"]+"-01")
            if mes >= date.fromisoformat(corte).replace(day=1):
                continue
            if not f["unidad"] or (unidad and unidad != f["unidad"]):
                return None
            unidad = f["unidad"]
            precio, brent = float(f["precio_clp"]), float(f["brent_usd"])
            if mes in serie or not (0 < precio < math.inf and 20 <= brent <= 250):
                return None
            serie[mes] = precio, brent
    except (TypeError, KeyError, ValueError, OverflowError):
        return None
    meses = sorted(serie)
    cambios = []
    for a,b in zip(meses,meses[1:]):
        if (b.year-a.year)*12+b.month-a.month != 1:
            continue
        cambios.append((serie[b][1]/serie[a][1]-1, serie[b][0]/serie[a][0]-1))
    if len(cambios) < 12:
        return None
    ajuste, prueba = cambios[:-3], cambios[-3:]
    divisor = sum(x*x for x,y in ajuste)
    if divisor < 0.001:
        return None
    beta = sum(x*y for x,y in ajuste)/divisor
    def error(k):
        return sum(abs(y-x*k) for x,y in prueba)/len(prueba)
    if not 0 <= beta <= 1 or error(beta) >= min(error(supuesto),error(0)):
        return None
    return dict(coeficiente=round(beta,6), pares=len(cambios), hasta=meses[-1].isoformat()[:7],
                error=error(beta), error_supuesto=error(supuesto), unidad=unidad)


def historial_piloto(tipo):
    """Índice de canasta fija. Nunca suma pesos, m² y kg directamente."""
    import csv
    from pathlib import Path
    archivo = Path(__file__).resolve().parents[3]/"datos/compras-simuladas.csv"
    iniciales, grupos = {}, {}
    with archivo.open(encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["tipo"] != tipo or fila["origen"] != "SIMULADO":
                continue
            precio = float(fila["precio_clp"])
            base = iniciales.setdefault(fila["partida"], precio)
            clave = fila["mes"],fila["rubro"],fila["brent_usd"]
            suma,peso = grupos.get(clave,(0,0))
            w = int(fila["ponderador"])
            grupos[clave] = suma+w*precio/base,peso+w
    return [dict(tipo=tipo, partida=f"materiales__{rubro}_out", mes=mes,
                 brent_usd=brent, unidad="índice base 100", precio_clp=100*suma/peso)
            for (mes,rubro,brent),(suma,peso) in grupos.items()]
