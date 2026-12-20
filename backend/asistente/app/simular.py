"""«Simula un edificio de 10 pisos», «¿cómo sería con 40 casas?»: abre la simulación en 3D con datos inventados. Solo reglas, sin modelo y sin consultar a nadie.

Alba no interpreta tamaños ni da cifras: entrega la frase, y la página del 3D elige lo más parecido y lo explica. Las obras del gerente ganan siempre: ante la duda no es una simulación.
"""
import re
import unicodedata

from . import propias
from .entender import CON_NOMBRE, DECENAS, LUGAR, NUM, es_orden, normal

LARGO = 160
AVISA = "Te abro una simulación con datos inventados. No es una de tus obras."
PARECIDO = "Te muestro lo más parecido que tengo."
PARECIDA = " Es lo más parecido que tengo."
PROPIA = {"puente": "El ejemplo es un puente inventado, de acceso a un loteo privado.", "hospital": "El ejemplo es un hospital inventado, de una clínica privada.",
          "colegio": "El ejemplo es un colegio inventado, particular.", "galpon": "El ejemplo es un galpón inventado, de una empresa industrial privada."}
EJEMPLO = "Ese es un ejemplo de la simulación, con datos inventados. No es una de tus obras."
PISOS_T3 = r"(?:14|catorce)"  # «el edificio de 14 pisos» es el Edificio T3, no un ejemplo

VIVIENDA = (r"(?:edificios?|torres?|rascacielos|departamentos?|deptos?|casas?|casitas?|viviendas?|condominios?|conjuntos?|villas?|barrios?|poblacion|cabanas?|duplex|lofts?|mansion(?:es)?|blocks?|loteos?"
            r"|urbanizacion|parcelas?|chalets?|palafitos?|multifamily)")
OTRA = (r"(?:lineas? de metro|tranvias?|teleferico|hospital(?:es)?|clinicas?|consultorios?|cesfam|puentes?|pasarelas?|tunel(?:es)?|viaductos?|carreteras?|autopistas?|caminos?|rutas?|colegios?|escuelas?|jardin(?:es)? infantil(?:es)?|liceos?|universidad(?:es)?"
        r"|campus|hotel(?:es)?|hostal(?:es)?|malls?|centros? (?:comercial|medico|deportivo|cultural|civico|de salud|de datos|de distribucion)(?:es)?|strip center|supermercados?|tiendas?|locales|restaurantes?|galpon(?:es)?|bodegas?"
        r"|fabricas?|plantas?|industrias?|oficinas|estadios?|gimnasios?|piscinas?|canchas?|iglesias?|templos?|carcel(?:es)?|aeropuertos?|terminal(?:es)?|estacion(?:es)?|metro|muelles?|puertos?|represas?|embalses?|canal(?:es)?"
        r"|parques?|plazas?|museos?|teatros?|cines?|bibliotecas?|estacionamientos?|casinos?|data centers?|comisarias?|cuartel(?:es)?|asilos?|residencias?|invernaderos?|silos?)")
CON_MODELO = ("puente", "hospital", "clinica", "colegio", "escuela", "liceo", "galpon")  # tienen su propia simulación: no son «lo más parecido»
TIPO = rf"(?:{VIVIENDA}|{OTRA})\b(?! (?:{LUGAR})\b)"
PISOS, CASAS = NUM + r" (?:pisos?|niveles)\b", NUM + r" (?:casas?|viviendas?)\b"
DIAS = NUM + r" (?:dias?|semanas?|quincenas?|mes(?:es)?)\b"
EN_3D = r"\ben (?:3 ?-?d|tres d)\b"
SIMULA = r"\b(?:simul(?:a|ar|as|es|ame|anos|arme|arnos|emos)|(?:una|otra) simulacion)\b"
MUESTRA = (r"\b(?:quiero|quisiera|queremos|necesito|necesitamos|m(?:ue|o)stra(?:r|s|me|nos|rme|rnos)?|muestres|(?:puedo|podemos|dejame|dejanos|vamos a) (?:ver|probar|construir|hacer)|veamos|prob(?:ar|emos)|prueba|dibuja\w*|imagina\w*|construye\w*|hazme|haznos)\b")
SUPONE = r"\b(?:si (?:fuera|fueran|fuese|fuesen|es|son|hago|hacemos|hiciera|hicieramos|construyo|construimos|construyera|tuviera|probamos|pruebo)|(?:como|que tal) (?:seria|serian|se veria|se verian|quedaria|quedarian|saldria)|que tal|que pasa(?:ria)? (?:si|con)|(?:se puede|puedes|funciona|sirve|resulta) (?:con|para))\b"
# Entre el verbo y la obra solo caben estas palabras: en «muéstrame el contrato del edificio de 10 pisos» pide otra cosa.
# (?>…): cada palabra se lee de una sola manera, así una frase rara no demora.
PASO = (r"(?:,? (?>(?:" + EN_3D[2:] + r"|" + NUM + r"|me|nos|unos|unas|otro|otra|de|con|en|como|que|probar|construir|hacer|queda|quedan|quedaria|quedarian|se|ve|ven|veria|verian|seria|serian|si|fuera|fueran|proyecto|obra|construccion|la construccion|nuev[oa]s?|gran|grande"
        r"|pequen[oa]s?|modern[oa]s?|por favor|alba|ahora|tambien|mejor|simular|ver)\b))*,? ")
NUEVA = rf"(?:\b(?:un|una|unos|unas|otro|otra|{NUM}) (?:(?:nuev|modern|pequen)[oa]s? |gran )?{TIPO}|^{TIPO}|{PISOS}|{CASAS})"
OTRA_COSA = r"\bfactoring\b|\bbanc\w+|\bfinanci|\blinea\b|\bcredito\b|\bcaja propia\b|%|por ciento|\bcontrato|\bcorreo|\bborrador|\bcuant\w+ (?!.*\bfalt)|\bventas?\b"
NO_ES_OBRA = (r"(?:atraso|retraso|demora|pagos?|escenario|caso|alza|aumento|baja|cambio|prestamo|adelanto|anticipo|rescate|flujo|mes|ano|plazo|dia|semana|costo|sobrecosto|gasto|descuento|tasa|cobro|multa|quiebra|aviso|alerta"
              r"|problema|situacion|crisis|inflacion|estado|adicional|comparacion|calculo|decision|respuesta|reunion|llamada|paro|huelga|lluvia|accidente|simulacion|poco|rato|interes|peor|mejor|retencion|falla|perdida"
              r"|ingreso|egreso|material\w*|proveedor\w*|subcontrat\w*|contratista|cliente|trabajador\w*|grafico|informe|dato|resumen|tabla|planilla|documento|cotizacion|salida|cosa|opcion)")
ARTICULO = r"(?:el|del|al|la|las|los)"
CON_TAMANO = rf"(?:(?:edificio|torre|condominio|conjunto)(?: de (?!{NUM})\w+)? (?:de|con) (?!{PISOS_T3} pisos)(?:{PISOS}|{CASAS})|{CASAS})"
PREGUNTA_POR = rf"(?:\bcomo (?:va|van|vamos|esta|estan|anda|andan|sigue|siguen|quedo|quedaron)|\bque (?:pasa|paso|hay) con|{MUESTRA}|{SIMULA})(?: en| con)? {ARTICULO} {CON_TAMANO}"
# Para seguir la simulación anterior, toda la frase tiene que caber aquí: «¿y a 60 días en mi obra?» ya habla de otra cosa.
SIGUE = (r"(?:y|e|o|ok|ahora|mejor|pero|entonces|bueno|alba|por|favor|si|me|nos|pag\w+|con|de|a|en|un|una|unos|unas|uno|otro|otra|que|tal|pasa|pasaria|como|seria|serian|queda|quedaria|fuera|fueran|fuese|son|sean|sea|es|se|lo|cambial[oa]|cambia"
         r"|hazl[oa]|haz|ponl[ea]|pon|prueba|probemos|probar|quiero|ver|veamos|muestra\w*|simula\w*|puede|solo|tambien|nuev[oa]s?)")


def _recta(frase):
    """Sin tildes ni mayúsculas y con el mismo largo, para poder cambiar la frase original en el mismo lugar."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] or " " for c in frase)


def _corta(frase, largo=LARGO):
    """Nunca parte una palabra ni un número: «90 días» no puede llegar como «9»."""
    frase = " ".join(frase.split())
    return frase if len(frase) <= largo else frase[:largo + 1].rsplit(" ", 1)[0][:largo]


def _es_suya(texto):
    """Nombra una obra por su nombre: «Edificio Norte», «la obra Los Aromos», «el T3». «Un Hotel Moderno» no es un nombre."""
    t = normal(texto)
    nombres = [m for p in CON_NOMBRE for m in re.finditer(p, texto) if not re.search(r"\b(un|una|unos|unas|otro|otra) $", normal(texto[:m.start()]) + " ")]
    return bool(nombres) or re.search(rf"\b(?:{VIVIENDA}|{OTRA}) (?:{LUGAR})\b|\bt\d{{1,2}}\b", t) is not None


def _pide(t):
    """Una obra que no existe todavía: un verbo y, pegado, un tipo o un tamaño."""
    if re.search(rf"(?:{SIMULA}|{MUESTRA}|{SUPONE}){PASO}(?:{TIPO}|{PISOS}|{CASAS})", t):
        return True
    if re.search(OTRA_COSA, t):  # «simula factoring al 2 % en un edificio de 10 pisos» prueba una tasa
        return False
    if re.match(rf"(?:(?:y|pero|ahora|mejor|entonces|alba|con|para|en|de),? )*(?:(?:un|una|otro|otra|{NUM}) (?:(?:nuev|modern|pequen)[oa]s? |gran )?{TIPO}|{TIPO} (?:de (?:oficinas|departamentos|deptos) )?(?:de|con) {PISOS}|{CASAS})", t):  # «un hospital», «edificio de 10 pisos», sin verbo
        return True
    if re.search(rf"{SIMULA} (?:el|la) (?!mall|bodega){OTRA}", t):  # «simula el hospital de Temuco»
        return True
    if re.search(rf"(?:{SIMULA}|{SUPONE}|\by si\b|\bfalta(?:ria)?\b).*{NUEVA}|{NUEVA}.*{EN_3D}", t) and not re.search(rf"\b(?:{ARTICULO}|mis?|nuestr[oa]s?|es[ea]s?|est[ea]s?) (?:{TIPO}|{CASAS})", t):
        return True
    return re.search(rf"{SIMULA} (?:un|una) (?:(?:nuev|modern|pequen)[oa] |gran )?(?!{NO_ES_OBRA}\b)[a-z]{{4,}}|\b(?:un|una) (?!{NO_ES_OBRA}\b)[a-z]{{4,}}.*{EN_3D}", t) is not None


def _junta(antes, ahora):
    """«¿Y a 60 días?» después de «simula 24 casas si me pagan a 90 días» → «simula 24 casas si me pagan a 60 días». Lo nuevo reemplaza; lo demás se conserva."""
    a, limpia = _recta(ahora), lambda x: x.strip(" ¿?¡!.,;:")
    plazo = re.search(DIAS, a) or re.search(r"(?<=\ba )(?:\d{2,3}|" + "|".join(DECENAS) + r")(?=\W*$)", a)
    plazo = plazo and (ahora[plazo.start():plazo.end()] + ("" if re.search(DIAS, a) else " días"))
    pisos = (m := re.search(PISOS, a)) and ahora[m.start():m.end()]
    if re.search(rf"(?<!\bel )(?<!\bla )(?<!\blas )(?<!\blos )(?:{TIPO})|{CASAS}", a):  # otra obra: solo se conserva el plazo
        viejo = re.search(DIAS, _recta(antes))
        base, cambios = limpia(ahora), () if plazo or not viejo else ((DIAS, antes[viejo.start():viejo.end()], ", con pago a "),)
    else:
        base, cambios = limpia(antes), ((PISOS, pisos, " de "), (DIAS, plazo, ", con pago a "))
    for patron, nuevo, une in cambios:
        if nuevo and (m := re.search(patron, _recta(base))):
            base = base[:m.start()] + nuevo + base[m.end():]
        elif nuevo:
            base = _corta(base, LARGO - len(une + nuevo)).rstrip(" ,") + une + nuevo
    return _corta(base)


def _sigue(t):
    """Solo cambia algo de la simulación que se acaba de abrir."""
    t = re.sub(r"\b(?:el|la|las|los) (?:edificio|torre|casas|conjunto|condominio)\b ?", "", t)  # «¿y si el edificio fuera de 20 pisos?»: el que se simuló
    nuevo = rf"{DIAS}|{PISOS}|{CASAS}|{TIPO}|\ba (?:\d{{2,3}}|{'|'.join(DECENAS)})$"
    return re.search(nuevo, t) is not None and re.fullmatch(rf"(?:(?>(?:{nuevo}|{EN_3D}|{SIGUE})\b)(?:,? |$))+", t) is not None


def pedido(texto, antes=None):
    """(qué contestar, tarjeta), o None si no pide una simulación. `antes`: la frase de la simulación que se acaba de abrir, si fue lo último que dijo Alba."""
    frase = _corta(texto)
    t = normal(frase)
    # Si el cliente es quien paga, no abrir una obra ficticia por el artículo «un».
    if re.match(propias.REGLA["cliente"], t):
        return None
    if es_orden(texto) or _es_suya(texto) or re.search(r"\bno (?:me |nos )?(?:simul|muestr)", t):
        return None
    if antes and _sigue(t) and (re.match(r"(?:y|ahora|mejor|pero)\b", t) or not _pide(t)):
        frase, dice = _junta(antes, texto), AVISA
    elif _pide(t):
        dice = AVISA
    elif re.search(PREGUNTA_POR, t):
        dice = EJEMPLO
    else:
        return None
    t = normal(frase)
    tipo = re.search(rf"\b(?:({VIVIENDA})|{OTRA})\b", t)  # manda el primero: «un edificio frente a un hospital» es un edificio
    c, tarjeta = propias.cual(frase), {"tipo": "simulacion", "datos": {"frase": frase}}
    if dice == AVISA and c and c["palabra"] in CON_MODELO and c["que"] in ("propia", "ese"):
        return (f"{AVISA} {PROPIA[c['obra']]}{PARECIDA if c['clase'] else ''}{propias.deja_fuera(c)}" if c["que"] == "propia" else propias.no_simulo(c) + propias.deja_fuera(c)), tarjeta
    parecida = dice == AVISA and not (tipo[1] if tipo else re.search(PISOS, t))
    return f"{dice} {PARECIDO}" if parecida else dice, tarjeta


def contestar(alba, texto, visto=None):
    """Se contesta antes que todo lo demás y sin tocar la obra de la que se habla. Lo que esperaba un «sí» se suelta, y se dice."""
    previo = next((m for m in alba.m.mensajes(alba.tenant, ultimos=2) if m["de"] == "asistente"), None)
    sigue = previo and (visto is None or visto == previo["id"]) and (previo["tarjeta"] or {}).get("tipo") == "simulacion"
    if (r := pedido(texto, previo["tarjeta"]["datos"]["frase"] if sigue else None)) is None:
        return None
    alba.paso = {"como": "reglas", "tema": "simulacion"}
    esperaba, alba.e["pendiente"] = alba.e["pendiente"], None  # un «sí» después de ver otra obra no aprueba nada
    return (f"No registré nada de lo anterior. {r[0]}" if esperaba else r[0]), r[1]
