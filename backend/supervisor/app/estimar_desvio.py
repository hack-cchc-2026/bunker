"""estimar_desvio: cuándo termina la obra, cuánto se desvía y cuánto cuesta. Función pura: sin red, sin reloj, sin IA y sin decidir nada.

Con las mismas entradas da siempre lo mismo. No sabe si un dato está confirmado ni si el resultado se publica: eso se comprueba y se decide aparte.
Todo en UF y en días corridos. Los días y costos van como rango: el mínimo supone que desde hoy se avanza al ritmo programado; el máximo, que se sigue igual de lento.
"""
import math
import re
from datetime import date, timedelta

AVANCE_CON_RITMO = 10  # supuesto: con menos de 10 % de avance, el ritmo todavía no dice cuándo termina. Igual que agente-planificacion
CONFIANZA, CONFIANZA_CON_DUDAS = 0.9, 0.5  # supuestos del equipo
REDONDEO = 0.5  # puntos: lo que puede diferir un avance programado declarado sin fracción
ID = re.compile(r"[a-z0-9_]{1,60}")


def _numero(v, que, hasta=math.inf):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= hasta or math.isinf(v):
        raise ValueError(f"{que}: no es un número válido")
    return v


def _abajo(x):
    return math.floor(round(x, 6))


def _arriba(x):
    return math.ceil(round(x, 6))


def leer_partidas(gantt):
    """{id: partida}, en orden: cada una después de las que espera. Rechaza dependencias que no existen o que dan la vuelta."""
    medido, partidas = date.fromisoformat(gantt["fecha_avance"]), {}
    for x in gantt["partidas"]:
        id, inicio, termino = x["id"], date.fromisoformat(x["inicio"]), date.fromisoformat(x["termino"])
        if not isinstance(id, str) or not ID.fullmatch(id) or id in partidas or termino < inicio:
            raise ValueError("Una partida viene sin id válido, repetida o termina antes de empezar")
        avance, plazo, corridos = _numero(x["avance_pct"], id, 100), (termino - inicio).days + 1, (medido - inicio).days
        programado, declarado = max(0, corridos) / plazo * 100, x.get("avance_programado_pct")  # siempre desde las fechas: lo declarado se compara, pero no se usa
        if declarado is not None:
            declarado = _numero(declarado, id, 100)
        partidas[id] = {"id": id, "nombre": x["nombre"], "inicio": inicio, "termino": termino, "plazo": plazo, "avance": avance, "programado": programado, "declarado": declarado, "espera": list(x.get("depende_de", [])),
                        "terminada_el": date.fromisoformat(x["termino_real"]) if x.get("termino_real") and avance == 100 else None}
        if x.get("termino_real") and not inicio <= (real := date.fromisoformat(x["termino_real"])) <= medido:
            raise ValueError(f"{x['nombre']}: su término real es {'antes de empezar' if real < inicio else 'después de la fecha de medición'}")
    if not partidas:
        raise ValueError("La Gantt viene sin partidas")
    if any(d not in partidas for x in partidas.values() for d in x["espera"]):
        raise ValueError("Una partida espera a otra que no está en la Gantt")
    orden, faltan = {}, dict(partidas)
    while faltan:
        listas = [id for id, x in faltan.items() if all(d in orden for d in x["espera"])]
        if not listas:
            raise ValueError("Las dependencias de la Gantt dan la vuelta")
        orden |= {id: faltan.pop(id) for id in listas}
    return orden


def _atraso(x, peor):
    """Días que ya se perdieron o, en el peor caso, que se perderán a este ritmo. La misma cuenta que agente-planificacion."""
    minimo = _abajo((x["programado"] - x["avance"]) / 100 * x["plazo"])
    if x["avance"] == 100 or minimo < 1:  # un adelanto no se cuenta como ganancia
        return 0
    return max(minimo, _arriba((x["programado"] / max(x["avance"], AVANCE_CON_RITMO) - 1) * x["plazo"])) if peor else minimo


def cronograma(partidas, peor):
    """{id: (término, holgura)}. Lo que falta de una partida no parte antes de que terminen las que espera.

    Si el programa ya traslapaba dos partidas, se respeta ese traslape: una obra al día da cero días de desvío.
    """
    fin, queda = {}, {}
    traslape = lambda x, d: min(0, (x["inicio"] - partidas[d]["termino"]).days - 1)
    for id, x in partidas.items():
        if x["avance"] == 100:
            fin[id] = x["terminada_el"] or x["termino"]
            continue
        queda[id] = _arriba(x["plazo"] * (1 - x["avance"] / 100))
        empuje = [fin[d] + timedelta(days=traslape(x, d) + queda[id]) for d in x["espera"]]
        fin[id] = max([x["termino"] + timedelta(days=_atraso(x, peor)), *empuje])
    ultimo = max(fin.values())
    limite = dict.fromkeys(partidas, ultimo)
    for id, x in reversed(partidas.items()):
        for d in x["espera"] if id in queda else ():
            limite[d] = min(limite[d], limite[id] - timedelta(days=traslape(x, d) + queda[id]))
    return {id: (fin[id], (limite[id] - fin[id]).days) for id in partidas}


def valor_ganado(partidas, presupuesto):
    """PV, EV y AC en UF. SPI y CPI van vacíos si no hay con qué dividir."""
    costos = {x["id"]: x for x in presupuesto["partidas"]}
    if set(costos) != set(partidas) or len(costos) != len(presupuesto["partidas"]):
        raise ValueError("El presupuesto y la Gantt no tienen las mismas partidas")
    suma = lambda f: round(sum(f(id, c) for id, c in costos.items()), 2)
    total = lambda id, c: _numero(c["presupuesto_uf"], id)
    pv, ev = (suma(lambda id, c: total(id, c) * min(100, partidas[id][k]) / 100) for k in ("programado", "avance"))
    ac = suma(lambda id, c: _numero(c["costo_real_uf"], id))
    return {"pv_uf": pv, "ev_uf": ev, "ac_uf": ac, "presupuesto_uf": suma(total), "spi": round(ev / pv, 3) if pv else None, "cpi": round(ev / ac, 3) if ac else None,
            "por_comprar_uf": suma(lambda id, c: _numero(c.get("materiales_por_comprar_uf", 0), id))}


def ajuste_de_materiales(por_comprar_uf, dias_que_faltan, externo, peso):
    """Alza sobre lo que falta por comprar. Los costos están en UF, así que cuenta solo lo que los materiales suben por sobre la UF.

    Supone compras parejas: en promedio se compra a mitad de lo que falta. No toca los días.
    """
    real = (1 + externo["valor"] / 100) / (1 + externo["uf_pct"] / 100) - 1
    return round(max(0, por_comprar_uf * real * max(0, dias_que_faltan) / 2 / 365 * peso), 1)


def estimar_desvio(gantt, presupuesto, contrato, anexos, configuracion, externos):
    """`anexos`: {nombre: datos}. `externos`: lista del servicio economia. Devuelve solo cifras, dudas y de dónde salió cada una."""
    partidas, dudas = leer_partidas(gantt), []
    medido = date.fromisoformat(gantt["fecha_avance"])
    plan = max(x["termino"] for x in partidas.values())
    casos = [cronograma(partidas, peor) for peor in (False, True)]
    terminos = [max(f for f, _ in c.values()) for c in casos]
    desvios = [(t - plan).days for t in terminos]  # negativo solo si la obra ya terminó antes
    ruta = [id for id in partidas if casos[1][id][1] == 0 and partidas[id]["avance"] < 100]
    terminada = all(x["avance"] == 100 for x in partidas.values())
    if terminada and any(x["termino"] == plan and not x["terminada_el"] for x in partidas.values()):
        dudas.append("La obra está terminada, pero falta la fecha real de término")
    flojas = [partidas[id]["nombre"] for id in ruta if partidas[id]["programado"] > 0 and partidas[id]["avance"] < AVANCE_CON_RITMO]
    if flojas:
        dudas.append(f"Con menos de {AVANCE_CON_RITMO} % de avance, el ritmo todavía dice poco: {', '.join(flojas)}")

    distintas = [f"{x['nombre']} ({x['declarado']:g} % declarado y {min(100, x['programado']):.1f} % por fechas)".replace(".", ",") for x in partidas.values()
                 if x["declarado"] is not None and abs(x["declarado"] - min(100, x["programado"])) > REDONDEO]
    if distintas:
        dudas.append(f"El avance programado declarado no es el que dan las fechas, y no se usa: {', '.join(distintas)}")

    # Plazo del contrato: un aumento de plazo mueve la fecha comprometida y la multa. No hace avanzar la obra.
    plazo, condiciones = contrato["plazo"], contrato["datos"]["condiciones"]
    aumentos = {n: _numero(a["aumento_plazo_dias"], n, 730) for n, a in anexos.items()}
    comprometida = date.fromisoformat(plazo["fecha_termino"]) + timedelta(days=sum(aumentos.values()))
    con_multa = [max(0, (t - comprometida).days) for t in terminos]
    precio, multa, tope = _numero(plazo["precio_uf"], "precio"), *(condiciones.get(k) or {} for k in ("multa", "tope_multa"))
    if multa.get("confirmada_por"):
        techo = precio * tope["valor"] / 100 if tope.get("confirmada_por") else math.inf
        multas = [round(min(d * precio * multa["valor"] / 100, techo), 1) for d in con_multa]
        if tope.get("valor") is not None and not tope.get("confirmada_por"):
            dudas.append("Nadie ha confirmado el tope de la multa: se calcula sin tope")
    else:
        multas = [None, None]
        dudas.append("Nadie ha confirmado la multa del contrato: el costo queda sin calcular")

    mes_extra = _numero(configuracion["mes_extra_uf"], "mes extra")
    extra = [round(max(0, d) / 30 * mes_extra, 1) for d in desvios]
    valor = valor_ganado(partidas, presupuesto)
    externo, materiales, aplicados = next((e for e in externos if e["id"] == "materiales_vs_uf"), None), [0, 0], []
    if externo and externo.get("uf_pct") is not None:
        peso = _numero(configuracion["peso_alza_materiales"], "peso del alza", 1)
        materiales = [ajuste_de_materiales(valor["por_comprar_uf"], (t - medido).days, externo, peso) for t in terminos]
        aplicados.append({**externo, "ajusta": "el costo de los materiales que faltan por comprar", "peso": peso, "efecto_uf": materiales})
    informados = [{"id": e["id"], "nombre": e["nombre"], "valor": e["valor"], "unidad": e["unidad"], "fecha": e["fecha"], "fuente": e["fuente"],
                   "por_que_no": e.get("por_que_no") or "No hay con qué relacionarlo con esta obra"} for e in externos if e["id"] not in {a["id"] for a in aplicados}]
    total = [None if m is None else round(m + x + a, 1) for m, x, a in zip(multas, extra, materiales)]

    fechas = {p["id"]: p for p in gantt["partidas"]}
    avance = {f"planificacion/{id}/{k}": fechas[id][k] for id in ruta or partidas for k in ("inicio", "termino", "avance_pct")}
    hecho, previsto = ({f"planificacion/{id}/{k}": fechas[id][k] for id in partidas for k in campos} for campos in (("avance_pct",), ("inicio", "termino")))
    montos = lambda *cuales: {f"costos/{k}": valor[k] for k in cuales}
    pacto = {"contratos/plazo/fecha_termino": plazo["fecha_termino"]} | {f"anexo/{n}/aumento_plazo_dias": d for n, d in aumentos.items()}
    cobro = {"contratos/plazo/precio_uf": precio} | {f"contratos/condiciones/{k}": c["valor"] for k, c in (("multa", multa), ("tope_multa", tope)) if c}
    gasto = {"configuracion/mes_extra_uf": mes_extra}
    compra = {"costos/por_comprar_uf": valor["por_comprar_uf"]} | ({"configuracion/peso_alza_materiales": aplicados[0]["peso"], "economia/materiales_vs_uf": externo["valor"], "economia/materiales_vs_uf/uf_pct": externo["uf_pct"]} if aplicados else {})
    usa = lambda *grupos: [{"ref": r, "valor": v} for g in grupos for r, v in g.items()]
    traza = [
        {"numero": "desvio_dias", "valor": desvios, "como": "término de la ruta crítica menos término del programa", "usa": usa(avance)},
        {"numero": "fecha_comprometida", "valor": comprometida.isoformat(), "como": "fecha del contrato más los aumentos de plazo firmados", "usa": usa(pacto)},
        {"numero": "dias_con_multa", "valor": con_multa, "como": "término estimado menos fecha comprometida", "usa": usa(avance, pacto)},
        {"numero": "multa_uf", "valor": multas, "como": f"días con multa × precio × multa diaria, {'con el tope del contrato' if tope.get('confirmada_por') else 'sin tope: no hay uno confirmado'}", "usa": usa(pacto, cobro)},
        {"numero": "mes_extra_uf", "valor": extra, "como": "días de desvío ÷ 30 × costo de un mes más de obra", "usa": usa(avance, gasto)},
        {"numero": "materiales_uf", "valor": materiales, "como": "por comprar × alza sobre la UF × la mitad de lo que falta de plazo × peso", "usa": usa(compra, avance)},
        {"numero": "costo_uf", "valor": total, "como": "multa + mes extra + materiales", "usa": []},
        {"numero": "spi", "valor": valor["spi"], "como": "EV ÷ PV: presupuesto × avance real, sobre presupuesto × avance que tocaba según las fechas", "usa": usa(montos("ev_uf", "pv_uf"), hecho, previsto)},
        {"numero": "cpi", "valor": valor["cpi"], "como": "EV ÷ AC: presupuesto × avance real, sobre costo real", "usa": usa(montos("ev_uf", "ac_uf"), hecho)},
    ]
    rango = lambda par: dict(zip(("min", "max"), par))
    return {
        "medido_el": gantt["fecha_avance"], "terminada": terminada, "termino_programado": plan.isoformat(), "termino_estimado": rango([t.isoformat() for t in terminos]), "desvio_dias": rango(desvios),
        "fecha_comprometida": comprometida.isoformat(), "dias_con_multa": rango(con_multa),
        "costo_uf": {"multa": rango(multas), "mes_extra": rango(extra), "materiales": rango(materiales), "total": rango(total)},
        "ruta_critica": ruta, "holgura_dias": {id: h for id, (_, h) in casos[1].items()}, "valor_ganado": valor, "externos_aplicados": aplicados, "externos_informados": informados,
        "supuestos": [f"Un mes más de obra cuesta {mes_extra:g} UF (configuración de la obra)", "Las multas usan el precio y las condiciones del contrato de la obra",
                      "Lo que falta por comprar se compra parejo hasta el término"],
        "dudas": dudas, "confianza": CONFIANZA_CON_DUDAS if dudas else CONFIANZA, "accion": accion(desvios, con_multa, [partidas[id]["nombre"] for id in ruta], terminada), "traza": traza}


def accion(desvios, con_multa, ruta, terminada):
    """Lo que conviene hacer. Lo externo lo aprueba una persona y nada se envía."""
    if con_multa[1] and (terminada or desvios[1] <= 0):  # sin atraso contra el programa también puede haber multa: el contrato vence antes
        que = f"La obra terminó {con_multa[1]} días después" if terminada else f"El programa no muestra atraso, pero termina hasta {con_multa[1]} días después"
        return {"tipo": "carta_aumento_plazo", "externa": True, "dias": con_multa[1],
                "texto": f"{que} de la fecha comprometida, y eso genera multa. Preparar la carta de aumento de plazo, solo si la causa es del mandante o de fuerza mayor"}
    if terminada or desvios[1] <= 0:
        return {"tipo": "seguir", "externa": False, "texto": "Seguir midiendo: el programa no muestra atraso" if not terminada else "La obra está terminada: cerrar el plazo con el mandante"}
    recuperar = f"Recuperar días en {', '.join(ruta)}"
    if not con_multa[1]:
        return {"tipo": "recuperar", "externa": False, "texto": f"{recuperar}. Todavía no genera multa"}
    return {"tipo": "carta_aumento_plazo", "externa": True, "dias": con_multa[1],
            "texto": f"{recuperar}. Preparar la carta de aumento de plazo, por hasta {con_multa[1]} días, solo si la causa es del mandante o de fuerza mayor. La carta no hace avanzar la obra: si la firman, baja la multa"}
