"""«¿Cómo me afecta el alza de la TPM?» El alza es un dato cargado a mano (`datos/tpm.json`). Lo que cuesta lo calcula financiamiento: aquí solo se comparan sus dos respuestas."""
import re

from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import en_palabras

from . import dominio, entender

CHICO = 0.05  # hasta un 5 % más de costo se dice que el efecto es chico


def anual(v):
    return f"{v:.2f} %".replace(".", ",")


def dia(fecha):
    return "-".join(reversed(fecha.split("-")))


def resumen(d):
    return f"TPM: {anual(d['antes_pct'])} → {anual(d['ahora_pct'])}, desde el {dia(d['desde'])[:5]}"


def que_cambio(d):
    verbo = "subió" if d["ahora_pct"] > d["antes_pct"] else "bajó"
    return f"El Banco Central {verbo} la TPM de {anual(d['antes_pct'])} a {anual(d['ahora_pct'])} anual, desde el {dia(d['desde'])} (dato cargado a mano el {dia(d['cargado'])})."


def de_donde_sale(d):
    return f"La TPM se cargó a mano el {dia(d['cargado'])}, de estas fuentes: {'; '.join(f['nombre'] for f in d['fuentes'])}. Lo que te costaría no está en un documento: lo calcula el motor de Bunker."


def otra_cosa(t, d):
    """Si preguntó por una baja o por otra tasa, se dice: aquí solo se calcula el cambio que está cargado."""
    cifras = {float(x.replace(",", ".")) for x in re.findall(r"(?<![\w.,])\d+(?:[.,]\d+)?(?= ?(?:%|por ciento))", t)}
    if re.search(r"\bbaj(a|o|ara|aria|e|an|ando)\b", t) and d["ahora_pct"] > d["antes_pct"] or cifras - {d["antes_pct"], d["ahora_pct"], round(d["ahora_pct"] - d["antes_pct"], 4)} or entender.supuestos(t)[0]:
        return "Solo puedo calcular el cambio que tengo cargado. "
    return ""


def efecto(hoy, con, obra, sube=True):
    """Las dos comparaciones del agente, en palabras. `con`: la línea con todo el cambio traspasado."""
    mejor = lambda f: next((o for o in f["opciones"] if o["id"] == f["recomendada"]), None)
    antes, despues, meses = mejor(hoy), mejor(con), hoy["horizonte_meses"]
    si = f"Si tu banco traspasara {'toda el alza' if sube else 'toda la baja'} a la línea, en {obra}"
    supuesto = "Es un supuesto: una línea pactada a tasa fija no cambia."
    if len(hoy["opciones"]) == 1:
        return f"En {obra} no te cambia la cuenta: no necesitas la línea, porque si te pagan a {hoy['dias_avisados']} días tu caja aguanta."
    falta = -hoy["opciones"][0]["caja_minima_clp"]
    plazo = f"el problema es el plazo de pago, no la TPM: con el pago a {hoy['dias_avisados']} días, {f'en el peor mes te faltan {en_palabras(falta)}' if falta > 0 else 'quedas bajo tu mínimo de caja'}" if hoy["equilibrio_dias"] is not None and hoy["equilibrio_dias"] < hoy["dias_avisados"] else ""
    if antes is None or despues is None:
        if antes or despues:
            return f"{si} cambiaría la recomendación: {'ya no alcanzaría ninguna de las salidas que comparé' if antes else 'alcanzaría ' + dominio._minuscula(despues['nombre'])}. {supuesto}"
        return f"{si} seguiría sin alcanzar ninguna de las salidas que comparé. {supuesto}" + (f" {dominio._mayuscula(plazo)}." if plazo else "")
    mas = despues["costo_clp"] - antes["costo_clp"]
    if antes["id"] != despues["id"]:
        return (f"{si} cambiaría la recomendación: de {dominio._minuscula(antes['nombre'])}, por {en_palabras(antes['costo_clp'])}, a {dominio._minuscula(despues['nombre'])}, por {en_palabras(despues['costo_clp'])} en {meses} meses. "
                f"{supuesto}")
    if not mas:
        return f"{si} la recomendación no cambia y cuesta lo mismo: {dominio._minuscula(antes['nombre'])}. {supuesto}"
    chico = abs(mas) <= CHICO * antes["costo_clp"]
    return (f"{si} {dominio._minuscula(antes['nombre'])} costaría {en_palabras(abs(mas))} {'más' if mas > 0 else 'menos'} en {meses} meses, sobre {en_palabras(antes['costo_clp'])}, y la recomendación no cambia; "
            f"es un supuesto, y una línea pactada a tasa fija no cambia{f'. El efecto es chico y {plazo}' if chico and plazo else '. El efecto es chico' if chico else ''}.")


def ventas(d, s):
    """Qué pasaría con las ventas de vivienda del país. Son puntos de crecimiento anual, no un porcentaje de viviendas. No toca la caja ni habla de una obra."""
    alza = d["ahora_pct"] - d["antes_pct"]
    if alza <= 0:
        return "No tengo un escenario de ventas para una baja de la TPM.", None
    x, p = s["hipotecaria_a_ventas"], s["periodo"]
    menos, (poco, mucho) = round(-x["puntos"] * alza), sorted(round(-v * alza) for v in x["rango"])
    iban = s["ejemplo_crecimiento_pct"]
    return (f"Con el alza sola no puedo pronosticar una baja. Si la tasa hipotecaria subiera los mismos {f'{alza:.2f}'.replace('.', ',')} puntos, las ventas de vivienda nueva en Chile crecerían unos {menos} puntos menos al año, "
            f"entre {poco} y {mucho}. Por ejemplo, si iban a crecer {iban} %, crecerían cerca de {iban - menos} %. "
            f"Es un escenario con datos del país de {p['desde']} a {p['hasta']}, sin {' ni '.join(map(str, p['sin']))}; no una proyección de tu obra."), None


def de_donde_salen_las_ventas(s):
    x, p = s["hipotecaria_a_ventas"], s["periodo"]
    return (f"Es un análisis hecho durante el evento con series públicas: {'; '.join(f['nombre'] for f in s['fuentes'])}. Compara {x['trimestres']} trimestres de {p['desde']} a {p['hasta']}, sin {' ni '.join(map(str, p['sin']))}. "
            "Sacar esos años es una elección nuestra: con ellos, el efecto no se distingue de cero.")


def contestar(a, texto):
    """(texto, tarjeta). `a` es el Asistente. No cambia los supuestos que probó el gerente ni deja nada por aprobar."""
    t, semaforo = entender.normal(texto), a.v.semaforo()
    una, _ = a._obra(texto, semaforo)
    d = a.v.tpm()
    cambio = f"{otra_cosa(t, d)}{que_cambio(d)}"
    if not semaforo:
        return f"{cambio} Todavía no tengo una revisión de tus obras para calcular cuánto te afecta.", None
    o = una or (None if entender.por_todas(texto) else a._de_la_que_se_habla(semaforo)) or semaforo[0]
    a.e["ultimo"] = [o["obra_id"], ""]
    aparte = "" if una else dominio.falta_en_otra(dominio.con_nombre(a.v.avisos(), semaforo), o["obra_id"])
    try:
        hoy = a.v.financiamiento(o["obra_id"], {})
        con = a.v.financiamiento(o["obra_id"], {"tasa_linea_pct": hoy["tasa_linea_pct"] + (d["ahora_pct"] - d["antes_pct"]) / 12})
    except FallaVecino as e:
        if e.codigo not in (409, 422):
            raise
        return f"{cambio} No tengo los datos de la línea del banco de {o['nombre']}, así que no puedo calcular cuánto te afecta. {aparte}".strip(), None
    a.e["ofrece"] = "tpm_ventas"
    return f"{cambio} {efecto(hoy, con, o['nombre'], d['ahora_pct'] > d['antes_pct'])} {aparte}".strip() + " ¿Quieres ver qué pasaría con las ventas?", {"tipo": "tpm", "datos": {"obra_id": o["obra_id"], "obra": o["nombre"], "tpm": d, "hoy": hoy, "con_el_cambio": con}}
