"""Lee y carga proyectos en Postgres (esquema bunker).

  python datos.py     crea las tablas y recarga SOLO los proyectos de ejemplo.json
"""
import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

AQUI = Path(__file__).parent
DSN = os.environ.get("BUNKER_DB", "dbname=hackcchc")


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


def cargar(con, proyectos):
    con.execute((AQUI / "esquema.sql").read_text(encoding="utf-8"))
    for p in proyectos:
        con.execute("delete from bunker.proyectos where id = %s", (p["id"],))
        con.execute("insert into bunker.proyectos (id, nombre, rol, mes_inicio, mes_actual, caja_inicial, nota) "
                    "values (%(id)s, %(nombre)s, %(rol)s, %(mes_inicio)s, %(mes_actual)s, %(caja_inicial)s, %(nota)s)", p)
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
    ejemplo = json.loads((AQUI / "ejemplo.json").read_text(encoding="utf-8"))
    with conectar() as con:
        cargar(con, ejemplo)
    print("cargados:", ", ".join(p["id"] for p in ejemplo))
