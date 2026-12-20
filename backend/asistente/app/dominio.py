"""Qué contesta el asistente. Sin red y sin IA: arma frases con las cifras que le pasan.

Cada respuesta sigue el mismo orden: qué pasa, por qué, cuánto es y qué se puede hacer. Frases cortas, porque también se escuchan.
"""
import re
from datetime import datetime

from bunker_shared.contratos import en_palabras

GERENTE = "Gerente general"
SEVERIDAD = {"critica": 0, "media": 1, "baja": 2}
MACRO = {  # palabra de la pregunta -> cifras del informe
    "material": ["materiales_vs_uf"], "sueldo": ["sueldos_reales"], "venta": ["ventas_pais", "meses_stock_pais"],
    "vivienda": ["terminadas_sin_vender", "meses_stock_pais", "inversion_vivienda_privada"], "inversion": ["inversion_total", "inversion_vivienda_privada"]}
MACRO_GENERAL = ["terminadas_sin_vender", "materiales_vs_uf"]
GENERAL = r"camara|cchc|informe|chilena|construccion|economia|economic\w+|macro\w*|mercado|sector|rubro|industria|dice|dicen|ultimo|segun|como|esta|estan|va|viene|anda|cuentame|sobre|pasa|hoy|ahora|ano|pais|chile|20\d\d|\w{1,3}"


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


def oferta(a):
    """Cómo termina la frase que pide confirmar. Si el correo está encendido, dice que también puede salir."""
    return "Si abajo escribes una dirección, le mando este aviso" if a.get("correo_disponible") else None


def contar_correo(c):
    """(frase, dato para la tarjeta) según lo que contestó `notificaciones`. Solo dice que salió si Resend lo aceptó."""
    if not c:
        return "", None
    if c["estado"] == "enviado":
        return f"Mandé el aviso aprobado a {c['para']}.", c
    return f"El correo a {c['para']} falló: {c['motivo']}. La aprobación quedó guardada igual.", c


def con_correo(tarjeta, correo):
    """El resultado del envío se ve en la tarjeta, también si la respuesta no traía una."""
    return {**(tarjeta or {"tipo": "correo", "datos": {}}), "correo": correo} if correo else tarjeta


def es_financiamiento(a):
    return a["clave"].startswith("financiamiento/")


def borradores_listos(b, recien=False, correo=None):
    para = [x["para"] for x in b["datos"]]
    quienes = lista([{"Inmobiliaria": "la inmobiliaria", "Empresa de factoring": "la empresa de factoring", "Banco": "el banco"}[p] for p in para])
    cuantos = "el borrador" if len(para) == 1 else "los borradores"
    inicio = f"Quedó aprobado y registrado, y te dejé {cuantos} para {quienes}." if recien else f"{'Este es' if len(para) == 1 else 'Estos son'} {cuantos} de {b['obra']} para {quienes}."
    orden = " Parte por la inmobiliaria: lo demás es por si no acepta." if len(para) > 1 else ""
    frase, dato = contar_correo(correo)
    return f"{inicio} {f'{frase} Los borradores no los envié.' if frase else 'No envié nada.'}{orden}", con_correo({"tipo": "borradores", "datos": b["datos"]}, dato)


def firma(a):
    """Cambia si cambia el aviso o si subió al gerente: solo eso es novedad."""
    return f"{a['obra_id']}|{a['clave']}|{a['huella']}|{a['escalado_a'] or ''}"


def novedades(avisos, contadas):
    return [a for a in abiertos(avisos) if firma(a) not in contadas and (a["severidad"] == "critica" or a["escalado_a"])]


def saludo(avisos, contadas, finanzas):
    """Lo que dice sin que le pregunten, o None si no hay nada nuevo. `finanzas`: {obra: comparación}, si se pudo calcular."""
    pendientes = abiertos(avisos)
    nuevos = novedades(avisos, contadas)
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
    return " ".join([*frases, *te_tocan(pendientes), cierre]), tarjeta, a


def te_tocan(avisos):
    """Solo lo que decide el gerente. Cuenta aparte lo crítico, porque eso es lo que cuenta el semáforo."""
    suyos = [a for a in avisos if puede_decidir(a)]
    criticas = sum(a["severidad"] == "critica" for a in suyos)
    if len(suyos) <= 1:
        return ["Te toca una decisión."] if suyos else []
    return [f"Te tocan {len(suyos)} decisiones" + (f": {criticas} {'crítica' if criticas == 1 else 'críticas'} y {len(suyos) - criticas} más." if 0 < criticas < len(suyos) else ", todas críticas." if criticas else ".")]


def aguanta(f):
    if f["equilibrio_dias"] is None:
        return "La caja propia no alcanza ni pagando a tiempo."
    if f["equilibrio_dias"] >= f["dias_avisados"]:
        return f"Si te pagan a {f['dias_avisados']} días, tu caja aguanta."
    return f"Tu caja aguanta que te paguen hasta a {f['equilibrio_dias']} días, y el pago viene a {f['dias_avisados']}."


def financiamiento(f, cambios=None, base=None, obra=None):
    """Caja propia, línea o factoring, en pocas frases: parte por la respuesta y sigue con el costo y el riesgo. El resto está en la tarjeta.

    Con un supuesto del gerente (`cambios`) dice solo qué cambia frente a `base`."""
    tarjeta = {"tipo": "financiamiento", "datos": f}
    mejor = next((o for o in f["opciones"] if o["id"] == f["recomendada"]), None)
    supuesto = _supuesto(cambios) + (f", en {obra}, " if obra else ", ") if cambios else ""
    if len(f["opciones"]) == 1:
        donde = supuesto or (f"En {obra}, " if obra else "")
        return f"{_mayuscula(f'{donde}no conviene pagar por adelantar la plata.')} {aguanta(f)}", tarjeta
    if mejor is None:
        donde = supuesto or (f"En {obra}, " if obra else "")
        return _mayuscula(f"{donde}no alcanza ninguna de las salidas que comparé: ni caja propia, ni banco, ni factoring. Hay que negociar el pago o bajar gastos."), tarjeta
    n, meses = mejor.get("facturas"), f["horizonte_meses"]
    ceder = f", cediendo {'un estado de pago' if n == 1 else f'{n} estados de pago'}" if n else ""
    conviene = f"de lo que comparé lo más barato que alcanza es {_minuscula(mejor['nombre'])}{ceder}: cuesta {en_palabras(mejor['costo_clp'])} en {meses} meses, con tasas supuestas"
    if cambios:
        falta = -f["opciones"][0]["caja_minima_clp"]
        if f["dias_avisados"] != base["dias_avisados"]:  # cambió el plazo: cambia también cuánto falta
            supuesto = f"{supuesto}{f'en el peor mes faltarían {en_palabras(falta)}' if falta > 0 else 'quedarías bajo tu mínimo de caja'}; "
        frases, antes = [f"{supuesto}{conviene}."], next((o for o in base["opciones"] if o["id"] == base["recomendada"]), None)
        if antes and antes["id"] == mejor["id"]:
            frases.append("Cuesta lo mismo que antes." if antes["costo_clp"] == mejor["costo_clp"] else f"Antes costaba {en_palabras(antes['costo_clp'])}.")
        elif antes and antes["id"] != "caja_propia":
            frases.append(f"Cambia la recomendación: antes era {_minuscula(antes['nombre'])}, por {en_palabras(antes['costo_clp'])}.")
        return " ".join(frases + _riesgo(mejor, f)), tarjeta
    respuesta = {"mixta": "ni caja propia ni solo factoring: combina la línea del banco y factoring", "linea": "ni caja propia ni factoring: usa la línea del banco",
                 "factoring": "la caja propia no alcanza: haz factoring"}[mejor["id"]] + ceder
    return " ".join([_mayuscula(f"{f'En {obra}, ' if obra else ''}{respuesta}."), f"De lo que comparé, es lo que menos cuesta: {en_palabras(mejor['costo_clp'])} en {meses} meses, con tasas supuestas.",
                     "Antes pide un calendario de pago, que no cuesta.", *_riesgo(mejor, f)]), tarjeta


def pago_entero(f, obra):
    """(respuesta, días con que se puede probar, o None). La cuenta reparte un pago que cae entre dos meses; entero en el segundo equivale a un atraso de meses completos."""
    atraso = max(0, f["dias_avisados"] - f["dias_pactados"])
    dias = f["dias_pactados"] + 30 * -(-atraso // 30)
    if dias == f["dias_avisados"]:
        return f"En {obra} los pagos a {dias} días caen en un solo mes, así que la cuenta ya los toma enteros.", None
    return f"La cuenta es por mes y reparte entre dos meses los pagos a {f['dias_avisados']} días de {obra}; si llegan enteros en el segundo, es como si te pagaran a {dias} días. ¿Lo probamos con {dias} días?", dias


def _riesgo(o, f):
    """Lo que puede salir mal con la salida recomendada, en una frase."""
    deuda = o.get("deuda_final_clp")
    partes = ["si el cliente no paga, hay que devolver el adelanto"] if o.get("facturas") and f["con_responsabilidad"] else []
    partes += [f"al cerrar esos {f['horizonte_meses']} meses todavía le deberías {en_palabras(deuda)} al banco"] if deuda else []
    return [f"Ojo: {'; además, '.join(partes)}."] if partes else []


def _mayuscula(t):
    return t[0].upper() + t[1:]


def _supuesto(cambios):
    dicho = {"dias_avisados": lambda v: f"el pago a {v} días", "tasa_linea_pct": lambda v: f"el banco al {_pct(v)} mensual", "descuento_factoring_pct": lambda v: f"el factoring al {_pct(v)} mensual"}
    return "Con " + " y ".join(dicho[k](v) for k, v in cambios.items())


def _hablado(t):
    """$319.428.110 -> $319,4 millones"""
    return re.sub(r"\$([\d.]*\d)", lambda m: en_palabras(int(m[1].replace(".", ""))), t)


def hablado(t):
    return _hablado(_punto(t))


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
        partes.append(f"Te recomiendo partir por {pendientes[0]['obra']}: {_minuscula(_hablado(_punto(pendientes[0]['texto'])))}")
        partes += te_tocan(pendientes)
    return " ".join(partes), tarjeta, pendientes[0] if pendientes else None


def una_obra(o, avisos):
    """Solo la que nombró."""
    suyos = [a for a in abiertos(avisos) if a["obra_id"] == o["obra_id"]]
    texto = f"{o['nombre']} está {'sin revisar' if o['color'] == 'sin_revisar' else 'en ' + o['color']}: {_minuscula(_hablado(_punto(o['razon'])))}"
    if suyos:
        lo_primero = "" if suyos[0]["titulo"] in o["razon"] else f" Lo primero: {_minuscula(_hablado(_punto(suyos[0]['titulo'])))}"
        texto += f"{lo_primero} Qué hacer: {_minuscula(_hablado(_punto(suyos[0]['texto'])))}"
    return texto, {"tipo": "semaforo", "datos": [o]}, suyos[0] if suyos else None


def una_obra_y_la_peor(o, peor, avisos):
    """La obra de la que se venía hablando y, aparte, la que está en rojo."""
    texto, tarjeta, _ = una_obra(o, avisos)
    if peor["color"] == "rojo":
        texto += f" Aparte, {peor['nombre']} está en rojo: {_minuscula(_hablado(_punto(peor['razon'])))}"
    return texto, tarjeta


def detalle(que, clave, avisos, obra=None, aqui=None):
    """Los avisos de un solo tema. Un aviso aprobado sigue contando: el problema no se ha ido.
    Sin nombrar obra van todos, cada uno con la suya: primero los de `aqui`, la obra de la que se venía hablando. Si ahí no hay, lo dice."""
    if aqui:
        avisos = sorted(avisos, key=lambda a: a["obra_id"] != aqui["obra_id"])
    avisos = [a for a in avisos if obra is None or a["obra_id"] == obra["obra_id"]]
    if que == "decisiones":
        suyos = [a for a in avisos if puede_decidir(a)]
        inicio = " ".join(te_tocan(suyos)) + " "
    else:
        suyos, inicio = [a for a in avisos if a["estado"] != "resuelto" and re.match(clave, a["clave"])], ""
    if not suyos:
        return f"No tengo {'decisiones para ti' if que == 'decisiones' else 'avisos de ' + que}{' en ' + obra['nombre'] if obra else ''}. Solo veo lo que está cargado y revisado.", None, None
    obras, a = list(dict.fromkeys(a["obra"] for a in suyos)), suyos[0]
    if aqui and a["obra_id"] != aqui["obra_id"]:
        inicio = f"En {aqui['nombre']} no tengo {'decisiones para ti' if que == 'decisiones' else 'avisos de ' + que}. {inicio}"
    partes = [f"En {o}: " + " ".join(_hablado(_punto(x["titulo"])) for x in suyos if x["obra"] == o) for o in obras]
    return inicio + " ".join(partes) + f" {'Partiría por la primera' if len(suyos) > 1 else 'Qué hacer'}: {_minuscula(_hablado(_punto(a['texto'])))}", tarjeta_aviso(a), a


def falta_en_otra(avisos, obra_id):
    """La obra a la que le falta caja, si no es esta. Sale de su aviso; vacío si no hay."""
    a = next((a for a in avisos if a["clave"].startswith("caja/") and a["estado"] != "resuelto"), None)
    if a is None or any(x["obra_id"] == obra_id and x["clave"].startswith("caja/") and x["estado"] != "resuelto" for x in avisos):
        return ""  # la tiene esta misma, o ninguna
    return f"La que tiene el problema es {a['obra']}: {_hablado(_punto(_minuscula(a['titulo'].split(': ', 1)[-1])))}"


def solo_la_caja(f, obra, aparte=""):
    """Hasta cuándo aguanta y cuánto falta, sin la comparación completa. `aparte`: lo que pasa en otra obra."""
    falta = -f["opciones"][0]["caja_minima_clp"]
    if len(f["opciones"]) == 1:
        return f"En {obra} {'no veo falta de caja' if aparte else 'la plata alcanza'}. {aguanta(f)} {aparte}".strip(), {"tipo": "financiamiento", "datos": f}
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
    temas = [k for k in MACRO if k in pregunta]
    if not temas and any(not re.fullmatch(GENERAL, p) for p in re.findall(r"\w+", pregunta)):
        return "Eso no lo encontré en los informes de la Cámara que leí. Tengo materiales, sueldos, ventas, viviendas e inversión.", None
    ids = [i for k in [k for k in temas if k in ("material", "sueldo")] or temas[:1] for i in MACRO[k]] or MACRO_GENERAL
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


def depende_del_pago(a):
    return a["clave"].startswith(("caja/", "financiamiento/", "meta/"))


def plazo_viejo(a, avisos, plazo):
    """Los días que avisaron después de calcular este aviso, o None si está al día."""
    if not plazo or not plazo["actualizado"]:
        return None
    if a["clave"].startswith("meta/"):  # junta varios temas: vale lo que diga el de la caja
        a = next((x for x in avisos if (x["obra_id"], x["clave"]) == (a["obra_id"], "caja/falta")), a)
    dicho = re.search(r"\bavisan (\d+)", a["titulo"])
    al_dia = int(dicho[1]) == plazo["dias_avisados"] if dicho else a["datos_al"] and datetime.fromisoformat(a["datos_al"]) >= datetime.fromisoformat(plazo["actualizado"])
    return None if al_dia else plazo["dias_avisados"]


def correo_de(a):
    """El correo en que se apoya el aviso, con su fecha: «correo de la inmobiliaria del 19-12-2026». None si no hay."""
    m = re.search(r"\bcorreo de [^,;(]*? del \d{2}-\d{2}-\d{4}", a.get("respaldo") or "", re.I)
    return m and _minuscula(m[0])


def pedir_confirmacion(a, decision, motivo="", probado=None, correo=None):
    """`probado`: supuestos que el gerente preguntó antes. Se aprueba el aviso, no esa prueba, y se dice."""
    que = "aprobar" if decision == "aprobado" else "rechazar"
    prueba = f"Lo que probamos {_minuscula(_supuesto(probado))} no cambia el aviso. " if probado else ""
    por_que = f"Tu motivo: «{motivo.strip(' .')}». " if motivo else ""
    dato = f"Se basa en el {correo}, que nadie ha confirmado. Si dices sí, confirmas ese dato y apruebas. " if correo else ""
    ofrece = oferta(a) if decision == "aprobado" else None
    listo = " y te dejo borradores para revisar" if decision == "aprobado" and es_financiamiento(a) else ""
    return f"Vas a {que} esto en {a['obra']}. {_hablado(_punto(a['texto']))} {prueba}{por_que}Queda registrado a tu nombre de gerente general{listo}; {f"no se paga nada. {ofrece}." if ofrece else "no se envía ni se paga nada."} {dato}¿Confirmas?", \
        tarjeta_aviso(a, confirmar=decision, motivo_rechazo=motivo, **({"correo": True} if ofrece else {}))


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
