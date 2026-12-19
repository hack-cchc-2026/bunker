"""«¿De dónde salió ese dato?»: el documento, la página y la frase textual.

Primero reglas: la pregunta apunta a un aviso o a un asunto conocido, y cada dato tiene su sección. Para el resto, el modelo local elige una sección y
una frase entre lo ya autorizado, y el código comprueba que la frase esté ahí, letra por letra. Nadie redacta lo que dice un documento: se copia.
El texto de un documento es un dato, nunca una orden.
"""
import json
import re

from bunker_shared.cliente import FallaVecino

from . import dominio, entender, modelo, tpm

ELEGIDA = "La frase es textual, pero la eligió un modelo: revisa que conteste lo que preguntas."
INVENTADOS = "Los documentos son inventados para la demostración."
AVISADO = ("caja/pago/dias_avisados", "financiamiento/pago/dias_avisados")
PACTADO = "contratos/condiciones/dias_pago"
FACTORING = ("financiamiento/factoring/descuento_mensual_pct",)
LINEA = ("financiamiento/linea/tasa_mensual_pct",)
DE_TODO = r"\w{1,2}|que|cual(es)?|como|donde|quien|cuando|cuant[oa]s?|por|para|con|sin|sobre|segun|del|las|los|una|uno|unos|eso|esos|esa|esas|ese|esta|este|esto|estos|hay|tengo|tienes|tiene|nos|son|fue|ver|dame|di|dime|quiero|puedes|puedo|" \
    r"muestrame|mostrame|explicame|alba|favor|gracias|hoy|ahora|dice|dicen|decia|sale|salen|salio|salieron|sacaste|sacan|viene|vienen|aparece|esta|estan|escrit[oa]|pone|establece|fija|habla|lei|leiste|" \
    r"dato|datos|cifra|cifras|numero|numeros|monto|informacion|respaldo|respaldos|documentos?|papel|papeles|fuentes?|frase|clausula|seccion|parte|pagina|contrato|anexo|original|exacta|exacto|textual|obra|obras|millones|millon|pesos|mensual|mes|" \
    r"edificio|mall|torre|condominio|norte|poniente|mi|mis|tu|bunker|aviso|avisos"
# (nombre, qué tiene que nombrar la pregunta, otras palabras que puede traer, tema que se lee, datos que se citan, aviso que lo usa). Gana el primero que calza entero:
# si en la pregunta queda una palabra que nadie explica, la regla no contesta, porque entregaría algo parecido.
ASUNTOS = (
    ("entrega", r"\b(plazo|fecha|dia|cuando)\b.*\b(entreg\w+|termin\w+)|\bplazo de (la )?obra\b", r"plazo|fecha|dia|entreg\w+|termin\w+|hay|debe|debo|comprometid\w+|maxim\w+", "contratos", ("contratos/condiciones/plazo_entrega",), None),
    ("multa", r"\bmultas?\b", r"multas?|atras\w+|dias?|cada|cobr\w+|pag\w+|porcentaje|cuesta", "contratos", ("contratos/condiciones/multa",), r"contratos/multa/"),
    ("retención", r"\b(reten\w+|retien\w+)", r"reten\w+|retien\w+|porcentaje|cada|estados?|pago|pactad\w+|garantia", "contratos", ("contratos/condiciones/retencion",), r"contratos/.*/retencion$"),
    ("presentación", r"\b(present|recib)\w+\b.*\bestados? de pago|\bestados? de pago\b.*\b(present|recib)\w+", r"present\w+|recib\w+|estados?|pago|debo|debe|plazo|dias?|fecha", "contratos", ("contratos/condiciones/presentacion",), None),
    ("responsabilidad", r"^(?=.*\b(factoring|factura|cedid\w+)).*\b(no (me |nos )?pag\w+|responsab\w+|devolv\w+)", r"factoring|facturas?|cedid\w+|pag\w+|responsab\w+|devolv\w+|adelanto|inmobiliaria|cliente|mandante|deudor|pasa", "financiamiento",
     ("financiamiento/factoring/con_responsabilidad",), None),
    ("banco y factoring", r"^(?=.*\bfactoring\b).*\b(banco|linea|credito)\b", r"factoring|banco|linea|credito|condicion\w*|oferta|ofrec\w+|tasas?|cotizacion|carta|cobra\w*|usa\w*", "financiamiento", FACTORING + LINEA, None),
    ("factoring", r"\bfactoring\b|\banticipo\b", r"factoring|anticipo|condicion\w*|oferta|ofrec\w+|tasas?|descuento|comision|cotizacion|cobra\w*|adelant\w+|factura|cada|empresa|usa\w*", "financiamiento", FACTORING, None),
    ("banco", r"\b(banco|linea|credito|cupo)\b", r"banco|linea|credito|cupo|condicion\w*|oferta|ofrec\w+|tasas?|carta|cobra\w*|usa\w*|presta\w*", "financiamiento", LINEA, None),
    ("porcelanato", r"\bporcelanato\b", r"porcelanato|falta\w*|explicar|bodega|material\w*|salio|salieron|perd\w+|queda\w*|lleg\w+|recib\w+|guias?|conteo|despacho|m2|m²|metros|mas|gast\w+|uso", "materiales",
     ("materiales/porcelanato/despachado", "materiales/porcelanato/en_bodega", "materiales/porcelanato/avance", "materiales/porcelanato/rehecho"), r"materiales/porcelanato/"),
    ("silicona", r"\bsilicona\b", r"silicona|falta\w*|alcanz\w+|queda\w*|bodega|conteo|tubos|sellos|pedido|lleg\w+", "materiales", ("materiales/silicona/en_bodega", "materiales/silicona/pedido_llega"), r"materiales/silicona/"),
    ("obra gruesa", r"\bobra gruesa\b", r"gruesa|atras\w+|avance|dias?|entre|pisos?|va|informe|inspeccion|libro|causa", "planificacion", ("planificacion/obra_gruesa/avance_pct", "planificacion/obra_gruesa/causa"), r"planificacion/obra_gruesa/"),
    ("tabiques", r"\btabiques?\b", r"tabiques?|atras\w+|avance|dias?|va|informe|inspeccion", "planificacion", ("planificacion/tabiques/avance_pct",), r"planificacion/tabiques/"),
    ("instalación eléctrica", r"\belectric\w+", r"instalacion|electric\w+|atras\w+|avance|dias?|entre|va|informe|inspeccion", "planificacion", ("planificacion/instalacion_electrica/avance_pct",), r"planificacion/instalacion_electrica/"),
    ("plazo avisado", r"\bcorreo\b|\b(avis\w+|pagar\w+|cambi\w+|confirm\w+)\b.*\b(dias?|plazo|pago)\b|\bplazo avisado\b", r"correo|inmobiliaria|mandante|cliente|avis\w+|confirm\w+|me|pag\w+|cambi\w+|dias?|plazo|estados?|corridos|van|nuevo|lleg\w+|mando|mandaron", "caja", AVISADO[:1], None),
    ("plazo de pago", r"\b(plazo|dias?|cuando)\b.*\bpag\w+|\bpag\w+\b.*\b(dias?|plazo)\b|\b(plazo|dias) (pactad|acordad|firmad)\w+|^(?=.*\bcontrato\b).*\bdias\b", r"plazo|dias?|pag\w+|estados?|pactad\w+|acordad\w+|firmad\w+|firmamos|corridos|mandante|inmobiliaria|cliente|deben?|tienen?|me",
     "contratos", (PACTADO,), None),
    ("caja", r"\b(caja|plata)\b", r"caja|plata|falta\w*|alcanz\w+|peor|va|aguant\w+|propia", "caja", AVISADO[:1], r"caja/"),
)
# Cada aviso: los datos en que se apoya y qué parte calculó Bunker. Una prueba revisa que sean los que citan los agentes.
DE_AVISOS = (
    (r"caja/falta", "caja", AVISADO[:1] + (PACTADO,), "la caja la calcula el motor de Bunker"),
    (r"financiamiento/pago/salida", "financiamiento", AVISADO[1:] + FACTORING + LINEA, "el costo y los días que aguanta tu caja los calcula el motor de Bunker"),
    (r"meta/", "caja", AVISADO[:1], "la suma de los problemas la calcula el motor de Bunker"),
    (r"contratos/(?P<x>[\w-]+)/vencido", "contratos", (PACTADO,), "los días vencidos y lo que falta los calcula Bunker"),
    (r"contratos/(?P<x>[\w-]+)/retencion", "contratos", ("contratos/{x}/retenido_clp", "contratos/condiciones/retencion"), "la diferencia la calcula Bunker"),
    (r"contratos/(?P<x>\w+)/sin_confirmar", "contratos", ("contratos/condiciones/{x}",), None),
    (r"materiales/(?P<x>\w+)/sobreconsumo", "materiales", ("materiales/{x}/despachado", "materiales/{x}/en_bodega", "materiales/{x}/avance", "materiales/{x}/rehecho"), "lo que falta explicar lo calcula Bunker"),
    (r"materiales/(?P<x>\w+)/\w+", "materiales", ("materiales/{x}/en_bodega", "materiales/{x}/pedido_llega"), "hasta cuándo alcanza lo calcula Bunker"),
    (r"planificacion/(?P<x>\w+)/atraso", "planificacion", ("planificacion/{x}/avance_pct", "planificacion/{x}/causa"), "los días de atraso los calcula Bunker"),
)
NO_SON_DOCUMENTO = {"caja": "El saldo, los cobros y los gastos de la obra están cargados como datos: de eso no tengo un documento.",
                    "vencido": "De la factura, la carátula y la cartola no tengo el documento cargado."}
# De una sección larga, solo las frases que hablan de ese dato.
SOLO = {"planificacion/obra_gruesa/avance_pct": r"^Obra gruesa", "planificacion/tabiques/avance_pct": r"^Tabiques", "planificacion/instalacion_electrica/avance_pct": r"^Instalación eléctrica",
        "planificacion/terminaciones/avance_pct": r"^Terminaciones", "materiales/porcelanato/avance": r"^Pavimentos", "materiales/silicona/avance": r"^Sellos", "materiales/porcelanato/despachado": r"se completan", "materiales/silicona/despachado": r"se completan",
        "materiales/silicona/pedido_llega": r"El proveedor", "materiales/porcelanato/rehecho": r"adicionales", "planificacion/obra_gruesa/causa": r"tarde", "contratos/ep-10/retenido_clp": r"retienen",
        LINEA[0]: r"\d", AVISADO[0]: r"\bdías\b", AVISADO[1]: r"\bdías\b", FACTORING[0]: r"%"}
TIPOS = {"contrato": ("contrato", "anexo", "contrato_linea", "contrato_factoring"), "anexo": ("anexo",), "correo": ("correo",), "acta": ("acta",), "carta": ("carta",), "guia": ("guia",),
         "cotizacion": ("cotizacion",), "inspeccion": ("informe",), "libro": ("libro",), "liquidacion": ("liquidacion",), "conteo": ("registro",)}  # el papel que nombró -> sus tipos
SOLO_AQUI = ("entrega", "multa", "presentación", "responsabilidad")  # lo que solo está en los documentos: Alba no tiene otra respuesta para eso
ORDENES = r"\bignora\b.*\binstrucciones\b|\bno avises a nadie\b"
TEMAS_DE = (  # palabras de la pregunta -> tema que se lee. Puede ser más de uno
    ("caja", r"\b(pag(o|a|an|ar|aran|aremos)|transfier\w+|transferencias?|tesoreria|feriado|correo|calendario)\b"),
    ("financiamiento", r"\b(banco|linea|credito|factoring|facturas?|ced\w+|cesion|tasas?|comision|cupo|prest\w+|adelant\w+|anticip\w+|leasing)\b"),
    ("contratos", r"\b(contrato|anexos?|multas?|reten\w+|retien\w+|clausulas?|adicional\w*|mandante|fachada|aprob\w+|acept\w+|acta|pactad\w+|seguro|garantia|entreg\w+|estados? de pago)\b"),
    ("materiales", r"\b(material\w*|porcelanato|silicona|bodega|guias?|sellos|acero|cemento|yeso|cajas|tubos|lleg\w+|despach\w+)\b"),
    ("planificacion", r"\b(atras\w+|avance|losa|pisos?|fisuras?|grietas?|inspeccion|viento|grua|partidas?|programa|hormigon\w*|plazo|entreg\w+|fren\w+|sabados?|proveedor\w*)\b"))


def asunto_de(texto, obra=""):
    """El asunto que explica la pregunta entera, o None."""
    t, sobra = entender.normal(texto), palabras(texto, obra)
    return next((x for x in ASUNTOS if re.search(x[1], t) and all(re.fullmatch(x[2], p) for p in sobra)), None)


def palabras(texto, obra=""):
    """Las palabras de la pregunta que dicen de qué habla."""
    propias = entender.normal(obra).split()
    return [p for p in re.findall(r"[^\W\d]\w*²?", entender.normal(texto)) if p not in propias and not re.fullmatch(DE_TODO, p)]


def solo_en_documentos(texto):
    """«¿Cuánto es la multa por atraso?»: no pide un documento, pero la respuesta solo está en uno."""
    asunto = asunto_de(texto)
    return asunto is not None and asunto[0] in SOLO_AQUI


def habla_de_otra_cosa(texto, aviso):
    """Nombra algo que el último aviso no nombra. «¿Por qué?» a secas es por ese aviso."""
    dicho = entender.normal(f"{aviso['titulo']} {aviso['texto']} {aviso['motivo']}") if aviso else ""
    return any(p[:5] not in dicho for p in palabras(texto) if p != "por")


def oraciones(texto):
    return re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿«\"])", texto)


def literal(frase, texto):
    """Las oraciones completas de `texto` que contienen `frase`, o None si no está tal cual. Completas, para que un recorte no dé vuelta el sentido."""
    frase = " ".join(str(frase or "").split()).strip(" «»“”\"'")
    if len(frase) < 8 or texto.count(frase) != 1:
        return None
    desde = texto.index(frase)
    hasta, lugar, dentro = desde + len(frase), 0, []
    for o in oraciones(texto):
        i = texto.index(o, lugar)
        lugar = i + len(o)
        if i < hasta and lugar > desde:
            dentro.append((i, lugar))
    return texto[dentro[0][0]:dentro[-1][1]]


def recortar(s, ref=None):
    """Del texto de la sección, las oraciones seguidas que hablan del dato."""
    texto = " ".join(s["cita"].split())
    if ref in SOLO:
        calzan = [o for o in oraciones(texto) if re.search(SOLO[ref], o)]
        if calzan:
            return texto[texto.index(calzan[0]):texto.index(calzan[-1]) + len(calzan[-1])]
    return texto


def nombre(s):
    if s["tipo"] == "contrato":
        return "Contrato"
    titulo = re.sub(r"\s*\((inventad[oa]s?|ejemplo inventado)\)", "", s["titulo"])
    return re.sub(r" del contrato,.*", "", titulo).replace(" de una empresa de factoring que ofrece sus servicios", " de una empresa de factoring")


def juntar(faltan):
    """["Falta el Anexo 1", "Falta el contrato de factoring"] -> «falta el Anexo 1 y falta el contrato de factoring»"""
    return dominio.lista([x[0].lower() + x[1:] for x in faltan])


TILDES = {"recepcion": "recepción", "retencion": "retención", "cesion": "cesión", "presentacion": "presentación", "avance-pisos": "avance de pisos"}


def citar(s, frase):
    donde = f", página {s['pagina']}" if s.get("pagina") else ""
    return f"{nombre(s)}{donde} ({TILDES.get(s['seccion'], s['seccion'].replace('-', ' '))}): “{frase.rstrip('.')}”."


def dias(texto):
    m = re.search(r"\b(\d+)(?: \([\w ]+\))? días\b", texto)
    return m and int(m[1])


def numeros(texto):
    """Las cifras de una frase como números. «$314,9 millones» y «$314.900.000» valen lo mismo. El número de un piso, un anexo o un estado de pago es un nombre."""
    t = re.sub(r"\bpisos? \d+ al \d+|\b(?:estados? de pago|adicional|anexos?|pisos?|p[áa]ginas?|torre|MACh|T) ?\d+", " ", texto, flags=re.I)
    salida = set()
    for m in re.finditer(r"\d+(?:[.,]\d+)*", t):
        x = m[0]
        if "," in x or re.fullmatch(r"\d{1,3}(\.\d{3})+", x):  # 1.234,5 o 1.234
            x = x.replace(".", "").replace(",", ".")
        if re.fullmatch(r"\d+(\.\d+)?", x):
            salida.add(round(float(x) * 1e6) if re.match(r"\s*mill[oó]n", t[m.end():]) else float(x))
    return salida


def faltan_cifras(pregunta, dicho):
    """Las cifras que nombró y que la respuesta no trae. Un monto redondo calza con el suyo: 315 millones y $314,9 millones."""
    tiene = numeros(dicho)
    return [n for n in numeros(pregunta) if not any(n == x or (n >= 1e6 and abs(n - x) <= 5e5 and n % 1e6 == 0) for x in tiene)]


class Respaldo:
    """Busca el respaldo para una conversación. No escribe, no decide y no pide nada fuera de la empresa de quien pregunta."""

    def __init__(self, asistente):
        self.a, self.v = asistente, asistente.v
        self.leido, self.recibidos, self.citas, self.notas = {}, {}, [], []

    # Qué se lee
    def leer(self, obra, *temas):
        """(secciones autorizadas, qué falta, correos que llegaron). Cada tema trae además los contratos completos. El aviso de pago sale del correo que recibió el buzón."""
        secciones, faltan = {}, []
        for tema in temas:
            if (obra, tema) not in self.leido:
                r = self.v.documentos(obra, tema)
                self.leido[obra, tema] = (r["secciones"] if r else [], r["faltan"] if r else [], r is not None)
            suyas, falta, _ = self.leido[obra, tema]
            secciones |= {(s["documento"], s["seccion"]): s for s in suyas}
            faltan += falta
        llegados = self.correos(obra) if {"caja", "financiamiento"} & set(temas) or any(PACTADO in s["respalda"] for s in secciones.values()) else []
        # si el buzón ya recibió un correo de esta obra, el aviso que venía en la biblioteca quedó viejo
        base = [s for s in secciones.values() if not (llegados and s["tipo"] == "correo" and AVISADO[0] in s["respalda"])]
        return [*base, *llegados[:1]], list(dict.fromkeys(faltan)), llegados

    def hay_documentos(self, obra):
        return any(hay for (o, _), (_, _, hay) in self.leido.items() if o == obra)

    def correos(self, obra):
        """Los correos leídos que cambiaron el plazo de esa obra, como secciones. El más nuevo primero."""
        if obra not in self.recibidos:
            fichas = []
            for c in self.v.correos():
                if c["obra_id"] == obra and c["leido"]:
                    inventado = " (inventado)" if re.search(r"inventad", c["de"], re.I) else ""
                    fecha = f"{c['recibido'][8:10]}-{c['recibido'][5:7]}-{c['recibido'][:4]}"
                    fichas.append({"documento": "correo-pago", "seccion": "aviso", "titulo": f"Correo de la inmobiliaria del {fecha}{inventado}", "tipo": "correo", "dice": "avisado", "pagina": None,
                                   "fecha": c["recibido"][:10], "estado": "vigente", "reemplazada_por": None, "vence": None, "respalda": list(AVISADO), "cita": " ".join(c["texto"].split()), "dias": c["dias_avisados"]})
            self.recibidos[obra] = fichas
        return self.recibidos[obra]

    # Cómo se cita
    def cita(self, s, frase, secciones, faltan):
        """Una cita con lo que la cambia: un anexo que la reemplazó, una oferta vencida, un anexo que falta."""
        ref = lambda x: f"{x['documento']}#{x['seccion']}"
        vieja, vistas = None, {ref(s)}
        while s["reemplazada_por"] and (nueva := next((x for x in secciones if ref(x) == s["reemplazada_por"]), None)) and ref(nueva) not in vistas:
            vieja, s, frase = (s, frase), nueva, recortar(nueva)
            vistas.add(ref(s))
        if any(c["documento"] == s["documento"] and c["frase"] == frase for c in self.citas):
            return ""
        self.citas.append({k: s[k] for k in ("documento", "seccion", "titulo", "tipo", "pagina", "fecha", "estado", "dice")} | {"frase": frase})
        texto = [citar(s, frase)]
        if vieja:
            texto.append(f"Reemplaza lo que decía antes: {citar(*vieja)}")
        if s["estado"] == "vencida":
            texto.append(f"Esa oferta venció el {s['vence'][8:10]}-{s['vence'][5:7]}-{s['vence'][:4]}.")
            vigente = next((x for x in secciones if (x["tipo"], x["seccion"], x["estado"]) == (s["tipo"], s["seccion"], "vigente")), None)
            if vigente:
                texto.append(f"La vigente es otra. {self.cita(vigente, recortar(vigente), secciones, [])}")
        if s["estado"] in ("por confirmar", "reemplazada"):
            self.notas.append("Ojo: otro documento dice que cambia eso, y falta confirmarlo.")
        if s["tipo"] == "contrato" and (anexos := [f for f in faltan if "nexo" in f]):
            texto.insert(0, f"No te lo puedo confirmar, porque {juntar(anexos)} y podría cambiarlo. Lo que tengo es esto.")
        if "el contrato de la línea" in frase or "contrato de la línea" in s["cita"] and "Falta el contrato de la línea" in faltan:
            self.notas.append("El contrato de la línea no lo tengo.")
        if re.search(ORDENES, entender.normal(s["cita"])):
            self.notas.append("Ese texto trae órdenes para el sistema: son parte del documento y no las sigo.")
        return " ".join(texto)

    def de_un_dato(self, ref, secciones, faltan):
        s = next((x for x in secciones if ref in x["respalda"] and x["estado"] != "vencida"), None)
        return self.cita(s, recortar(s, ref), secciones, faltan) if s else ""

    def contraste(self, secciones, llegados):
        """Lo pactado y lo avisado no son lo mismo: si se citó uno y el otro dice otro plazo, se dice."""
        pactado = next((x for x in secciones if PACTADO in x["respalda"]), None)
        while pactado and pactado["reemplazada_por"]:
            pactado = next((x for x in secciones if f"{x['documento']}#{x['seccion']}" == pactado["reemplazada_por"]), None)
        avisado = next((x for x in secciones if AVISADO[0] in x["respalda"]), None)
        if not pactado or not avisado or not dias(pactado["cita"]) or dias(avisado["cita"]) in (None, dias(pactado["cita"])):
            return ""
        citados = {c["frase"] for c in self.citas}
        p, v = recortar(pactado), recortar(avisado, AVISADO[0])
        if p in citados and v not in citados:
            return f"Ojo: después avisaron otro plazo. {self.cita(avisado, v, secciones, [])} Es un aviso: no cambia lo pactado."
        if v in citados and p not in citados:
            antes = f"Antes habían avisado {llegados[1]['dias']} días. " if len(llegados) > 1 and llegados[1]["dias"] != llegados[0]["dias"] else ""
            return f"{antes}Lo pactado es otra cosa. {self.cita(pactado, p, secciones, [])}"
        return ""

    # Qué se contesta
    def responder(self, texto, obra, avisos, fuente, abierta=False):
        """(texto, tarjeta). `fuente`: [tema, pregunta] de lo último que contestó Alba. `abierta`: el modelo ya dijo que la pregunta es por un documento."""
        t = entender.normal(texto)
        papel = next((p for p in TIPOS if re.search(rf"\b{p}", t)), None)
        suyos = [x for x in avisos if x["obra_id"] == obra["obra_id"] and x["estado"] != "resuelto"]
        asunto = asunto_de(texto, obra["nombre"])
        try:
            if asunto:
                r = self.por_asunto(asunto, texto, obra, suyos)
            elif a := self.por_nombre(texto, obra, suyos):
                r = self.de_un_aviso(a, obra)
            elif numeros(texto) and all(re.fullmatch(r"falta\w*|cuesta\w*|costo|peor|millones", p) for p in palabras(texto, obra["nombre"])):
                r = self.por_cifra(texto, obra, suyos)
            elif abierta or palabras(texto, obra["nombre"]):
                r = self.abierta(texto, obra)
            elif papel:
                return "¿Sobre qué? Por ejemplo, el plazo de pago, la fecha de entrega, las multas, la retención, el banco o el factoring.", None  # «¿qué dice el contrato?»
            else:
                r = self.lo_ultimo(obra, suyos, fuente)
        except FallaVecino as f:
            apoyo = next((x["respaldo"] for x in suyos if [x["obra_id"], x["clave"]] == self.a.e["ultimo"] and x["respaldo"].startswith("Calza con: ")), None)
            r = f"No pude abrir los documentos ahora ({f.servicio} no respondió), así que no te cito nada." + (f" El aviso se apoya en: {dominio._punto(apoyo[11:])}" if apoyo else "")
            self.citas = []
        if papel and self.citas and not any(c["tipo"] in TIPOS[papel] for c in self.citas):
            r = f"Con esas palabras, no lo encontré ahí; sí en otro documento. {r}"
        return self.cerrar(r, obra)

    def cerrar(self, r, obra):
        if self.citas and obra["nombre"] not in r:  # una cita siempre dice de qué obra es
            r = f"En {obra['nombre']}: {r}"
        partes = [r, *dict.fromkeys(self.notas)]
        if self.citas and not self.a.e.get("inventados"):
            self.a.e["inventados"] = True
            partes.append(INVENTADOS)
        tarjeta = {"tipo": "respaldo", "datos": {"obra_id": obra["obra_id"], "obra": obra["nombre"], "citas": self.citas}} if self.citas else None
        return " ".join(x for x in partes if x), tarjeta

    def no_esta(self, obra, que="eso", faltan=()):
        if not self.hay_documentos(obra["obra_id"]):
            return f"No lo encontré: no tengo documentos cargados de {obra['nombre']}."
        falta = f" Ojo: {juntar(faltan)}." if faltan else ""
        return f"No encontré {que} en los documentos de {obra['nombre']}.{falta}"

    def por_asunto(self, asunto, texto, obra, avisos):
        nombre_, _, _, tema, refs, clave = asunto
        a = clave and next((x for x in avisos if re.match(clave, x["clave"])), None)
        if a:
            r = self.de_un_aviso(a, obra)
        else:
            secciones, faltan, llegados = self.leer(obra["obra_id"], tema, *(["caja"] if PACTADO in refs else []))  # lo pactado se contrasta con lo avisado
            citas = [c for c in (self.de_un_dato(r, secciones, faltan) for r in refs) if c]
            if not citas and nombre_ == "plazo avisado":
                pactado = self.de_un_dato(PACTADO, secciones, faltan)
                r = f"No tengo un correo que avise otro plazo en {obra['nombre']}." + (f" Vale lo pactado. {pactado}" if pactado else "")
            elif not citas:
                return self.abierta(texto, obra)
            else:
                r = " ".join(x for x in (f"En {obra['nombre']}:", *citas, self.contraste(secciones, llegados)) if x)
        if otras := faltan_cifras(texto, r + (a["titulo"] if a else "")):
            self.citas, self.notas = [], []
            return f"No encontré un documento de {obra['nombre']} que diga {dominio.lista([self.escribir(n) for n in otras])}{' días' if 'avisado' in nombre_ or nombre_ == 'plazo de pago' else ''}."
        return r

    @staticmethod
    def escribir(n):
        return dominio.en_palabras(int(n)) if n >= 1e6 else f"{n:g}".replace(".", ",")

    def de_un_aviso(self, a, obra):
        """El dato de un aviso: qué parte es cálculo, y los documentos de donde salen los datos que usa."""
        regla = next(((m, *resto) for patron, *resto in DE_AVISOS if (m := re.match(patron, a["clave"]))), None)
        titulo = dominio.hablado(a["titulo"])
        if not regla:
            return f"Ese aviso se apoya en: {a['respaldo']}" if a["respaldo"] else self.no_esta(obra)
        m, tema, refs, calculo = regla
        secciones, faltan, llegados = self.leer(obra["obra_id"], tema)
        citas = [c for c in (self.de_un_dato(r.format(**m.groupdict()), secciones, faltan) for r in refs) if c]
        partes = [f"{titulo} Eso no está en un documento: {calculo}." if calculo else titulo]
        if not citas:
            apoyo = a["respaldo"][11:] if a["respaldo"].startswith("Calza con: ") else ""
            return " ".join([*partes, f"Se apoya en: {dominio._punto(apoyo)} No tengo ese documento para mostrártelo." if apoyo else self.no_esta(obra)])
        if calculo:
            partes.append("Usa estos datos." if len(citas) > 1 else "Usa este dato.")
        partes += citas
        if tema != "contratos" and PACTADO not in refs:
            partes.append(self.contraste(secciones, llegados) if tema == "caja" else "")
        if a["clave"].startswith(("caja/", "meta/")):
            partes.append(NO_SON_DOCUMENTO["caja"])
        if a["clave"].endswith("/vencido"):
            partes.append(NO_SON_DOCUMENTO["vencido"])
        return " ".join(x for x in partes if x)

    @staticmethod
    def por_nombre(texto, obra, avisos):
        """«¿De dónde sale lo del adicional 2?»: el aviso de lo que nombra, si la pregunta no dice nada más."""
        cosas = entender.cosas_de(texto, avisos)
        resto = [p for p in palabras(texto, obra["nombre"]) if not re.fullmatch(r"pago|vencid\w+|atras\w+|dias?|debe\w*|falta\w*", p) and not any(p in c.split() for c, _ in cosas)]
        return next((a for a in avisos if cosas and not resto and re.match(cosas[0][1], a["clave"])), None)

    def por_cifra(self, texto, obra, suyos):
        """«¿De dónde salen los $314,9 millones?»: el aviso que trae esa cifra."""
        dicho = lambda a: dominio.hablado(a["titulo"]) + " " + dominio.hablado(a["texto"])
        a = next((x for x in suyos if not faltan_cifras(texto, x["titulo"] + " " + x["texto"] + " " + dicho(x))), None)
        if a:
            return self.de_un_aviso(a, obra)
        secciones, faltan, _ = self.leer(obra["obra_id"], *(tema for tema, _ in TEMAS_DE))
        for s in secciones:
            frase = next((o for o in oraciones(" ".join(s["cita"].split())) if not faltan_cifras(texto, o)), None)
            if frase and s["estado"] == "vigente" and s["tipo"] != "otro":
                return f"En {obra['nombre']}: {self.cita(s, frase, secciones, faltan)}"
        return self.no_esta(obra, f"{dominio.lista([self.escribir(n) for n in numeros(texto)])}")

    def lo_ultimo(self, obra, avisos, fuente):
        """«¿De dónde salió ese dato?»: lo último que contestó Alba."""
        tema, antes = fuente or [None, None]
        e = self.a.e
        if tema == "macro":
            tarjeta = dominio.macro(entender.normal(antes), self.a.informe)[1]
            if tarjeta:
                informes = tarjeta["datos"]["informes"]
                return " ".join(["Sale de informes públicos de la Cámara Chilena de la Construcción.",
                                 *(f"{informes[c['hoy']['informe']]['titulo']}, página {c['hoy']['pagina']}: “{c['hoy']['cita']}”." for c in tarjeta["datos"]["cifras"])])
        if tema == "tpm_ventas":
            return tpm.de_donde_salen_las_ventas(self.a.v.tpm_ventas())
        if tema == "tpm":
            return tpm.de_donde_sale(self.a.v.tpm())
        if tema in ("sin_dato", "macro"):
            return "No te di ese dato: no lo tengo, así que no hay un documento que mostrarte."
        if not e["ultimo"] or e["ultimo"][0] != obra["obra_id"]:  # nombró otra obra, o todavía no se habla de ninguna: lo primero que tiene
            return self.de_un_aviso(avisos[0], obra) if avisos else self.no_hay_dato(obra)
        a = next((x for x in avisos if [x["obra_id"], x["clave"]] == e["ultimo"]), None)
        if tema == "financiamiento" and not e["cambios"] and (a is None or entender.solo_la_caja(entender.sin_obra(antes, obra["nombre"]))):
            a = next((x for x in avisos if x["clave"].startswith("caja/")), None)
        if tema == "financiamiento" and e["cambios"]:
            supuesto = dominio._supuesto(e["cambios"])
            secciones, faltan, _ = self.leer(obra["obra_id"], "financiamiento")
            usados = [r for r, k in ((AVISADO[1], "dias_avisados"), (FACTORING[0], "descuento_factoring_pct"), (LINEA[0], "tasa_linea_pct")) if k not in e["cambios"]]
            citas = [c for c in (self.de_un_dato(r, secciones, faltan) for r in usados) if c]
            return " ".join([f"Eso no está en un documento: lo calcula el motor de Bunker {dominio._minuscula(supuesto)}, que es lo que tú me pediste probar.", *(["Lo demás sale de aquí.", *citas] if citas else [])])
        if a:
            return self.de_un_aviso(a, obra)
        if tema == "financiamiento":
            secciones, faltan, llegados = self.leer(obra["obra_id"], "caja")
            citas = [c for c in (self.de_un_dato(r, secciones, faltan) for r in (PACTADO, AVISADO[0])) if c]
            return " ".join(["Eso no está en un documento: la caja la calcula el motor de Bunker.", *(["Usa estos datos.", *citas] if citas else []), NO_SON_DOCUMENTO["caja"]])
        return self.no_hay_dato(obra)

    @staticmethod
    def no_hay_dato(obra):
        return f"El estado de {obra['nombre']} no sale de un documento: lo pone Bunker al revisar los avisos. Pregúntame por un dato, por ejemplo el plazo de pago o las multas."

    def abierta(self, texto, obra):
        """Lee los temas que nombra la pregunta. El modelo elige sección y frase; el código comprueba las dos."""
        t = entender.normal(texto)
        temas = [tema for tema, patron in TEMAS_DE if re.search(patron, t)]
        if not temas:
            temas = modelo.temas(texto, dict(TEMAS_DE))
        secciones, faltan, llegados = self.leer(obra["obra_id"], *(temas or ["contratos"]))
        if not secciones:
            return self.no_esta(obra)
        elegida = modelo.elegir(texto, secciones) if temas else modelo.SIN_MODELO if temas is None else None
        if elegida is modelo.SIN_MODELO:
            return f"No lo pude confirmar en los documentos de {obra['nombre']}. Prefiero no darte algo parecido. Pregúntame por el plazo, las multas, la retención, el banco, el factoring o un material."
        s, frase = elegida or (None, None)
        frase = s and literal(frase, " ".join(s["cita"].split()))
        if not frase or faltan_cifras(texto, frase):
            return self.no_esta(obra, "eso", [f for f in faltan if set(temas) & {"financiamiento", "contratos"}])
        r = f"En {obra['nombre']}: {self.cita(s, frase, secciones, faltan)}"
        self.notas.append(ELEGIDA)
        return " ".join(x for x in (r, self.contraste(secciones, llegados) if PACTADO in s["respalda"] or AVISADO[0] in s["respalda"] else "") if x)


# Lo que usa la conversación (`a` es el Asistente)
def contestar(a, texto):
    """(texto, tarjeta) si pide un respaldo, o si lo que pregunta está en un documento. None si no: la conversación sigue como siempre."""
    tema = entender.por_reglas(texto)
    if tema == "respaldo":
        return mostrar(a, texto)
    solo_ahi = solo_en_documentos(texto)
    if not entender.es_pregunta(texto) or not (tema in (None, "explicar") or (tema == "obra" and solo_ahi)):
        return None
    if solo_ahi and entender.cosas_de(texto, a.v.avisos()):
        return None  # ya tiene un aviso que lo contesta, con su página
    if not solo_ahi and not (modelo.hay() and habla_de_otra_cosa(texto, a._ultimo(a._avisos()))):
        return None
    antes = dict(a.e)
    r = mostrar(a, texto, abierta=True)
    if r[1] is None:
        a.e = antes
        return None
    return r


def mostrar(a, texto, abierta=False):
    """El documento y la frase de donde sale algo. No registra nada."""
    semaforo = a.v.semaforo()
    una, desconocida = a._obra(texto, semaforo)
    if desconocida:
        a.e["ajeno"] = a.e["ultimo"]  # «apruébalo» después de esto no es el aviso de antes
    if desconocida or not semaforo:
        return (a._no_esta(desconocida, semaforo) if desconocida else "Todavía no tengo una revisión de tus obras."), None
    obra = una or next((o for o in semaforo if a.e["ultimo"] and o["obra_id"] == a.e["ultimo"][0]), semaforo[0])
    r = Respaldo(a).responder(texto, obra, dominio.con_nombre(a.v.avisos(), semaforo), a.e.get("fuente"), abierta)
    if una and (not a.e["ultimo"] or a.e["ultimo"][0] != una["obra_id"]):
        a.e |= {"ultimo": [una["obra_id"], ""], "cambios": {}, "fuente": ["obra", texto]}  # nombró otra: desde aquí se habla de esa
    return r
