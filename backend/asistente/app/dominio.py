"""Qué contesta el asistente. Sin red y sin IA: arma frases con las cifras que le pasan.

Cada respuesta sigue el mismo orden: qué pasa, por qué, cuánto es y qué se puede hacer. Frases cortas, porque también se escuchan.
"""
import re

from bunker_shared.contratos import en_palabras

GERENTE = "Gerente general"
SEVERIDAD = {"critica": 0, "media": 1, "baja": 2}
MACRO = {  # palabra de la pregunta -> cifras del informe
    "material": ["materiales_vs_uf"], "precio": ["materiales_vs_uf"], "sueldo": ["sueldos_reales"], "venta": ["ventas_pais", "meses_stock_pais"],
    "vivienda": ["terminadas_sin_vender", "meses_stock_pais", "inversion_vivienda_privada"], "inversion": ["inversion_total", "inversion_vivienda_privada"]}
MACRO_GENERAL = ["terminadas_sin_vender", "materiales_vs_uf"]


def abiertos(avisos):
    return [a for a in avisos if a["estado"] == "por_decidir"]


def puede_decidir(a):
    return a["estado"] == "por_decidir" and (a["para"] == GERENTE or a["escalado_a"] == GERENTE)


def con_nombre(avisos, semaforo):
    """A cada aviso le pone el nombre de su obra."""
    nombres = {o["obra_id"]: o["nombre"] for o in semaforo}
    return [{**a, "obra": nombres.get(a["obra_id"], a["obra_id"])} for a in avisos]


def tarjeta_aviso(a, **mas):
    return {"tipo": "aviso", "datos": {**{k: a.get(k) for k in ("obra_id", "obra", "clave", "severidad", "titulo", "texto", "motivo", "respaldo", "para", "estado", "escalado_a",
                                                              "decidir_antes_de", "datos_al", "huella")}, "puedes_decidir": puede_decidir(a), **mas}}


def es_financiamiento(a):
    return a["clave"].startswith("financiamiento/")


def borradores_listos(b, recien=False):
    para = [x["para"] for x in b["datos"]]
    quienes = lista([{"Inmobiliaria": "la inmobiliaria", "Empresa de factoring": "la empresa de factoring", "Banco": "el banco"}[p] for p in para])
    cuantos = "el borrador" if len(para) == 1 else "los borradores"
    inicio = f"Quedó aprobado y registrado, y te dejé {cuantos} para {quienes}." if recien else f"{'Este es' if len(para) == 1 else 'Estos son'} {cuantos} de {b['obra']} para {quienes}, con los datos del momento en que los preparé."
    orden = " Parte por la inmobiliaria: lo demás es por si no acepta." if len(para) > 1 else ""
    return f"{inicio} No envié nada.{orden}", {"tipo": "borradores", "datos": b["datos"]}


def firma(a):
    """Cambia si cambia el aviso o si subió al gerente: solo eso es novedad."""
    return f"{a['obra_id']}|{a['clave']}|{a['huella']}|{a['escalado_a'] or ''}"


def saludo(avisos, contadas, finanzas):
    """Lo que dice sin que le pregunten, o None si no hay nada nuevo. `finanzas`: {obra: comparación}, si se pudo calcular."""
    pendientes = abiertos(avisos)
    nuevos = [a for a in pendientes if firma(a) not in contadas and (a["severidad"] == "critica" or a["escalado_a"])]
    if not nuevos:
        return None
    a = nuevos[0]  # la bandeja ya viene ordenada por prioridad
    f = finanzas.get(a["obra_id"])
    if f and len(f["opciones"]) > 1 and a["clave"].startswith(("caja/", "financiamiento/")):
        falta = -f["opciones"][0]["caja_minima_clp"]
        frases = [f"Revisé {a['obra']} y la plata no va a alcanzar.", aguanta(f)]
        if falta > 0:
            frases.append(f"En el peor mes faltarían {en_palabras(falta)}.")
        cierre, tarjeta = "¿Vemos las salidas?", {"tipo": "financiamiento", "datos": f}
    else:
        frases = [f"Revisé {a['obra']} y hay algo que mirar: {_minuscula(_hablado(a['titulo']))}."]
        cierre, tarjeta = "¿Te lo explico?", tarjeta_aviso(a)
    otros, tuyos = len(pendientes) - 1, sum(puede_decidir(x) for x in pendientes)
    if otros:
        frases.append(f"Hay {otros} {'aviso' if otros == 1 else 'avisos'} más sin decidir." + (f" En total, {tuyos} {'espera' if tuyos == 1 else 'esperan'} tu decisión." if tuyos else ""))
    return " ".join([*frases, cierre]), tarjeta, a


def aguanta(f):
    if f["equilibrio_dias"] is None:
        return "La caja propia no alcanza ni pagando a tiempo."
    if f["equilibrio_dias"] >= f["dias_avisados"]:
        return f"Si te pagan a {f['dias_avisados']} días, tu caja aguanta."
    return f"Tu caja aguanta que te paguen hasta a {f['equilibrio_dias']} días, y el pago viene a {f['dias_avisados']}."


def financiamiento(f, cambios=None, base=None, obra=None):
    """Caja propia, línea o factoring: primero lo que conviene. Con un supuesto del gerente (`cambios`) dice solo qué cambia frente a `base`."""
    tarjeta = {"tipo": "financiamiento", "datos": f}
    mejor = next((o for o in f["opciones"] if o["id"] == f["recomendada"]), None)
    falta = -f["opciones"][0]["caja_minima_clp"]
    por_que = [aguanta(f)]
    if len(f["opciones"]) > 1:
        por_que.append(f"En el peor mes faltarían {en_palabras(falta)}." if falta > 0 else "Quedarías bajo tu mínimo de caja.")
    if cambios and f["dias_avisados"] == base["dias_avisados"]:
        por_que = []
    inicio = f"{_supuesto(cambios)}, " if cambios else f"En {obra}, " if obra else ""
    if len(f["opciones"]) == 1:
        return " ".join([_mayuscula(f"{inicio}no conviene pagar por adelantar la plata."), *por_que]), tarjeta
    if mejor is None:
        return " ".join([_mayuscula(f"{inicio}ninguna de estas salidas alcanza por sí sola."), *por_que, "Hay que negociar el pago o bajar gastos."]), tarjeta
    n = mejor.get("facturas")
    ceder = f", cediendo {'un estado de pago' if n == 1 else f'{n} estados de pago'}" if n else ""
    frases = [_mayuscula(f"{inicio}lo más barato que alcanza es {_minuscula(mejor['nombre'])}{ceder}: cuesta {en_palabras(mejor['costo_clp'])} en {f['horizonte_meses']} meses.")]
    if cambios:
        antes = next((o for o in base["opciones"] if o["id"] == base["recomendada"]), None)
        if antes and antes["id"] == mejor["id"]:
            frases.append("Cuesta lo mismo que antes." if antes["costo_clp"] == mejor["costo_clp"] else f"Antes costaba {en_palabras(antes['costo_clp'])}.")
        elif antes and antes["id"] != "caja_propia":
            frases.append(f"Cambia la recomendación: antes era {_minuscula(antes['nombre'])}, por {en_palabras(antes['costo_clp'])}.")
        return " ".join(frases + por_que + _queda_debiendo(mejor, f)), tarjeta
    frases += por_que + _queda_debiendo(mejor, f)
    for o in f["opciones"][1:]:
        if o is not mejor:
            frases.append(f"{o['nombre']} costaría {en_palabras(o['costo_clp'])}." if o["alcanza"] else f"{o['nombre']} no alcanza" + (f": {_minuscula(_hablado(o['por_que_no']))}." if o.get("por_que_no") else "."))
    if n and f["con_responsabilidad"]:
        frases.append("Ojo: si el cliente no paga, hay que devolver el adelanto.")
    return " ".join([*frases, "Antes intenta acordar un calendario de pago, que no cuesta. Las tasas son un supuesto, no una cotización."]), tarjeta


def _queda_debiendo(o, f):
    deuda = o.get("deuda_final_clp")
    return [f"Al cerrar esos {f['horizonte_meses']} meses todavía le deberías {en_palabras(deuda)} al banco."] if deuda else []


def _mayuscula(t):
    return t[0].upper() + t[1:]


def _supuesto(cambios):
    dicho = {"dias_avisados": lambda v: f"el pago a {v} días", "tasa_linea_pct": lambda v: f"el banco al {_pct(v)} mensual", "descuento_factoring_pct": lambda v: f"el factoring al {_pct(v)} mensual"}
    return "Con " + " y ".join(dicho[k](v) for k, v in cambios.items())


def _hablado(t):
    """$319.428.110 -> $319,4 millones"""
    return re.sub(r"\$([\d.]*\d)", lambda m: en_palabras(int(m[1].replace(".", ""))), t)


def obra(avisos, semaforo):
    """Cómo van todas: primero la que está peor. El color y la razón vienen del semáforo; aquí no se decide nada."""
    if not semaforo:
        return "Todavía no tengo una revisión de tus obras, así que no puedo decir que estén bien.", None, None
    tarjeta = {"tipo": "semaforo", "datos": semaforo}
    de = lambda c: [o["nombre"] for o in semaforo if o["color"] == c]
    partes = [f"{o['nombre']} está en rojo: {_minuscula(_hablado(_punto(o['razon'])))}" for o in semaforo if o["color"] == "rojo"]
    for c, uno, varios in (("amarillo", "está en amarillo", "están en amarillo"), ("sin_revisar", "está sin revisar", "están sin revisar"), ("verde", "está en verde", "están en verde")):
        if de(c):
            partes.append(f"{lista(de(c))} {uno if len(de(c)) == 1 else varios}.")
    pendientes = abiertos(avisos)
    if pendientes:
        tuyos = sum(a["escalado_a"] == GERENTE for a in pendientes)
        partes.append(f"Te recomiendo partir por {pendientes[0]['obra']}: {_minuscula(_hablado(_punto(pendientes[0]['texto'])))}")
        if tuyos:
            partes.append(f"{'Un aviso subió' if tuyos == 1 else f'{tuyos} avisos subieron'} a ti porque nadie decidió a tiempo.")
    return " ".join(partes), tarjeta, pendientes[0] if pendientes else None


def una_obra(o, avisos):
    """Solo la que nombró."""
    suyos = [a for a in abiertos(avisos) if a["obra_id"] == o["obra_id"]]
    texto = f"{o['nombre']} está {'sin revisar' if o['color'] == 'sin_revisar' else 'en ' + o['color']}: {_minuscula(_hablado(_punto(o['razon'])))}"
    if suyos:
        lo_primero = "" if suyos[0]["titulo"] in o["razon"] else f" Lo primero: {_minuscula(_hablado(_punto(suyos[0]['titulo'])))}"
        texto += f"{lo_primero} Qué hacer: {_minuscula(_hablado(_punto(suyos[0]['texto'])))}"
    return texto, {"tipo": "semaforo", "datos": [o]}, suyos[0] if suyos else None


def detalle(que, clave, avisos, obra=None):
    """Los avisos de un solo tema. Un aviso aprobado sigue contando: el problema no se ha ido."""
    avisos = [a for a in avisos if obra is None or a["obra_id"] == obra["obra_id"]]
    if que == "decisiones":
        suyos = [a for a in avisos if puede_decidir(a)]
        inicio = f"Te {'toca una decisión' if len(suyos) == 1 else f'tocan {len(suyos)} decisiones'}. "
    else:
        suyos, inicio = [a for a in avisos if a["estado"] != "resuelto" and re.match(clave, a["clave"])], ""
    if not suyos:
        return f"No tengo {'decisiones para ti' if que == 'decisiones' else 'avisos de ' + que}{' en ' + obra['nombre'] if obra else ''}. Solo veo lo que está cargado y revisado.", None, None
    obras, a = list(dict.fromkeys(a["obra"] for a in suyos)), suyos[0]
    partes = [f"En {o}: " + " ".join(_hablado(_punto(x["titulo"])) for x in suyos if x["obra"] == o) for o in obras]
    return inicio + " ".join(partes) + f" {'Partiría por la primera' if len(suyos) > 1 else 'Qué hacer'}: {_minuscula(_hablado(_punto(a['texto'])))}", tarjeta_aviso(a), a


def solo_la_caja(f, obra):
    """Hasta cuándo aguanta y cuánto falta, sin la comparación completa."""
    falta = -f["opciones"][0]["caja_minima_clp"]
    if len(f["opciones"]) == 1:
        return f"En {obra} la plata alcanza. {aguanta(f)}", {"tipo": "financiamiento", "datos": f}
    return " ".join([f"En {obra} la plata no alcanza.", aguanta(f), f"En el peor mes faltarían {en_palabras(falta)}." if falta > 0 else "Quedarías bajo tu mínimo de caja.", "¿Vemos las salidas?"]), \
        {"tipo": "financiamiento", "datos": f}


def lista(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def explicar(a):
    frases = [_punto(a["titulo"]), _punto(a["motivo"]), _punto(a["respaldo"])]
    if a.get("datos_al"):
        frases.append(f"Son datos del {a['datos_al'][8:10]}-{a['datos_al'][5:7]}.")
    return _hablado(" ".join(x for x in [*frases, f"Qué hacer: {_punto(a['texto'])}"] if x)), tarjeta_aviso(a)


def macro(pregunta, informe):
    ids = next((v for k, v in MACRO.items() if k in pregunta), MACRO_GENERAL)
    cifras = [c for i in ids for c in informe["cifras"] if c["id"] == i]
    frases, anio = [], re.search(r"\b20\d\d\b", pregunta)
    for c in cifras:
        antes = c["anterior"] or c["promedio"]
        frase = f"{c['nombre']}: {_valor(c, c['hoy'])}, {c['hoy']['periodo']}"
        if c["tipo"].startswith("proyec"):
            frase += ", proyectado"
        if "punto medio" in c["unidad"]:
            frase += " (es el punto medio del rango que publica)"
        frases.append(frase + (f". {'El año anterior' if c['anterior'] else 'El promedio'} fue {_valor(c, antes)}, {antes['periodo']}. " if antes else ". ") + _otro_anio(c, anio and anio[0]) + f"Nuestra lectura: {_minuscula(_punto(c['efecto_en_caja']))}")
    texto = "Esto dice la Cámara Chilena de la Construcción. " + " ".join(frases) + " Es contexto: no cambia sola la caja de tus obras."
    if ids is MACRO_GENERAL:
        texto += " También tengo sueldos, ventas e inversión."
    fuentes = {c["hoy"]["informe"] for c in cifras}
    return texto, {"tipo": "macro", "datos": {"cifras": cifras, "informes": {k: informe["informes"][k] for k in informe["informes"] if k in fuentes},
                                              "nota": "Las leyó una IA de los informes. Falta que una persona las apruebe."}}


def _otro_anio(c, anio):
    """Si preguntó por otro año, lo que dice el informe de ese año, o que no lo tenemos."""
    if not anio or anio in c["hoy"]["periodo"] or (c["anterior"] and anio in c["anterior"]["periodo"]):
        return ""
    return next((f + " " for f in re.split(r"(?<=\.) ", c["nota"]) if anio in f), f"No tengo la cifra de {anio}. ")


def pedir_confirmacion(a, decision, motivo="", probado=None):
    """`probado`: supuestos que el gerente preguntó antes. Se aprueba el aviso, no esa prueba, y se dice."""
    que = "aprobar" if decision == "aprobado" else "rechazar"
    prueba = f"Lo que probamos {_minuscula(_supuesto(probado))} no cambia el aviso. " if probado else ""
    por_que = f"Tu motivo: «{motivo.strip(' .')}». " if motivo else ""
    listo = " y te dejo borradores para revisar" if decision == "aprobado" and es_financiamiento(a) else ""
    return f"Vas a {que} esto en {a['obra']}. {_hablado(_punto(a['texto']))} {prueba}{por_que}Queda registrado a tu nombre de gerente general{listo}; no se envía ni se paga nada. ¿Confirmas?", \
        tarjeta_aviso(a, confirmar=decision, motivo_rechazo=motivo)


def no_le_toca(a):
    if a["estado"] != "por_decidir":
        return f"Ese aviso ya no está por decidir: {_minuscula(a['titulo'])}."
    return f"Esa decisión todavía le toca a otra persona: {_minuscula(a['para'])}. Si no decide a tiempo, sube a ti."


def _pct(v):
    return f"{v:g} %".replace(".", ",")


def _valor(c, x):
    v = f"{x['valor']:,}".replace(",", "x").replace(".", ",").replace("x", ".").replace("-", "−")
    v = v[:-2] if v.endswith(",0") else v
    return v + (" %" if c["unidad"].startswith("%") else f" {c['unidad']}")


def _minuscula(t):
    """Para seguir una frase. No toca siglas ni signos de pregunta."""
    return t[0].lower() + t[1:] if len(t) > 1 and t[1].islower() else t


def _punto(t):
    t = (t or "").strip()
    return t if not t or t[-1] in ".?!" else t + "."
