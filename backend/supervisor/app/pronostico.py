"""Arma las entradas, llama a estimar_desvio, pide la comprobación y decide si la versión vale sola o la revisa una persona.

Son tres pasos separados a propósito: el cálculo no sabe si sus datos están confirmados, la comprobación no ve el resultado, y aquí no se cambia ninguna cifra.
"""
from datetime import date

from bunker_shared.contratos import Evidencia

from .documentos import CONFIANZA_MINIMA, MALOS
from .estimar_desvio import estimar_desvio

NADA = {"min": None, "max": None}
UNICOS = ("contrato", "gantt", "presupuesto", "configuracion")
QUE_FRENAN = ("alerta/dos_vigentes", "alerta/anexo_sin_contrato")  # la copia con otro nombre se informa, pero no cambia el cálculo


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
    filas += [(f"contratos/plazo/{k}", contrato["plazo"][k], pacto) for k in ("fecha_termino", "precio_uf")]
    filas += [(f"contratos/condiciones/{k}", c["valor"], pacto) for k in ("multa", "tope_multa") if (c := contrato["datos"]["condiciones"].get(k)) and c["valor"] is not None]
    filas += [(f"anexo/{a['nombre']}/aumento_plazo_dias", a["contenido"]["datos"]["aumento_plazo_dias"], a["fecha"]) for a in anexos]
    return [Evidencia(tipo="documento", ref=r, valor=v, fecha=f) for r, v, f in filas]


def reglas(vigentes):
    """Contra qué se mide el desvío: las fechas del programa, el contrato y los aumentos de plazo. Correrlas haría desaparecer un atraso sin que la obra avance."""
    uno, anexos = separar(vigentes)
    contrato = uno["contrato"]["contenido"]
    return {"programa": sorted([p["id"], p["inicio"], p["termino"], sorted(p.get("depende_de", []))] for p in uno["gantt"]["contenido"]["datos"]["partidas"]),
            "contrato": {**{k: contrato["plazo"][k] for k in ("fecha_termino", "precio_uf")}, **{k: (contrato["datos"]["condiciones"].get(k) or {}).get("valor") for k in ("multa", "tope_multa")}},
            "anexos": {a["nombre"]: a["contenido"]["datos"]["aumento_plazo_dias"] for a in anexos}}


QUE_REGLA = {"programa": "las fechas del programa", "contrato": "el plazo, el precio o la multa del contrato", "anexos": "los aumentos de plazo"}


def referencia(vigente):
    """Contra qué se mide el cambio: lo último que aprobó una persona, o la primera versión. Así, muchos cambios chicos seguidos también llegan al umbral."""
    if vigente is None:
        return {"version": None, "dias": {"min": 0, "max": 0}, "uf": {"min": 0, "max": 0}, "reglas": None}
    if vigente["contenido"] is None:  # dañada: no hay contra qué medir, así que lo ve una persona
        return {"version": vigente["version"], "dias": NADA, "uf": NADA, "reglas": None}
    c = vigente["contenido"]
    if vigente["aprobada_por_persona"] or not c["referencia"]["version"]:
        return {"version": vigente["version"], "dias": c["calculo"]["desvio_dias"], "uf": c["calculo"]["costo_uf"]["total"], "reglas": c["reglas"]}
    return c["referencia"]


def _salto(antes, ahora):
    return None if None in (*antes.values(), *ahora.values()) else round(max(abs(ahora[k] - antes[k]) for k in ("min", "max")), 1)


def comprobacion(veredicto):
    """Aquí nunca dice «confirmada». Los dos documentos pudo cargarlos la misma persona, y hoy no hay cómo saberlo."""
    if veredicto.resultado != "confirmada":
        return {"resultado": veredicto.resultado, "detalle": veredicto.detalle}
    return {"resultado": "coincide", "detalle": f"{veredicto.detalle}. No se sabe quién cargó cada documento: coinciden, pero no es una segunda fuente verificada"}


def excesos(calculo, ref, umbral, pacto):
    """Lo que siempre decide una persona, aunque los documentos coincidan: pasar el umbral o cambiar aquello contra lo que se mide."""
    motivos = []
    for que, salto, tope in (("días", _salto(ref["dias"], calculo["desvio_dias"]), umbral["umbral_dias"]), ("UF", _salto(ref["uf"], calculo["costo_uf"]["total"]), umbral["umbral_uf"])):
        if salto is not None and salto > tope:
            contra = f"la versión {ref['version']}" if ref["version"] else "el programa"
            motivos.append(f"Cambia {salto:g} {que} contra {contra}, y el umbral es {tope:g}".replace(".", ","))
    if ref["version"] and ref["reglas"] is None:
        motivos.append(f"No se puede leer la versión {ref['version']}, que es la vigente")
    elif ref["version"] and (otras := [QUE_REGLA[k] for k in pacto if pacto[k] != ref["reglas"][k]]):
        motivos.append(f"Cambian {' y '.join(otras)}, y eso mueve contra qué se mide el atraso")
    return motivos


def dudas(calculo, veredicto, alertas, hoy=None, vigencia=31):
    motivos = [] if veredicto.resultado == "confirmada" else [veredicto.detalle]
    motivos += calculo["dudas"] + [a["detalle"] for a in alertas if a["clave"].startswith(QUE_FRENAN)]
    if hoy and (hoy - date.fromisoformat(calculo["medido_el"])).days > vigencia:
        motivos.append(f"El avance se midió hace más de {vigencia:g} días")
    return motivos


def armar(leido, calculo, externos, veredicto, hoy=None, vigencia=31):
    """(cuerpo para `datos`, versión que ya dice lo mismo, motivo). Repetir el ciclo no crea versiones."""
    vigentes = leido["vigentes"]
    uno, _ = separar(vigentes)
    vigente = next((v for v in vigentes if v["tipo"] == "pronostico"), None)
    usados = [v for v in vigentes if v["tipo"] not in ("pronostico", "sin_leer")]
    ref = referencia(vigente)
    espera, pacto = [v for v in leido["por_revisar"] if v["tipo"] == "pronostico"], reglas(vigentes)
    obligan = excesos(calculo, ref, uno["configuracion"]["contenido"]["datos"], pacto)
    if not obligan and any(v["contenido"] is None or v["contenido"]["exige_persona"] for v in espera):  # otro documento no destraba lo que ya esperaba a una persona
        obligan = ["Reemplaza a un pronóstico que ya esperaba a una persona"]
    motivos = obligan + dudas(calculo, veredicto, leido["alertas"], hoy, vigencia)
    contenido = {"calculo": calculo, "comprobacion": comprobacion(veredicto), "reglas": pacto, "exige_persona": bool(obligan), "externos": externos, "referencia": ref,
                 "documentos": {f"{v['tipo']}/{v['nombre']}": {k: v[k] for k in ("id", "version", "hash_contenido", "fuente", "fecha")} for v in usados if v["tipo"] != "flujo_caja"}}
    igual = lambda v: v and v["contenido"] and all(v["contenido"][k] == contenido[k] for k in ("calculo", "comprobacion", "documentos", "externos"))
    for v, motivo in (*((v, "Sigue esperando a una persona") for v in espera), *([] if espera else [(vigente, "")]), (leido["rechazado"], "Una persona ya rechazó este mismo cálculo")):
        if igual(v):
            return None, v, motivo
    return {"tipo": "pronostico", "nombre": "pronostico", "contenido": contenido, "estado": "a_revisar" if motivos else "vigente", "sobre": vigente and vigente["id"],
            "calculado_con": [v["id"] for v in usados], "reemplaza_a": [v["id"] for v in espera],
            "confianza": min(calculo["confianza"], CONFIANZA_MINIMA if veredicto.resultado == "confirmada" else CONFIANZA_MINIMA - 0.2),
            "fuente": "estimar_desvio", "fecha": calculo["medido_el"], "motivo": ". ".join(motivos)[:1000]}, None, ""
