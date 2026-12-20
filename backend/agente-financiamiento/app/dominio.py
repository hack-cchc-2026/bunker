"""No me pagan: ¿pongo caja propia, uso la línea del banco o hago factoring? Sin IA: las cifras salen del motor de Bunker.

Responde tres cosas: hasta qué día aguanta la caja propia, qué cuesta cada salida en el horizonte y desde qué tasa del banco conviene el factoring.
"""
import copy
import math
from itertools import combinations

from bunker_shared import motor
from bunker_shared.contratos import EfectoCaja, Evidencia, Hallazgo, pesos

ORDEN = {"caja_propia": 0, "linea": 1, "factoring": 2, "mixta": 3}  # a igual costo, la más simple
TASA_TOPE = 10  # % mensual: hasta dónde se busca la tasa que empata
BUSCAR_DIAS = 365
TOPE_MESES = 10  # con más meses, probar todas las combinaciones demora demasiado


def _numero(v, que, hasta):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= hasta:
        raise ValueError(f"{que}: no es un número válido")
    return v


def _validar(datos):
    f, l, pago = datos["factoring"], datos["linea"], datos["pago"]
    _numero(f["anticipo_pct"], "anticipo", 100), _numero(f["descuento_mensual_pct"], "descuento", 20), _numero(f["comision_pct"], "comisión", 20)
    _numero(l["tasa_mensual_pct"], "tasa de la línea", 20), _numero(l["cupo_clp"], "cupo de la línea", 10**13)
    if not isinstance(datos["horizonte_meses"], int) or not 1 <= datos["horizonte_meses"] <= TOPE_MESES:
        raise ValueError("El horizonte va de 1 a 10 meses")
    for k in ("dias_pactados", "dias_avisados"):
        _numero(pago[k], k, BUSCAR_DIAS)
    if not isinstance(f["con_responsabilidad"], bool):
        raise ValueError("Falta decir si el factoring es con responsabilidad")


def con_cambios(datos, dias_avisados=None, tasa_linea_pct=None, descuento_factoring_pct=None, sin_linea=False):
    """«¿Y si me pagan a 90? ¿Y si el banco me cobra 2 %?» Los mismos datos con otro supuesto, sin guardar nada."""
    d = copy.deepcopy(datos)
    if dias_avisados is not None:
        d["pago"]["dias_avisados"] = dias_avisados
    if tasa_linea_pct is not None:
        d["linea"]["tasa_mensual_pct"] = tasa_linea_pct
    if descuento_factoring_pct is not None:
        d["factoring"]["descuento_mensual_pct"] = descuento_factoring_pct
    if sin_linea:  # el banco la cortó: sin cupo tampoco se puede combinar con factoring
        d["linea"]["cupo_clp"] = 0
    return d


def _minimo(p, horizonte):
    """El saldo más bajo dentro del horizonte, en pesos."""
    return min(m["saldo_clp"] for m in motor.saldos(p)[:horizonte])


def dias_que_aguanta(p, datos):
    """El último día en que pueden pagar sin que la caja propia cruce la línea roja. Es el punto de equilibrio."""
    pactados = datos["pago"]["dias_pactados"]
    aguanta = None
    for d in range(pactados, BUSCAR_DIAS + 1):
        if _minimo(motor.atrasar(p, d - pactados), datos["horizonte_meses"]) < datos["linea_roja_clp"]:
            return aguanta
        aguanta = d
    return aguanta


def con_factoring(p, datos, ceder):
    """(proyecto, costo, recibe): cede los estados de pago que se esperaba cobrar en los meses `ceder`.

    Cada factura se cede al presentarla: ahí entra el adelanto y desde ahí corre el interés, hasta que paga el cliente. La que ya está
    presentada se cede el mes que viene. El resto de la factura llega cuando paga el cliente.
    """
    f, pago = datos["factoring"], datos["pago"]
    demora = max(0, pago["dias_avisados"] - pago["dias_pactados"])
    nuevo, adelantos, costos, costo = copy.deepcopy(p), {}, {}, 0
    for x in nuevo["partidas"]:
        if x["tipo"] != "estado_pago" or x["sentido"] != "ingreso":
            continue
        for m in sorted(ceder & x["flujo"].keys()):
            monto = x["flujo"][m]["proyectado"]
            adelanto, entra = monto * f["anticipo_pct"] / 100, max(p["mes_actual"] + 1, m - pago["dias_pactados"] / 30)
            meses = m + demora / 30 - entra
            cobra = adelanto * f["descuento_mensual_pct"] / 100 * meses + monto * f["comision_pct"] / 100
            x["flujo"][m]["proyectado"] = monto - adelanto
            motor.repartir(adelantos, entra, adelanto)
            motor.repartir(costos, entra, cobra)
            costo += cobra
    nuevo = motor.atrasar(nuevo, demora)
    motor.agregar(nuevo, "factoring_adelanto", "credito", "ingreso", adelantos)
    motor.agregar(nuevo, "factoring_costo", "gastos_financieros", "egreso", costos)
    return nuevo, motor.a_pesos(costo), sum(x["adelanto_clp"] for x in facturas_a_ceder(p, datos, ceder))


def facturas_a_ceder(p, datos, ceder):
    """Una fila por factura. `mes` es cuando se esperaba cobrarla y `presentacion`, cuando se presenta según el plan. Si no está `presentada`
    al cierre del mes actual de la obra, todavía no se puede ceder."""
    f, filas = datos["factoring"], []
    for x in p["partidas"]:
        if x["tipo"] != "estado_pago" or x["sentido"] != "ingreso":
            continue
        for m in ceder & x["flujo"].keys():
            monto, se_presenta = x["flujo"][m]["proyectado"], math.ceil(m - datos["pago"]["dias_pactados"] / 30)
            if monto:
                filas.append({"partida": x["id"], "nombre": x["nombre"], "mes": motor.fecha_de(p, m).isoformat(), "monto_clp": motor.a_pesos(monto),
                              "adelanto_clp": motor.a_pesos(monto * f["anticipo_pct"] / 100),
                              "presentacion": motor.fecha_de(p, se_presenta).isoformat(), "presentada": se_presenta <= p["mes_actual"]})
    return sorted(filas, key=lambda x: (x["mes"], x["partida"]))


def _ceder_lo_mas_barato(p, datos, evaluar):
    """Prueba todas las combinaciones de meses y se queda con la de menor costo. evaluar(proyecto) -> costo extra, o None si no alcanza."""
    meses, mejor = motor.meses_de_cobro(p, datos["horizonte_meses"]), None
    for n in range(1, len(meses) + 1):
        for ceder in combinations(meses, n):
            con, costo, recibe = con_factoring(p, datos, set(ceder))
            extra = evaluar(con)
            if extra is not None and (mejor is None or costo + extra < mejor["costo_clp"]):
                filas = facturas_a_ceder(p, datos, set(ceder))
                mejor = {"proyecto": con, "costo_clp": costo + extra, "recibe_clp": recibe, "facturas": len(filas), "ceder": filas}
    return mejor


def comparar(datos):
    """Las tres salidas con su costo, la caja que dejan y si alcanzan. El costo es lo que se le paga a un tercero."""
    _validar(datos)
    p, pago, linea = motor.preparar(datos["proyecto"]), datos["pago"], datos["linea"]
    horizonte, roja = datos["horizonte_meses"], datos["linea_roja_clp"]
    tarde = motor.atrasar(p, max(0, pago["dias_avisados"] - pago["dias_pactados"]))
    minimo = _minimo(tarde, horizonte)
    opciones = [{"id": "caja_propia", "nombre": "Poner caja propia", "costo_clp": 0, "recibe_clp": 0, "caja_minima_clp": minimo, "alcanza": minimo >= roja}]
    if minimo < roja:
        usar = lambda proyecto: motor.con_linea(proyecto, linea["tasa_mensual_pct"], roja, horizonte)
        ilegal = lambda deuda: motor.exceso_de_tasa(p, linea["tasa_mensual_pct"], deuda)
        con, deuda, interes, final = usar(tarde)
        por_que_no = f"Se necesitan {pesos(deuda)} y el cupo es de {pesos(linea['cupo_clp'])}" if deuda > linea["cupo_clp"] else ilegal(deuda)
        opciones.append({"id": "linea", "nombre": "Usar la línea del banco", "costo_clp": interes, "recibe_clp": deuda, "deuda_final_clp": final,
                         "caja_minima_clp": _minimo(con, horizonte), "alcanza": por_que_no is None, "por_que_no": por_que_no})

        solo = _ceder_lo_mas_barato(p, datos, lambda x: 0 if _minimo(x, horizonte) >= roja else None)
        if solo:
            opciones.append({"id": "factoring", "nombre": "Hacer factoring", "caja_minima_clp": _minimo(solo.pop("proyecto"), horizonte), "alcanza": True, **solo})
        else:
            todos = set(motor.meses_de_cobro(p, horizonte))
            (con, costo, recibe), filas = con_factoring(p, datos, todos), facturas_a_ceder(p, datos, todos)
            opciones.append({"id": "factoring", "nombre": "Hacer factoring", "costo_clp": costo, "recibe_clp": recibe,
                             "facturas": len(filas), "ceder": filas, "caja_minima_clp": _minimo(con, horizonte), "alcanza": False})

        def hasta_el_cupo(x):
            _, deuda, interes, _ = usar(x)
            return interes if deuda <= linea["cupo_clp"] and not ilegal(deuda) else None
        mixta = _ceder_lo_mas_barato(p, datos, hasta_el_cupo) if por_que_no and linea["cupo_clp"] else None
        if mixta and usar(mixta["proyecto"])[1]:  # la línea sola no alcanza: se usa hasta el cupo y se cede menos
            con, deuda, _, final = usar(mixta.pop("proyecto"))
            opciones.append({"id": "mixta", "nombre": "Combinar la línea del banco y factoring", "deuda_clp": deuda, "deuda_final_clp": final, "caja_minima_clp": _minimo(con, horizonte),
                             "alcanza": True, **mixta, "recibe_clp": mixta["recibe_clp"] + deuda})
    sirven = sorted((o for o in opciones if o["alcanza"]), key=lambda o: (o["costo_clp"], ORDEN[o["id"]]))
    aguanta = dias_que_aguanta(p, datos)
    return {"dias_pactados": pago["dias_pactados"], "dias_avisados": pago["dias_avisados"], "equilibrio_dias": aguanta, "horizonte_meses": horizonte, "opciones": opciones,
            "recomendada": sirven[0]["id"] if sirven else None, "tasa_equilibrio_pct": _tasa_que_empata(tarde, opciones, roja, horizonte), "tasa_linea_pct": linea["tasa_mensual_pct"],
            "por_que": _por_que(aguanta, pago["dias_avisados"], opciones, sirven), "con_responsabilidad": datos["factoring"]["con_responsabilidad"],
            "supuestos": _supuestos(datos)}


def _tasa_que_empata(tarde, opciones, roja, horizonte):
    """La tasa mensual del banco con que la línea cuesta lo mismo que el factoring. None si no hay empate que mostrar."""
    factoring = next((o for o in opciones if o["id"] == "factoring" and o["alcanza"]), None)
    if factoring is None or motor.con_linea(tarde, TASA_TOPE, roja, horizonte)[2] < factoring["costo_clp"]:
        return None
    baja, alta = 0.0, float(TASA_TOPE)
    while alta - baja > 0.005:
        media = (baja + alta) / 2
        baja, alta = (media, alta) if motor.con_linea(tarde, media, roja, horizonte)[2] < factoring["costo_clp"] else (baja, media)
    return round(alta, 2)


def _supuestos(datos):
    """Las condiciones usadas, en frases: sin ellas a la vista nadie puede revisar el costo."""
    f, l, pct = datos["factoring"], datos["linea"], lambda x: f"{x:g} %".replace(".", ",")
    reparte = max(0, datos["pago"]["dias_avisados"] - datos["pago"]["dias_pactados"]) % 30  # con meses justos no hay nada que repartir
    return [f"Factoring: adelanta {pct(f['anticipo_pct'])} de cada factura, cobra {pct(f['descuento_mensual_pct'])} mensual y {pct(f['comision_pct'])} de comisión",
            "Factoring con responsabilidad: si el cliente no paga, hay que devolver el adelanto" if f["con_responsabilidad"] else "Factoring sin responsabilidad",
            f"Línea del banco: {pct(l['tasa_mensual_pct'])} mensual, con cupo de {pesos(l['cupo_clp'])}",
            f"Todos los estados de pago llegan a {datos['pago']['dias_avisados']} días. Se comparan {datos['horizonte_meses']} meses",
            *(["La cuenta es por mes y reparte cada pago entre dos meses. Si llega entero en el segundo, falta más plata y hay que recalcular"] if reparte else []),
            "Falta leer el contrato de la línea: podría limitar la cesión de facturas",
            "Poner caja propia no incluye lo que esa plata rendiría en otra parte"]


def _por_que(aguanta, avisan, opciones, sirven):
    if len(opciones) == 1:
        return f"La caja propia alcanza aunque paguen a {avisan} días. No conviene pagar por adelantar la plata."
    hasta = f"La caja propia aguanta hasta {aguanta} días y avisan {avisan}" if aguanta is not None else "La caja propia no alcanza ni pagando a tiempo"
    if not sirven:
        return f"{hasta}. Ninguna de estas salidas alcanza por sí sola."
    otras = [o for o in opciones if o["id"] != "caja_propia" and o is not sirven[0]]
    detalle = "; ".join(f"{o['nombre'].lower()} cuesta {pesos(o['costo_clp'])}" if o["alcanza"] else
                        f"{o['nombre'].lower()} no alcanza{': ' + o['por_que_no'][0].lower() + o['por_que_no'][1:] if o.get('por_que_no') else ''}" for o in otras)
    return f"{hasta}. {sirven[0]['nombre']} cuesta {pesos(sirven[0]['costo_clp'])} y alcanza; {detalle}."


def revisar(datos):
    c = comparar(datos)
    if len(c["opciones"]) == 1:
        return []
    pago, mejor = datos["pago"], next((o for o in c["opciones"] if o["id"] == c["recomendada"]), None)
    accion = "Ninguna salida alcanza por sí sola: revisar el caso con gerencia"
    if mejor:
        n = mejor.get("facturas")
        ceder = f", cediendo {'un estado de pago' if n == 1 else f'{n} estados de pago'}" if n else ""
        accion = (f"Si no aceptan un calendario de pago, {mejor['nombre'].lower()}{ceder}. Cuesta {pesos(mejor['costo_clp'])} en {datos['horizonte_meses']} meses. "
                  "Pedir la cotización por escrito antes de decidir")
        if mejor.get("deuda_final_clp"):
            accion += f". Al final de esos meses todavía se deben {pesos(mejor['deuda_final_clp'])} al banco"
        if n and c["con_responsabilidad"]:
            accion += ". Si el cliente no paga, hay que devolver el adelanto"
    titulo = (f"¿Factoring o caja propia? Tu caja aguanta hasta {c['equilibrio_dias']} días y avisan {pago['dias_avisados']}"
              if c["equilibrio_dias"] is not None else "¿Factoring o caja propia? Tu caja no alcanza ni pagando a tiempo")
    return [Hallazgo(
        id="financiamiento/pago/salida", causa="financiamiento", partida="estados_de_pago", fecha=datos["fecha"], titulo=titulo,
        impacto_clp=mejor["costo_clp"] if mejor else None, severidad="media",  # la alerta crítica por la falta la da agente-caja
        evidencia=[Evidencia(tipo="documento", ref="financiamiento/pago/dias_avisados", valor=pago["dias_avisados"], fecha=pago["fecha_aviso"]),
                   Evidencia(tipo="documento", ref="financiamiento/factoring/descuento_mensual_pct", valor=datos["factoring"]["descuento_mensual_pct"],
                             fecha=datos["factoring"]["fecha_cotizacion"])],
        accion_recomendada=accion, decide="Gerente general", deriva_por=["pago"], confianza=0.8,
        efecto_caja=EfectoCaja(costo_clp=0, dias_atraso_min=0, dias_atraso_max=0),  # es una salida, no un problema más: no se suma
    )]
