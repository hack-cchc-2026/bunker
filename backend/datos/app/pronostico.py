"""Rutas de las obras versionadas. Quién puede qué se comprueba aquí, con la llave y el permiso; no depende de que cada servicio se porte bien.

| Quién | Lee | Escribe |
| internos | /v1/tema: su documento vigente. Caja, además, /v1/costos | nada |
| supervisor | vigentes, respaldos, alertas | versiones |
| historico | todas las versiones | su tabla de eventos |
| orquestador y economia | nada | nada |
"""
import base64
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any, Literal

from bunker_shared.contratos import Base, Cargo
from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, Field

from . import drive
from .almacen import AlmacenCaido, AlmacenDrive, AlmacenLocal, ContenidoMalo, EntradaDrive, EntradaLocal, MuyGrande
from .versiones import SIN_LEER, Choque, NoCalza, Versiones

TIPO_DE = {"planificacion": "gantt", "caja": "flujo_caja", "contratos": "contrato"}  # qué documento lee cada agente interno
COSTOS = "presupuesto"  # también lo lee caja, en su propia ruta
Tipo = Literal["contrato", "anexo", "gantt", "flujo_caja", "presupuesto", "configuracion", "respaldo", "pronostico", "sin_leer"]
SIN_DATOS_DE_OBRA = ("economia",)  # trabaja con fuentes públicas: nunca recibe permiso para una obra


class Original(Base):
    """El archivo tal como llegó. `donde` lo entiende el almacén que lo guardó («drive:<id>»); la huella permite comprobar que es el mismo."""
    nombre: str = Field(min_length=1, max_length=200)
    huella: str = Field(pattern=r"^[0-9a-f]{64}$")
    donde: str = Field(min_length=1, max_length=300)


class DeEntrada(Base):
    """De qué archivo de la carpeta de entrada viene. Con esto no se procesa dos veces."""
    archivo: str = Field(min_length=1, max_length=255)
    marca: str = Field(min_length=1, max_length=120)


class Nueva(Base):
    tipo: Tipo
    nombre: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,79}$")
    contenido: dict[str, Any]
    estado: Literal["vigente", "a_revisar"]
    sobre: int | None  # obligatorio, aunque sea vacío: sobre qué versión vigente se escribe
    calculado_con: list[int] | None = None  # obligatorio en un pronóstico: los documentos vigentes que se leyeron
    reemplaza_a: list[int] = []
    anexo_de: int | None = None
    confianza: float = Field(ge=0, le=1)
    fuente: str = Field(min_length=1, max_length=200)
    fecha: date
    original: Original | None = None
    entrada: DeEntrada | None = None
    motivo: str = Field(default="", max_length=1000)


class Resuelve(Base):
    decision: Literal["aprobar", "rechazar"]
    cargo: Cargo
    motivo: str = Field(default="", max_length=400)


class Evento(Base):
    clave: str = Field(min_length=1, max_length=200)
    que: str = Field(min_length=1, max_length=40)
    detalle: str = Field(max_length=600)
    quien: str = Field(max_length=80)
    cuando: AwareDatetime
    de_version: str | None = None
    a_version: str | None = None


def exigir(c, agente):
    if c.agente != agente:
        raise HTTPException(403, f"Solo el {agente} puede usar esta ruta")


class Registro:
    """Une el registro con las obras de ejemplo que dicen «versionada». Las demás siguen igual que siempre."""

    def __init__(self, casos):
        self._casos, self._versiones, self._ruta = casos, None, None
        self.drive = None  # se arma al primer uso; las pruebas ponen aquí uno falso

    @property
    def v(self):
        ruta = os.environ.get("BUNKER_VERSIONES")
        if not ruta:
            raise HTTPException(503, "El registro de versiones no está configurado")
        if ruta != self._ruta:
            self._versiones, self._ruta = Versiones(ruta), ruta
        return self._versiones

    def _en_drive(self):
        if self.drive is None:
            self.drive = drive.desde_entorno()
        return self.drive

    def originales(self, c):
        """El almacén de originales de la obra del permiso. Sin configurar Drive, una carpeta junto al registro."""
        self.donde(c)
        return AlmacenDrive(d, c.tenant_id, c.obra_id) if (d := self._en_drive()) else AlmacenLocal(f"{self._ruta_local(c)}/originales")

    def entrada(self, c):
        self.donde(c)
        return EntradaDrive(d, c.tenant_id, c.obra_id) if (d := self._en_drive()) else EntradaLocal(f"{self._ruta_local(c)}/entrada")

    def _ruta_local(self, c):
        return f"{os.environ['BUNKER_VERSIONES']}.archivos/{c.tenant_id}/{c.obra_id}"

    def problemas(self, c, versiones):
        """Originales que faltan o que ya no son los que se registraron: {nombre, problema}. Se miran a la vez."""
        con_original = [v for v in versiones if v["original"] and v["tipo"] != SIN_LEER]
        if not con_original:
            return []
        almacen = self.originales(c)

        def mirar(v):
            try:
                return almacen.comprobar(v["original"]["huella"], v["original"]["donde"])
            except ContenidoMalo as e:
                return {"nombre": v["original"]["nombre"], "problema": str(e)}
        with ThreadPoolExecutor(max_workers=8) as grupo:
            return [p for p in grupo.map(mirar, con_original) if p]

    def donde(self, c):
        rut = self._casos.rut(c.tenant_id)
        if not rut or not self._casos.versionada(c.tenant_id, c.obra_id):
            raise HTTPException(409, "Esa obra no guarda versiones")
        return rut, c.obra_id

    def tema(self, c):
        return self.documento(c, TIPO_DE.get(c.agente))

    def documento(self, c, tipo):
        """(fecha, datos) del documento vigente. Con dos vigentes no se elige uno en silencio."""
        vigentes = self.v.vigentes(*self.donde(c), tipo) if tipo else []
        if len(vigentes) > 1:
            raise HTTPException(409, f"Hay {len(vigentes)} documentos vigentes de tipo {tipo}")
        if malos := self.problemas(c, vigentes):
            raise HTTPException(503, f"El original de {malos[0]['nombre']} {malos[0]['problema']}")
        return (f"{vigentes[0]['fecha']}T00:00:00-03:00", vigentes[0]["contenido"].get("datos")) if vigentes else (None, None)

    def respaldo(self, c, ref):
        """Segunda fuente de un dato. Un papel no se confirma solo: no sirve el mismo documento, aunque llegue con otro nombre, ni otro de la misma fuente."""
        vigentes, tema = self.v.vigentes(*self.donde(c)), ref.split("/")[0]
        de = [v for v in vigentes if v["tipo"] == TIPO_DE.get(tema, tema)]
        norma = lambda v: {v["hash_contenido"], "nombre " + v["nombre"], "fuente " + v["fuente"].strip().casefold()}
        suyos = set().union(*map(norma, de))
        otros = [v for v in vigentes if v["tipo"] == "respaldo" and not norma(v) & suyos and ref in v["contenido"].get("respaldos", {})]
        if not otros:
            return None
        ultimo = max(otros, key=lambda v: (v["fecha"], v["id"]))
        return {"valor": ultimo["contenido"]["respaldos"][ref], "documento": ultimo["fuente"]}


def conectar(app, casos, corrida):
    registro = Registro(casos)

    @app.exception_handler(ContenidoMalo)
    def contenido_malo(_, e):
        return JSONResponse({"detail": f"Un contenido guardado {e}"}, 503)

    @app.exception_handler(AlmacenCaido)
    def almacen_caido(_, e):
        return JSONResponse({"detail": str(e)}, 504)  # aparte del 503: el dato no está malo, solo no se pudo llegar a él

    def intentar(hacer):
        try:
            return hacer()
        except LookupError as e:
            raise HTTPException(404, str(e)) from None
        except Choque as e:
            raise HTTPException(409, str(e)) from None
        except NoCalza as e:
            raise HTTPException(422, str(e)) from None

    @app.get("/v1/costos")
    def costos(c=Depends(corrida)):
        """Presupuesto y costos reales. Aparte del tema de caja, para no cambiar lo que ese agente ya calcula."""
        exigir(c, "caja")
        actualizado, datos = registro.documento(c, COSTOS)
        return {"tenant_id": c.tenant_id, "obra_id": c.obra_id, "run_id": c.run_id, "actualizado": actualizado, "datos": datos}

    @app.get("/v1/vigentes")
    def vigentes(comprobar: bool = False, c=Depends(corrida)):
        """Con `comprobar`, mira además que cada original siga siendo el que se registró. Es obligatorio antes de calcular."""
        exigir(c, "supervisor")
        donde = registro.donde(c)
        lista = registro.v.vigentes(*donde)
        return {"run_id": c.run_id, "tenant_id": c.tenant_id, "vigentes": [v | {"aprobada_por_persona": registro.v.aprobada_por_persona(v["id"])} for v in lista],
                "por_revisar": registro.v.por_revisar(*donde), "rechazado": registro.v.ultimo_rechazado(*donde), "alertas": registro.v.alertas(*donde),
                "originales_malos": registro.problemas(c, lista) if comprobar else None}

    @app.post("/v1/versiones", status_code=201)
    def agregar(n: Nueva, c=Depends(corrida)):
        """El autor sale de la llave. Nadie puede decir que es otro."""
        exigir(c, "supervisor")
        if n.tipo == "pronostico":
            if n.calculado_con is None:
                raise HTTPException(422, "Un pronóstico dice con qué documentos se calculó")
            if n.estado == "vigente" and (n.contenido.get("comprobacion") or {}).get("resultado") != "confirmada":
                raise HTTPException(422, "Sin segunda fuente confirmada, el pronóstico queda por revisar")
        if n.tipo == SIN_LEER and n.estado != "a_revisar":
            raise HTTPException(422, "Un archivo que no se supo leer lo revisa una persona")
        if n.original and n.tipo != SIN_LEER:  # no se anota una referencia que no se puede volver a leer
            try:
                registro.originales(c).comprobar(n.original.huella, n.original.donde)
            except ContenidoMalo as e:
                raise HTTPException(422, f"El original {e}") from None
        version, nueva = intentar(lambda: registro.v.agregar(*registro.donde(c), c.agente, **n.model_dump(exclude={"fecha"}), fecha=n.fecha.isoformat()))
        return {"version": version, "nueva": nueva}

    @app.post("/v1/versiones/{id}/decision")
    def decidir(id: int, r: Resuelve, c=Depends(corrida)):
        exigir(c, "supervisor")
        return intentar(lambda: registro.v.decidir(*registro.donde(c), id, r.decision == "aprobar", r.cargo, r.motivo))

    @app.get("/v1/entrada")
    def mirar_entrada(c=Depends(corrida)):
        """Los archivos de la carpeta de entrada que todavía no se procesan."""
        exigir(c, "supervisor")
        ya = registro.v.procesados(*registro.donde(c))
        return {"archivos": [a for a in registro.entrada(c).listar() if (a["id"], a["marca"]) not in ya]}

    @app.post("/v1/entrada/{id}/original", status_code=201)
    def guardar_original(id: str, c=Depends(corrida)):
        """Copia un archivo de la entrada al almacén de originales y lo entrega. La carpeta de entrada no se toca."""
        exigir(c, "supervisor")
        entrada, almacen = registro.entrada(c), registro.originales(c)
        archivo = next((a for a in entrada.listar() if a["id"] == id), None)
        if archivo is None:
            raise HTTPException(404, "Ese archivo no está en la carpeta de entrada")
        try:
            contenido = entrada.traer(id)
            huella = almacen.guardar(contenido, archivo["nombre"])
        except MuyGrande as e:
            raise HTTPException(413, str(e)) from None
        return {"original": {"nombre": archivo["nombre"][:200], "huella": huella, "donde": almacen.donde(huella)}, "contenido": base64.b64encode(contenido).decode()}

    @app.get("/v1/versiones")
    def todas(empresa: bool = False, c=Depends(corrida)):
        """Todas, también las reemplazadas. Con `empresa`, las de todas sus obras: el riesgo se suma por RUT."""
        exigir(c, "historico")
        rut, obra = registro.donde(c)
        obra = None if empresa else obra
        return {"run_id": c.run_id, "rut_empresa": rut, "versiones": registro.v.todas(rut, obra), "cambios": registro.v.cambios(rut, obra)}

    @app.get("/v1/historico")
    def leer_historico(c=Depends(corrida)):
        exigir(c, "historico")
        return registro.v.historico(*registro.donde(c))

    @app.post("/v1/historico", status_code=201)
    def anotar(eventos: list[Evento], c=Depends(corrida)):
        exigir(c, "historico")
        return {"nuevos": intentar(lambda: registro.v.anotar(*registro.donde(c), [e.model_dump(mode="json") for e in eventos]))}

    return registro
