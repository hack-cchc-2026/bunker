"""Arma las entradas, llama a estimar_desvio, pide la comprobación y decide si la versión vale sola o la revisa una persona.

Son tres pasos separados a propósito: el cálculo no sabe si sus datos están confirmados, la comprobación no ve el resultado, y aquí no se cambia ninguna cifra.
"""
from datetime import date

from bunker_shared.contratos import Evidencia

from .documentos import CONFIANZA_MINIMA, MALOS
from .estimar_desvio import estimar_desvio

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


def referencia(vigente):
    """Contra qué se mide el cambio: lo último que aprobó una persona, o la primera versión. Así, muchos cambios chicos seguidos también llegan al umbral."""
    if vigente is None:
        return {"version": None, "dias": {"min": 0, "max": 0}, "uf": {"min": 0, "max": 0}}
    c = vigente["contenido"]
    if vigente["aprobada_por_persona"] or not c["referencia"]["version"]:
        return {"version": vigente["version"], "dias": c["calculo"]["desvio_dias"], "uf": c["calculo"]["costo_uf"]["total"]}
    return c["referencia"]


def _salto(antes, ahora):
    return None if None in (*antes.values(), *ahora.values()) else round(max(abs(ahora[k] - antes[k]) for k in ("min", "max")), 1)


def motivos_para_revisar(calculo, veredicto, ref, umbral, alertas, hoy=None, vigencia=31):
    motivos = [] if veredicto.resultado == "confirmada" else [veredicto.detalle]
    for que, salto, tope in (("días", _salto(ref["dias"], calculo["desvio_dias"]), umbral["umbral_dias"]), ("UF", _salto(ref["uf"], calculo["costo_uf"]["total"]), umbral["umbral_uf"])):
        if salto is not None and salto > tope:
            contra = f"la versión {ref['version']}" if ref["version"] else "el programa"
            motivos.append(f"Cambia {salto:g} {que} contra {contra}, y el umbral es {tope:g}".replace(".", ","))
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
    motivos = motivos_para_revisar(calculo, veredicto, ref, uno["configuracion"]["contenido"]["datos"], leido["alertas"], hoy, vigencia)
    contenido = {"calculo": calculo, "comprobacion": {"resultado": veredicto.resultado, "detalle": veredicto.detalle}, "externos": externos, "referencia": ref,
                 "documentos": {f"{v['tipo']}/{v['nombre']}": {k: v[k] for k in ("id", "version", "hash_contenido", "fuente", "fecha")} for v in usados if v["tipo"] != "flujo_caja"}}
    igual = lambda v: v and all(v["contenido"][k] == contenido[k] for k in ("calculo", "comprobacion", "documentos", "externos"))
    espera = [v for v in leido["por_revisar"] if v["tipo"] == "pronostico"]
    for v, motivo in (*((v, "Sigue esperando a una persona") for v in espera), *([] if espera else [(vigente, "")]), (leido["rechazado"], "Una persona ya rechazó este mismo cálculo")):
        if igual(v):
            return None, v, motivo
    return {"tipo": "pronostico", "nombre": "pronostico", "contenido": contenido, "estado": "a_revisar" if motivos else "vigente", "sobre": vigente and vigente["id"],
            "calculado_con": [v["id"] for v in usados], "reemplaza_a": [v["id"] for v in espera],
            "confianza": calculo["confianza"] if veredicto.resultado == "confirmada" else min(calculo["confianza"], CONFIANZA_MINIMA - 0.2),
            "fuente": "estimar_desvio", "fecha": calculo["medido_el"], "motivo": ". ".join(motivos)[:1000]}, None, ""
