"""La meta: que la caja no cruce la línea roja dentro del horizonte. Aquí se decide qué hacer con cada hallazgo.

Las reglas están en código, sin IA: un agente puede pedir más atención, nunca menos.
"""
from concurrent.futures import ThreadPoolExecutor

from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Aviso, Veredicto, pesos


def decidir(h, veredicto, deriva_siempre=frozenset()):
    """(decisión, por qué). Lo que mueve plata, es grave o no calza va siempre a una persona."""
    if veredicto is None:
        return "escalar", "El supervisor no pudo revisarlo"
    if veredicto.resultado == "contradicha":
        return "escalar", "Dos fuentes dicen cosas distintas"
    if h.severidad == "critica":
        return "escalar", "Es crítico"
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
    Días: pueden correr a la vez (vale el mayor) o uno tras otro (se suman). En la misma partida vale el mayor.
    """
    costos, dias_min, dias_max, sin_cuantificar = {}, {}, {}, []
    for h in confirmados:
        e = h.efecto_caja
        if e.costo_clp is None or e.dias_atraso_max is None:
            sin_cuantificar.append(h.id)
        costos.setdefault(h.partida, []).append(e.costo_clp or 0)
        dias_min[h.partida] = max(dias_min.get(h.partida, 0), e.dias_atraso_min or 0)
        dias_max[h.partida] = max(dias_max.get(h.partida, 0), e.dias_atraso_max or 0)
    return {"mejor": {"costo_clp": sum(max(c) for c in costos.values()), "dias_atraso": max(dias_min.values(), default=0)},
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


def revisar_obra(vecinos, desde=None, disparador="diario"):
    sin_revisar, hallazgos, estados = {}, [], {}
    # La caja se revisa siempre entera: la meta depende de ella aunque nada haya cambiado.
    for nombre, r in _a_la_vez(lambda n: vecinos.correr(n, None if n == "caja" else desde, disparador), vecinos.conectados()):
        if isinstance(r, FallaVecino):
            estados[nombre], sin_revisar[nombre] = "error", str(r)
            continue
        estados[nombre] = r.estado
        if r.estado in ("error", "sin_datos"):
            sin_revisar[nombre] = r.mensaje
        hallazgos += r.hallazgos

    filas, confirmados = [], []
    for h, v in _a_la_vez(vecinos.contrastar, hallazgos):
        v = v if isinstance(v, Veredicto) else None
        decision, motivo = decidir(h, v, vecinos.deriva_siempre())
        if v and v.resultado == "confirmada":
            confirmados.append(h)
        filas.append({"hallazgo": h, "veredicto": v, "decision": decision, "motivo": motivo})

    efecto, meta = juntar(confirmados), None
    try:
        sola, mejor, meta = vecinos.proyectar(), vecinos.proyectar(**efecto["mejor"]), vecinos.proyectar(**efecto["peor"])
        meta["empeora_clp"] = sola["peor_saldo_clp"] - meta["peor_saldo_clp"]
        meta["mejor_caso_clp"] = mejor["peor_saldo_clp"]
    except (FallaVecino, KeyError):
        meta = None
        sin_revisar.setdefault("caja", "No se pudo proyectar la caja")

    avisos = armar_avisos(vecinos.tenant, vecinos.obra, filas, meta, sin_revisar)
    entregas = [{"clave": a.clave, "estado": "no_entregado" if isinstance(r, FallaVecino) else r["estado"]}
                for a, r in _a_la_vez(vecinos.avisar, avisos)]
    return {"obra_id": vecinos.obra, "agentes": estados, "sin_conectar": vecinos.sin_conectar(), "sin_revisar": sin_revisar,
            "hallazgos": filas, "efecto_conjunto": efecto, "meta": meta, "avisos": entregas}


def armar_avisos(tenant, obra, filas, meta, sin_revisar):
    nuevo = lambda clave, **x: Aviso(clave=clave, tenant_id=tenant, obra_id=obra, **x)
    avisos = []
    for f in filas:
        h, v = f["hallazgo"], f["veredicto"]
        texto = f"{h.accion_recomendada}. Motivo del aviso: {f['motivo'].lower()}. Respaldo: {v.detalle if v else 'sin revisar por el supervisor'}."
        avisos.append(nuevo(h.id, severidad="media" if v and v.resultado == "contradicha" and h.severidad == "baja" else h.severidad,
                            para=h.decide, titulo=h.titulo, texto=texto, requiere_decision=f["decision"] == "escalar"))
    if meta and not meta["cumple"] and meta["empeora_clp"] > 0:
        avisos.append(nuevo("meta/caja", severidad="critica", para="Gerente de finanzas", requiere_decision=True,
                            titulo="Los problemas de la obra empeoran la falta de caja",
                            texto=f"Si todo lo confirmado se suma, la caja cruza la línea roja en {meta['cruza_en'][:7]} y el peor mes queda en "
                                  f"{pesos(meta['peor_saldo_clp'])}, {pesos(meta['empeora_clp'])} menos que sin estos problemas. "
                                  f"Si algunos son el mismo problema o corren a la vez, quedaría en {pesos(meta['mejor_caso_clp'])}."))
    if sin_revisar:
        avisos.append(nuevo("meta/sin_revisar", severidad="critica" if "caja" in sin_revisar else "media", para="Administrador de obra",
                            requiere_decision=False, titulo="Quedó una parte sin revisar: " + ", ".join(sorted(sin_revisar)),
                            texto="No significa que esté todo bien. " + " ".join(f"{k}: {x}." for k, x in sorted(sin_revisar.items()))))
    return avisos
