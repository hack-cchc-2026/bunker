"""Contrato común. Por fuera todos los agentes son iguales; por dentro cada uno elige cómo trabaja.

Quitar o cambiar un campo exige otra VERSION. Los campos nuevos son opcionales.
"""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

VERSION = "1.0"
Agente = Annotated[str, Field(pattern=r"^[a-z][a-z_]{0,39}$")]  # la lista vive en orquestador/agentes.json: sumar uno no cambia el contrato
Severidad = Literal["critica", "media", "baja"]
# Cargos que pueden recibir un aviso. Lista cerrada: un agente no puede dirigirlo a otra parte. Después la fija cada empresa.
Cargo = Literal["Gerente general", "Gerente de finanzas", "Jefe de finanzas", "Administrador de obra", "Administrador de contrato", "Jefe de obra", "Jefe de bodega",
                "Encargado de compras", "Encargado de cobranza", "Encargado de pagos", "Jefe de oficina técnica", "Prevencionista"]
# Lo que siempre decide una persona, aunque parezca menor
Deriva = Literal["pago", "contrato", "contratista", "trabajador", "seguridad", "externo"]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Valoracion(Base):
    mensaje_id: int = Field(strict=True, ge=1, le=9223372036854775807)
    obra_id: str | None = Field(default=None, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    voto: Literal["si", "no"] | None
    comentario: str | None = Field(default=None, max_length=500)


class Entrada(Base):
    """Lo que recibe cada agente en POST /run. La empresa y la obra reales las fija el permiso de la corrida."""
    tenant_id: str = Field(min_length=1, max_length=64)
    obra_id: str = Field(min_length=1, max_length=64)
    run_id: str = Field(min_length=1, max_length=64)
    desde: datetime | None = None  # sin fecha, revisa todo
    disparador: Literal["diario", "documento_nuevo"] = "diario"


CITA_MAXIMA = 2000


class Documento(Base):
    """El papel que respalda un dato, leído en `biblioteca`. Informa: no cambia el dato ni decide. `cita` es texto ajeno: se muestra como cita y nada más."""
    estado: Literal["coincide", "por_confirmar"]
    nota: str = Field(min_length=1, max_length=600)  # la escribe el código
    documento: str | None = Field(default=None, max_length=64)  # con la sección y la huella se vuelve a pedir
    seccion: str | None = Field(default=None, max_length=64)
    huella: str | None = Field(default=None, max_length=16)
    titulo: str | None = Field(default=None, max_length=200)
    pagina: int | None = Field(default=None, ge=1)
    fecha: date | None = None
    cita: str | None = Field(default=None, max_length=CITA_MAXIMA)


class Evidencia(Base):
    """De dónde sale el dato. `ref` se puede volver a pedir; `valor` es lo que el agente leyó ahí."""
    tipo: Literal["documento", "fila"]
    ref: str = Field(min_length=1, max_length=200)
    valor: float | str
    fecha: date  # la del dato, no la de la revisión
    pagina: int | None = Field(default=None, ge=1)  # solo si sale de un documento
    cita: str | None = Field(default=None, max_length=600)
    documento: Documento | None = Field(default=None, exclude_if=lambda x: x is None)  # sin él, la salida es la de siempre


class EfectoCaja(Base):
    """Lo que el orquestador suma al motor. No repite lo que la proyección ya trae. El efecto en la caja lo calcula el motor.

    Vacío es «no se sabe»; cero es «no hay». Los días van como rango, con los dos extremos o ninguno.
    """
    costo_clp: int | None = Field(default=None, ge=0)
    dias_atraso_min: int | None = Field(default=None, ge=0, le=730)
    dias_atraso_max: int | None = Field(default=None, ge=0, le=730)

    @model_validator(mode="after")
    def _rango(self):
        if (self.dias_atraso_min is None) != (self.dias_atraso_max is None):
            raise ValueError("El rango de días lleva los dos extremos o ninguno")
        if self.dias_atraso_max is not None and self.dias_atraso_min > self.dias_atraso_max:
            raise ValueError("El mínimo de días no puede pasar al máximo")
        return self


class Hallazgo(Base):
    id: str = Field(min_length=1, max_length=120)  # parte con el agente, «caja/falta»; el mismo problema repite id: se actualiza, no se duplica
    causa: Agente
    partida: str = Field(min_length=1, max_length=80)  # con partida y fecha se ve que dos avisos son el mismo atraso
    fecha: date  # cuándo se vio
    fecha_impacto: date | None = None  # cuándo pega en la obra o en la caja
    titulo: str = Field(min_length=1, max_length=200)
    impacto_clp: int | None = Field(default=None, ge=0)  # vacío si no se sabe: no se inventa
    severidad: Severidad
    evidencia: list[Evidencia] = Field(min_length=1)  # sin evidencia no hay aviso
    accion_recomendada: str = Field(min_length=1, max_length=400)
    decide: Cargo
    deriva_por: list[Deriva] = Field(default_factory=list)
    confianza: float = Field(ge=0, le=1)
    efecto_caja: EfectoCaja = Field(default_factory=EfectoCaja)


class Salida(Base):
    """ok revisó; sin_cambios, nada nuevo desde la última vez; sin_datos, no hay qué revisar; error, falló.

    Así «no hay problemas» no se confunde con «no pude revisar».
    """
    version: Literal["1.0"] = VERSION
    agente: Agente
    run_id: str
    estado: Literal["ok", "sin_cambios", "sin_datos", "error"]
    datos_al: AwareDatetime | None = None  # con qué versión de los datos se calculó. Siempre con zona horaria
    hallazgos: list[Hallazgo] = Field(default_factory=list)
    mensaje: str | None = None

    @model_validator(mode="after")
    def _coherente(self):
        if self.estado != "ok" and self.hallazgos:
            raise ValueError("Solo una salida ok trae hallazgos")
        if self.estado in ("error", "sin_datos") and not self.mensaje:
            raise ValueError("Hay que explicar qué pasó")
        if any(h.causa != self.agente for h in self.hallazgos):
            raise ValueError("Cada agente opina solo de su tema")
        if not all(h.id.startswith(f"{self.agente}/") for h in self.hallazgos):
            raise ValueError("El id parte con el nombre del agente")
        ids = [h.id for h in self.hallazgos]
        if len(set(ids)) != len(ids):
            raise ValueError("Hay dos hallazgos con el mismo id")
        return self


class Contraste(Base):
    """Lo que recibe el supervisor: solo la evidencia. No ve el título, la recomendación ni la confianza del agente."""
    run_id: str
    hallazgo_id: str
    evidencia: list[Evidencia] = Field(min_length=1)


class Veredicto(Base):
    hallazgo_id: str
    resultado: Literal["confirmada", "sin_contraste", "contradicha"]
    detalle: str


# Una sola dirección de correo, sin nombre ni espacios: la escribe una persona en la pantalla.
Direccion = Annotated[str, Field(max_length=254, pattern=r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)+$")]


class Aviso(Base):
    """Un borrador para una persona. Nada de esto se envía sin que ella lo apruebe y escriba a quién."""
    clave: str = Field(min_length=1, max_length=200)  # si llega dos veces, es el mismo aviso
    tenant_id: str
    obra_id: str
    severidad: Severidad
    para: Cargo
    titulo: str = Field(max_length=200)
    texto: str = Field(max_length=2000)  # qué se recomienda
    motivo: str = Field(default="", max_length=400)  # por qué llega a esta persona
    respaldo: str = Field(default="", max_length=1000)  # qué encontró el supervisor
    requiere_decision: bool
    datos_al: AwareDatetime | None = None  # de cuándo son los datos con que se calculó
    prioridad: int = Field(default=0, ge=0)  # solo ordena: no es un monto en juego
    orden_por: str = Field(default="", max_length=400)  # cómo se calculó la prioridad
    documentos: list[Documento] = Field(default_factory=list, exclude_if=lambda x: not x)  # lo que se leyó en los papeles. Informa: no es parte de lo que se aprueba


def severidad_por_monto(clp):
    """Supuesto del equipo, por validar con una empresa: desde $20 millones es crítica y desde $5 millones, media."""
    return "critica" if clp >= 20_000_000 else "media" if clp >= 5_000_000 else "baja"


def pesos(clp):
    return f"{'−' if clp < 0 else ''}${abs(clp):,.0f}".replace(",", ".")


def en_palabras(clp):
    """Para conversar o leer en voz alta: $314,9 millones. Bajo un millón, el monto completo."""
    if abs(clp) < 1_000_000:
        return pesos(clp)
    return f"{'−' if clp < 0 else ''}${abs(clp) / 1_000_000:,.1f} millones".replace(",", "x").replace(".", ",").replace("x", ".").replace(",0 ", " ")


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def mes(fecha):
    """'2027-01-01' -> 'enero de 2027'"""
    anio, m = str(fecha).split("-")[:2]
    return f"{MESES[int(m) - 1]} de {anio}"
