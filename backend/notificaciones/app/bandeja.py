"""Bandeja de borradores en SQLite. Un aviso repetido se actualiza; si cambia después de decidido, vuelve a quedar pendiente.

Si el cargo no decide a tiempo, el aviso sube al gerente general. El plazo corre desde que pide decisión y no se reinicia si cambia el texto.
"""
import hashlib
import json
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

CAMPOS = ("severidad", "para", "titulo", "texto", "motivo", "respaldo", "requiere_decision")
GERENTE = "Gerente general"
CAJA, SALIDA = "caja/falta", "financiamiento/pago/salida"  # la falta de plata y cómo cubrirla
VIGENTE = timedelta(hours=26)  # un día y un margen: la revisión es diaria
DATOS_VIGENTES = timedelta(days=float(os.environ.get("BUNKER_DATOS_VIGENTES_DIAS", 7)))
ORDEN = ("rojo", "amarillo", "sin_revisar", "verde")
NUEVAS = {"pendiente_desde": "text", "escalado": "text", "prioridad": "integer not null default 0", "orden_por": "text not null default ''", "documentos": "text not null default '[]'"}
TABLAS = """
create table if not exists avisos (
  tenant_id text not null, obra_id text not null, clave text not null, severidad text not null, para text not null, titulo text not null,
  texto text not null, motivo text not null, respaldo text not null, requiere_decision integer not null, estado text not null, actualizado text not null, datos_al text,
  primary key (tenant_id, obra_id, clave));
create table if not exists registro (
  tenant_id text not null, obra_id text not null, clave text not null, cuando text not null, que text not null, cargo text, motivo text,
  huella text, contenido text);
create table if not exists obras (
  tenant_id text not null, obra_id text not null, nombre text not null, revisada_al text, falto text not null default '[]', datos_al text, datos_por_tema text not null default '{}',
  primary key (tenant_id, obra_id));
create table if not exists envios (
  tenant_id text not null, obra_id text not null, clave text not null, huella text not null, para text not null, cuando text not null,
  estado text not null, id_resend text, motivo text, primary key (tenant_id, obra_id, clave, huella));
create table if not exists sello (valor text not null);
"""


def _envio(fila):
    return {"estado": fila["estado"], "para": fila["para"], "cuando": fila["cuando"], "id": fila["id_resend"], "motivo": fila["motivo"]}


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


def cuantos(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def como_se_cubre(abiertos):
    """Qué se espera si el gerente ya aprobó cómo cubrir la falta de caja, o None. Aprobar no trae la plata: el color no cambia.

    Si cambia el aviso aprobado, vuelve a quedar por decidir. Si después de decidir cambió la falta de caja, esa decisión ya no la cubre."""
    caja = next((a for a in abiertos if a["clave"] == CAJA), None)
    salida = next((a for a in abiertos if a["clave"] == SALIDA and a["estado"] == "aprobado"), None)
    if not caja or not salida or datetime.fromisoformat(caja["actualizado"]) > datetime.fromisoformat(salida["decision"]["cuando"]):
        return None
    if "ninguna salida alcanza" in salida["texto"].lower():  # se aprobó revisar el caso, no una forma de cubrirlo
        return None
    return "Ya decidiste. Falta la respuesta de la inmobiliaria"


def color(obra, abiertos, ahora):
    """(color, razón). Verde exige una revisión completa y reciente y nada abierto: ante la duda, no es verde."""
    por_decidir = [a for a in abiertos if a["estado"] == "por_decidir"]
    criticos = [a for a in por_decidir if a["severidad"] == "critica"]
    nunca = obra["revisada_al"] is None
    vieja = nunca or ahora - datetime.fromisoformat(obra["revisada_al"]) >= VIGENTE
    if criticos:  # lo grave que ya se sabe no se tapa porque falte revisar
        cubierto = como_se_cubre(abiertos) if any(a["clave"] == CAJA for a in criticos) else None
        otros = [a for a in criticos if a["clave"] != CAJA] if cubierto else criticos
        partes = ([cubierto] if cubierto else []) + ([f"{cuantos(len(otros), 'aviso crítico', 'avisos críticos')} por decidir. Primero: {otros[0]['titulo']}"] if otros else [])
        return "rojo", ". Además, ".join(partes + (["falta la revisión de hoy"] if vieja else []))
    if nunca:
        return "sin_revisar", "Nunca se ha revisado"
    if vieja:
        return "sin_revisar", "La última revisión tiene más de un día" + (f" y quedan {cuantos(len(abiertos), 'aviso abierto', 'avisos abiertos')}" if abiertos else "")
    decididos = sum(a["estado"] in ("aprobado", "rechazado") for a in abiertos)
    informan = len(abiertos) - len(por_decidir) - decididos
    partes = [cuantos(len(por_decidir), "aviso por decidir", "avisos por decidir")] if por_decidir else []
    partes += ["faltó revisar: " + ", ".join(json.loads(obra["falto"]))] if json.loads(obra["falto"]) else []
    partes += [cuantos(decididos, "aviso decidido que sigue sin resolverse", "avisos decididos que siguen sin resolverse")] if decididos else []
    partes += [cuantos(informan, "aviso para saber", "avisos para saber")] if informan else []
    datos_al = obra["datos_al"] and datetime.fromisoformat(obra["datos_al"])
    if datos_al and ahora - datos_al > DATOS_VIGENTES:  # revisar hoy datos viejos no dice cómo está la obra hoy
        partes.append(f"los datos son del {datos_al:%d-%m-%Y}")
    if partes:
        texto = "; ".join(partes)
        return "amarillo", texto[0].upper() + texto[1:]
    return "verde", "Se revisó completa y no hay nada abierto"


class Bandeja:
    def __init__(self, ruta=":memory:"):
        self._con = sqlite3.connect(ruta, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(TABLAS)
        hay = {c["name"] for c in self._con.execute("pragma table_info(avisos)")}
        for c in NUEVAS.keys() - hay:  # una bandeja guardada antes de este cambio
            self._con.execute(f"alter table avisos add column {c} {NUEVAS[c]}")
        if "datos_por_tema" not in {c["name"] for c in self._con.execute("pragma table_info(obras)")}:
            self._con.execute("alter table obras add column datos_por_tema text not null default '{}'")
        self._con.execute("update avisos set pendiente_desde = actualizado where pendiente_desde is null and estado = 'por_decidir'")
        # Si se apagó a mitad de un envío, no se sabe si salió. No se repite solo: se dice.
        self._con.execute("update envios set estado = 'fallido', motivo = 'Bunker se reinició antes de saber si salió' where estado = 'enviando'")
        self._con.execute("insert into sello select ? where not exists (select 1 from sello)", (secrets.token_hex(16),))
        self._sello = self._con.execute("select valor from sello").fetchone()["valor"]  # una bandeja nueva es otra aprobación; la misma, reabierta, no
        self._con.commit()
        self._candado = threading.Lock()

    def _anotar(self, donde, que, cargo=None, motivo=None):
        """Guarda también qué decía el aviso en ese momento: sin eso, no se sabría qué se aprobó."""
        fila = self._con.execute("select * from avisos where (tenant_id, obra_id, clave) = (?,?,?)", donde).fetchone()
        self._con.execute("insert into registro values (?,?,?,?,?,?,?,?,?)",
                          (*donde, datetime.now(timezone.utc).isoformat(), que, cargo, motivo, huella(fila), contenido(fila)))

    def guardar(self, a):
        donde, nuevo = (a.tenant_id, a.obra_id, a.clave), tuple(getattr(a, c) for c in CAMPOS)
        al, documentos = a.datos_al and a.datos_al.isoformat(), json.dumps([d.model_dump(mode="json") for d in a.documentos], ensure_ascii=False)
        with self._candado, self._con:
            fila = self._con.execute("select * from avisos where (tenant_id, obra_id, clave) = (?,?,?)", donde).fetchone()
            if fila and fila["estado"] != "resuelto" and tuple(fila[c] for c in CAMPOS) == nuevo:
                self._con.execute("update avisos set datos_al = ?, prioridad = ?, orden_por = ?, documentos = ? where (tenant_id, obra_id, clave) = (?,?,?)",
                                  (al, a.prioridad, a.orden_por, documentos, *donde))
                return "sin_cambios"
            estado = "por_decidir" if a.requiere_decision else "borrador"
            ahora = datetime.now(timezone.utc).isoformat()
            desde, escalado = (ahora if a.requiere_decision else None), None
            if fila and a.requiere_decision and fila["estado"] == "por_decidir":  # sigue pendiente: cambiar el texto no regala plazo
                desde, escalado = fila["pendiente_desde"], fila["escalado"]
            columnas = ("tenant_id", "obra_id", "clave", *CAMPOS, "estado", "actualizado", "datos_al", *NUEVAS)
            self._con.execute(f"insert or replace into avisos ({', '.join(columnas)}) values ({', '.join('?' * len(columnas))})",
                              (*donde, *nuevo, estado, ahora, al, desde, escalado, a.prioridad, a.orden_por, documentos))
            self._anotar(donde, "actualizado" if fila else "creado")
            return "actualizado" if fila else "creado"

    def cerrar(self, tenant, obra, vigentes, revisados, falto=(), datos_al=None, obras=(), por_tema=None):
        """Deja anotada la revisión, también si no encontró nada: sin eso, «sin avisos» y «sin revisar» se verían igual.

        Marca resuelto lo que ya no aparece, solo de los agentes que sí revisaron. La clave parte con el agente."""
        with self._candado, self._con:
            for o in ({"obra_id": obra, "nombre": obra}, *obras):  # las demás obras de la empresa aparecen aunque nadie las haya revisado
                self._con.execute("insert into obras (tenant_id, obra_id, nombre) values (?,?,?) on conflict do update set nombre = excluded.nombre", (tenant, o["obra_id"], o["nombre"]))
            self._con.execute("update obras set revisada_al = ?, falto = ?, datos_al = ?, datos_por_tema = ? where (tenant_id, obra_id) = (?,?)",
                              (datetime.now(timezone.utc).isoformat(), json.dumps(sorted(falto), ensure_ascii=False), datos_al and datos_al.isoformat(),
                               json.dumps({k: v.isoformat() for k, v in (por_tema or {}).items()}), tenant, obra))
            filas = self._con.execute("select clave from avisos where (tenant_id, obra_id) = (?,?) and estado <> 'resuelto'", (tenant, obra)).fetchall()
            fuera = [f["clave"] for f in filas if f["clave"] not in vigentes and f["clave"].split("/")[0] in revisados]
            for clave in fuera:
                self._con.execute("update avisos set estado = 'resuelto' where (tenant_id, obra_id, clave) = (?,?,?)", (tenant, obra, clave))
                self._anotar((tenant, obra, clave), "resuelto")
        return fuera

    def escalar(self, tenant, ahora, horas, obra=None):
        """Marca lo que nadie decidió a tiempo. `ahora` llega de afuera para poder mostrarlo; el registro guarda además la hora real."""
        subieron = []
        with self._candado, self._con:
            filas = self._con.execute("select * from avisos where tenant_id = ? and obra_id = coalesce(?, obra_id) and estado = 'por_decidir' "
                                      "and escalado is null and para <> ? order by obra_id, clave", (tenant, obra, GERENTE)).fetchall()
            for f in filas:
                if ahora < datetime.fromisoformat(f["pendiente_desde"]) + timedelta(hours=horas[f["severidad"]]):
                    continue
                donde = (tenant, f["obra_id"], f["clave"])
                self._con.execute("update avisos set escalado = ? where (tenant_id, obra_id, clave) = (?,?,?)", (ahora.isoformat(), *donde))
                self._anotar(donde, "escalado", GERENTE, f"{f['para']} no decidió en {horas[f['severidad']]:g} horas. Hora usada: {ahora.isoformat(timespec='minutes')}")
                subieron.append({"obra_id": f["obra_id"], "clave": f["clave"]})
        return subieron

    def listar(self, tenant):
        with self._candado:
            filas = self._con.execute("select * from avisos where tenant_id = ? order by severidad <> 'critica', prioridad desc, "
                                      "case severidad when 'media' then 0 else 1 end, obra_id, clave", (tenant,)).fetchall()
            decidido = {(r["obra_id"], r["clave"]): {"decidio": r["cargo"], "motivo": r["motivo"], "cuando": r["cuando"]} for r in self._con.execute(
                "select * from registro where tenant_id = ? and que in ('aprobado', 'rechazado') order by rowid", (tenant,))}
            envios = {(e["obra_id"], e["clave"], e["huella"]): _envio(e) for e in self._con.execute("select * from envios where tenant_id = ?", (tenant,))}
        ver = lambda f: decidido[f["obra_id"], f["clave"]] if f["estado"] in ("aprobado", "rechazado") else None
        papeles = lambda f: {"documentos": json.loads(f["documentos"])} if f["documentos"] != "[]" else {}  # sin documentos, el aviso es el de siempre
        correo = lambda f: {"correo": e} if (e := envios.get((f["obra_id"], f["clave"], huella(f)))) else {}  # solo el de lo que el aviso dice ahora
        return [{**{k: f[k] for k in f.keys() if k != "documentos"}, **papeles(f), **correo(f), "decision": ver(f), "escalado_a": GERENTE if f["escalado"] else None, "requiere_decision": bool(f["requiere_decision"]), "huella": huella(f)} for f in filas]

    def semaforo(self, tenant, ahora):
        avisos = [a for a in self.listar(tenant) if a["estado"] != "resuelto"]
        with self._candado:
            obras = {o["obra_id"]: dict(o) for o in self._con.execute("select * from obras where tenant_id = ?", (tenant,))}
        for a in avisos:  # una bandeja guardada antes de que se anotaran las revisiones
            obras.setdefault(a["obra_id"], {"obra_id": a["obra_id"], "nombre": a["obra_id"], "revisada_al": None, "falto": "[]", "datos_al": None, "datos_por_tema": "{}"})
        filas = []
        for o in obras.values():
            suyos = [a for a in avisos if a["obra_id"] == o["obra_id"]]
            c, razon = color(o, suyos, ahora)
            pendientes = [a for a in suyos if a["estado"] == "por_decidir"]
            filas.append({"obra_id": o["obra_id"], "nombre": o["nombre"], "color": c, "razon": razon, "revisada_al": o["revisada_al"], "datos_al": o["datos_al"], "datos_por_tema": json.loads(o["datos_por_tema"]),
                          "por_decidir": len(pendientes), "escalados": sum(a["escalado_a"] is not None for a in pendientes)})
        return sorted(filas, key=lambda f: (ORDEN.index(f["color"]), -f["escalados"], -f["por_decidir"], f["obra_id"]))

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
            pueden = [fila["para"]] + ([GERENTE] if fila["escalado"] else [])
            if cargo not in pueden:
                raise OtroCargo(f"Esta decisión le toca a: {' o '.join(pueden)}")
            self._con.execute("update avisos set estado = ? where (tenant_id, obra_id, clave) = (?,?,?)", (decision, *donde))
            self._anotar(donde, decision, cargo, motivo)

    def apartar_envio(self, tenant, obra, clave, leida, para):
        """(aviso aprobado, clave de idempotencia), o (None, envío anterior) si ese mismo aviso ya salió. Toma lo que quedó en el registro al aprobar."""
        donde = (tenant, obra, clave)
        with self._candado, self._con:
            r = self._con.execute("select * from registro where (tenant_id, obra_id, clave, huella) = (?,?,?,?) and que in ('aprobado', 'rechazado') order by rowid desc limit 1", (*donde, leida)).fetchone()
            if r is None or r["que"] != "aprobado":
                raise LookupError("Ese aviso no está aprobado")
            antes = self._con.execute("select * from envios where (tenant_id, obra_id, clave, huella) = (?,?,?,?)", (*donde, leida)).fetchone()
            if antes and antes["estado"] != "fallido":
                return None, _envio(antes)
            self._con.execute("insert or replace into envios (tenant_id, obra_id, clave, huella, para, cuando, estado) values (?,?,?,?,?,?,'enviando')",
                              (*donde, leida, para, datetime.now(timezone.utc).isoformat()))
            nombre = self._con.execute("select nombre from obras where (tenant_id, obra_id) = (?,?)", (tenant, obra)).fetchone()
        idempotencia = "alba-" + hashlib.sha256(json.dumps([self._sello, *donde, leida]).encode()).hexdigest()
        return {**json.loads(r["contenido"]), "obra": nombre["nombre"] if nombre else obra, "cargo": r["cargo"], "nota": r["motivo"], "cuando": r["cuando"]}, idempotencia

    def anotar_envio(self, tenant, obra, clave, leida, id_resend=None, motivo=None):
        """Enviado solo si Resend entregó su id."""
        donde = (tenant, obra, clave, leida)
        with self._candado, self._con:
            self._con.execute("update envios set estado = ?, id_resend = ?, motivo = ? where (tenant_id, obra_id, clave, huella) = (?,?,?,?)",
                              ("enviado" if id_resend else "fallido", id_resend, motivo, *donde))
            return _envio(self._con.execute("select * from envios where (tenant_id, obra_id, clave, huella) = (?,?,?,?)", donde).fetchone())
