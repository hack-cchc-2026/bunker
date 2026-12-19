"""Lee y carga proyectos en Postgres (esquema bunker).

  python datos.py          crea las tablas y recarga SOLO los proyectos de ejemplo.json
  python datos.py --demo   deja como al inicio SOLO la obra de la demo, con un cobro sin fecha de pago

Recargar una obra borra sus cierres, avisos y casos pendientes de los agentes. El registro de acciones se conserva.
"""
import json
import os
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

AQUI = Path(__file__).parent
DEMO = ("edificio-t3-constructora", "edificio-t3-contratista")
# El cobro que la inmobiliaria atrasa en la demo. Parte sin fecha de pago: la trae su correo.
COBRO_DEMO = {"id": "Estado de pago 10", "presentado": "2026-12-01", "partida": "estados_de_pago_in", "mes": 10,
              "compra_partida": "materiales__terminaciones_out"}
DSN = os.environ.get("BUNKER_DB", "")  # vacío: la base que usa psql si no se le dice otra


def conectar():
    return psycopg.connect(DSN, row_factory=dict_row)


def _num(fila):
    return {k: float(v) if type(v).__name__ == "Decimal" else v for k, v in fila.items()}


def leer(con, id):
    """Proyecto en el formato de cierre.py, o None si no existe."""
    p = con.execute("select * from bunker.proyectos where id = %s", (id,)).fetchone()
    if not p:
        return None
    p = _num(p)
    p["partidas"] = [{**f, "flujo": {}} for f in con.execute(
        "select id, nombre, sentido, tipo from bunker.partidas where proyecto = %s order by sentido desc, id", (id,))]
    por_id = {x["id"]: x for x in p["partidas"]}
    for f in con.execute("select partida, mes, original, proyectado, real from bunker.flujo "
                         "where proyecto = %s order by partida, mes", (id,)):
        f = _num(f)
        por_id[f.pop("partida")]["flujo"][f.pop("mes")] = f
    p["supuestos"] = [_num(s) for s in con.execute(
        "select id, nombre, unidad, valor, fecha, fuente, valor_hoy, fecha_hoy, fuente_hoy "
        "from bunker.supuestos where proyecto = %s order by id", (id,))]
    return p


def olvidar(con, id):
    """Borra la memoria de los agentes sobre una obra: sin su aviso, un caso en pausa no sirve."""
    for t in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
        if con.execute("select to_regclass(%s) as t", (f"bunker_grafo.{t}",)).fetchone()["t"]:
            con.execute(f"delete from bunker_grafo.{t} where starts_with(thread_id, %s) or starts_with(thread_id, %s)",
                        (f"vigia:{id}:", f"consejero:{id}:"))


def crear_tablas(con):
    """Se puede repetir. El candado evita que dos servicios que parten juntos choquen al crearlas."""
    con.execute("select pg_advisory_xact_lock(2, 0)")
    con.execute((AQUI / "esquema.sql").read_text(encoding="utf-8"))


def cargar(con, proyectos):
    crear_tablas(con)
    for p in proyectos:
        antes = con.execute("delete from bunker.proyectos where id = %s returning empresa", (p["id"],)).fetchone()
        olvidar(con, p["id"])
        con.execute("insert into bunker.proyectos (id, nombre, rol, mes_inicio, mes_actual, caja_inicial, nota, empresa) "
                    "values (%(id)s, %(nombre)s, %(rol)s, %(mes_inicio)s, %(mes_actual)s, %(caja_inicial)s, %(nota)s, %(empresa)s)",
                    {**p, "empresa": p.get("empresa") or (antes and antes["empresa"])})  # recargar una obra no la cambia de dueño
        for x in p["partidas"]:
            con.execute("insert into bunker.partidas values (%s, %s, %s, %s, %s)",
                        (p["id"], x["id"], x["nombre"], x["sentido"], x["tipo"]))
            for c in x["flujo"]:
                con.execute("insert into bunker.flujo values (%s, %s, %s, %s, %s, %s)",
                            (p["id"], x["id"], c["mes"], c["proyectado"], c["proyectado"], c["real"]))
        for s in p["supuestos"]:
            con.execute("insert into bunker.supuestos values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (p["id"], s["id"], s["nombre"], s["unidad"], s["valor"], s["fecha"], s["fuente"],
                         s["valor_hoy"], s["fecha_hoy"], s["fuente_hoy"]))


def anotar_cobro_demo(con, p, contratista=DEMO[1]):
    """Deja el cobro pendiente, por el monto que la obra espera recibir ese mes."""
    c = COBRO_DEMO
    monto = next(x["proyectado"] for y in p["partidas"] if y["id"] == c["partida"] for x in y["flujo"] if x["mes"] == c["mes"])
    con.execute("insert into bunker.cobros (proyecto, id, monto, presentado, contratista, compra_partida) "
                "values (%s, %s, %s, %s, %s, %s)", (p["id"], c["id"], monto, c["presentado"], contratista, c["compra_partida"]))


def guardar_cierre(con, p):
    """Guarda lo real del mes cerrado y la proyección nueva. La columna `original` no se toca."""
    for x in p["partidas"]:
        for mes, c in x["flujo"].items():
            if mes >= p["mes_actual"]:
                con.execute("insert into bunker.flujo (proyecto, partida, mes, proyectado, real) values (%s, %s, %s, %s, %s) "
                            "on conflict (proyecto, partida, mes) do update "
                            "set proyectado = excluded.proyectado, real = excluded.real",
                            (p["id"], x["id"], mes, c["proyectado"], c["real"]))
    con.execute("update bunker.proyectos set mes_actual = %s where id = %s", (p["mes_actual"], p["id"]))


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--demo"]):
        sys.exit(__doc__)
    if sys.argv[1:]:
        obras = json.loads((AQUI.parent / "datos" / "edificio-api.json").read_text(encoding="utf-8"))
        obras = [p for p in obras if p["id"] in DEMO]
    else:
        obras = json.loads((AQUI / "ejemplo.json").read_text(encoding="utf-8"))
    with conectar() as con:
        cargar(con, obras)
        if sys.argv[1:]:
            anotar_cobro_demo(con, next(p for p in obras if p["id"] == DEMO[0]))
    print("cargados:", ", ".join(p["id"] for p in obras))
