"""Entrar con correo y clave, y qué obras alcanza cada persona. Se activa con BUNKER_LOGIN=1 en la API y en los agentes.

Cada persona es de una empresa y alcanza solo las obras de esa empresa. Lo decide la base en cada pedido: cambiar el rol,
quitar a alguien o mover una obra rige al instante.

  python sesiones.py empresa ID NOMBRE
  python sesiones.py usuario CORREO PERSONA ve|propone|aprueba EMPRESA     pide la clave sin mostrarla
  python sesiones.py obra PROYECTO EMPRESA
"""
import base64
import getpass
import hashlib
import hmac
import os
import secrets
import sys
import threading

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

import datos
import permisos

COOKIE, HORAS = "bunker_sesion", 8
INTENTOS, MINUTOS = 5, 5
N, R, P = 2**15, 8, 3  # scrypt: 32 MB por intento
MALA = "El correo o la clave no son correctos"  # igual exista o no el correo
_cupo = threading.Semaphore(4)  # que muchos intentos juntos no se coman la memoria


def _scrypt(clave, sal, n=N, r=R, p=P):
    with _cupo:
        return hashlib.scrypt(clave.encode(), salt=sal, n=n, r=r, p=p, maxmem=256 * n * r, dklen=32)


def cifrar(clave):
    sal = secrets.token_bytes(16)
    b = lambda x: base64.b64encode(x).decode()
    return f"scrypt${N}${R}${P}${b(sal)}${b(_scrypt(clave, sal))}"


def coincide(clave, guardada):
    _, n, r, p, sal, esperado = guardada.split("$")
    return hmac.compare_digest(_scrypt(clave, base64.b64decode(sal), int(n), int(r), int(p)), base64.b64decode(esperado))


NADIE = cifrar(secrets.token_urlsafe(16))  # con un correo que no existe se hace el mismo trabajo: el tiempo no lo delata


def crear_empresa(con, id, nombre):
    con.execute("insert into bunker.empresas values (%s, %s) on conflict (id) do update set nombre = excluded.nombre", (id, nombre))


def crear_usuario(con, correo, clave, persona, rol, empresa):
    """Crea o reemplaza a una persona. Reemplazarla cierra sus sesiones."""
    correo, persona = correo.strip().lower(), persona.strip()
    if len(clave) < 10:
        raise ValueError("La clave necesita 10 caracteres o más")
    if "@" not in correo or not permisos._nombre_valido(persona) or rol not in permisos.ROLES:
        raise ValueError(f"Falta el correo, la persona o el rol (uno de {permisos.ROLES}). «sistema» está reservado")
    con.execute("insert into bunker.usuarios (correo, persona, rol, empresa, clave) values (%s, %s, %s, %s, %s) "
                "on conflict (correo) do update set persona = excluded.persona, rol = excluded.rol, empresa = excluded.empresa, "
                "clave = excluded.clave", (correo, persona, rol, empresa, cifrar(clave)))
    con.execute("delete from bunker.sesiones where correo = %s", (correo,))


def asignar(con, proyecto, empresa):
    if not con.execute("update bunker.proyectos set empresa = %s where id = %s", (empresa, proyecto)).rowcount:
        raise LookupError(f"No existe el proyecto {proyecto}")


def abrir(correo, clave):
    """Devuelve el token, None si no calza, o lanza 429. El intento se anota antes de revisar: muchos juntos no se cuelan."""
    correo = correo.strip().lower()
    with datos.conectar() as con:
        con.execute("select pg_advisory_xact_lock(3, hashtext(%s))", (correo,))
        con.execute("delete from bunker.intentos where cuando < now() - make_interval(mins => %s)", (MINUTOS,))
        n = con.execute("select count(*) as n from bunker.intentos where correo = %s", (correo,)).fetchone()["n"]
        if n < INTENTOS:
            con.execute("insert into bunker.intentos (correo) values (%s)", (correo,))
        u = con.execute("select clave from bunker.usuarios where correo = %s", (correo,)).fetchone()
    if n >= INTENTOS:
        raise HTTPException(429, f"Demasiados intentos. Espera {MINUTOS} minutos", {"Retry-After": str(MINUTOS * 60)})
    if not coincide(clave, u["clave"] if u else NADIE) or not u:
        return None
    token = secrets.token_urlsafe(32)
    with datos.conectar() as con:
        # Si la clave cambió mientras se revisaba, no hay fila y no se entra.
        nueva = con.execute("insert into bunker.sesiones (token, correo, vence) select %s, correo, now() + make_interval(hours => %s) "
                            "from bunker.usuarios where correo = %s and clave = %s", (permisos._hash(token), HORAS, correo, u["clave"]))
        con.execute("delete from bunker.intentos where correo = %s", (correo,))
        con.execute("delete from bunker.sesiones where vence < now()")
    return token if nueva.rowcount else None


def leer(token):
    """Persona, rol, empresa y obras de una sesión vigente, o None."""
    if not token:
        return None
    with datos.conectar() as con:
        s = con.execute("select u.persona, u.rol, u.empresa, e.nombre as empresa_nombre from bunker.sesiones s "
                        "join bunker.usuarios u using (correo) join bunker.empresas e on e.id = u.empresa "
                        "where s.token = %s and s.vence > now()", (permisos._hash(token),)).fetchone()
        if s:
            s["proyectos"] = con.execute("select id, nombre, rol, mes_actual from bunker.proyectos where empresa = %s order by id",
                                         (s["empresa"],)).fetchall()
    return s


def _ficha(s):
    return {"persona": s["persona"], "rol": s["rol"], "empresa": {"id": s["empresa"], "nombre": s["empresa_nombre"]}, "proyectos": s["proyectos"]}


class Entrada(BaseModel):
    correo: str = Field(min_length=3, max_length=200, pattern=r"^[^\x00]*$")
    clave: str = Field(min_length=1, max_length=200)


def con_login():
    """Sin BUNKER_LOGIN estas rutas no existen."""
    if not permisos.con_login():
        raise HTTPException(404, "El ingreso con clave no está activo")


rutas = APIRouter(prefix="/sesion", tags=["sesión"], dependencies=[Depends(con_login)])


@rutas.post("", name="entrar")
def entrar(e: Entrada, respuesta: Response):
    """Abre la sesión y la deja en una cookie que la página no puede leer."""
    q = permisos.Quien("entrar")
    try:
        token = abrir(e.correo, e.clave)
    except HTTPException:
        permisos.registrar(q, None, "negado", "demasiados intentos")
        raise
    if not token:
        permisos.registrar(q, None, "negado", "correo o clave incorrectos")
        raise HTTPException(401, MALA)
    s = leer(token)
    if not s:  # quitaron a la persona justo ahora
        raise HTTPException(401, MALA)
    permisos.registrar(permisos.Quien("entrar", s["persona"], verificada=True, empresa=s["empresa"]), None, "hecho")
    respuesta.set_cookie(COOKIE, token, max_age=HORAS * 3600, httponly=True, samesite="strict", path="/",
                         secure=os.environ.get("BUNKER_HTTPS", "").strip() not in ("", "0"))
    respuesta.headers["Cache-Control"] = "no-store"
    return _ficha(s)


@rutas.get("", name="ver_sesion")
def ver_sesion(pedido: Request, respuesta: Response, q: permisos.Quien = Depends(permisos.quien)):
    """Quién entró, su empresa y sus obras. 401 si no hay sesión."""
    respuesta.headers["Cache-Control"] = "no-store"
    s = leer(pedido.cookies.get(COOKIE))
    if not s:  # venció entre las dos consultas
        raise HTTPException(401, permisos.SIN_SESION)
    return _ficha(s)


@rutas.post("/salir", name="salir")
def salir(pedido: Request, respuesta: Response):
    """Cierra la sesión en el servidor, no solo en el navegador. Repetirlo no falla."""
    token = pedido.cookies.get(COOKIE)
    if token:
        with datos.conectar() as con:
            con.execute("delete from bunker.sesiones where token = %s", (permisos._hash(token),))
    respuesta.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
    return {"sesion": "cerrada"}


if __name__ == "__main__":
    try:
        with datos.conectar() as con:
            datos.crear_tablas(con)
            match sys.argv[1:]:
                case ["empresa", id, nombre]:
                    crear_empresa(con, id, nombre)
                case ["usuario", correo, persona, rol, empresa]:
                    crear_usuario(con, correo, getpass.getpass("Clave: "), persona, rol, empresa)
                case ["obra", proyecto, empresa]:
                    asignar(con, proyecto, empresa)
                case _:
                    sys.exit(__doc__)
    except (ValueError, LookupError, datos.psycopg.Error) as e:
        sys.exit(f"No se guardó. {e}")
    print("Listo")
