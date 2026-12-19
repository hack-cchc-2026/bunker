"""Vigía: grafo de LangGraph que lee la obra, detecta la falta de caja, avisa y espera a una persona.

  leer -> (sin novedad: fin) -> explicar -> avisar -> (ya avisado: fin) -> esperar -> registrar

Las cifras salen de api/cierre.py. La IA solo redacta la causa. No envía, no paga y no cambia la proyección.
  python vigia.py [proyecto ...]     revisa la caja y los cobros de esos proyectos, o de todos
"""
import sys
import uuid
from pathlib import Path
from typing import TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from psycopg.types.json import Jsonb

import cierre
import datos
import redactor

MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()
ESTADOS = ("aprobado", "editado", "rechazado")
SISTEMA = "sistema"  # firma los avisos que se cierran solos


class Estado(TypedDict, total=False):
    proyecto: str
    hilo: str
    tipo: str          # falta_caja | supuesto_cambio
    hechos: dict       # lo que calculó el motor; única fuente de cifras
    causa: str
    redactado_por: str  # modelo | plantilla
    aviso: int
    decision: dict
    resultado: str     # sin_novedad | ya_avisado | actualizado | pendiente | aprobado | editado | rechazado


def nombre_mes(inicio, mes):
    n = inicio.month - 1 + mes - 1
    return f"{MESES[n % 12]} de {inicio.year + n // 12}"


def hechos_de(p):
    """Resume con el motor qué pasa con la caja y qué partidas pesan en el mes en rojo."""
    ind, alertas = cierre.indicadores(p), cierre.alertas(p)
    h = {"obra": p["nombre"], "rol": p["rol"],
         "supuestos": [a["mensaje"] for a in alertas if a["tipo"] == "supuesto_cambio"]}
    mes = ind["mes_sin_caja"]
    if mes is None:
        return h
    saldos = {s["mes"]: s for s in ind["meses"]}
    seguidos = 0
    while (s := saldos.get(mes - seguidos)) and s["neto"] < 0:
        seguidos += 1
    en_mes = [(cierre.monto(x["flujo"][mes]), x) for x in p["partidas"] if mes in x["flujo"]]
    mayores = lambda sentido: [x["nombre"] for m, x in sorted(en_mes, key=lambda t: -t[0])
                               if x["sentido"] == sentido and m > 0][:3]
    return {**h, "mes": mes, "mes_nombre": nombre_mes(p["mes_inicio"], mes),
            "falta": round(-saldos[mes]["saldo"], 1),
            "mes_peor_nombre": nombre_mes(p["mes_inicio"], ind["mes_peor"]),
            "falta_peor": round(-ind["saldo_peor"], 1),
            "meses_seguidos_gastando_mas": seguidos,
            "mayores_gastos": mayores("egreso"), "mayores_ingresos": mayores("ingreso")}


def mensaje(tipo, h, causa):
    if tipo == "supuesto_cambio":
        return " ".join(h["supuestos"])
    plata = lambda n: f"${n:.1f}".replace(".", ",") + " millones"
    texto = f"En {h['mes_nombre']} faltan {plata(h['falta'])} en la caja de {h['obra']}."
    if h["mes_peor_nombre"] != h["mes_nombre"]:
        texto += f" El peor mes es {h['mes_peor_nombre']}, con {plata(h['falta_peor'])}."
    return f"{texto} {causa}"


# --- Pasos del grafo ---
def leer(e: Estado):
    with datos.conectar() as con:
        p = datos.leer(con, e["proyecto"])
    if not p:
        raise LookupError(f"No existe el proyecto {e['proyecto']}")
    h = hechos_de(p)
    tipo = "falta_caja" if "mes" in h else "supuesto_cambio" if h["supuestos"] else None
    return {"hechos": h, "tipo": tipo, "resultado": "pendiente" if tipo else "sin_novedad"}


def explicar(e: Estado):
    if e["tipo"] != "falta_caja":
        return {"causa": "", "redactado_por": "plantilla"}
    causa, por = redactor.causa(e["hechos"])
    return {"causa": causa, "redactado_por": por}


def avisar(e: Estado):
    """Un aviso vigente por proyecto y tipo. Se puede repetir sin duplicar."""
    h = e["hechos"]
    texto = mensaje(e["tipo"], h, e["causa"])
    propuesta = {"hilo": e["hilo"], "agente": "vigia", "hechos": h, "causa": e["causa"],
                 "redactado_por": e["redactado_por"]}
    with datos.conectar() as con:
        con.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"{e['proyecto']}:{e['tipo']}",))
        previo = con.execute("select id, estado, decidido_por, propuesta from bunker.avisos where proyecto = %s and tipo = %s "
                             "and propuesta->>'agente' = 'vigia' order by id desc limit 1",
                             (e["proyecto"], e["tipo"])).fetchone()
        if previo:
            if previo["propuesta"]["hilo"] == e["hilo"]:
                return {"aviso": previo["id"], "resultado": "pendiente"}  # reintento de este mismo paso
            # Si el sistema lo cerró y el problema volvió igual, hay que avisar de nuevo.
            if previo["propuesta"]["hechos"] == h and previo["decidido_por"] != SISTEMA:
                return {"aviso": previo["id"], "resultado": "ya_avisado"}
            if previo["estado"] == "pendiente":
                # Cambiaron las cifras: se corrige el aviso y sigue esperando en su hilo original.
                propuesta["hilo"] = previo["propuesta"]["hilo"]
                con.execute("update bunker.avisos set mensaje = %s, propuesta = %s where id = %s",
                            (texto, Jsonb(propuesta), previo["id"]))
                return {"aviso": previo["id"], "resultado": "actualizado"}
        nuevo = con.execute("insert into bunker.avisos (proyecto, tipo, mensaje, propuesta) "
                            "values (%s, %s, %s, %s) returning id",
                            (e["proyecto"], e["tipo"], texto, Jsonb(propuesta))).fetchone()
    return {"aviso": nuevo["id"], "resultado": "pendiente"}


def esperar(e: Estado):
    # Paso aparte y sin escrituras: LangGraph lo ejecuta de nuevo desde el inicio al retomar.
    return {"decision": interrupt({"aviso": e["aviso"], "opciones": list(ESTADOS)})}


def registrar(e: Estado):
    d = e["decision"]
    with datos.conectar() as con:
        con.execute("update bunker.avisos set estado = %s, decidido_por = %s, decidido = now(), motivo = %s "
                    "where id = %s and estado = 'pendiente'",
                    (d["estado"], d["persona"], d.get("motivo"), e["aviso"]))
    return {"resultado": d["estado"]}


def construir(memoria):
    g = StateGraph(Estado)
    for paso in (leer, explicar, avisar, esperar, registrar):
        g.add_node(paso.__name__, paso)
    g.add_edge(START, "leer")
    g.add_conditional_edges("leer", lambda e: "explicar" if e["tipo"] else END, ["explicar", END])
    g.add_edge("explicar", "avisar")
    g.add_conditional_edges("avisar", lambda e: "esperar" if e["resultado"] == "pendiente" else END, ["esperar", END])
    g.add_edge("esperar", "registrar")
    g.add_edge("registrar", END)
    return g.compile(checkpointer=memoria)


# --- Uso desde la API, el reloj o la consola ---
def revisar(grafo, proyecto):
    hilo = f"vigia:{proyecto}:{uuid.uuid4()}"
    with datos.conectar() as con:
        # Una revisión a la vez por obra: una lenta no puede pisar con cifras viejas a una más nueva.
        con.execute("select pg_advisory_xact_lock(1, hashtext(%s))", (proyecto,))
        e = grafo.invoke({"proyecto": proyecto, "hilo": hilo}, {"configurable": {"thread_id": hilo}})
        if e["tipo"] == "falta_caja" and e["hechos"]["supuestos"]:
            corregir_supuestos(proyecto, e["hechos"])
        cerrados = cerrar_resueltos(grafo, proyecto, e["hechos"])
    return {**{k: e.get(k) for k in ("proyecto", "resultado", "tipo", "aviso", "redactado_por")}, "cerrados": cerrados}


def corregir_supuestos(proyecto, h):
    """Con falta de caja el grafo solo avisa eso. Si ya había un aviso de supuestos pendiente, se deja al día."""
    h = {k: h[k] for k in ("obra", "rol", "supuestos")}
    with datos.conectar() as con:
        con.execute("update bunker.avisos set mensaje = %s, propuesta = propuesta || %s where proyecto = %s "
                    "and tipo = 'supuesto_cambio' and estado = 'pendiente' and propuesta->>'agente' = 'vigia'",
                    (mensaje("supuesto_cambio", h, ""), Jsonb({"hechos": h}), proyecto))


def cerrar_resueltos(grafo, proyecto, h):
    """Cierra los avisos pendientes de un problema que ya no existe. Devuelve sus id."""
    vigentes = [t for t, sigue in (("falta_caja", "mes" in h), ("supuesto_cambio", h["supuestos"])) if sigue]
    with datos.conectar() as con:
        ids = [a["id"] for a in con.execute(
            "select id from bunker.avisos where proyecto = %s and estado = 'pendiente' "
            "and propuesta->>'agente' = 'vigia' and tipo <> all(%s) order by id", (proyecto, vigentes))]
    cerrados = []
    for id in ids:
        try:
            decidir(grafo, id, "rechazado", SISTEMA, "Ya no corresponde: con la proyección vigente el problema no existe")
            cerrados.append(id)
        except RuntimeError:  # una persona alcanzó a decidirlo: vale lo suyo
            pass
    return cerrados


def decidir(grafo, aviso, estado, persona, motivo=None):
    if estado not in ESTADOS:
        raise ValueError(f"La decisión debe ser una de {ESTADOS}")
    if not persona.strip():
        raise ValueError("Falta quién decide")
    with datos.conectar() as con:
        # El candado dura hasta salir: dos personas no pueden decidir el mismo aviso a la vez.
        con.execute("select pg_advisory_xact_lock(%s)", (aviso,))
        a = con.execute("select estado, propuesta from bunker.avisos where id = %s", (aviso,)).fetchone()
        if not a or (a["propuesta"] or {}).get("agente") != "vigia":
            raise LookupError(f"No existe el aviso {aviso} del Vigía")
        if a["estado"] != "pendiente":
            raise RuntimeError(f"El aviso {aviso} ya fue {a['estado']}")
        retomar = lambda: grafo.invoke(Command(resume={"estado": estado, "persona": persona, "motivo": motivo}),
                                       {"configurable": {"thread_id": a["propuesta"]["hilo"]}})
        e = retomar()
        if e["resultado"] == "pendiente":  # se cortó al avisar, antes de la pausa: recién ahora quedó esperando
            e = retomar()
    return {"aviso": aviso, "resultado": e["resultado"]}


if __name__ == "__main__":
    import cobros
    import consejero
    import memoria
    with memoria.abrir() as m:
        grafo, grafo_consejero = construir(m), consejero.construir(m)
        with datos.conectar() as con:
            ids = sys.argv[1:] or [f["id"] for f in con.execute("select id from bunker.proyectos order by id")]
        fallas = 0
        for i in ids:
            try:
                print(revisar(grafo, i))
                print(cobros.revisar(grafo_consejero, i))
            except Exception as err:  # una obra con error no detiene la revisión de las demás
                fallas += 1
                print(f"ERROR {i}: {err}", file=sys.stderr)
    sys.exit(bool(fallas))
