"""Combina medidas, para cuando ninguna alcanza sola o no la aceptan: plazo con la inmobiliaria, traspaso a contratistas y línea de crédito. Sin IA.

  python3 agentes/combinar.py     las que cierran en el edificio de la demo

Usa el mismo cálculo y las mismas reglas que acciones.py. Todavía no está conectado al Consejero ni a la pantalla.
"""
import json
import math
from pathlib import Path

import acciones


def combinar(p, evento, contratista=None, parametros=None):
    """Las combinaciones de dos o tres medidas que no dejan sin caja a nadie, de la más barata a la más cara.

    Cada una usa lo justo: la línea entra solo si falta caja, y no se agrega una medida que no mejora nada.
    No incluye la compra anticipada: gasta caja antes, aunque después ahorre.
    """
    if p["rol"] != "constructora":
        raise ValueError("Por ahora el Consejero trabaja para la constructora")
    pactados, avisados = evento["dias_pactados"], evento["dias_pago"]
    if avisados <= pactados:
        raise ValueError("El plazo nuevo debe ser mayor que el pactado")
    for x in (p, contratista):
        if x:
            acciones.exigir_futuro(x)
    tasa = {**acciones.PARAMETROS, **(parametros or {})}["tasa_linea_mensual_pct"]
    sin_actuar = acciones.resumen(acciones.a_plazo(p, evento, avisados))
    contratista_hoy = contratista and acciones.resumen(contratista)
    sirven = []
    for dias in [*range(pactados + acciones.PASO_DIAS, avisados, acciones.PASO_DIAS), avisados]:
        cobros = acciones.a_plazo(p, evento, dias)
        for semanas in range(math.ceil(acciones.semanas_de(dias, pactados)) + 1):  # no se traspasa más que el atraso propio
            nuevo = acciones.correr(cobros, {"materiales", "subcontratos"}, semanas)
            otro = contratista and acciones.resumen(acciones.atrasar_cobros(contratista, semanas))
            alcanza = not acciones.resumen(nuevo)["sin_caja"]
            datos = {"dias_pago": dias, "semanas": semanas, "monto": 0}
            if not alcanza:
                nuevo, deuda, maxima = acciones.con_linea(nuevo, tasa)
                datos.update(monto=round(maxima, 1), deuda_final=round(deuda, 1))
            medidas = [m for m, usa in (("calendario", dias < avisados), ("traspaso", semanas), ("linea", datos["monto"])) if usa]
            caja = acciones.resumen(nuevo)
            if medidas and not acciones.por_que_no(p, caja, otro, contratista_hoy, datos, tasa):
                sirven.append({"medidas": medidas, "datos": datos, "constructora": caja, "contratista": otro,
                               "costo": round(sin_actuar["saldo_final"] - caja["saldo_final"], 1)})
            if alcanza:
                break  # traspasar más semanas solo carga más al contratista
    sobra = lambda c: any(set(x["medidas"]) < set(c["medidas"]) and _no_pide_mas(x, c) for x in sirven)
    sirven = [c for c in sirven if len(c["medidas"]) > 1 and not sobra(c)]
    return sorted(sirven, key=lambda c: (c["costo"], len(c["medidas"]), c["datos"]["semanas"]))


def _no_pide_mas(x, c):
    """La combinación x logra lo mismo que c sin exigir más a la inmobiliaria, al contratista ni al banco."""
    a, b = x["datos"], c["datos"]
    return a["dias_pago"] >= b["dias_pago"] and a["semanas"] <= b["semanas"] and a["monto"] <= b["monto"] and x["costo"] <= c["costo"]


def en_palabras(c, evento):
    d = c["datos"]
    n = lambda x: f"{x:,.0f}".replace(",", ".")
    partes = [f"la inmobiliaria acepta pagar a {d['dias_pago']} días en vez de {evento['dias_pago']}" if "calendario" in c["medidas"] else "",
              f"contratistas y proveedores cobran {d['semanas']} {'semana' if d['semanas'] == 1 else 'semanas'} más tarde" if d["semanas"] else "",
              f"una línea de ${n(d['monto'])} millones" if d["monto"] else ""]
    otro = f", contratista {n(c['contratista']['saldo_peor'])}" if c["contratista"] else ""
    return f"{' + '.join(filter(None, partes))}. Peor mes: constructora {n(c['constructora']['saldo_peor'])}{otro}. Costo para la constructora: {n(c['costo'])}"


if __name__ == "__main__":
    obras = json.loads((Path(__file__).resolve().parents[1] / "datos" / "edificio-api.json").read_text(encoding="utf-8"))
    o = {p["rol"]: {**p, "partidas": [{**x, "flujo": {c["mes"]: c for c in x["flujo"]}} for x in p["partidas"]]} for p in obras}
    ev = {"dias_pactados": 30, "dias_pago": 75}
    for c in combinar(o["constructora"], ev, o["contratista"]):
        print("-", en_palabras(c, ev))
