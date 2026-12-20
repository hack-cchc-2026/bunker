"""Arma las entradas, llama a estimar_desvio, pide la comprobación y dice qué mirar. Aprobar lo hace siempre una persona.

Son tres pasos separados a propósito: el cálculo no sabe si sus datos están confirmados, la comprobación no ve el resultado, y aquí no se cambia ninguna cifra.
"""
import json
import re
from datetime import date

from bunker_shared.contratos import Evidencia

from .documentos import CONFIANZA_MINIMA, MALOS
from .estimar_desvio import estimar_desvio

AVANCE = re.compile(r"planificacion/[a-z0-9_]{1,60}/(avance_pct|termino_real)")
SIN_MOTIVOS = "Cambio chico, dentro del umbral"
UNICOS = ("contrato", "gantt", "presupuesto", "configuracion")


class SinPronostico(Exception):
    """No hay con qué calcular. El pronóstico anterior sigue vigente."""


def separar(vigentes):
    """Los documentos que usa el cálculo. Falta uno o hay dos: no se elige en silencio."""
    for tipo in UNICOS:
        if (n := sum(v["tipo"] == tipo for v in vigentes)) != 1:
            raise SinPronostico(f"Falta el documento de tipo {tipo}" if not n else f"Hay {n} documentos vigentes de tipo {tipo}: una persona debe decir cuál vale")
    return {v["tipo"]: v for v in vigentes if v["tipo"] in UNICOS}, [v for v in vigentes if v["tipo"] == "anexo"]


def calcular(vigentes, externos):
    uno, anexos = separar(vigentes)
    try:
        return estimar_desvio(uno["gantt"]["contenido"]["datos"], uno["presupuesto"]["contenido"]["datos"], uno["contrato"]["contenido"], {a["nombre"]: a["contenido"]["datos"] for a in anexos},
                              uno["configuracion"]["contenido"]["datos"], externos)
    except MALOS as e:
        raise SinPronostico(f"Los documentos no se pueden calcular juntos: {e or type(e).__name__}") from None


def evidencia(vigentes):
    """Lo que mueve el plazo y la multa, para contrastarlo con otro documento: avance de cada partida empezada, plazo, precio, multa y anexos."""
    uno, anexos = separar(vigentes)
    gantt, contrato = uno["gantt"]["contenido"]["datos"], uno["contrato"]["contenido"]
    al, pacto = gantt["fecha_avance"], uno["contrato"]["fecha"]
    filas = [(f"planificacion/{p['id']}/avance_pct", p["avance_pct"], al) for p in gantt["partidas"] if p["inicio"] <= al or p["avance_pct"]]
    filas += [(f"planificacion/{p['id']}/termino_real", p["termino_real"], al) for p in gantt["partidas"] if p.get("termino_real")]
    filas += [(f"contratos/plazo/{k}", contrato["plazo"][k], pacto) for k in ("fecha_termino", "precio_uf")]
    filas += [(f"contratos/condiciones/{k}", c["valor"], pacto) for k in ("multa", "tope_multa") if (c := contrato["datos"]["condiciones"].get(k)) and c["valor"] is not None]
    filas += [(f"anexo/{a['nombre']}/aumento_plazo_dias", a["contenido"]["datos"]["aumento_plazo_dias"], a["fecha"]) for a in anexos]
    return [Evidencia(tipo="documento", ref=r, valor=v, fecha=f) for r, v, f in filas]


def base(vigentes, externos):
    """Todo lo que entró en el cálculo, para poder compararlo campo por campo con la próxima versión. La `fecha` de un documento cambia en cada entrega y no entra en el cálculo: queda fuera."""
    return {"economia": externos, **{f"{v['tipo']}/{v['nombre']}": {k: v[k] for k in ("contenido", "confianza", *(("fuente",) if v["tipo"] != "respaldo" else ()))} for v in vigentes if v["tipo"] not in ("pronostico", "sin_leer")}}


def _hojas(x, ruta=()):
    """{ruta: valor} de cada dato suelto. Una lista de partidas se recorre por su id; aparte va su orden. Un vacío también cuenta."""
    if isinstance(x, list):
        ids = [y.get("id") if isinstance(y, dict) else None for y in x]
        if all(isinstance(i, str) for i in ids) and len({*ids}) == len(ids) and ids:
            return {(*ruta, "orden"): json.dumps(ids)} | {r: v for i, y in zip(ids, x) for r, v in _hojas(y, (*ruta, f"id {i}")).items()}
        x = dict(enumerate(x))
    if isinstance(x, dict) and x:
        return {r: v for k, y in x.items() for r, v in _hojas(y, (*ruta, str(k))).items()}
    return {ruta: json.dumps(x)}


def _es_avance(ruta):
    """Lo que cambia en cada medición, y el respaldo de esa medición. Cualquier otro cambio se nombra."""
    documento, *campo = ruta
    if documento.startswith("gantt/"):
        return campo == ["contenido", "datos", "fecha_avance"] or (campo[:3] == ["contenido", "datos", "partidas"] and len(campo) == 5 and campo[4] in ("avance_pct", "termino_real"))
    return documento.startswith("respaldo/") and campo[:2] == ["contenido", "respaldos"] and len(campo) == 3 and bool(AVANCE.fullmatch(campo[2]))


def otros_cambios(antes, ahora):
    """Documentos y campos que cambiaron fuera de la lista. Lo nuevo, lo quitado y lo desconocido cuentan."""
    salida = []
    for doc in sorted({*antes, *ahora}):
        viejas, nuevas = (_hojas(x[doc], (doc,)) if doc in x else {} for x in (antes, ahora))
        fuera = [r for r in sorted({*viejas, *nuevas}) if viejas.get(r) != nuevas.get(r) and not (_es_avance(r) and not (r[-1] == "termino_real" and r in viejas))]  # un término real ya aprobado no cambia solo
        if doc.startswith("respaldo/") and not viejas:
            fuera = [r for r in fuera if r[1:] != ("confianza",)]  # un informe nuevo que solo trae avances acompaña a la Gantt
        if fuera:
            campos = [" ".join(p for p in r[1:] if p not in ("contenido", "datos", "partidas")) for r in fuera]
            que = "es nuevo" if not viejas else "ya no está" if not nuevas else ", ".join(campos[:3]) + (f" y {len(campos) - 3} más" if len(campos) > 3 else "")
            salida.append(f"{doc} ({que})")
    return salida


def _salto(antes, ahora):
    return None if None in (*antes.values(), *ahora.values()) else round(max(abs(ahora[k] - antes[k]) for k in ("min", "max")), 1)


def comprobacion(veredicto):
    """Aquí nunca dice «confirmada». Los dos documentos pudo cargarlos la misma persona, y hoy no hay cómo saberlo."""
    if veredicto.resultado != "confirmada":
        return {"resultado": veredicto.resultado, "detalle": veredicto.detalle}
    return {"resultado": "coincide", "detalle": f"{veredicto.detalle}. No se sabe quién cargó cada documento: coinciden, pero no es una segunda fuente verificada"}


def saltos(antes, calculo, umbral, contra):
    """Motivos por el tamaño del cambio. Sin cifra antes o después no se puede medir, y eso también es un motivo."""
    motivos = []
    for que, viejo, ahora, tope in (("días", antes["desvio_dias"], calculo["desvio_dias"], umbral["umbral_dias"]), ("UF", antes["costo_uf"]["total"], calculo["costo_uf"]["total"], umbral["umbral_uf"])):
        salto = _salto(viejo, ahora)
        if salto is None:
            motivos.append(f"Falta la cifra en {que}, antes o ahora, para comparar con {contra}")
        elif salto > tope:
            motivos.append(f"Cambia {salto:g} {que} contra {contra}, y el umbral es {tope:g}".replace(".", ","))
    return motivos


def fecha_del_respaldo(vigentes, medido):
    """El informe que respalda los avances tiene que ser de la misma medición."""
    informes = [v["fecha"] for v in vigentes if v["tipo"] == "respaldo" and not v["danado"] and any(AVANCE.fullmatch(r) for r in v["contenido"]["respaldos"])]
    return [f"El avance se midió el {medido} y el informe que lo respalda es del {max(informes)}"] if informes and max(informes) != medido else []


def que_mirar(leido, calculo, externos, veredicto, vigente, hoy, vigencia):
    """Lo que debería mirar la persona antes de aprobar. No decide nada: todo pronóstico la espera, tenga o no motivos."""
    vigentes, umbral, medido = leido["vigentes"], separar(leido["vigentes"])[0]["configuracion"]["contenido"]["datos"], calculo["medido_el"]
    motivos = []
    if vigente is None:
        motivos.append(f"Es la primera versión: fija el programa, el contrato y los umbrales ({umbral['umbral_dias']:g} días y {umbral['umbral_uf']:g} UF)")
    else:  # la vigente es siempre la última que aprobó una persona: muchos cambios chicos sin aprobar también llegan al umbral
        antes = vigente["contenido"]
        motivos += saltos(antes["calculo"], calculo, umbral, f"la versión {vigente['version']}, la última que aprobó una persona")
        if otros := otros_cambios(antes["base"], base(vigentes, externos)):
            motivos.append(f"Cambia algo más que el avance medido: {'; '.join(otros)}")
        if medido < antes["calculo"]["medido_el"]:
            motivos.append(f"La medición es anterior a la de la versión aprobada ({antes['calculo']['medido_el']})")
    if veredicto.resultado != "confirmada":
        motivos.append(veredicto.detalle)
    motivos += fecha_del_respaldo(vigentes, medido)
    if hoy and medido > hoy.isoformat():
        motivos.append("El avance viene con una fecha futura")
    if hoy and (hoy - date.fromisoformat(medido)).days > vigencia:
        motivos.append(f"El avance se midió hace más de {vigencia:g} días")
    return motivos + calculo["dudas"] + [a["detalle"] for a in leido["alertas"]]


def armar(leido, calculo, externos, veredicto, hoy=None, vigencia=31):
    """(cuerpo para `datos`, versión que ya dice lo mismo, motivo). Repetir el ciclo no crea versiones. El registro deja todo pronóstico `a_revisar`."""
    vigentes = leido["vigentes"]
    vigente = next((v for v in vigentes if v["tipo"] == "pronostico"), None)
    usados, espera = [v for v in vigentes if v["tipo"] not in ("pronostico", "sin_leer")], [v for v in leido["por_revisar"] if v["tipo"] == "pronostico"]
    try:
        motivos = que_mirar(leido, calculo, externos, veredicto, vigente, hoy, vigencia) or [SIN_MOTIVOS]
    except MALOS:
        motivos = ["No se pudo comparar con la última versión aprobada"]
    contenido = {"calculo": calculo, "comprobacion": comprobacion(veredicto), "base": base(vigentes, externos), "externos": externos, "motivos": motivos,
                 "documentos": {f"{v['tipo']}/{v['nombre']}": {k: v[k] for k in ("id", "version", "hash_contenido", "fuente", "fecha")} for v in usados if v["tipo"] != "flujo_caja"}}
    igual = lambda v: v and v["contenido"] and all(v["contenido"][k] == contenido[k] for k in ("calculo", "comprobacion", "documentos", "externos"))
    for v, motivo in (*((v, "Sigue esperando a una persona") for v in espera if v["contenido"] and v["contenido"]["motivos"] == motivos), *([] if espera else [(vigente, "")]), (leido["rechazado"], "Una persona ya rechazó este mismo cálculo")):
        if igual(v):
            return None, v, motivo
    return {"tipo": "pronostico", "nombre": "pronostico", "contenido": contenido, "estado": "a_revisar", "sobre": vigente and vigente["id"],
            "calculado_con": [v["id"] for v in usados], "reemplaza_a": [v["id"] for v in espera],
            "confianza": min(calculo["confianza"], CONFIANZA_MINIMA if veredicto.resultado == "confirmada" else CONFIANZA_MINIMA - 0.2),
            "fuente": "estimar_desvio", "fecha": calculo["medido_el"], "motivo": ". ".join(motivos)[:1000]}, None, ""
