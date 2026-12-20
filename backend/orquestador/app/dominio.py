"""La meta: que la caja no cruce la línea roja dentro del horizonte. Aquí se decide qué hacer con cada hallazgo.

Las reglas están en código, sin IA: un agente puede pedir más atención, nunca menos.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Aviso, Veredicto, mes, pesos

from .prioridad import clave_de_orden, puntaje


def decidir(h, veredicto, deriva_siempre=frozenset()):
    """(decisión, por qué). Lo que mueve plata, es grave o no calza va siempre a una persona."""
    if veredicto is None:
        return "escalar", "El supervisor no pudo revisarlo"
    if veredicto.resultado == "contradicha":
        return "escalar", "Dos fuentes dicen cosas distintas"
    if h.severidad == "critica":
        partes = ([f"hay {pesos(h.impacto_clp)} en juego"] if h.impacto_clp else []) + ([f"pega desde el {h.fecha_impacto:%d-%m-%Y}"] if h.fecha_impacto else [])
        return "escalar", "Es crítico" + (": " + " y ".join(partes) if partes else "")
    if h.causa in deriva_siempre or h.deriva_por:
        return "escalar", "Es un tema que siempre decide una persona"
    if h.impacto_clp or h.efecto_caja.costo_clp or h.efecto_caja.dias_atraso_max:
        return "escalar", "Cuesta plata o atrasa la obra"
    if h.severidad == "media":
        return "notificar", "Alguien debe saberlo y no hay nada que aprobar"
    return "vigilar", "Sin urgencia ni plata: va en el resumen semanal"


def juntar(confirmados):
    """Efecto conjunto, del mejor al peor caso. No elige en silencio cuando no se sabe si dos avisos son el mismo problema.

    Costos: dos en la misma partida pueden ser el mismo (vale el mayor) o dos (se suman). En partidas distintas se suman.
    Días: dentro de un mismo agente corren a la vez, así que vale el mayor. Entre agentes, en el peor caso se suman.
    """
    costos, dias_min, dias_max, sin_cuantificar = {}, 0, {}, []
    for h in confirmados:
        e = h.efecto_caja
        if e.costo_clp is None or e.dias_atraso_max is None:
            sin_cuantificar.append(h.id)
        costos.setdefault(h.partida, []).append(e.costo_clp or 0)
        dias_min = max(dias_min, e.dias_atraso_min or 0)
        dias_max[h.causa] = max(dias_max.get(h.causa, 0), e.dias_atraso_max or 0)
    return {"mejor": {"costo_clp": sum(max(c) for c in costos.values()), "dias_atraso": dias_min},
            "peor": {"costo_clp": sum(sum(c) for c in costos.values()), "dias_atraso": sum(dias_max.values())},
            "sin_cuantificar": sin_cuantificar}


def _a_la_vez(funcion, cosas):
    """Todos a la vez. Si uno falla, los demás terminan: devuelve (cosa, resultado o la falla)."""
    def segura(x):
        try:
            return x, funcion(x)
        except FallaVecino as e:
            return x, e
    with ThreadPoolExecutor(max_workers=8) as grupo:
        return list(grupo.map(segura, cosas))


def revisar_obra(vecinos, disparador="diario"):
    """Siempre revisa todo. Si un agente respondiera «sin cambios», su problema saldría de la cuenta y la caja parecería mejor."""
    sin_revisar, hallazgos, estados, datos_al = {}, [], {}, {}
    for nombre, r in _a_la_vez(lambda n: vecinos.correr(n, disparador), vecinos.conectados()):
        if isinstance(r, FallaVecino):
            estados[nombre], sin_revisar[nombre] = "error", str(r)
            continue
        estados[nombre] = r.estado
        if r.estado != "ok":
            sin_revisar[nombre] = r.mensaje or "Respondió sin revisar"
        hallazgos += r.hallazgos
        datos_al[nombre] = r.datos_al

    filas, confirmados, dudosos = [], [], []
    for h, v in _a_la_vez(vecinos.contrastar, hallazgos):
        v = v if isinstance(v, Veredicto) else None
        decision, motivo = decidir(h, v, vecinos.deriva_siempre())
        if v and v.resultado == "confirmada":
            confirmados.append(h)
        else:
            dudosos.append(h)
            if v is None:
                sin_revisar["supervisor"] = "No alcanzó a contrastar todos los avisos"
        filas.append({"hallazgo": h, "veredicto": v, "decision": decision, "motivo": motivo})

    # La meta se mide con todo, también con lo que está en duda: si se dejara fuera en silencio, la caja se vería mejor de lo que está.
    efecto, con_dudas, meta = juntar(confirmados), juntar(confirmados + dudosos), None
    try:
        sola, mejor, seguro, meta = (vecinos.proyectar(**e) for e in ({}, efecto["mejor"], efecto["peor"], con_dudas["peor"]))
        meta |= {"empeora_clp": sola["peor_saldo_clp"] - meta["peor_saldo_clp"], "mejor_caso_clp": mejor["peor_saldo_clp"],
                 "confirmado_clp": seguro["peor_saldo_clp"], "en_duda": [h.id for h in dudosos]}
    except (FallaVecino, KeyError):
        meta = None
        sin_revisar.setdefault("caja", "No se pudo proyectar la caja")

    priorizar(filas, vecinos.tipo_obra)
    avisos = armar_avisos(vecinos.tenant, vecinos.obra, filas, meta, sin_revisar, len(con_dudas["sin_cuantificar"]), datos_al, vecinos.tipo_obra)
    entregas = [{"clave": a.clave, "estado": "no_entregado" if isinstance(r, FallaVecino) else r["estado"]}
                for a, r in _a_la_vez(vecinos.avisar, avisos)]
    # Lo que el semáforo tiene que saber: agentes que fallaron o no están, y avisos que no llegaron a la bandeja.
    falto = {*sin_revisar, *vecinos.sin_conectar(), *(["entrega de avisos"] if any(e["estado"] == "no_entregado" for e in entregas) else [])}
    # Un problema que ya no aparece se cierra solo, pero únicamente si su agente alcanzó a revisar.
    revisados = [n for n, e in estados.items() if e == "ok"] + ([] if meta is None or sin_revisar else ["meta"])
    try:
        cerrados = vecinos.cerrar([a.clave for a in avisos], revisados, sorted(falto), {n: d for n, d in datos_al.items() if d})
    except FallaVecino:
        cerrados = []
    try:
        escalados = vecinos.escalar(datetime.now(timezone.utc))
    except FallaVecino:
        escalados = []
    return {"obra_id": vecinos.obra, "tipo_obra": vecinos.tipo_obra, "cerrados": cerrados, "escalados": escalados, "agentes": estados, "sin_conectar": vecinos.sin_conectar(), "sin_revisar": sin_revisar,
            "hallazgos": filas, "efecto_conjunto": efecto, "efecto_con_dudas": con_dudas, "meta": meta, "avisos": entregas}


def severidad_del_aviso(f):
    h, v = f["hallazgo"], f["veredicto"]
    return "media" if v and v.resultado == "contradicha" and h.severidad == "baja" else h.severidad


def priorizar(filas, tipo_obra):
    for f in filas:
        h = f["hallazgo"]
        impacto = h.impacto_clp if h.impacto_clp is not None else h.efecto_caja.costo_clp or None
        f["prioridad"], f["orden_por"] = puntaje(h.causa, severidad_del_aviso(f), h.confianza, impacto, tipo_obra)
    filas.sort(key=lambda f: clave_de_orden(severidad_del_aviso(f), f["prioridad"], f["hallazgo"].id))


def armar_avisos(tenant, obra, filas, meta, sin_revisar, sin_cifra, datos_al, tipo_obra=None):
    nuevo = lambda clave, **x: Aviso(clave=clave, tenant_id=tenant, obra_id=obra, **x)
    avisos = []
    for f in filas:
        h, v = f["hallazgo"], f["veredicto"]
        avisos.append(nuevo(h.id, severidad=severidad_del_aviso(f), prioridad=f["prioridad"], orden_por=f["orden_por"],
                            para=h.decide, titulo=h.titulo, texto=h.accion_recomendada, motivo=f["motivo"],
                            respaldo=v.detalle[:1000] if v else "Sin revisar por el supervisor", requiere_decision=f["decision"] == "escalar", datos_al=datos_al.get(h.causa),
                            documentos=[e.documento for e in h.evidencia if e.documento]))
    if meta and not meta["cumple"] and meta["empeora_clp"] > 0:
        dudas = meta["confirmado_clp"] != meta["peor_saldo_clp"]
        extra = f" Cuenta también lo que está en duda. Solo con lo confirmado quedaría en {pesos(meta['confirmado_clp'])}." if dudas else ""
        if not dudas and meta["mejor_caso_clp"] != meta["peor_saldo_clp"]:
            extra += f" Si algunos son el mismo problema o corren a la vez, quedaría en {pesos(meta['mejor_caso_clp'])}."
        if sin_cifra:
            extra += f" No incluye {sin_cifra} {'aviso' if sin_cifra == 1 else 'avisos'} sin cifra completa: podría ser peor."
        ya_avisada = any(f["hallazgo"].causa == "caja" for f in filas)  # si el agente de caja no avisó, esta es la única alerta: pide decisión
        extra += " Este aviso informa: se resuelve decidiendo los demás avisos de la obra." if ya_avisada else " Conviene revisar hoy el plan de caja con gerencia."
        prioridad, orden_por = puntaje("meta", "critica", 1, meta["empeora_clp"], tipo_obra)
        avisos.append(nuevo("meta/caja", severidad="critica", prioridad=prioridad, orden_por=orden_por, para="Gerente de finanzas", requiere_decision=not ya_avisada, datos_al=min(filter(None, datos_al.values()), default=None),
                            titulo="Los problemas de la obra empeoran la falta de caja" if ya_avisada else "Los problemas de la obra dejan sin caja",
                            texto=f"Con los problemas encontrados, la caja cruza la línea roja en {mes(meta['cruza_en'])} y el peor mes queda en "
                                  f"{pesos(meta['peor_saldo_clp'])}, {pesos(meta['empeora_clp'])} menos que sin estos problemas.{extra}"))
    if sin_revisar:
        severidad = "critica" if "caja" in sin_revisar else "media"
        prioridad, orden_por = puntaje("sin_revisar", severidad, 1, None, tipo_obra)
        avisos.append(nuevo("meta/sin_revisar", severidad=severidad, prioridad=prioridad, orden_por=orden_por, para="Administrador de obra",
                            requiere_decision=False, titulo="Quedó una parte sin revisar: " + ", ".join(sorted(sin_revisar)),
                            texto="No significa que esté todo bien. " + " ".join(f"{k}: {x}." for k, x in sorted(sin_revisar.items()))))
    return avisos
