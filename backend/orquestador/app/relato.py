"""Cuenta una revisión ya terminada, para el registro de eventos. Solo lee el resultado: no cambia cifras ni decisiones."""
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import en_palabras, mes
from bunker_shared.registro import evento

GRAVEDAD = {"critica": 0, "media": 1, "baja": 2}


def _tramo(tiempos, quien):
    """Desde que partió el primero hasta que terminó el último: van a la vez."""
    t = tiempos.get(quien)
    return {"inicio": min(i for i, _ in t), "fin": max(f for _, f in t)} if t else {}


def _meta(m, efecto, filas):
    if m is None:
        return "No se pudo proyectar la caja"
    if m["cumple"]:
        return "Con todo junto, la caja no cruza la línea roja"
    cruza = f"La caja cruza la línea roja en {mes(m['cruza_en'])}"
    cuestan = {f["hallazgo"].causa for f in filas if f["hallazgo"].efecto_caja.costo_clp}
    suma = (["el material" if cuestan == {"materiales"} else "los costos encontrados"] if efecto["costo_clp"] else []) + (["los días de atraso"] if efecto["dias_atraso"] else [])
    if not suma or m["empeora_clp"] <= 0:  # nada la empeora: es la misma cifra que ya dio el agente de caja
        return cruza
    peor = m["peor_saldo_clp"]
    return f"Sumando {' y '.join(suma)}, en el peor mes {'faltarían' if peor < 0 else 'quedarían'} {en_palabras(abs(peor))}. {cruza}"


def de_revision(r, tiempos, inicio):
    obra, filas = r["obra_id"], r["hallazgos"]
    eventos, veredictos = [], {}
    for nombre, estado in r["agentes"].items():
        suyos = sorted((f["hallazgo"] for f in filas if f["hallazgo"].causa == nombre), key=lambda h: (GRAVEDAD[h.severidad], -(h.impacto_clp or 0)))
        resumen = r["sin_revisar"].get(nombre) if estado != "ok" else suyos[0].titulo if suyos else "Revisó y no encontró problemas"
        eventos.append(evento(nombre, "reviso", resumen, estado={"ok": "ok", "error": "falla"}.get(estado, "duda"), obra=obra,
                              cuantos=len(suyos), severidad=suyos[0].severidad if suyos else None, **_tramo(tiempos, nombre)))
    eventos += [evento(nombre, "reviso", "No está conectado", estado="falla", obra=obra, cuantos=0, severidad=None) for nombre in r["sin_conectar"]]
    for f in filas:
        v = veredictos.setdefault(f["hallazgo"].causa, {})
        que = f["veredicto"].resultado if f["veredicto"] else "sin_revisar"
        v[que] = v.get(que, 0) + 1
    if filas:
        total = {q: sum(v.get(q, 0) for v in veredictos.values()) for q in ("confirmada", "contradicha", "sin_contraste", "sin_revisar")}
        eventos.append(evento("supervisor", "contrasto", estado="falla" if total["sin_revisar"] else "ok", obra=obra, veredictos=veredictos, total=total, **_tramo(tiempos, "supervisor")))
    eventos.append(evento("orquestador", "proyecto", _meta(r["meta"], r["efecto_con_dudas"]["peor"], filas), estado="ok" if r["meta"] else "falla", obra=obra, **_tramo(tiempos, "meta")))
    if r["avisos"]:
        perdidos = sum(a["estado"] == "no_entregado" for a in r["avisos"])
        eventos.append(evento("notificaciones", "guardo", estado="falla" if perdidos else "ok", obra=obra, cuantos=len(r["avisos"]) - perdidos, perdidos=perdidos, **_tramo(tiempos, "notificaciones")))
    return [*eventos, evento("orquestador", "fin", inicio=inicio, obra=obra)]


def de_comparacion(r, obra, inicio, tasa=None):
    """`r` es la comparación del agente de financiamiento, o la falla. `tasa`: la de la línea, si se pidió otra."""
    if isinstance(r, FallaVecino):
        faltan = r.codigo in (409, 422)
        return evento("financiamiento", "comparo", "Faltan datos para comparar las salidas" if faltan else "No respondió", estado="duda" if faltan else "falla", inicio=inicio, obra=obra)
    elegida = next((o["nombre"] for o in r["opciones"] if o["id"] == r["recomendada"]), None)
    return evento("financiamiento", "comparo", f"Con pago a {r['dias_avisados']} días{f' y la línea al {tasa:.2f} % mensual'.replace('.', ',') if tasa is not None else ''}: {elegida[0].lower() + elegida[1:] if elegida else 'ninguna salida alcanza'}", inicio=inicio, obra=obra)
