"""Registro de versiones. Solo se agrega: nada se edita ni se borra, y la propia base lo impide.

`versiones` guarda metadatos y huella, y el contenido va al almacén; `estados`, cada cambio de estado (el último es el que vale); `historico`, lo que anota el agente histórico;
`entradas`, qué archivos de la carpeta de entrada ya se procesaron.
"""
import json
import sqlite3
import threading
from datetime import datetime, timezone

from .almacen import AlmacenLocal, ContenidoMalo, huella_de

TABLAS = """
create table if not exists versiones (
  id integer primary key autoincrement, rut_empresa text not null, obra_id text not null, tipo text not null, nombre text not null, version integer not null,
  hash_contenido text not null, original text, reemplaza_a text not null, sobre integer, calculado_con text, anexo_de integer references versiones(id),
  confianza real not null check (confianza between 0 and 1), fuente text not null, fecha text not null, autor text not null, creada text not null,
  unique (rut_empresa, obra_id, tipo, nombre, version));
create table if not exists estados (
  n integer primary key autoincrement, version_id integer not null references versiones(id), estado text not null check (estado in ('vigente', 'a_revisar', 'reemplazado')),
  que text not null, quien text not null, motivo text not null, cuando text not null);
create index if not exists estados_por_version on estados (version_id, n);
create table if not exists historico (
  n integer primary key autoincrement, rut_empresa text not null, obra_id text not null, clave text not null, que text not null, detalle text not null,
  quien text not null, cuando text not null, de_version text, a_version text, anotado text not null);
create table if not exists entradas (
  n integer primary key autoincrement, rut_empresa text not null, obra_id text not null, archivo text not null, marca text not null, version_id integer not null references versiones(id), cuando text not null,
  unique (rut_empresa, obra_id, archivo, marca));
create view if not exists con_estado as select v.*, (select estado from estados e where e.version_id = v.id order by n desc limit 1) as estado,
  (select que from estados e where e.version_id = v.id order by n desc limit 1) as ultimo_cambio from versiones v;
""" + "".join(f"create trigger if not exists {t}_sin_{x} before {x} on {t} begin select raise(abort, 'Solo se agrega'); end;\n"
              for t in ("versiones", "estados", "historico", "entradas") for x in ("update", "delete"))
# «insert or replace» borra la fila vieja sin avisar a esos frenos si lo hace otra conexión. Por eso se frena antes: una clave que ya existe no entra.
CLAVES = {"versiones": (("id",), ("rut_empresa", "obra_id", "tipo", "nombre", "version")), "estados": (("n",),), "historico": (("n",),), "entradas": (("n",), ("rut_empresa", "obra_id", "archivo", "marca"))}
TABLAS += "".join(f"create trigger if not exists {t}_sin_repetir before insert on {t} when " + " or ".join(f"exists (select 1 from {t} where {' and '.join(f'{k} = new.{k}' for k in clave)})" for clave in claves)
                  + " begin select raise(abort, 'Solo se agrega'); end;\n" for t, claves in CLAVES.items())
CON_PERSONA = {"configuracion", "contrato"}
SIN_LEER = "sin_leer"  # un archivo que Bunker no supo leer: se guarda y espera a una persona, pero no entra en ningún cálculo
EN_JSON = ("original", "reemplaza_a", "calculado_con")


class Choque(Exception):
    """Algo cambió después de que se leyó: hay que volver a calcular."""


class NoCalza(ValueError):
    pass


def en_bytes(contenido):
    """Siempre igual para el mismo contenido, aunque cambie el orden de las claves."""
    return json.dumps(contenido, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def huella(contenido):
    return huella_de(en_bytes(contenido))


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Versiones:
    def __init__(self, ruta, almacen=None):
        self._almacen = AlmacenLocal(f"{ruta}.contenidos") if almacen is None else almacen
        self._con = sqlite3.connect(ruta, check_same_thread=False, isolation_level=None, timeout=10)
        self._con.row_factory = sqlite3.Row
        self._con.execute("pragma foreign_keys = on")
        self._con.execute("pragma recursive_triggers = on")  # sin esto, un «insert or replace» borraría sin pasar por el freno
        self._con.executescript(TABLAS)
        self._candado = threading.RLock()

    def _transaccion(self, hacer):
        """Todo o nada. Toma la escritura antes de leer: entre comprobar y guardar no entra nadie, tampoco otro proceso."""
        with self._candado:
            self._con.execute("begin immediate")
            try:
                r = hacer()
                self._con.execute("commit")
                return r
            except BaseException:
                self._con.execute("rollback")
                raise

    def _filas(self, consulta, *valores):
        with self._candado:
            filas = [dict(f) for f in self._con.execute(consulta, valores)]
        filas = [{k: json.loads(v) if k in EN_JSON and v is not None else v for k, v in f.items()} for f in filas]
        return [f | self._contenido(f["hash_contenido"]) if "hash_contenido" in f else f for f in filas]

    def _contenido(self, h):
        """Uno dañado no bota a los demás: viene vacío y con el motivo. Quien lo necesite para calcular tiene que mirar `danado`."""
        try:
            return {"contenido": json.loads(self._almacen.leer(h)), "danado": None}
        except ContenidoMalo as e:
            return {"contenido": None, "danado": str(e)}

    def vigentes(self, rut, obra, tipo=None):
        return self._filas("select * from con_estado where rut_empresa = ? and obra_id = ? and estado = 'vigente' and tipo = coalesce(?, tipo) order by id", rut, obra, tipo)

    def por_revisar(self, rut, obra):
        return self._filas("select * from con_estado where rut_empresa = ? and obra_id = ? and estado = 'a_revisar' order by id", rut, obra)

    def ultimo_rechazado(self, rut, obra):
        return next(iter(self._filas("select * from con_estado where rut_empresa = ? and obra_id = ? and tipo = 'pronostico' and ultimo_cambio = 'rechazada' order by id desc limit 1", rut, obra)), None)

    def todas(self, rut, obra=None):
        return self._filas("select * from con_estado where rut_empresa = ? and obra_id = coalesce(?, obra_id) order by id", rut, obra)

    def cambios(self, rut, obra=None):
        return self._filas("select e.* from estados e join versiones v on v.id = e.version_id where rut_empresa = ? and obra_id = coalesce(?, obra_id) order by n", rut, obra)

    def ya_rigen(self, rut, obra):
        """Los tipos que desde ahora solo cambia una persona: la configuración y el contrato, si la obra ya tuvo uno en cualquier estado, o si ya tuvo un pronóstico."""
        tipos = {f["tipo"] for f in self._filas("select distinct tipo from versiones where rut_empresa = ? and obra_id = ?", rut, obra)}
        return sorted(CON_PERSONA if "pronostico" in tipos else tipos & CON_PERSONA)

    def todo(self, rut, obra=None):
        """(versiones, cambios) del mismo instante: si otro ciclo escribe entre una lectura y la otra, habría cambios de una versión que no se leyó."""
        with self._candado:
            self._con.execute("begin")
            try:
                return self.todas(rut, obra), self.cambios(rut, obra)
            finally:
                self._con.execute("rollback")

    def procesados(self, rut, obra):
        return {(f["archivo"], f["marca"]) for f in self.entradas(rut, obra)}

    def entradas(self, rut, obra):
        """Los archivos ya procesados, en orden, con el original que quedó guardado de cada uno."""
        return self._filas("select e.archivo, e.marca, e.version_id, v.original from entradas e join versiones v on v.id = e.version_id where e.rut_empresa = ? and e.obra_id = ? order by e.n", rut, obra)

    def una(self, rut, obra, id):
        return next(iter(self._filas("select * from con_estado where id = ? and rut_empresa = ? and obra_id = ?", id, rut, obra)), None)

    def _estado(self, id, estado, que, quien, motivo=""):
        self._con.execute("insert into estados (version_id, estado, que, quien, motivo, cuando) values (?,?,?,?,?,?)", (id, estado, que, quien, motivo, _ahora()))

    def _comprobar_base(self, rut, obra, tipo, nombre, sobre, calculado_con):
        """Lo que leyó quien escribe tiene que seguir siendo lo vigente."""
        vigentes = self.vigentes(rut, obra)
        actual = next((v["id"] for v in vigentes if v["tipo"] == tipo and v["nombre"] == nombre), None)
        if actual != sobre:
            raise Choque("La versión vigente cambió desde que se leyó")
        if calculado_con is not None and {v["id"] for v in vigentes if v["tipo"] not in (tipo, SIN_LEER)} != set(calculado_con):
            raise Choque("Los documentos cambiaron desde que se calculó")

    def _freno(self, rut, obra, tipo, nombre, estado):
        """Documentos que no entran directo, lo pida quien lo pida."""
        if estado == "vigente" and tipo in self.ya_rigen(rut, obra):
            raise Choque(f"Un cambio de {tipo} lo aprueba una persona")
        if estado == "vigente" and any((v["tipo"], v["nombre"]) == (tipo, nombre) for v in self.por_revisar(rut, obra)):
            raise Choque("El anterior con ese nombre espera a una persona")

    def agregar(self, rut, obra, autor, **nueva):
        return self.agregar_lote(rut, obra, autor, [nueva])[0]

    def agregar_lote(self, rut, obra, autor, nuevas):
        """Entran todas o ninguna. Un id negativo en `reemplaza_a` o `anexo_de` nombra a otra de la misma lista: -1 es la primera."""
        huellas = [self._almacen.guardar(en_bytes(n["contenido"])) for n in nuevas]

        def hacer():
            hechas = []
            for n, h in zip(nuevas, huellas):
                try:
                    real = lambda i: i if i is None or i >= 0 else hechas[-i - 1][0]["id"]
                    n = n | {"reemplaza_a": [real(i) for i in n["reemplaza_a"]], "anexo_de": real(n["anexo_de"])}
                except IndexError:
                    raise NoCalza("Nombra un documento que no viene antes en la lista") from None
                hechas.append(self._agregar(rut, obra, autor, h, **n))
            return hechas
        return self._transaccion(hacer)

    def _agregar(self, rut, obra, autor, h, *, tipo, nombre, contenido, estado, reemplaza_a, sobre, calculado_con, anexo_de, confianza, fuente, fecha, original=None, entrada=None, motivo=""):
        """Inserta una fila nueva. `original`: dónde está el archivo del que se leyó, si se guardó. `sobre`: id de la vigente que leyó quien escribe, o None si no había. Devuelve (version, si es nueva)."""
        if tipo == "pronostico":
            estado = "a_revisar"  # sin excepciones, diga lo que diga quien lo manda. A vigente se llega solo por `decidir`, que pide la llave de una persona

        def hacer():
            r = insertar()
            if entrada:  # en la misma transacción: un archivo queda procesado solo si su versión quedó guardada
                self._con.execute("insert into entradas (rut_empresa, obra_id, archivo, marca, version_id, cuando) values (?,?,?,?,?,?)", (rut, obra, entrada["archivo"], entrada["marca"], r[0]["id"], _ahora()))
            return r

        def insertar():
            if entrada and (entrada["archivo"], entrada["marca"]) in self.procesados(rut, obra):
                raise Choque("Ese archivo ya se procesó")
            self._comprobar_base(rut, obra, tipo, nombre, sobre, calculado_con)
            lugar = (original or {}).get("donde")
            # Mismo nombre y mismo contenido es el mismo documento, salvo que traiga otro original: así se repone uno que se dañó. Con otro nombre se guarda, y el histórico lo reporta.
            # Si además nombra a otro vigente que reemplaza, tampoco es lo mismo: se agrega la versión que lo deja fuera.
            vigentes = self.vigentes(rut, obra)
            otros = {v["id"] for v in vigentes} & {*reemplaza_a} - {sobre}
            for v in [] if otros else [v for v in vigentes if v["tipo"] == tipo] + self.por_revisar(rut, obra):
                # Un informe puede repetir los mismos avances en otra medición: ahí la fecha lo hace distinto
                if (v["tipo"], v["nombre"], v["hash_contenido"]) == (tipo, nombre, h) and (tipo != "respaldo" or v["fecha"] == fecha) and lugar in (None, (v["original"] or {}).get("donde")):
                    return v, False
            self._freno(rut, obra, tipo, nombre, estado)
            reemplaza = sorted({*reemplaza_a, *([sobre] if sobre else [])})
            viejas = [self.una(rut, obra, i) for i in reemplaza]
            if any(v is None for v in viejas) or (anexo_de and self.una(rut, obra, anexo_de) is None):
                raise NoCalza("Nombra una versión que no es de esta obra")
            if any(v["estado"] == "reemplazado" for v in viejas):
                raise Choque("Una de las versiones que reemplaza ya no está en uso")
            anteriores = [v["version"] for v in self.todas(rut, obra) if v["tipo"] == tipo and (v["nombre"] == nombre or v["id"] in reemplaza)]
            id = self._con.execute(
                "insert into versiones (rut_empresa, obra_id, tipo, nombre, version, hash_contenido, original, reemplaza_a, sobre, calculado_con, anexo_de, confianza, fuente, fecha, autor, creada) "
                "values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rut, obra, tipo, nombre, max(anteriores, default=0) + 1, h, original and json.dumps(original, ensure_ascii=False), json.dumps(reemplaza), sobre,
                 None if calculado_con is None else json.dumps(sorted(calculado_con)), anexo_de, confianza, fuente, fecha, autor, _ahora())).lastrowid
            self._estado(id, estado, "publicada" if estado == "vigente" else "por_revisar", autor, motivo)
            for v in viejas:  # una versión por revisar todavía no reemplaza a la vigente; sí a otra que también esperaba
                if estado == "vigente" or v["estado"] == "a_revisar":
                    self._estado(v["id"], "reemplazado", "reemplazada", autor, f"La reemplaza la versión con id {id}")
            return self.una(rut, obra, id), True
        return hacer()

    def decidir(self, rut, obra, id, aprobar, quien, motivo):
        """Una persona resuelve una versión por revisar. Aprobar exige que siga calculada sobre lo vigente."""
        def hacer():
            v = self.una(rut, obra, id)
            if v is None:
                raise LookupError("No existe esa versión")
            if v["estado"] != "a_revisar":
                raise Choque("Esa versión ya no está por revisar")
            if not aprobar:
                self._estado(id, "reemplazado", "rechazada", quien, motivo)
                return self.una(rut, obra, id)
            self._comprobar_base(rut, obra, v["tipo"], v["nombre"], v["sobre"], v["calculado_con"])
            self._estado(id, "vigente", "aprobada", quien, motivo)
            for i in v["reemplaza_a"]:
                if self.una(rut, obra, i)["estado"] != "reemplazado":
                    self._estado(i, "reemplazado", "reemplazada", quien, f"La reemplaza la versión con id {id}")
            return self.una(rut, obra, id)
        return self._transaccion(hacer)

    def anotar(self, rut, obra, eventos):
        """Eventos del histórico. Si lo último que se anotó con esa clave es lo mismo, no se repite."""
        def hacer():
            nuevos = []
            for e in eventos:
                ultimo = self._con.execute("select que from historico where rut_empresa = ? and obra_id = ? and clave = ? order by n desc limit 1", (rut, obra, e["clave"])).fetchone()
                if ultimo and ultimo["que"] == e["que"]:
                    continue
                self._con.execute("insert into historico (rut_empresa, obra_id, clave, que, detalle, quien, cuando, de_version, a_version, anotado) values (?,?,?,?,?,?,?,?,?,?)",
                                  (rut, obra, e["clave"], e["que"], e["detalle"], e["quien"], e["cuando"], e["de_version"], e["a_version"], _ahora()))
                nuevos.append(e["clave"])
            return nuevos
        return self._transaccion(hacer)

    def historico(self, rut, obra):
        return self._filas("select * from historico where rut_empresa = ? and obra_id = ? order by n", rut, obra)

    def alertas(self, rut, obra):
        """Las que siguen abiertas: lo último que se anotó con su clave es la alerta."""
        ultimo = {e["clave"]: e for e in self.historico(rut, obra)}
        return [e for e in ultimo.values() if e["que"] == "alerta"]
