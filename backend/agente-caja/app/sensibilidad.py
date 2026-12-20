"""Sensibilidad del ensayo local. Montos del flujo en millones de CLP."""
from copy import deepcopy
from decimal import Decimal as D
import json
from pathlib import Path

from runpy import run_path
from .calibracion import estimar, historial_piloto

PESOS = run_path(str(Path(__file__).resolve().parents[3] / "modelo/parametros.py"))["PESOS"]

INDICADORES = Path(__file__).resolve().parents[3] / "riesgo/indicadores.json"
BRENT = next(i for i in json.loads(INDICADORES.read_text())["ejemplo"] if i["id"] == "petroleo")
PERFILES = {
    "vivienda": "Verifica las órdenes de acero y hormigón de la estructura pendiente.",
    "mall": "Verifica las terminaciones de locales y si los arrendatarios cubren parte del costo.",
}


def aplicar(datos, tipo, cambios):
    copia = deepcopy(datos)
    p = copia["proyecto"]
    perfil = datos.get("sensibilidad", {})
    rubros = perfil.get("rubros", ("acero", "hormigon", "terminaciones") if tipo in PERFILES else ())
    control = perfil.get("control", PERFILES.get(tipo, "Confirma las partidas expuestas de esta obra."))
    base = D(str(cambios.get("base", perfil.get("brent_base", BRENT["valor"]))))
    precio = D(str(cambios.get("brent", base)))
    acero = D(str(cambios.get("acero", 0)))
    if not (20 <= base <= 250 and 20 <= precio <= 250 and -100 <= acero <= 500):
        raise ValueError("Revisa el Brent (20 a 250 USD/barril) y el acero (−100 a +500 %).")
    delta = precio / base - 1
    historial = perfil.get("historial", [])
    simulado = perfil.get("piloto_simulado") is True and not historial
    if simulado and "brent" in cambios:
        historial = historial_piloto(tipo)
    filas = []
    total = D(0)
    for x in p["partidas"]:
        if x["sentido"] != "egreso":
            continue
        rubro = next((r for r in rubros if x["id"] == f"materiales__{r}_out"), None)
        config = perfil.get("partidas", {}).get(x["id"], {})
        peso = D(str(config.get("petroleo", PESOS.get(rubro, {}).get("g_petroleo", 0)))) if rubro else D(0)
        ajuste = None
        if peso and "petroleo" not in config and "brent" in cambios:
            ajuste = estimar(historial, tipo, x["id"], datos.get("fecha"), float(peso))
            if ajuste:
                peso = D(str(ajuste["coeficiente"]))
        fijo = D(str(config.get("fijo_pct", 0)))
        if rubro == "acero" and "fijo" in cambios:
            fijo = D(str(cambios["fijo"]))
        if not 0 <= fijo <= 100 or not 0 <= peso <= 1:
            raise ValueError("Revisa la proporción a precio fijo y el traspaso del petróleo.")
        directo = rubro == "acero" and "acero" in cambios
        tasa = acero / 100 if directo else delta * peso
        pendiente = D(0)
        for c in x["flujo"]:
            if c["mes"] <= p["mes_actual"]:
                continue
            monto = D(str(c["proyectado"]))
            total += monto
            pendiente += monto
            if tasa:
                c["proyectado"] = float(monto * (1 + tasa * (1 - fijo / 100)))
        if pendiente and (directo or ("brent" in cambios and peso)):
            filas.append(dict(rubro=rubro, ajuste=ajuste, pendiente_clp=round(pendiente*10**6),
                              fijo_pct=float(fijo), traspaso=float(1 if directo else peso),
                              cambio_pct=float(tasa*100), variable="acero" if directo else "brent",
                              impacto_clp=round(pendiente * (1-fijo/100) * tasa * 10**6)))
    if set(cambios).intersection({"brent","acero"}) != {f["variable"] for f in filas} or not filas:
        raise ValueError("Faltan partidas pendientes o coeficientes para este escenario. No calculé un total parcial.")
    impacto = sum(f["impacto_clp"] for f in filas)
    extra = {}
    costo = sum(f["impacto_clp"] for f in filas if f["variable"] == "brent")
    ahorro = sum(f["pendiente_clp"] for f in filas if f["variable"] == "acero") * -acero / 100
    if 0 < costo < ahorro:
        extra["umbral_fijo_pct"] = float(100 * (1 - costo / ahorro))
    return copia, dict(**extra, simulado=simulado, control=control, tipo=tipo, corte=p["mes_actual"], partidas=filas, impacto_clp=impacto,
                       egresos_base_clp=round(total*10**6), egresos_nuevos_clp=round(total*10**6)+impacto,
                       brent_base=float(base), fecha_ejemplo=BRENT["fecha"], ejemplo="base" not in cambios and "brent_base" not in perfil)
