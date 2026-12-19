"""Quién puede hacer qué, y registro de acciones. Lo comparten la API y el servicio de agentes.

Cada persona manda su llave en el encabezado X-Bunker-Llave. BUNKER_LLAVES dice dónde está el archivo, fuera del
repo, con una entrada por persona: {"persona", "rol", "proyectos", "hash"}. La llave nunca se guarda.
Sin BUNKER_LLAVES no se pide llave (modo demostración). Definida pero con el archivo ausente o malo, no entra nadie.
Con llaves y BUNKER_DOS_PERSONAS=1, nadie aprueba lo que propuso o pidió.

  python permisos.py crear PERSONA ve|propone|aprueba PROYECTO...     ('*' = todos los proyectos)

Muestra la llave una sola vez. Repetirlo para la misma persona reemplaza su llave anterior.
"""
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from fastapi import Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

import datos

ENCABEZADO = "X-Bunker-Llave"
ROLES = ("ve", "propone", "aprueba")  # cada uno incluye a los anteriores
registro = logging.getLogger("uvicorn.error")  # el que se ve en el registro del servicio


class MismaMaquina:
    """El navegador solo puede llamar desde páginas servidas en esta misma dirección (otro puerto) o en localhost."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        propia = re.escape((scope.get("server") or ("localhost",))[0])  # dónde entró la conexión, no el encabezado Host
        await CORSMiddleware(self.app, allow_origin_regex=rf"http://({propia}|localhost|127\.0\.0\.1):\d+",
                             allow_methods=["GET", "POST"], allow_headers=["content-type", ENCABEZADO])(scope, receive, send)


class LlavesMalas(Exception):
    """El archivo de llaves falta o no se entiende."""


@dataclass(frozen=True)
class Quien:
    accion: str
    persona: str | None = None
    rol: str = "aprueba"
    proyectos: tuple = ("*",)
    verificada: bool = False  # True solo si la persona salió de una llave
    llave: str | None = field(default=None, repr=False)

    def firma(self, persona):
        """Con llave manda la llave. En demostración, vale el nombre que venga en el pedido."""
        return self if self.verificada else replace(self, persona=persona)

    def visibles(self):
        """Proyectos para filtrar una lista, o None si son todos."""
        return None if "*" in self.proyectos else list(self.proyectos)

    def exigir(self, rol, proyecto=None):
        if ROLES.index(self.rol) < ROLES.index(rol):
            self._negar(f"Tu rol es «{self.rol}» y esto necesita «{rol}»", proyecto)
        if proyecto is not None and not {"*", proyecto} & set(self.proyectos):
            self._negar("Tu llave no incluye este proyecto", proyecto)

    def _negar(self, motivo, proyecto):
        registrar(self, proyecto, "negado", motivo)
        raise HTTPException(403, motivo)


def _hash(llave):
    # La llave es azar de 256 bits: basta SHA-256, sin la lentitud que necesita una contraseña.
    return hashlib.sha256(llave.encode()).hexdigest()


def _nombre_valido(persona):
    return isinstance(persona, str) and persona.strip().lower() not in ("", "sistema")  # «sistema» firma por los agentes


def _bien(x):
    return (_nombre_valido(x["persona"]) and x["rol"] in ROLES and len(bytes.fromhex(x["hash"])) == 32
            and isinstance(x["proyectos"], list) and all(isinstance(p, str) for p in x["proyectos"]))


def leer_llaves():
    """None en modo demostración. Se lee en cada pedido: quitar una llave rige al instante."""
    if "BUNKER_LLAVES" not in os.environ:
        return None
    try:
        llaves = json.loads(Path(os.environ["BUNKER_LLAVES"]).read_text(encoding="utf-8"))
        if not isinstance(llaves, list) or not all(map(_bien, llaves)):
            raise ValueError("hay una entrada mal escrita")
        return llaves
    except Exception as e:
        raise LlavesMalas(f"{type(e).__name__}: {e}") from e


def quien(request: Request, llave: str | None = Depends(APIKeyHeader(name=ENCABEZADO, auto_error=False))):
    """Dependencia de FastAPI: identifica a la persona o corta el pedido."""
    q = Quien(request.scope["route"].name)
    try:
        llaves = leer_llaves()
    except LlavesMalas as e:
        registro.error("Permisos mal configurados, no entra nadie. %s", e)
        codigo, motivo = 503, "Los permisos están mal configurados: no se acepta ningún pedido"
    else:
        if llaves is None:
            return q
        for x in llaves:
            if llave and hmac.compare_digest(_hash(llave), x["hash"].lower()):
                return replace(q, persona=x["persona"].strip(), rol=x["rol"], proyectos=tuple(x["proyectos"]),
                               verificada=True, llave=llave)
        codigo, motivo = 401, "Esa llave no existe" if llave else f"Falta tu llave en el encabezado {ENCABEZADO}"
    # Sin proyecto: si no, cualquiera sin llave llenaría el registro de una obra ajena. La ruta queda en el detalle.
    registrar(q, None, "negado", f"{motivo} ({request.url.path})")
    raise HTTPException(codigo, motivo)


def ver(id: str, q: Quien = Depends(quien)):
    """Dependencia para las consultas de un proyecto que no guardan nada."""
    q.exigir("ve", id)


def proyecto_de(aviso):
    with datos.conectar() as con:
        a = con.execute("select proyecto from bunker.avisos where id = %s", (aviso,)).fetchone()
    return a and a["proyecto"]


def dos_personas():
    return os.environ.get("BUNKER_DOS_PERSONAS", "").strip() not in ("", "0")


def autor_de(aviso):
    """Quién propuso el cierre o pidió el consejo. None si el agente lo hizo solo."""
    with datos.conectar() as con:
        a = con.execute("select coalesce(propuesta->>'propuesto_por', propuesta->>'pedido_por') as autor "
                        "from bunker.avisos where id = %s", (aviso,)).fetchone()
    return a and a["autor"]


@contextmanager
def accion(q, rol, proyecto, autor=None):
    """Exige el rol y deja escrito cómo terminó. Entrega una lista para agregar detalles.

    autor: quién propuso lo que se va a aprobar. Si la empresa pide dos personas, no puede ser la misma.
    """
    q.exigir(rol, proyecto)
    if autor and q.verificada and dos_personas() and autor.strip().casefold() == q.persona.casefold():
        q._negar("Tú propusiste esto: lo tiene que aprobar otra persona", proyecto)
    detalle = []
    try:
        yield detalle
    except Exception as e:
        registrar(q, proyecto, "fallido", str(e.detail) if isinstance(e, HTTPException) else f"Error interno: {type(e).__name__}")
        raise
    registrar(q, proyecto, "hecho", ", ".join(detalle))


def registrar(q, proyecto, resultado, detalle=None):
    limpio = lambda t: t and t.replace("\x00", "")[:500]  # Postgres no guarda el carácter nulo
    fila = (limpio(q.persona), q.verificada, q.accion, limpio(proyecto), resultado, limpio(detalle))
    try:
        with datos.conectar() as con:
            con.execute("insert into bunker.acciones (persona, verificada, accion, proyecto, resultado, detalle) "
                        "values (%s, %s, %s, %s, %s, %s)", fila)
    except Exception:
        # La acción ya ocurrió (o ya se negó): responder con un error haría creer lo contrario.
        registro.exception("No se pudo guardar en el registro de acciones: %s", fila)


def acciones(q, proyecto=None, limite=100, resultado=None):
    q.exigir("ve", proyecto)
    with datos.conectar() as con:
        return con.execute("select * from bunker.acciones where (%(p)s::text is null or proyecto = %(p)s) "
                           "and (%(r)s::text is null or resultado = %(r)s) "
                           "and (%(v)s::text[] is null or proyecto = any(%(v)s)) order by id desc limit %(n)s",
                           {"p": proyecto, "v": q.visibles(), "n": limite, "r": resultado}).fetchall()


def estado():
    """Si se piden llaves. No necesita llave."""
    try:
        activos = leer_llaves() is not None
    except LlavesMalas:
        return {"permisos": "error", "mensaje": "Permisos mal configurados: no se acepta ningún pedido"}
    if activos:
        return {"permisos": "activos", "mensaje": f"Cada persona entra con su llave en el encabezado {ENCABEZADO}"
                + (". Nadie aprueba lo que propuso" if dos_personas() else "")}
    return {"permisos": "demostracion", "mensaje": "Modo demostración: no se piden llaves y la persona no se verifica"
            + (". BUNKER_DOS_PERSONAS no rige sin llaves" if dos_personas() else "")}


def al_partir():
    """Crea las tablas que falten y deja en el registro de arranque cómo quedaron los permisos."""
    with datos.conectar() as con:
        datos.crear_tablas(con)
    e = estado()
    registro.log({"activos": logging.INFO, "demostracion": logging.WARNING}.get(e["permisos"], logging.ERROR),
                 "Permisos: %s", e["mensaje"])


def crear(persona, rol, proyectos):
    """Agrega o reemplaza la llave de una persona y la devuelve. En el archivo queda solo su hash."""
    if not os.environ.get("BUNKER_LLAVES"):
        raise ValueError("Define BUNKER_LLAVES con la ruta del archivo de llaves")
    archivo, persona = Path(os.environ["BUNKER_LLAVES"]).resolve(), persona.strip()
    if archivo.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("El archivo de llaves no puede quedar dentro del repo, que es público")
    if not _nombre_valido(persona) or rol not in ROLES or not proyectos:
        raise ValueError(f"Falta la persona, el rol (uno de {ROLES}) o los proyectos. «sistema» está reservado")
    llaves = leer_llaves() if archivo.exists() else []
    llave = secrets.token_urlsafe(32)
    llaves = [x for x in llaves if x["persona"].strip() != persona]
    llaves.append({"persona": persona, "rol": rol, "proyectos": list(proyectos), "hash": _hash(llave)})
    # Se escribe aparte y se cambia de una vez: un pedido nunca lee el archivo a medias. mkstemp lo deja en 600.
    fd, nuevo = tempfile.mkstemp(dir=archivo.parent)
    with open(fd, "w", encoding="utf-8") as f:
        json.dump(llaves, f, ensure_ascii=False, indent=2)
    os.replace(nuevo, archivo)
    return llave


if __name__ == "__main__":
    if len(sys.argv) < 5 or sys.argv[1] != "crear":
        sys.exit(__doc__)
    try:
        nueva = crear(sys.argv[2], sys.argv[3], sys.argv[4:])
    except (ValueError, LlavesMalas, OSError) as e:
        sys.exit(f"No se creó la llave. {e}")
    print(f"Llave de {sys.argv[2]}. Se muestra solo esta vez:\n{nueva}")
