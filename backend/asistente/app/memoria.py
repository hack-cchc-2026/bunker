"""La conversación de cada empresa, en SQLite. Sigue donde quedó: no parte de cero cada vez."""
import json
import sqlite3
import threading
from . import conocimiento
from datetime import datetime, timezone

TABLAS = """
create table if not exists mensajes (id integer primary key autoincrement, tenant_id text not null, de text not null, texto text not null, cuando text not null, tarjeta text);
create index if not exists mensajes_empresa on mensajes (tenant_id, id);
create table if not exists revisiones_alba (
    mensaje_id integer primary key references mensajes(id), tenant_id text not null,
    factores text not null, escenario text);
create table if not exists votos_alba (
    mensaje_id integer primary key references mensajes(id), voto text not null check(voto in ('si','no')),
    actualizado text not null);
create table if not exists estado (tenant_id text primary key, valor text not null);
"""
VACIO = {"contadas": [], "ultimo": None, "cambios": {}, "pendiente": None}


class Memoria:
    def __init__(self, ruta=":memory:"):
        self._con = sqlite3.connect(ruta, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(TABLAS)
        self.idf = conocimiento.indexar(self._con)
        if "comentario" not in [c["name"] for c in self._con.execute("pragma table_info(votos_alba)")]:
            self._con.execute("alter table votos_alba add column comentario text")
        self._candado = threading.Lock()
        self._turnos = {}

    def turno(self, tenant):
        """Una empresa, un mensaje a la vez: dos pestañas no se cruzan."""
        with self._candado:
            return self._turnos.setdefault(tenant, threading.Lock())

    def anotar(self, tenant, de, texto, tarjeta=None, *, revisiones=None, escenario=None):
        cuando = datetime.now(timezone.utc).isoformat()
        with self._candado, self._con:
            i = self._con.execute("insert into mensajes (tenant_id, de, texto, cuando, tarjeta) values (?,?,?,?,?)",
                                  (tenant, de, texto, cuando, json.dumps(tarjeta, ensure_ascii=False) if tarjeta else None)).lastrowid
            if revisiones or escenario:
                self._con.execute("insert into revisiones_alba values (?,?,?,?)",
                                  (i, tenant, json.dumps(revisiones), json.dumps(escenario) if escenario else None))
        return {"id": i, "de": de, "texto": texto, "cuando": cuando, "tarjeta": tarjeta}

    def mensajes(self, tenant, ultimos=100):
        with self._candado:
            filas = self._con.execute("select m.*, v.voto, v.comentario from mensajes m left join votos_alba v on v.mensaje_id = m.id where m.tenant_id = ? order by m.id desc limit ?", (tenant, ultimos)).fetchall()
        return [{**({"voto": f["voto"], "comentario": f["comentario"] or ""} if f["voto"] else {}), "id": f["id"], "de": f["de"], "texto": f["texto"], "cuando": f["cuando"], "tarjeta": json.loads(f["tarjeta"]) if f["tarjeta"] else None} for f in reversed(filas)]

    def valorar(self, hilo, mensaje_id, voto, comentario=None):
        with self._candado, self._con:
            if not self._con.execute("select 1 from mensajes where tenant_id=? and id=? and de='asistente'",
                                     (hilo, mensaje_id)).fetchone():
                return False
            if voto is None:
                self._con.execute("delete from votos_alba where mensaje_id=?", (mensaje_id,))
            else:
                self._con.execute("insert or replace into votos_alba (mensaje_id, voto, actualizado, comentario) values (?,?,?,?)",
                                  (mensaje_id, voto, datetime.now(timezone.utc).isoformat(), (comentario or "").strip() or None))
            return True

    def ultimo_escenario(self, tenant, obra):
        """Consulta solo el historial de este hilo y esta obra, incluso tras reiniciar."""
        with self._candado:
            fila = self._con.execute(
                "select escenario from revisiones_alba where tenant_id=? and escenario is not null "
                "and json_extract(escenario, '$[0]')=? order by mensaje_id desc limit 1",
                (tenant, obra)).fetchone()
        return json.loads(fila["escenario"])[1] if fila else None

    def estado(self, tenant):
        with self._candado:
            f = self._con.execute("select valor from estado where tenant_id = ?", (tenant,)).fetchone()
        return {**VACIO, **(json.loads(f["valor"]) if f else {})}

    def guardar(self, tenant, estado):
        with self._candado, self._con:
            self._con.execute("insert or replace into estado values (?,?)", (tenant, json.dumps(estado, ensure_ascii=False)))
