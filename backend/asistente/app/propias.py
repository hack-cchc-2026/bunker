"""Cuándo una frase pide el ejemplo propio de un puente, un hospital, un colegio o un galpón. Lista cerrada: antes y después de la palabra solo cabe lo que está aquí.

Es la misma regla de la página del 3D (pantalla/obra3d-pedido.js): las pruebas comparan las dos tablas y les pasan las mismas frases.
"""
import re
import unicodedata

LARGO = 160
MAX_NUMEROS = 8  # con más, las reglas largas pueden tardar minutos: no es un pedido
REGLA = {
    "palabra": r"\b(puentes?|hospital(?:es)?|clinicas?|colegios?|escuelas?|liceos?|galpon(?:es)?|pasarelas?|viaductos?|consultorios?|cesfam|jardin(?:es)? infantil(?:es)?|jardin|bodegas?|fabricas?|industrias?)\b",
    "numero": r"^(?:tarde|atrasad[oa]|\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)$",
    "antes": r"^(?:(?:(?:(?:y|si|que|pasa|pasaria|pero|cuando|donde|con|el|la|me|nos|se|cliente|mandante|inmobiliaria|pag[a-z]*|cobr[a-z]*|demor[a-z]*|atras[a-z]*|tard[a-z]*|plazo|de) )*(?:al contado|de inmediato|tarde|atrasad[oa]|con atraso|(?:(?:a|en|de) )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:dias?|semanas?|mes(?:es)?)(?: y medio)?(?: (?:de pago|plazo|en pag[a-z]+))?)|en (?:3|tres) d|por favor|(?:edificio|torre) (?:de|para)|(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))*|y|o|ahora|mejor|pero|entonces|alba|oye|hola|bueno|ok|con|para|en|de|a|si|me|nos|se|es|son|sea|fuera|fueran|fuese|como|que|tal|pasa|pasaria|ve|ven|veria|verian|seria|serian|queda|quedaria|quedarian|quiero|quisiera|queremos|necesito|necesitamos|ver|veamos|hacer|hago|hacemos|hiciera|hicieramos|haz|hazme|haznos|tuviera|prob[a-z]+|prueb[a-z]+|simul[a-z]+|muestr[a-z]+|mostr[a-z]+|dibuj[a-z]+|imagin[a-z]+|constru[a-z]+|pued[a-z]+|podemos|podrias|dejame|dejanos|vamos|funciona|sirve|resulta|ejemplo|proyecto|obra|unos|unas|otro|otra|el|la|los|las|nuev[oa]s?|gran|grande|pequen[oa]s?|modern[oa]s?|tambien) )*$",
    "despues": r"^(?: (?:(?:(?:y|si|que|pasa|pasaria|pero|cuando|donde|con|el|la|me|nos|se|cliente|mandante|inmobiliaria|pag[a-z]*|cobr[a-z]*|demor[a-z]*|atras[a-z]*|tard[a-z]*|plazo|de) )*(?:al contado|de inmediato|tarde|atrasad[oa]|con atraso|(?:(?:a|en|de) )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:dias?|semanas?|mes(?:es)?)(?: y medio)?(?: (?:de pago|plazo|en pag[a-z]+))?)|en (?:3|tres) d|(?:(?:y|si|que|con|me|nos|el|de|pag[a-z]*|cobr[a-z]*|plazo) )*a (?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))*$|(?:(?:de|con|y) )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:metros?(?: cuadrados)?|mts?2?|m2?|pisos?|niveles|nivel|plantas?|tramos?|kilometros?|km|salas?|camas?|alumnos|pabellones)(?: (?:de )?(?:largo|ancho|construidos))?|(?:(?:que|y|con|un|por|de|cuesta|vale|costo|presupuesto|valor) )*(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:uf|pesos|dolares|millones)(?: de (?:pesos|dolares))?|por favor|gracias|alba|ahora|tambien|entonces|nuev[oa]s?|pequen[oa]s?|chic[oa]s?|grandes?|modern[oa]s?|como (?:seria|quedaria|se veria)|USO))*$",
    "nada_antes": r"\b(?:credito|prestamo|linea|financiamiento|feriado|dia|calle|avenida|pasaje|sector|comuna|contrato|correo|factura|boleta|lo|paga|pagara|debe)s?(?: (?:de|del|al|a|el|la|las|los|un|una))* $|\ben (?:el|la|los|las) $",
    "cliente": r"(?:^(?!u(?:n|na) [a-z]+ (?:(?:me|nos) pagan\b|pago a\b))|\b(?:que|si) )(?:un|una|el|la|los|las) (?:puentes?|hospital(?:es)?|clinicas?|colegios?|escuelas?|liceos?|galpon(?:es)?|pasarelas?|viaductos?|consultorios?|cesfam|jardin(?:es)? infantil(?:es)?|jardin|bodegas?|fabricas?|industrias?) (?:(?:no|me|nos|se|lo) )*(?:pag|deb|demor|tard|atras|cobr|pidio factura)[a-z]*",
    "sueltas": r"^(?:bodega|fabrica|industria|jardin)$",
    "clase": r"^ (?:veterinari[oa]s?|dental(?:es)?|estetic[oa]s?|peatonal(?:es)?|colgantes?|atirantad[oa]s?|ferroviari[oa]s?|agricolas?|frigorific[oa]s?|de madera)\b",
    "publica": r"\b(?:public[oa]s?|municipal(?:es)?|municipalidad|municipio|minister[a-z]+|minvu|mop|serviu|junji|ejercito|armada|carabineros|gendarmeria|fuerza aerea|estatal(?:es)?|fiscal(?:es)?|del estado|gobierno|regional(?:es)?|concesion[a-z]*)\b",
    "nombre": r" [A-Z][a-z]{2,}",
    "esa_misma": r"\b(?:el|la|los|las) $",
    "cola_libre": r"^(?: (?:a|con|como|cuando|donde|para|pero|por|que|se|me|si|sin|y)\b|$)",
    "nada_despues": r"^ (?:alto|grua|termico|financier[oa]|(?:de )?(?:financiamiento|plata|caja|credito|ingenieros|arquitectos|constructores|abogados|profesores)|(?:con|entre) (?:el|la|mi|un|una) (?:banco|inmobiliaria|cliente|mandante|factoring))\b",
    "vecino": r"\b(?:frente|al lado|cerca|junto|detras)(?: (?:a|al|de|del))+(?: (?:un|una|el|la|los|las))? [a-z]+",
    "otra": r"\b(edificio|torre|rascacielos|departamento|depto|oficina|casa|vivienda|condominio|conjunto|villa|loteo|cabana|parcela|barrio|hotel|mall|centro comercial|supermercado|universidad|iglesia|gimnasio|estadio|tunel|camino|carretera|autopista|represa|parque|plaza|cancha|piscina|estacionamiento)(?:s|es)?\b",
    "suma": r" (?:y|e|mas|con) (?:(?:otro|otra|(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))*) )(?:nuev[oa]s? )?(puentes?|hospital(?:es)?|clinicas?|colegios?|escuelas?|liceos?|galpon(?:es)?|pasarelas?|viaductos?|consultorios?|cesfam|jardin(?:es)? infantil(?:es)?|jardin|bodegas?|fabricas?|industrias?|edificios?|torres?|rascacielos|departamento|depto|oficina|casas?|vivienda|condominio|conjunto|villa|loteo|cabana|parcela|barrio|hotel|mall|centro comercial|supermercado|universidad|iglesia|gimnasio|estadio|tunel|camino|carretera|autopista|represa|parque|plaza|cancha|piscina|estacionamiento)(?: (?:de|con) (?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:pisos|niveles|casas|viviendas|metros))?(?= |$)",
}
USO = {
    "puente": r"privad[oa]s?|(?:(?:de|para) acceso(?: (?:a|al|de|para|en))?|de|para|en)(?: (?:un|el))? (?:nuevo )?(?:loteo|condominio)(?: privado)?(?: (?:de|con) (?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:casas|viviendas))?|(?:de|para) acceso",
    "hospital": r"privad[oa]s?|particular(?:es)?",
    "colegio": r"privad[oa]s?|particular(?:es)?",
    "galpon": r"industrial(?:es)?|privad[oa]s?|particular(?:es)?",
}
NOMBRES = {"puente": "el puente", "hospital": "el hospital", "clinica": "la clínica", "colegio": "el colegio", "escuela": "la escuela", "liceo": "el liceo", "galpon": "el galpón", "pasarela": "la pasarela", "viaducto": "el viaducto", "consultorio": "el consultorio", "cesfam": "el consultorio", "jardin": "el jardín infantil", "bodega": "la bodega", "fabrica": "la fábrica", "industria": "la industria", "edificio": "el edificio", "torre": "la torre", "rascacielos": "el rascacielos", "departamento": "los departamentos", "depto": "los departamentos", "oficina": "las oficinas", "casa": "las casas", "vivienda": "las viviendas", "condominio": "el condominio", "conjunto": "el conjunto", "villa": "la villa", "loteo": "el loteo", "cabana": "las cabañas", "parcela": "las parcelas", "barrio": "el barrio", "hotel": "el hotel", "mall": "el mall", "centro comercial": "el centro comercial", "supermercado": "el supermercado", "universidad": "la universidad", "iglesia": "la iglesia", "gimnasio": "el gimnasio", "estadio": "el estadio", "tunel": "el túnel", "camino": "el camino", "carretera": "la carretera", "autopista": "la autopista", "represa": "la represa", "parque": "el parque", "plaza": "la plaza", "cancha": "la cancha", "piscina": "la piscina", "estacionamiento": "el estacionamiento"}
OBRA_DE = {"puente": "puente", "hospital": "hospital", "clinica": "hospital", "colegio": "colegio", "escuela": "colegio", "liceo": "colegio", "galpon": "galpon", "pasarela": "puente", "viaducto": "puente", "consultorio": "hospital", "cesfam": "hospital", "jardin": "colegio", "bodega": "galpon", "fabrica": "galpon", "industria": "galpon"}
EJEMPLOS = {"puente": "un puente de acceso a un loteo, obra privada", "hospital": "un hospital privado", "colegio": "un colegio particular", "galpon": "un galpón industrial, obra privada"}


def _raiz(palabra):
    return next(k for k in NOMBRES if palabra.startswith(k))


def cual(frase):
    """None si no nombra ninguna. `que`: «propia», se abre el ejemplo; y `libre` si dijo algo más que no se entiende; «ese», pide uno con nombre o público; «otra», manda la obra que nombró antes."""
    # Las mayúsculas sirven para ver un nombre propio, pero no las que abren una oración.
    t = re.sub(r"(^|[.?!¿¡:;]\s*)([A-ZÁÉÍÓÚÑ])", lambda m: m[1] + m[2].lower(), frase[:LARGO])
    t = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", t)).replace("²", "2")
    con_mayusculas = re.sub(r"(\d)([A-Za-z])", r"\1 \2", re.sub(r"[^A-Za-z0-9%]+", " ", re.sub(r"(\d)\.(?=\d{3}(?!\d))", r"\1", t))).strip()
    if sum(re.search(REGLA["numero"], x) is not None for x in con_mayusculas.lower().split()) > MAX_NUMEROS:
        return None
    t = re.sub(REGLA["vecino"], "", con_mayusculas.lower()).strip()  # el vecino no es la obra

    def halla(x):
        return next((m for m in re.finditer(REGLA["palabra"], x) if not re.search(REGLA["nada_antes"], x[:m.start()]) and not re.search(REGLA["nada_despues"], x[m.end():])), None)

    def cabe(x, m):
        return re.search(REGLA["antes"], x[:m.start()]) and re.search(REGLA["despues"].replace("USO", USO[obra]), x[m.end():])

    if re.search(REGLA["cliente"], t) or not (m := halla(t)):  # «que un hospital me paga a 90 días»: es el cliente
        return None
    palabra = _raiz(m[1])
    obra = OBRA_DE[palabra]
    base = {"palabra": palabra, "obra": obra, "fuera": None, "clase": False, "libre": False}
    if cabe(t, m):
        return {**base, "que": "propia"}
    otra, suma = re.search(REGLA["otra"], t), re.search(REGLA["suma"], t)
    if otra and otra.start() < m.start():
        return {**base, "que": "otra", "fuera": palabra if suma and _raiz(suma[1]) == palabra else None}
    if suma and suma.start() >= m.start():
        resto = t[:suma.start()] + t[suma.end():]
        if (n := halla(resto)) and cabe(resto, n):
            return {**base, "que": "propia", "fuera": _raiz(suma[1])}
    if re.search(REGLA["sueltas"], palabra):
        return None
    sigue, dicha, fuera = t[m.end():], halla(con_mayusculas.lower()), _raiz(suma[1]) if suma and suma.start() >= m.start() else None
    if dicha is None:  # solo la nombró para decir dónde queda
        return None
    if re.search(REGLA["publica"], t) or re.search(REGLA["nombre"], con_mayusculas[dicha.end():]) or (re.search(REGLA["esa_misma"], t[:m.start()]) and not re.search(REGLA["cola_libre"], sigue)):
        return {**base, "que": "ese", "fuera": fuera}
    return {**base, "que": "propia", "fuera": fuera, "libre": True, "clase": re.search(REGLA["clase"], sigue) is not None}


def no_simulo(c):
    return f"No simulo {re.sub('^la', 'esa', re.sub('^el', 'ese', NOMBRES[c['palabra']]))}. Te muestro un ejemplo inventado: {EJEMPLOS[c['obra']]}."


def deja_fuera(c):
    return f" Dejé fuera {NOMBRES[c['fuera']]}." if c["fuera"] else ""
