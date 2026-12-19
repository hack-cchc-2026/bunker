"""Una fila por empresa y periodo. Solo datos agregados, en pesos enteros."""
import csv
import sys
from decimal import Decimal


def evaluar(fila):
    def valor(campo):
        n = int(fila[campo])
        if n < 0:
            raise ValueError(campo)
        return n

    costo = valor("precio") + valor("implementacion")
    minutos = valor("minutos_base") - valor("minutos_piloto")
    tiempo = Decimal(minutos * valor("valor_hora")) / 60
    evidencia = fila["respaldo"].strip()
    if evidencia and not (fila["costo_base"] and fila["costo_real"]):
        raise ValueError("El respaldo necesita ambos costos")
    diferencia = valor("costo_base") - valor("costo_real") if evidencia else 0
    beneficio = tiempo + diferencia
    return {
        "periodo": fila["periodo"], "segmento": fila["segmento"],
        "minutos_liberados": minutos, "valor_tiempo": round(tiempo),
        "diferencia_documentada": diferencia if evidencia else "sin evidencia",
        "neto_estimado": round(beneficio - costo),
        "beneficio_sobre_costo": round(beneficio / costo, 2) if costo else "sin costo",
        "retorno_neto_pct": round(100 * (beneficio - costo) / costo, 1) if costo else "sin costo",
    }


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as archivo:
        filas = [evaluar(f) for f in csv.DictReader(archivo)]
    if filas:
        salida = csv.DictWriter(sys.stdout, fieldnames=filas[0])
        salida.writeheader()
        salida.writerows(filas)
