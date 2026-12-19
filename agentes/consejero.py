"""Consejero: grafo de LangGraph que compara opciones, recomienda una y sigue el caso hasta la respuesta.

  comparar -> redactar -> proponer -> [decide el gerente] -> anotar_decision -> [responde la contraparte] -> anotar_respuesta
     ^                                                                                                          |
     +--------------------------- no aceptó: vuelve a comparar sin esa opción ---------------------------------+

Las cifras salen de acciones.py. La IA solo redacta el mensaje, y lo envía una persona.
La proyección cambia únicamente cuando alguien confirma que la contraparte aceptó.
"""
import json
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
MENSAJES = {
    "calendario": ("la inmobiliaria", "Nos informaron que los estados de pago de {obra} se pagarán a {dias_avisados} días. "
                   "Para mantener el ritmo de la obra, les proponemos un calendario con pago a {dias_propuestos} días como máximo. "
                   "¿Podemos coordinar una reunión para revisarlo?"),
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
    evento: dict        # dias_pactados, dias_pago
    contratista: str | None
    parametros: dict
    descartadas: list   # opciones que la contraparte no aceptó
    comparacion: dict
    huella: dict        # caja con la que se calculó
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
    """Lo que hace válida una propuesta: los saldos de cada mes. TIR y ROI no cambian el consejo."""
    i = cierre.indicadores(p)
    return _plano({"mes_actual": p["mes_actual"], "meses": i["meses"]})


def _plata(n):
    return f"${abs(n):,.0f}".replace(",", ".") + " millones"


def _opcion(e, id):
    return next(o for o in e["comparacion"]["opciones"] if o["id"] == id)


def _escribir(e, id, obra):
    destinatario, borrador = MENSAJES[id]
    d = _opcion(e, id)["datos"]
    campos = {"obra": obra, "dias_avisados": e["evento"]["dias_pago"], "dias_propuestos": d["dias_pago"],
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
        return texto + " Ninguna opción alcanza por sí sola: hay que combinar medidas."
    o = _opcion(e, c["recomendada"])
    plazo = f", a {o['datos']['dias_pago']} días como máximo" if o["id"] == "calendario" else ""
    costo = f"Cuesta {_plata(o['costo'])}." if o["costo"] > 0.5 else "No tiene costo financiero."
    texto += f" Recomiendo: {o['nombre'].lower()}{plazo}. "
    texto += "La caja llega justo a cero. " if o["constructora"]["saldo_peor"] < 0.5 else \
             f"La caja no baja de {_plata(o['constructora']['saldo_peor'])}. "
    return texto + costo


# --- Pasos del grafo ---
def comparar(e: Estado):
    with datos.conectar() as con:
        p = _leer(con, e["proyecto"])
        otro = _leer(con, e["contratista"]) if e.get("contratista") else None
    c = acciones.comparar(p, e["evento"], otro, e["parametros"], e["descartadas"])
    r = "sin_problema" if not c["sin_actuar"]["sin_caja"] else "pendiente" if c["recomendada"] else "sin_opciones"
    return {"comparacion": _plano(c), "huella": _huella(p), "opcion": c["recomendada"], "resultado": r}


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
        con.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"{e['proyecto']}:consejero",))
        previo = con.execute("select id from bunker.avisos where propuesta->>'hilo' = %s and propuesta->>'ronda' = %s",
                             (e["hilo"], str(ronda))).fetchone()
        if previo:
            return {"aviso": previo["id"]}
        obra = _leer(con, e["proyecto"])["nombre"]
        con.execute("update bunker.avisos set estado = 'rechazado', decidido_por = 'sistema', decidido = now(), "
                    "motivo = 'Reemplazado por una propuesta nueva' where proyecto = %s and estado = 'pendiente' "
                    "and propuesta->>'agente' = 'consejero'", (e["proyecto"],))
        propuesta = {"agente": "consejero", "hilo": e["hilo"], "ronda": ronda, "opcion": e["opcion"],
                     "contratista": e.get("contratista"), "parametros": e["parametros"], "mensaje": e["mensaje"],
                     "redactado_por": e["redactado_por"], "huella": e["huella"], "seguimiento": "espera_decision",
                     **e["comparacion"]}
        a = con.execute("insert into bunker.avisos (proyecto, tipo, mensaje, propuesta) values (%s, 'consejo', %s, %s) "
                        "returning id", (e["proyecto"], resumen(e, obra), Jsonb(propuesta))).fetchone()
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
        con.execute("update bunker.avisos set estado = %s, decidido_por = %s, decidido = now(), motivo = %s, "
                    "propuesta = propuesta || %s where id = %s and estado = 'pendiente'",
                    (d["estado"], d["persona"], d.get("motivo"), Jsonb(sigue), e["aviso"]))
    return {"opcion": opcion, "mensaje": texto, "redactado_por": por, "resultado": d["estado"]}


def esperar_respuesta(e: Estado):
    return {"respuesta": interrupt({"aviso": e["aviso"], "espera": "respuesta"})}


def anotar_respuesta(e: Estado):
    r = e["respuesta"]
    with datos.conectar() as con:
        if r["acepta"]:
            _aplicar(con, e)
        con.execute("update bunker.avisos set propuesta = propuesta || jsonb_build_object('respuesta', %s::jsonb || "
                    "jsonb_build_object('fecha', now()), 'seguimiento', %s::text) where id = %s",
                    (Jsonb(r), "aplicado" if r["acepta"] else "no_aceptado", e["aviso"]))
    if r["acepta"]:
        return {"resultado": "aplicado"}
    return {"descartadas": e["descartadas"] + [e["opcion"]]}


def _aplicar(con, e):
    """Guarda la proyección con el plazo nuevo y la opción. `original` y lo ya cerrado no se tocan."""
    con.execute("select 1 from bunker.proyectos where id = %s for update", (e["proyecto"],))
    p = _leer(con, e["proyecto"])
    if _huella(p) != e["huella"]:
        raise Conflicto("La caja cambió después de esta propuesta. Pide un consejo nuevo")
    nuevo, _, d = acciones.construir(e["opcion"], p, e["evento"], None, e["parametros"])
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
def aconsejar(grafo, proyecto, dias_pago, dias_pactados=None, contratista=None, parametros=None):
    with datos.conectar() as con:
        p = _leer(con, proyecto)
    vigente = next((s["valor"] for s in p["supuestos"] if s["id"] == "dias_pago"), 30)
    hilo = f"consejero:{proyecto}:{uuid.uuid4()}"
    e = grafo.invoke({"proyecto": proyecto, "hilo": hilo, "contratista": contratista, "parametros": parametros or {},
                      "descartadas": [], "evento": {"dias_pago": dias_pago, "dias_pactados": int(dias_pactados or vigente)}},
                     {"configurable": {"thread_id": hilo}})
    return {"proyecto": proyecto, "resultado": e["resultado"], "aviso": e.get("aviso"),
            "recomendada": e["opcion"] if e["resultado"] == "pendiente" else None}


def _retomar(grafo, aviso, seguimiento, valor, exige_vigente):
    with datos.conectar() as con:
        con.execute("select pg_advisory_xact_lock(%s)", (aviso,))
        a = con.execute("select proyecto, estado, propuesta from bunker.avisos where id = %s", (aviso,)).fetchone()
        if not a or (a["propuesta"] or {}).get("agente") != "consejero":
            raise LookupError(f"No existe el consejo {aviso}")
        pr = a["propuesta"]
        if a["estado"] == "rechazado" or pr["seguimiento"] != seguimiento:
            raise Conflicto(f"El consejo {aviso} no está esperando eso: {a['estado']}, {pr['seguimiento']}")
        if exige_vigente and _huella(_leer(con, a["proyecto"])) != pr["huella"]:
            raise Conflicto("La caja cambió después de esta propuesta. Pide un consejo nuevo")
        if valor.get("opcion") and valor["opcion"] not in {o["id"] for o in pr["opciones"]}:
            raise ValueError(f"La opción {valor['opcion']!r} no está en esta propuesta")
        if valor.get("estado") in ("aprobado", "editado") and not (valor.get("opcion") or pr["opcion"]):
            raise ValueError("No hay una opción recomendada: elige una o rechaza")
        return grafo.invoke(Command(resume=valor), {"configurable": {"thread_id": pr["hilo"]}})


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
    e = _retomar(grafo, aviso, "espera_decision", {"estado": estado, "persona": persona, "motivo": motivo,
                                                  "opcion": opcion, "mensaje": mensaje}, estado != "rechazado")
    return {"aviso": aviso, "resultado": e["resultado"], "opcion": e["opcion"], "mensaje": e["mensaje"],
            "redactado_por": e["redactado_por"]}


def responder(grafo, aviso, acepta, persona, motivo=None):
    """Una persona anota lo que respondió la contraparte. Si no aceptó, el agente propone lo que sigue."""
    if not persona.strip():
        raise ValueError("Falta quién anota la respuesta")
    e = _retomar(grafo, aviso, "espera_respuesta", {"acepta": acepta, "persona": persona.strip(), "motivo": motivo}, acepta)
    nuevo = e["aviso"] if e["aviso"] != aviso else None
    return {"aviso": aviso, "resultado": e["resultado"], "aviso_nuevo": nuevo, "recomendada": e["opcion"] if nuevo else None}
