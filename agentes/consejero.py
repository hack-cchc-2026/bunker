"""Consejero: grafo de LangGraph que compara opciones, recomienda una y sigue el caso hasta la respuesta.

  comparar -> redactar -> proponer -> [decide el gerente] -> anotar_decision -> [responde la contraparte] -> anotar_respuesta
     ^                                                                                                          |
     +--------------------------- no aceptó: vuelve a comparar sin esa opción ---------------------------------+

Las cifras salen de acciones.py. La IA solo redacta el mensaje, y lo envía una persona.
La proyección cambia únicamente cuando alguien confirma que la contraparte aceptó.
"""
import hashlib
import json
import re
import uuid
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from psycopg.types.json import Jsonb

import acciones  # primero: agrega api/ y motor/ a la ruta
import cierre
import datos
import redactor

ESTADOS = ("aprobado", "editado", "rechazado")
OJO = " Ojo: el contratista "  # desde aquí el aviso habla de la caja de otra empresa: servidor.py lo quita a quien no puede verla
MENSAJES = {
    "calendario": ("la inmobiliaria", "Nos informaron que los estados de pago de {obra} se pagarán a {dias_avisados} días. "
                   "Para mantener el ritmo de la obra, les proponemos un calendario con pago a {dias_propuestos} días como máximo "
                   "desde que presentamos cada estado de pago: hasta {dias_revision} para aprobarlo y {dias_factura} desde que reciben "
                   "la factura. ¿Podemos coordinar una reunión para revisarlo?"),
    "traspaso": ("los contratistas y proveedores de la obra", "Por un cambio en las fechas de pago de {obra}, necesitamos "
                 "acordar con ustedes un nuevo calendario, que mueve los pagos pendientes {semanas} semanas. ¿Pueden revisarlo con nosotros?"),
    "compra": ("el proveedor", "Queremos adelantar compras de {partida} para {obra}, por cerca de {compra} millones de pesos. "
               "¿Nos pueden enviar una cotización con entrega programada y el precio que mantienen?"),
    "linea": ("el banco", "Necesitamos evaluar una línea de crédito de hasta {monto} millones de pesos para el capital de "
              "trabajo de {obra}. ¿Qué condiciones y antecedentes necesitan para revisarla?"),
}


class Conflicto(Exception):
    """El aviso ya se resolvió, o la caja cambió después de la propuesta."""


class Estado(TypedDict, total=False):
    proyecto: str
    hilo: str
    evento: dict        # dias_pactados, dias_pago, dias_base
    origen: dict        # el cobro atrasado que lo activó; None si lo pidió una persona
    pedido_por: str | None  # quién pidió el consejo o anotó el cobro, si entró con llave
    contratista: str | None
    parametros: dict
    descartadas: list   # opciones que la contraparte no aceptó
    comparacion: dict
    huella: list        # con qué datos se calculó: la obra y el contratista
    opcion: str
    mensaje: str
    redactado_por: str
    aviso: int
    decision: dict
    respuesta: dict
    resultado: str      # sin_problema | sin_opciones | pendiente | aprobado | editado | rechazado | aplicado


def _plano(x):
    return json.loads(json.dumps(x, default=str))


def _leer(con, id):
    p = datos.leer(con, id)
    if not p:
        raise LookupError(f"No existe el proyecto {id}")
    return p


def _huella(p):
    """Cambia si cambia cualquier monto o mes de la obra: ahí la propuesta ya no vale."""
    if not p:
        return None
    flujo = {x["id"]: {m: [c["proyectado"], c["real"]] for m, c in sorted(x["flujo"].items())} for x in p["partidas"]}
    return hashlib.sha256(json.dumps([p["mes_actual"], p["caja_inicial"], flujo], sort_keys=True).encode()).hexdigest()


def _huellas(con, proyecto, contratista):
    return [_huella(_leer(con, proyecto)), _huella(_leer(con, contratista)) if contratista else None]


def vigente(con, a):
    """False si la caja cambió desde la propuesta. None si no es un consejo abierto o rechazado: rechazar no quita el atraso."""
    pr = a["propuesta"] or {}
    if pr.get("agente") != "consejero" or pr["seguimiento"] not in ("espera_decision", "espera_respuesta", "cerrado"):
        return None
    return _huellas(con, a["proyecto"], pr.get("contratista")) == pr.get("huella")


def bloquear(con, proyecto):
    """Un solo paso a la vez por obra: pedir, decidir o responder. Dura hasta cerrar la conexión."""
    con.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"{proyecto}:consejero",))


def _cerrar_vigentes(con, proyecto):
    """Solo hay un consejo vivo por obra. El pendiente se rechaza; el aprobado que esperaba respuesta queda reemplazado."""
    con.execute("update bunker.avisos set estado = 'rechazado', decidido_por = 'sistema', decidido = now(), "
                "motivo = 'Reemplazado por una consulta nueva', propuesta = propuesta || '{\"seguimiento\": \"reemplazado\"}' "
                "where proyecto = %s and estado = 'pendiente' and propuesta->>'agente' = 'consejero'", (proyecto,))
    con.execute("update bunker.avisos set propuesta = propuesta || '{\"seguimiento\": \"reemplazado\"}' where proyecto = %s "
                "and propuesta->>'agente' = 'consejero' and propuesta->>'seguimiento' = 'espera_respuesta'", (proyecto,))


def cerrar_todo(con, proyecto):
    """La caja alcanza: lo propuesto ya no hace falta. Lo rechazado conserva quién, cuándo y por qué, pero deja de alertar."""
    _cerrar_vigentes(con, proyecto)
    con.execute("update bunker.avisos set propuesta = propuesta || '{\"seguimiento\": \"reemplazado\"}' where proyecto = %s "
                "and propuesta->>'agente' = 'consejero' and propuesta->>'seguimiento' = 'cerrado'", (proyecto,))


def _cobros(p):
    return {x["id"]: {m: c["proyectado"] for m, c in x["flujo"].items() if m > p["mes_actual"]}
            for x in p["partidas"] if x["sentido"] == "ingreso" and x["tipo"] != "credito"}


def _con_base(con, p, evento):
    """Si ya se aplicó otro plazo y nada cambió después, vuelve a los cobros originales y cuenta el atraso completo."""
    a = con.execute("select propuesta->'base' as base from bunker.avisos where proyecto = %s and "
                    "propuesta->>'seguimiento' = 'aplicado' order by id desc limit 1", (p["id"],)).fetchone()
    base = a and a["base"]
    if not base or base["huella"] != _huella(p) or base["dias_vigentes"] != evento["dias_pactados"]:
        return p, {**evento, "dias_base": evento["dias_pactados"]}
    for x in p["partidas"]:
        if x["id"] in base["cobros"]:
            x["flujo"] = {m: c for m, c in x["flujo"].items() if m <= p["mes_actual"]}
            x["flujo"].update({int(m): {"proyectado": v, "real": None} for m, v in base["cobros"][x["id"]].items()})
    return p, {**evento, "dias_base": base["dias_base"]}


def _plata(n):
    return f"${abs(n):,.0f}".replace(",", ".") + " millones"


def _opcion(e, id):
    return next(o for o in e["comparacion"]["opciones"] if o["id"] == id)


def _escribir(e, id, obra):
    destinatario, borrador = MENSAJES[id]
    d = _opcion(e, id)["datos"]
    if id == "calendario" and d["dias_pago"] <= acciones.DIAS_FACTURA:  # no queda plazo que repartir
        borrador = re.sub(r" desde que presentamos.*?la factura", "", borrador)
    campos = {"obra": obra, "dias_avisados": e["evento"]["dias_pago"], "dias_propuestos": d["dias_pago"],
              "dias_factura": acciones.DIAS_FACTURA, "dias_revision": d["dias_pago"] - acciones.DIAS_FACTURA,
              "semanas": d.get("semanas"), "partida": str(d.get("partida", "")).split(":")[-1].strip(),
              "compra": f"{d.get('compra', 0):.0f}", "monto": f"{d.get('monto', 0):.0f}"}
    return redactor.mensaje(borrador, destinatario, campos)


def resumen(e, obra):
    c, ev = e["comparacion"], e["evento"]
    s = c["sin_actuar"]
    texto = (f"Si la inmobiliaria paga {obra} a {ev['dias_pago']} días en vez de {ev['dias_pactados']}, falta caja desde "
             f"{s['sin_caja']}. El peor mes es {s['mes_peor']}, con {_plata(s['saldo_peor'])} menos de lo necesario.")
    if e["descartadas"]:
        texto = f"No aceptaron: {', '.join(acciones.NOMBRES[i].lower() for i in e['descartadas'])}. " + texto
    if not c["recomendada"]:
        if any(o.get("ilegal") and len(o["por_que_no"]) == 1 for o in c["opciones"]):
            return texto + " La línea de crédito alcanza, pero a esta tasa supera el máximo legal: hay que conseguir una más baja."
        return texto + " Ninguna opción alcanza por sí sola: hay que combinar medidas."
    o = _opcion(e, c["recomendada"])
    plazo = f", a {o['datos']['dias_pago']} días como máximo" if o["id"] == "calendario" else ""
    n = o["costo"]
    costo = "No tiene costo financiero." if n <= 0 else "Cuesta menos de $1 millón." if n <= 0.5 else f"Cuesta {_plata(n)}."
    texto += f" Recomiendo: {o['nombre'].lower()}{plazo}. "
    texto += "La caja llega justo a cero. " if o["constructora"]["saldo_peor"] < 0.5 else \
             f"A fin de mes, la caja no baja de {_plata(o['constructora']['saldo_peor'])}. "
    if o["id"] == "calendario":  # la cuenta es mensual: el mismo aviso de pantalla/salvedades.js
        texto += "Hay que fijar la fecha de cada pago. "
    otro = o["contratista"]
    if otro and otro["sin_caja"]:  # la regla no lo hunde más, pero la persona debe saberlo antes de decidir
        costo += f"{OJO}ya estaba sin caja y sigue así desde {otro['sin_caja']}."
    return texto + costo


# --- Pasos del grafo ---
def comparar(e: Estado):
    with datos.conectar() as con:
        p = _leer(con, e["proyecto"])
        otro = _leer(con, e["contratista"]) if e.get("contratista") else None
        huella = [_huella(p), _huella(otro)]
        p, evento = _con_base(con, p, e["evento"])
    c = acciones.comparar(p, evento, otro, e["parametros"], e["descartadas"])
    r = "sin_problema" if not c["sin_actuar"]["sin_caja"] else "pendiente" if c["recomendada"] else "sin_opciones"
    return {"comparacion": _plano(c), "huella": huella, "opcion": c["recomendada"], "resultado": r}


def redactar(e: Estado):
    if not e["opcion"]:
        return {"mensaje": "", "redactado_por": "plantilla"}
    with datos.conectar() as con:
        obra = _leer(con, e["proyecto"])["nombre"]
    texto, por = _escribir(e, e["opcion"], obra)
    return {"mensaje": texto, "redactado_por": por}


def proponer(e: Estado):
    """Un aviso por ronda. Si LangGraph repite el paso, encuentra el que ya dejó."""
    ronda = len(e["descartadas"])
    with datos.conectar() as con:
        previo = con.execute("select id from bunker.avisos where propuesta->>'hilo' = %s and propuesta->>'ronda' = %s",
                             (e["hilo"], str(ronda))).fetchone()
        if previo:
            return {"aviso": previo["id"]}
        obra = _leer(con, e["proyecto"])["nombre"]
        _cerrar_vigentes(con, e["proyecto"])
        propuesta = {"agente": "consejero", "hilo": e["hilo"], "ronda": ronda, "opcion": e["opcion"],
                     "contratista": e.get("contratista"), "parametros": e["parametros"], "mensaje": e["mensaje"],
                     "redactado_por": e["redactado_por"], "huella": e["huella"], "seguimiento": "espera_decision",
                     "origen": e.get("origen"), "pedido_por": e.get("pedido_por"), **e["comparacion"]}
        a = con.execute("insert into bunker.avisos (proyecto, tipo, mensaje, propuesta) values (%s, 'consejo', %s, %s) "
                        "returning id", (e["proyecto"], " ".join(filter(None, ((e.get("origen") or {}).get("texto"), resumen(e, obra)))), Jsonb(propuesta))).fetchone()
    return {"aviso": a["id"]}


def esperar_decision(e: Estado):
    return {"decision": interrupt({"aviso": e["aviso"], "espera": "decision"})}


def anotar_decision(e: Estado):
    d = e["decision"]
    opcion = d.get("opcion") or e["opcion"]
    texto, por = e["mensaje"], e["redactado_por"]
    if d.get("mensaje"):
        texto, por = d["mensaje"], "persona"
    elif opcion != e["opcion"]:
        with datos.conectar() as con:
            obra = _leer(con, e["proyecto"])["nombre"]
        texto, por = _escribir(e, opcion, obra)
    sigue = {"opcion": opcion, "mensaje": texto, "redactado_por": por,
             "seguimiento": "cerrado" if d["estado"] == "rechazado" else "espera_respuesta"}
    with datos.conectar() as con:
        a = con.execute("select estado, decidido_por from bunker.avisos where id = %s for update", (e["aviso"],)).fetchone()
        if a["estado"] == "pendiente":
            con.execute("update bunker.avisos set estado = %s, decidido_por = %s, decidido = now(), motivo = %s, "
                        "propuesta = propuesta || %s where id = %s",
                        (d["estado"], d["persona"], d.get("motivo"), Jsonb(sigue), e["aviso"]))
        elif (a["estado"], a["decidido_por"]) != (d["estado"], d["persona"]):  # si son iguales, es un reintento
            raise Conflicto(f"El consejo {e['aviso']} ya fue {a['estado']} por {a['decidido_por']}")
    return {"opcion": opcion, "mensaje": texto, "redactado_por": por, "resultado": d["estado"]}


def esperar_respuesta(e: Estado):
    return {"respuesta": interrupt({"aviso": e["aviso"], "espera": "respuesta"})}


def anotar_respuesta(e: Estado):
    r = e["respuesta"]
    sigue = "aplicado" if r["acepta"] else "no_aceptado"
    with datos.conectar() as con:
        a = con.execute("select propuesta->>'seguimiento' as s from bunker.avisos where id = %s for update",
                        (e["aviso"],)).fetchone()
        if a["s"] == "espera_respuesta":
            extra = {"base": _aplicar(con, e)} if r["acepta"] else {}
            con.execute("update bunker.avisos set propuesta = propuesta || %s || jsonb_build_object('respuesta', %s::jsonb || "
                        "jsonb_build_object('fecha', now()), 'seguimiento', %s::text) where id = %s",
                        (Jsonb(extra), Jsonb(r), sigue, e["aviso"]))
        elif a["s"] != sigue:  # si son iguales, es un reintento y ya quedó guardado
            raise Conflicto(f"El consejo {e['aviso']} ya está {a['s']}")
    if r["acepta"]:
        return {"resultado": "aplicado"}
    return {"descartadas": e["descartadas"] + [e["opcion"]]}


def _aplicar(con, e):
    """Guarda la proyección con el plazo nuevo y la opción. `original` y lo ya cerrado no se tocan.

    Devuelve los cobros a su plazo base, por si la inmobiliaria vuelve a cambiar el plazo.
    """
    con.execute("select 1 from bunker.proyectos where id = %s for update", (e["proyecto"],))
    p = _leer(con, e["proyecto"])
    if _huellas(con, e["proyecto"], e.get("contratista")) != e["huella"]:
        raise Conflicto("La caja cambió después de esta propuesta. Pide un consejo nuevo")
    p, evento = _con_base(con, p, e["evento"])
    cobros = _cobros(p)
    nuevo, _, d = acciones.construir(e["opcion"], p, evento, None, e["parametros"])
    con.execute("update bunker.flujo set proyectado = 0 where proyecto = %s and mes > %s", (p["id"], p["mes_actual"]))
    for x in nuevo["partidas"]:
        con.execute("insert into bunker.partidas (proyecto, id, nombre, sentido, tipo) values (%s, %s, %s, %s, %s) "
                    "on conflict do nothing", (p["id"], x["id"], x["nombre"], x["sentido"], x["tipo"]))
    datos.guardar_cierre(con, nuevo)
    # El plazo vigente queda guardado: así un consejo posterior no cuenta dos veces el mismo atraso.
    con.execute("insert into bunker.supuestos (proyecto, id, nombre, unidad, valor, fecha, fuente) values "
                "(%s, 'dias_pago', 'Plazo de pago del mandante', 'días', %s, current_date, %s) on conflict (proyecto, id) "
                "do update set valor = excluded.valor, fecha = excluded.fecha, fuente = excluded.fuente",
                (p["id"], d["dias_pago"], f"Confirmado por {e['respuesta']['persona']}"))
    return {"dias_base": evento["dias_base"], "dias_vigentes": d["dias_pago"], "cobros": cobros,
            "huella": _huella(_leer(con, p["id"]))}


def construir(memoria):
    g = StateGraph(Estado)
    for paso in (comparar, redactar, proponer, esperar_decision, anotar_decision, esperar_respuesta, anotar_respuesta):
        g.add_node(paso.__name__, paso)
    g.add_edge(START, "comparar")
    g.add_conditional_edges("comparar", lambda e: END if e["resultado"] == "sin_problema" else "redactar", ["redactar", END])
    g.add_edge("redactar", "proponer")
    g.add_edge("proponer", "esperar_decision")
    g.add_edge("esperar_decision", "anotar_decision")
    g.add_conditional_edges("anotar_decision", lambda e: END if e["resultado"] == "rechazado" else "esperar_respuesta",
                            ["esperar_respuesta", END])
    g.add_edge("esperar_respuesta", "anotar_respuesta")
    g.add_conditional_edges("anotar_respuesta", lambda e: END if e["resultado"] == "aplicado" else "comparar", ["comparar", END])
    return g.compile(checkpointer=memoria)


# --- Uso desde la API ---
def aconsejar(grafo, proyecto, dias_pago, dias_pactados=None, contratista=None, parametros=None, origen=None, visto=None,
              pedido_por=None):
    """`origen` viene solo si lo activó un cobro atrasado. En ese caso no puede anular lo que ya aprobó una persona.

    `visto` es el caso que la persona tiene en pantalla: así una pestaña vieja no anula un acuerdo que no muestra.
    """
    with datos.conectar() as con:
        bloquear(con, proyecto)
        if visto is not None:
            a = con.execute("select concat(id, ' ', propuesta->>'seguimiento') as caso from bunker.avisos where proyecto = %s "
                            "and propuesta->>'agente' = 'consejero' order by id desc limit 1", (proyecto,)).fetchone()
            if visto != (a["caso"] if a else ""):
                raise Conflicto("Este caso cambió mientras lo mirabas. Revisa cómo quedó antes de calcular de nuevo")
        if origen:
            a = con.execute("update bunker.avisos set propuesta = propuesta || jsonb_build_object('atraso_mayor', %s::jsonb) "
                            "where proyecto = %s and propuesta->>'agente' = 'consejero' "
                            "and propuesta->>'seguimiento' = 'espera_respuesta' returning id", (Jsonb(origen), proyecto)).fetchone()
            if a:
                return {"proyecto": proyecto, "resultado": "espera_respuesta", "aviso": a["id"], "recomendada": None}
        p = _leer(con, proyecto)
        vigente = next((s["valor"] for s in p["supuestos"] if s["id"] == "dias_pago"), 30)
        evento = {"dias_pago": dias_pago, "dias_pactados": int(dias_pactados or vigente)}
        # Si un cobro se atrasa más que esto, anunciado o detectado, es solo una pregunta: se responde, y la alerta no cambia.
        u = con.execute("select propuesta->>'seguimiento' as paso from bunker.avisos where proyecto = %s "
                        "and propuesta->>'agente' = 'consejero' order by id desc limit 1", (proyecto,)).fetchone()
        # Con 365, el tope de una consulta, siempre se calcula. Una fecha anunciada que ya venció no tapa el atraso detectado.
        if not origen and dias_pago < 365 and u and u["paso"] in ("cerrado", "espera_decision") and con.execute(
                "select 1 from bunker.cobros where proyecto = %s and pagado is null and case when pago_anunciado >= current_date "
                "then pago_anunciado - presentado else greatest(pago_anunciado - presentado, dias_consultados) end > %s limit 1",
                (proyecto, dias_pago)).fetchone():
            c = comparar({"proyecto": proyecto, "contratista": contratista, "parametros": parametros or {}, "descartadas": [], "evento": evento})
            return {"proyecto": proyecto, "resultado": "solo_pregunta", "aviso": None, "recomendada": None,
                    "sin_actuar": {k: c["comparacion"]["sin_actuar"][k] for k in ("saldo_peor", "mes_peor", "sin_caja")}}
        hilo = f"consejero:{proyecto}:{uuid.uuid4()}"
        e = grafo.invoke({"proyecto": proyecto, "hilo": hilo, "contratista": contratista, "parametros": parametros or {},
                          "origen": origen, "pedido_por": pedido_por, "descartadas": [], "evento": evento},
                         {"configurable": {"thread_id": hilo}})
        if e["resultado"] == "sin_problema":
            cerrar_todo(con, proyecto)
    return {"proyecto": proyecto, "resultado": e["resultado"], "aviso": e.get("aviso"),
            "recomendada": e["opcion"] if e["resultado"] == "pendiente" else None}


def _entregar(grafo, hilo, clave, valor):
    """Da la respuesta humana al grafo. Si un intento anterior falló a medias, vale la respuesta nueva."""
    cfg = {"configurable": {"thread_id": hilo}}
    for _ in range(5):
        sigue = grafo.get_state(cfg).next
        if sigue == (f"esperar_{clave}",):
            return grafo.invoke(Command(resume=valor), cfg)
        if sigue == (f"anotar_{clave}",):
            grafo.update_state(cfg, {clave: valor}, as_node=f"esperar_{clave}")
            return grafo.invoke(None, cfg)
        if not sigue:
            break
        grafo.invoke(None, cfg)  # termina el paso que había quedado a medias
    raise Conflicto("Este caso no se puede retomar. Pide un consejo nuevo")


def _retomar(grafo, aviso, clave, valor, exige_vigente):
    with datos.conectar() as con:
        a = con.execute("select proyecto, propuesta from bunker.avisos where id = %s", (aviso,)).fetchone()
        if not a or (a["propuesta"] or {}).get("agente") != "consejero":
            raise LookupError(f"No existe el consejo {aviso}")
        bloquear(con, a["proyecto"])
        a = con.execute("select proyecto, estado, propuesta from bunker.avisos where id = %s", (aviso,)).fetchone()
        pr = a["propuesta"]
        cfg = {"configurable": {"thread_id": pr["hilo"]}}
        if pr["seguimiento"] == "no_aceptado" and valor.get("acepta") is False:
            if con.execute("select 1 from bunker.avisos where proyecto = %s and id > %s and propuesta->>'agente' = 'consejero' limit 1",
                           (a["proyecto"], aviso)).fetchone():  # reintentar el viejo anularía el nuevo
                raise Conflicto("Ya hay un caso más nuevo en esta obra")
            s = grafo.get_state(cfg)
            if s.values.get("aviso") == aviso and s.next and s.next[0] in ("anotar_respuesta", "comparar", "redactar", "proponer"):
                return grafo.invoke(None, cfg)  # ya estaba anotado; faltó proponer lo que sigue
            if s.values.get("aviso") == aviso and not s.next and s.values.get("resultado") == "sin_problema":
                return s.values  # la caja ya alcanzaba; faltó cerrar el caso
        if pr["seguimiento"] != f"espera_{clave}":
            raise Conflicto(f"El consejo {aviso} no está esperando eso: {a['estado']}, {pr['seguimiento']}")
        if exige_vigente and _huellas(con, a["proyecto"], pr.get("contratista")) != pr["huella"]:
            raise Conflicto("La caja cambió después de esta propuesta. Pide un consejo nuevo")
        if valor.get("opcion") and valor["opcion"] not in {o["id"] for o in pr["opciones"]}:
            raise ValueError(f"La opción {valor['opcion']!r} no está en esta propuesta")
        if valor.get("estado") in ("aprobado", "editado") and not (valor.get("opcion") or pr["opcion"]):
            raise ValueError("No hay una opción recomendada: elige una o rechaza")
        # Las demás advertencias son criterio de negocio y la persona puede decidir distinto. Esta es la ley.
        ilegal = next((o.get("ilegal") for o in pr["opciones"] if o["id"] == (valor.get("opcion") or pr["opcion"])), None)
        if valor.get("estado") in ("aprobado", "editado") and ilegal:
            raise ValueError(f"No se puede aprobar: {ilegal}. Pide un consejo con una tasa más baja")
        return _entregar(grafo, pr["hilo"], clave, valor)


def decidir(grafo, aviso, estado, persona, motivo=None, opcion=None, mensaje=None):
    persona, motivo, mensaje = persona.strip(), (motivo or "").strip() or None, (mensaje or "").strip() or None
    if estado not in ESTADOS:
        raise ValueError(f"La decisión debe ser una de {ESTADOS}")
    if not persona:
        raise ValueError("Falta quién decide")
    if estado == "rechazado" and not motivo:
        raise ValueError("Para rechazar hay que decir por qué")
    if (estado == "editado") != bool(opcion or mensaje):
        raise ValueError("Otra opción u otro mensaje van solo, y siempre, al editar")
    e = _retomar(grafo, aviso, "decision", {"estado": estado, "persona": persona, "motivo": motivo,
                                                  "opcion": opcion, "mensaje": mensaje}, estado != "rechazado")
    return {"aviso": aviso, "resultado": e["resultado"], "opcion": e["opcion"], "mensaje": e["mensaje"],
            "redactado_por": e["redactado_por"]}


def responder(grafo, aviso, acepta, persona, motivo=None):
    """Una persona anota lo que respondió la contraparte. Si no aceptó, el agente propone lo que sigue."""
    if not persona.strip():
        raise ValueError("Falta quién anota la respuesta")
    e = _retomar(grafo, aviso, "respuesta", {"acepta": acepta, "persona": persona.strip(), "motivo": motivo}, acepta)
    if e["resultado"] == "sin_problema":  # no aceptaron, pero con la caja de hoy ya alcanza: el caso terminó
        with datos.conectar() as con:
            con.execute("update bunker.avisos set propuesta = propuesta || '{\"seguimiento\": \"reemplazado\"}' where id = %s", (aviso,))
    nuevo = e["aviso"] if e["aviso"] != aviso else None
    return {"aviso": aviso, "resultado": e["resultado"], "aviso_nuevo": nuevo, "recomendada": e["opcion"] if nuevo else None}
