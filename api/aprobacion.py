"""Propuesta y aprobación del cierre de mes. Nada cambia en la proyección hasta que una persona decide.

Usa la misma tabla de avisos que el Vigía, con propuesta->>'agente' = 'cierre'.
"""
import json

from psycopg.types.json import Jsonb

import cierre
import datos

ESTADOS = ("aprobado", "editado", "rechazado")


class Conflicto(Exception):
    """La decisión ya no corresponde a lo que la persona vio."""


def _plano(x):
    """Igual que como vuelve desde Postgres: sirve para comparar y para guardar fechas."""
    return json.loads(json.dumps(x, default=str))


def _bloquear(con, proyecto):
    if not con.execute("select 1 from bunker.proyectos where id = %s for update", (proyecto,)).fetchone():
        raise LookupError(f"No existe el proyecto {proyecto}")
    return datos.leer(con, proyecto)


def _mensaje(r):
    a, d = r["antes"], r["despues"]
    dudas = sum(c["preguntar"] for c in r["cambios"])
    caja = (f"Con este cierre, la caja queda en rojo en el mes {d['mes_sin_caja']}." if d["mes_sin_caja"]
            else "Con este cierre, la caja alcanza hasta el final.")
    if a["mes_sin_caja"] != d["mes_sin_caja"]:
        caja += f" Antes: {'mes ' + str(a['mes_sin_caja']) if a['mes_sin_caja'] else 'sin problemas'}."
    return f"Cierre del mes {r['mes']}: {len(r['cambios'])} partidas con diferencias, {dudas} por confirmar. {caja}"


def proponer(proyecto, reales, decisiones=None, persona=None, mes=None):
    """Deja el cierre pendiente de aprobación. Si ya había uno pendiente, lo reemplaza.

    mes: el que la persona cree estar cerrando. Si otra ya lo cerró, se rechaza en vez de cerrar el siguiente.
    """
    with datos.conectar() as con:
        p = _bloquear(con, proyecto)
        if mes is not None and mes != p["mes_actual"] + 1:
            raise Conflicto(f"El mes {mes} ya está cerrado. Recarga para ver quién lo cerró" if mes <= p["mes_actual"]
                            else f"Antes del mes {mes} hay que cerrar el {p['mes_actual'] + 1}")
        r = cierre.cerrar_mes(p, reales, decisiones)
        propuesta = _plano({
            "agente": "cierre", "mes": r["mes"], "reales": reales, "decisiones": decisiones or {},
            "cambios": r["cambios"], "antes": r["antes"], "despues": r["despues"],
            "propuesto_por": persona,
            "supuestos": p["supuestos"]})  # con qué valores, fuentes y fechas se calculó
        mensaje = _mensaje(r)
        # Un id nuevo: quien tenía abierta la propuesta anterior no puede aprobar esta sin verla.
        con.execute("update bunker.avisos set estado = 'rechazado', decidido_por = 'sistema', decidido = now(), "
                    "motivo = 'Reemplazado por una propuesta nueva' where proyecto = %s and estado = 'pendiente' "
                    "and propuesta->>'agente' = 'cierre'", (proyecto,))
        return con.execute("insert into bunker.avisos (proyecto, tipo, mensaje, propuesta) "
                           "values (%s, 'cierre_mes', %s, %s) returning *",
                           (proyecto, mensaje, Jsonb(propuesta))).fetchone()


def decidir(aviso, estado, persona, motivo=None, decisiones=None):
    """aprobado: tal como se propuso. editado: con otras reglas. rechazado: no cambia nada."""
    persona, motivo = persona.strip(), (motivo or "").strip() or None
    if estado not in ESTADOS:
        raise ValueError(f"La decisión debe ser una de {ESTADOS}")
    if not persona:
        raise ValueError("Falta quién decide")
    if estado == "rechazado" and not motivo:
        raise ValueError("Para rechazar hay que decir por qué")
    if (estado == "editado") != bool(decisiones):
        raise ValueError("Las reglas nuevas van solo, y siempre, al editar")
    with datos.conectar() as con:
        a = con.execute("select proyecto from bunker.avisos where id = %s and propuesta->>'agente' = 'cierre'",
                        (aviso,)).fetchone()
        if not a:
            raise LookupError(f"No existe el cierre {aviso}")
        p = _bloquear(con, a["proyecto"])  # mismo orden de candados que proponer()
        a = con.execute("select * from bunker.avisos where id = %s for update", (aviso,)).fetchone()
        if a["estado"] != "pendiente":
            raise Conflicto(f"El cierre {aviso} ya fue {a['estado']} por {a['decidido_por']}")
        propuesta = a["propuesta"]
        if estado != "rechazado":
            if _plano(cierre.indicadores(p)) != propuesta["antes"] or p["mes_actual"] + 1 != propuesta["mes"]:
                raise Conflicto("La proyección cambió después de esta propuesta. Hay que proponer el cierre de nuevo")
            r = cierre.cerrar_mes(p, propuesta["reales"], {**propuesta["decisiones"], **(decisiones or {})})
            datos.guardar_cierre(con, r["proyecto"])
            propuesta["aplicado"] = _plano({"cambios": r["cambios"], "despues": r["despues"]})
        return con.execute("update bunker.avisos set estado = %s, decidido_por = %s, decidido = now(), motivo = %s, "
                           "propuesta = %s where id = %s returning *",
                           (estado, persona, motivo, Jsonb(propuesta), aviso)).fetchone()


def historial(proyecto):
    with datos.conectar() as con:
        return con.execute("select * from bunker.avisos where proyecto = %s and propuesta->>'agente' = 'cierre' "
                           "order by id desc", (proyecto,)).fetchall()
