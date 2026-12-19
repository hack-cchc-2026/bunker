"""Qué puede hacer la constructora si le pagan más tarde, y cuánto le sirve cada opción. Sin IA.

Lista cerrada: cada opción recalcula la caja con el motor y muestra también la caja del contratista.
La recomendada sale de una regla: no deja sin caja a ninguno de los dos y es la de menor costo.
"""
import copy
import math
import sys
from pathlib import Path

for carpeta in ("api", "motor"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / carpeta))

import cierre  # noqa: E402
from falta_caja import con_choques, fecha  # noqa: E402

# Supuestos del equipo, por validar con mentores. Se pueden cambiar en cada consulta.
PARAMETROS = {"tasa_linea_mensual_pct": 0.8, "compra_partida": None, "compra_alza_anual_pct": 7.7, "compra_meses": 3}
NOMBRES = {"calendario": "Acordar un calendario de pago con la inmobiliaria",
           "traspaso": "Pagar más tarde a contratistas y proveedores",
           "compra": "Comprar por anticipado", "linea": "Usar una línea de crédito"}


PASO_DIAS = 15  # los plazos se negocian de 15 en 15


def semanas_de(dias, pactados):
    """Igual que el motor: 30 días son un mes completo, de 4 semanas."""
    return round((dias - pactados) / 30 * 4, 6)


def atrasar_cobros(p, semanas):
    return con_choques(p, {"pago_atrasado": semanas})


# Ley 19.983, artículos 2 a 2 ter, leída en LeyChile el 18-12-2026. No es asesoría legal.
DIAS_FACTURA = 30
NOTAS = {
    "calendario": "El plazo se cuenta desde que se presenta el estado de pago. La ley da 30 días desde que se recibe la factura: "
                  "lo demás es tiempo para aprobarlo. Si pagan después, corresponde interés y una comisión de 1 % del saldo.",
    "traspaso": "Si la constructora es grande y el contratista es de menor tamaño, la ley no permite acordar un pago a más de "
                "30 días desde la factura, salvo excepciones que lo beneficien.",
    "linea": "Supone que el banco presta todo el monto. Con un cupo menor no alcanza.",
}


# Interés máximo convencional, pesos no reajustables, 90 días o más. Cambia cada mes: hay que actualizarlo.
# Bajo 200 UF rigen otros topes, más altos: ahí no se revisa.
TASA_LEGAL = {"desde_uf": 200, "corte_uf": 5000, "anual_sobre": 10.05, "anual_bajo": 30.03, "uf": 41574.08, "fecha": "15-12-2026",
              "fuente": "CMF, Diario Oficial, CVE 2918444",
              "enlace": "https://www.diariooficial.interior.gob.cl/publicaciones/2026/12/15/44624/01/2918444.pdf"}


def tasa_maxima(monto, uf=None):
    """Tasa mensual más alta que permite la ley para una deuda de `monto` millones de pesos."""
    grande = monto * 1e6 / (uf or TASA_LEGAL["uf"]) > TASA_LEGAL["corte_uf"]
    return TASA_LEGAL["anual_sobre" if grande else "anual_bajo"] / 12


def exceso_de_tasa(tasa_pct, monto, uf=None):
    """Por qué no se puede usar esa tasa, o None si está dentro del máximo legal."""
    maxima = tasa_maxima(monto, uf)
    if monto * 1e6 <= TASA_LEGAL["desde_uf"] * (uf or TASA_LEGAL["uf"]) or tasa_pct <= maxima:
        return None
    coma = lambda n: f"{n:.4f}".rstrip("0").rstrip(".").replace(".", ",")
    return (f"una tasa de {coma(tasa_pct)} % mensual supera el máximo legal para ese monto: {coma(maxima * 12)} % anual, "
            f"o {coma(maxima)} % mensual ({TASA_LEGAL['fuente']}, {TASA_LEGAL['fecha']})")


def solo_un_cobro(p, monto, vence, llega):
    """La caja si se atrasa este cobro y los que vienen llegan a tiempo. None si el cobro no calza con la proyección."""
    anio, inicio = map(int, str(p["mes_inicio"])[:7].split("-"))
    antes, despues = ((d.year - anio) * 12 + d.month - inicio + 1 for d in (vence, llega))
    nuevo = copy.deepcopy(p)
    for x in nuevo["partidas"]:
        c = x["flujo"].get(antes)
        if x["tipo"] == "estado_pago" and x["sentido"] == "ingreso" and c and antes > p["mes_actual"] and c["proyectado"] >= monto - 0.01:
            c["proyectado"] -= monto
            x["flujo"].setdefault(despues, {"proyectado": 0, "real": None})["proyectado"] += monto
            r = resumen(nuevo)
            return {k: r[k] for k in ("saldo_peor", "mes_peor", "sin_caja")}
    return None


def correr(p, tipos, semanas):
    """Mueve hacia adelante las partidas futuras de esos tipos, con la misma regla de 4 semanas por mes del motor."""
    nuevo, hoy = copy.deepcopy(p), p["mes_actual"]
    enteros, parte = divmod(semanas / 4, 1)
    for x in nuevo["partidas"]:
        if x["tipo"] not in tipos:
            continue
        flujo = {m: c for m, c in x["flujo"].items() if m <= hoy}
        for m, c in x["flujo"].items():
            for destino, peso in ((m + int(enteros), 1 - parte), (m + int(enteros) + 1, parte)):
                if m > hoy and peso:
                    flujo.setdefault(destino, {"proyectado": 0, "real": None})["proyectado"] += c["proyectado"] * peso
        x["flujo"] = flujo
    return nuevo


def con_linea(p, tasa_pct):
    """Gira lo justo para no quedar bajo cero y devuelve apenas hay caja. El interés se paga cada mes."""
    nuevo, saldo, deuda, maxima = copy.deepcopy(p), p["caja_inicial"], 0.0, 0.0
    flujos = {"linea_giro": {}, "linea_pago": {}, "linea_interes": {}}
    for m, neto in cierre.flujo_mensual(p).items():
        saldo += neto
        if m <= p["mes_actual"]:
            continue
        interes = deuda * tasa_pct / 100
        saldo -= interes
        giro, pago = max(0, -saldo), min(deuda, max(0, saldo))
        saldo, deuda = saldo + giro - pago, deuda + giro - pago
        maxima = max(maxima, deuda)
        for k, v in (("linea_giro", giro), ("linea_pago", pago), ("linea_interes", interes)):
            if v > 1e-9:
                flujos[k][m] = {"proyectado": v, "real": None}
    # Si ya había una línea, la nueva va aparte: no pisa sus montos.
    usados, n = {x["id"] for x in p["partidas"]}, 1
    while any(f"{k}_{n}" in usados for k in flujos):
        n += 1
    for id, nombre, sentido, tipo in (("linea_giro", "Giros de la línea de crédito", "ingreso", "credito"),
                                      ("linea_pago", "Pago de la línea de crédito", "egreso", "credito"),
                                      ("linea_interes", "Intereses de la línea", "egreso", "gastos_financieros")):
        if flujos[id]:
            nuevo["partidas"].append({"id": f"{id}_{n}", "nombre": nombre if n == 1 else f"{nombre} ({n})", "sentido": sentido, "tipo": tipo, "flujo": flujos[id]})
    return nuevo, deuda, maxima


def comprar_antes(p, partida, alza_anual_pct, meses):
    """Paga el mes siguiente lo que se iba a comprar en los `meses` que vienen después, sin el alza de esa espera."""
    nuevo = copy.deepcopy(p)
    x = next((x for x in nuevo["partidas"] if x["id"] == partida and x["sentido"] == "egreso"), None)
    if x is None or x["tipo"] != "materiales":
        raise ValueError(f"{partida!r} no es una partida de materiales de esta obra")
    compra = p["mes_actual"] + 1
    ahorro = total = 0.0
    for i in range(1, meses + 1):
        c = x["flujo"].get(compra + i)
        if c and c["proyectado"]:
            hoy = c["proyectado"] / (1 + alza_anual_pct / 100) ** (i / 12)
            ahorro, total, c["proyectado"] = ahorro + c["proyectado"] - hoy, total + hoy, 0
    x["flujo"].setdefault(compra, {"proyectado": 0, "real": None})["proyectado"] += total
    return nuevo, x["nombre"], round(total, 1), round(ahorro, 1)


def resumen(p):
    """Resumen de la caja de un proyecto: peor mes, desde cuándo falta y saldo final."""
    i = cierre.indicadores(p)
    return {"saldo_peor": i["saldo_peor"], "mes_peor": fecha(p, i["mes_peor"]),
            "sin_caja": i["mes_sin_caja"] and fecha(p, i["mes_sin_caja"]), "saldo_final": i["saldo_final"],
            "meses": [{"mes": s["mes"], "saldo": s["saldo"]} for s in i["meses"]]}


def exigir_futuro(p):
    if p["mes_actual"] >= max((m for x in p["partidas"] for m in x["flujo"]), default=0):
        raise ValueError(f"El proyecto {p['id']} no tiene meses por proyectar")


def a_plazo(p, evento, dias):
    """Los cobros de `p` están a `dias_base`. Siempre se parte de ahí: medio mes más medio mes debe dar un mes."""
    return atrasar_cobros(p, semanas_de(dias, evento.get("dias_base", evento["dias_pactados"])))


def si_llega_entero(p, evento, dias):
    """Un plazo con medio mes se reparte entre dos meses, pero un pago real llega entero: la caja si todos llegan en el segundo."""
    base = evento.get("dias_base", evento["dias_pactados"])
    if (dias - base) % 30 == 0:
        return None
    tope = base + 30 * math.ceil((dias - base) / 30)
    r = resumen(a_plazo(p, evento, tope))
    return {k: r[k] for k in ("saldo_peor", "mes_peor", "sin_caja")}


def construir(id, p, evento, contratista=None, parametros=None):
    """Proyecto con el atraso y la opción aplicada, caja del contratista y datos de la opción.

    evento: dias_pactados (plazo vigente), dias_pago (plazo avisado) y, si ya hubo otro cambio, dias_base.
    """
    par = {**PARAMETROS, **(parametros or {})}
    pactados, total = evento["dias_pactados"], semanas_de(evento["dias_pago"], evento["dias_pactados"])
    tarde, datos = a_plazo(p, evento, evento["dias_pago"]), {"dias_pago": evento["dias_pago"]}
    if id == "calendario":
        # El plazo más largo, de 15 en 15 días, con que la caja no queda bajo cero.
        plazos = range(pactados, evento["dias_pago"], PASO_DIAS)
        caja = lambda d: cierre.indicadores(a_plazo(p, evento, d))
        datos["dias_pago"] = max((d for d in plazos if caja(d)["mes_sin_caja"] is None), default=pactados)
        nuevo = a_plazo(p, evento, datos["dias_pago"])
    elif id == "traspaso":
        # Lo menos que debe traspasar para no quedar bajo cero; si no alcanza, todo el atraso.
        tope = math.ceil(total)
        traspasar = lambda k: correr(tarde, {"materiales", "subcontratos"}, k)
        datos["semanas"] = next((k for k in range(1, tope) if cierre.indicadores(traspasar(k))["mes_sin_caja"] is None), tope)
        nuevo = traspasar(datos["semanas"])
        contratista = contratista and atrasar_cobros(contratista, datos["semanas"])
    elif id == "compra":
        nuevo, datos["partida"], datos["compra"], datos["ahorro"] = comprar_antes(
            tarde, par["compra_partida"], par["compra_alza_anual_pct"], par["compra_meses"])
    elif id == "linea":
        nuevo, deuda, maxima = con_linea(tarde, par["tasa_linea_mensual_pct"])
        datos.update(monto=round(maxima, 1), deuda_final=round(deuda, 1))  # el monto incluye girar para intereses
    else:
        raise ValueError(f"Opción desconocida: {id}")
    return nuevo, contratista, datos


def _uf(p):
    return next((s.get("valor_hoy") or s["valor"] for s in p["supuestos"] if s["id"] == "uf"), None)


def por_que_no(p, caja, caja_otro, contratista_hoy, datos, tasa_pct):
    """Motivos para no recomendar una opción, o una combinación. Lista vacía si sirve."""
    motivos = []
    if caja["sin_caja"]:
        motivos.append(f"la constructora queda sin caja en {caja['sin_caja']}")
    if caja_otro and caja_otro["sin_caja"]:
        if not contratista_hoy["sin_caja"]:
            motivos.append(f"el contratista queda sin caja en {caja_otro['sin_caja']}")
        elif caja_otro["saldo_peor"] < contratista_hoy["saldo_peor"]:
            motivos.append("el contratista ya está sin caja y queda peor")
    if datos.get("semanas") and not caja_otro:
        motivos.append("no hay datos del contratista para saber si resiste")
    exceso = exceso_de_tasa(tasa_pct, datos.get("monto", 0), _uf(p))
    if exceso:
        motivos.append(exceso)
    if datos.get("deuda_final"):
        motivos.append("la línea no se alcanza a pagar dentro de la obra")
    return motivos


def comparar(p, evento, contratista=None, parametros=None, descartadas=()):
    if p["rol"] != "constructora":
        raise ValueError("Por ahora el Consejero trabaja para la constructora")
    if evento["dias_pago"] <= evento["dias_pactados"]:
        raise ValueError("El plazo nuevo debe ser mayor que el pactado")
    exigir_futuro(p)
    if contratista and contratista["mes_actual"] >= max((m for x in contratista["partidas"] for m in x["flujo"]), default=0):
        raise ValueError("La obra del contratista no tiene meses por proyectar")  # sin nombrarla: puede leerlo quien no la ve
    par = {**PARAMETROS, **(parametros or {})}
    tarde = resumen(a_plazo(p, evento, evento["dias_pago"]))
    contratista_hoy = contratista and resumen(contratista)
    opciones = []
    for id in NOMBRES:
        if id in descartadas or (id == "compra" and not par["compra_partida"]):
            continue
        nuevo, otro, datos = construir(id, p, evento, contratista, par)
        caja, caja_otro = resumen(nuevo), otro and resumen(otro)
        motivos = por_que_no(p, caja, caja_otro, contratista_hoy, datos, par["tasa_linea_mensual_pct"])
        opciones.append({"id": id, "nombre": NOMBRES[id], "datos": datos, "constructora": caja, "contratista": caja_otro,
                         "costo": round(tarde["saldo_final"] - caja["saldo_final"], 1),
                         "sirve": not motivos, "por_que_no": motivos,
                         "ilegal": exceso_de_tasa(par["tasa_linea_mensual_pct"], datos.get("monto", 0), _uf(p)), "nota": NOTAS.get(id),
                         "entero": si_llega_entero(p, evento, datos["dias_pago"]) if id == "calendario" else None})
    sirven = sorted((o for o in opciones if o["sirve"]), key=lambda o: (o["costo"], -o["constructora"]["saldo_peor"]))
    return {"evento": evento, "antes": resumen(a_plazo(p, evento, evento["dias_pactados"])), "sin_actuar": tarde, "contratista_hoy": contratista_hoy,
            "opciones": opciones, "recomendada": sirven[0]["id"] if sirven else None}
