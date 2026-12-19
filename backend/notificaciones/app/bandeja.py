"""Bandeja de borradores en SQLite. Un aviso repetido se actualiza; si cambia después de decidido, vuelve a quedar pendiente."""
import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone

CAMPOS = ("severidad", "para", "titulo", "texto", "motivo", "respaldo", "requiere_decision")
TABLAS = """
create table if not exists avisos (
  tenant_id text not null, obra_id text not null, clave text not null, severidad text not null, para text not null, titulo text not null,
  texto text not null, motivo text not null, respaldo text not null, requiere_decision integer not null, estado text not null, actualizado text not null, datos_al text,
  primary key (tenant_id, obra_id, clave));
create table if not exists registro (
  tenant_id text not null, obra_id text not null, clave text not null, cuando text not null, que text not null, cargo text, motivo text,
  huella text, contenido text);
"""


class YaDecidido(Exception):
    pass


class Cambio(Exception):
    """El aviso ya no dice lo que la persona leyó."""


class OtroCargo(Exception):
    pass


def contenido(fila):
    return json.dumps({c: fila[c] if c != "requiere_decision" else bool(fila[c]) for c in CAMPOS}, ensure_ascii=False, sort_keys=True)


def huella(fila):
    """Identifica lo que decía el aviso al leerlo. Se aprueba eso y no lo que diga después."""
    return hashlib.sha256(contenido(fila).encode()).hexdigest()


class Bandeja:
    def __init__(self, ruta=":memory:"):
        self._con = sqlite3.connect(ruta, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(TABLAS)
        self._candado = threading.Lock()

    def _anotar(self, donde, que, cargo=None, motivo=None):
        """Guarda también qué decía el aviso en ese momento: sin eso, no se sabría qué se aprobó."""
        fila = self._con.execute("select * from avisos where (tenant_id, obra_id, clave) = (?,?,?)", donde).fetchone()
        self._con.execute("insert into registro values (?,?,?,?,?,?,?,?,?)",
                          (*donde, datetime.now(timezone.utc).isoformat(), que, cargo, motivo, huella(fila), contenido(fila)))

    def guardar(self, a):
        donde, nuevo = (a.tenant_id, a.obra_id, a.clave), tuple(getattr(a, c) for c in CAMPOS)
        al = a.datos_al and a.datos_al.isoformat()
        with self._candado, self._con:
            fila = self._con.execute("select * from avisos where (tenant_id, obra_id, clave) = (?,?,?)", donde).fetchone()
            if fila and fila["estado"] != "resuelto" and tuple(fila[c] for c in CAMPOS) == nuevo:
                self._con.execute("update avisos set datos_al = ? where (tenant_id, obra_id, clave) = (?,?,?)", (al, *donde))
                return "sin_cambios"
            estado = "por_decidir" if a.requiere_decision else "borrador"
            self._con.execute("insert or replace into avisos values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (*donde, *nuevo, estado, datetime.now(timezone.utc).isoformat(), al))
            self._anotar(donde, "actualizado" if fila else "creado")
            return "actualizado" if fila else "creado"

    def cerrar(self, tenant, obra, vigentes, revisados):
        """Marca resuelto lo que ya no aparece, solo de los agentes que sí revisaron. La clave parte con el agente."""
        with self._candado, self._con:
            filas = self._con.execute("select clave from avisos where (tenant_id, obra_id) = (?,?) and estado <> 'resuelto'", (tenant, obra)).fetchall()
            fuera = [f["clave"] for f in filas if f["clave"] not in vigentes and f["clave"].split("/")[0] in revisados]
            for clave in fuera:
                self._con.execute("update avisos set estado = 'resuelto' where (tenant_id, obra_id, clave) = (?,?,?)", (tenant, obra, clave))
                self._anotar((tenant, obra, clave), "resuelto")
        return fuera

    def listar(self, tenant):
        with self._candado:
            filas = self._con.execute("select * from avisos where tenant_id = ? order by case severidad when 'critica' then 0 when 'media' then 1 "
                                      "else 2 end, obra_id, clave", (tenant,)).fetchall()
            decidido = {(r["obra_id"], r["clave"]): {"decidio": r["cargo"], "motivo": r["motivo"], "cuando": r["cuando"]} for r in self._con.execute(
                "select * from registro where tenant_id = ? and que in ('aprobado', 'rechazado') order by rowid", (tenant,))}
        ver = lambda f: decidido[f["obra_id"], f["clave"]] if f["estado"] in ("aprobado", "rechazado") else None
        return [{**dict(f), "decision": ver(f), "requiere_decision": bool(f["requiere_decision"]), "huella": huella(f)} for f in filas]

    def registro(self, tenant):
        with self._candado:
            filas = self._con.execute("select * from registro where tenant_id = ? order by rowid", (tenant,)).fetchall()
        return [{**dict(f), "contenido": json.loads(f["contenido"])} for f in filas]

    def decidir(self, tenant, obra, clave, leida, decision, cargo, motivo):
        donde = (tenant, obra, clave)
        with self._candado, self._con:
            fila = self._con.execute("select * from avisos where (tenant_id, obra_id, clave) = (?,?,?)", donde).fetchone()
            if fila is None:
                raise LookupError("No existe ese aviso")
            if fila["estado"] != "por_decidir":
                raise YaDecidido("Ese aviso ya se decidió o no pide una decisión")
            if huella(fila) != leida:
                raise Cambio("El aviso cambió después de que lo leíste. Revísalo de nuevo")
            if fila["para"] != cargo:
                raise OtroCargo(f"Esta decisión le toca a: {fila['para']}")
            self._con.execute("update avisos set estado = ? where (tenant_id, obra_id, clave) = (?,?,?)", (decision, *donde))
            self._anotar(donde, decision, cargo, motivo)
