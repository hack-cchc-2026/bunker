"""Memoria de LangGraph en Postgres, en un esquema aparte (bunker_grafo) del de los datos."""
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

import datos


@contextmanager
def abrir():
    with datos.conectar() as con:
        con.execute("create schema if not exists bunker_grafo")
    # check: si Postgres se reinició, cambia la conexión cortada antes de entregarla.
    with ConnectionPool(datos.DSN, min_size=1, max_size=5, check=ConnectionPool.check_connection, kwargs={
            "autocommit": True, "prepare_threshold": 0, "row_factory": dict_row,
            "options": "-c search_path=bunker_grafo"}) as pool:
        m = PostgresSaver(pool)
        m.setup()
        yield m
