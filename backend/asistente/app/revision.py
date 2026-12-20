"""Revisar hechos vigentes y mantenerlos separados de los supuestos del gerente."""
import re
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import pesos
from . import adverso, entender


def evaluar(alba, texto):
    if (adverso.en_peligro(texto) or entender.es_si(texto) or entender.es_orden(texto)
            or re.fullmatch(r"hola|gracias|ok|buenos dias|no", entender.normal(texto))):
        return {}
    try:
        obras = [alba.fija] if alba.fija else alba.v.semaforo()
    except FallaVecino:
        return {"cartera": {"faltan":["acceso a la cartera"]}}
    dichas, otra = entender.obras_de(texto, obras)
    if not obras:
        return {"cartera":{"faltan":["obras disponibles"]}}
    if otra and not alba.fija:
        return {}
    revisiones = {}
    for obra in dichas or obras:
        oid = obra["obra_id"]
        try:
            r = alba.v.revisar(oid)
        except FallaVecino:
            revisiones[oid] = {"nombre":obra["nombre"], "faltan":["revisión completa"]}
            continue
        faltan = set(r["sin_revisar"]) | set(r["sin_conectar"])
        if any(a["estado"] == "no_entregado" for a in r["avisos"]):
            faltan.add("entrega de avisos")
        if not r["meta"]:
            faltan.add("caja")
        hallazgos = [h["hallazgo"] for h in r["hallazgos"]]
        criticos = [h for h in hallazgos if h["severidad"] == "critica"]
        consulta = entender.normal(texto)
        relacionados = [h for h in hallazgos if consulta and len(consulta) >= 4 and consulta in entender.normal(h["titulo"])]
        revisiones[oid] = {"nombre":obra["nombre"], "agentes":r["agentes"], "faltan":sorted(faltan),
                           "prioridades":hallazgos[:3], "relacionados":relacionados[:2],
                           "meta":r["meta"], "efecto":r["efecto_con_dudas"], "criticos":criticos,
                           "escalados":r["escalados"], "cerrados":r["cerrados"]}
    return revisiones


def contexto(revisiones, escenario):
    notas = []
    for oid, r in revisiones.items():
        if r["faltan"]:
            notas.append(f"Revisión incompleta de {r.get('nombre',oid)}. Falta verificar " + ", ".join(r["faltan"]) + ".")
        if not r.get("meta") or (escenario and oid != escenario[0]):
            continue
        meta = r["meta"]
        if not escenario:
            continue
        if r["criticos"]:
            h = r["criticos"][0]
            notas.append(f"Prioridad vigente en {r['nombre']}: {h['titulo']}. {h['accion_recomendada']}")
        if meta.get("en_duda") or r["efecto"].get("sin_cuantificar"):
            notas.append("Hay riesgos sin confirmar o sin monto. El cálculo puede cambiar.")
        if meta.get("empeora_clp", 0) > 0:
            notas.append(f"Por separado, el peor saldo con los riesgos vigentes es {pesos(meta['peor_saldo_clp'])}. "
                         "No sumé ese efecto a tu escenario porque podría contar dos veces un mismo atraso o gasto.")
    return " ".join(notas)
