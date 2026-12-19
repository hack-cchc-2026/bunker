"""Qué exige cada documento antes de entrar. Uno que no se puede calcular no llega a ser vigente: el anterior sigue valiendo."""
from datetime import date

from bunker_shared.contratos import Base
from pydantic import Field

from .estimar_desvio import _numero, leer_partidas

CONFIANZA_MINIMA = 0.7  # supuesto: con menos, lo revisa una persona
MALOS = (ValueError, LookupError, TypeError, AttributeError, ArithmeticError)


class Documento(Base):
    tipo: str = Field(pattern=r"^(contrato|anexo|gantt|flujo_caja|presupuesto|configuracion|respaldo)$")  # un pronóstico no entra por aquí
    nombre: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,79}$")
    contenido: dict  # lo leído del documento
    original: dict | None = None  # referencia al archivo; su forma la comprueba `datos`
    confianza: float = Field(ge=0, le=1)
    fuente: str = Field(min_length=1, max_length=200)
    fecha: date
    reemplaza: list[str] = []  # nombres de otros documentos vigentes, además del que se llame igual
    anexo_de: str | None = None  # nombre del contrato; sin él, el único vigente


def _contrato(c):
    date.fromisoformat(c["plazo"]["fecha_termino"])
    _numero(c["plazo"]["precio_uf"], "precio")
    c["datos"]["condiciones"].items()


def _presupuesto(c):
    for x in c["datos"]["partidas"]:
        for k in ("presupuesto_uf", "costo_real_uf", "materiales_por_comprar_uf"):
            _numero(x[k], f"{x['id']}, {k}")


def _respaldo(c):
    if not c["respaldos"] or not all(isinstance(v, (int, float, str)) for v in c["respaldos"].values()):
        raise ValueError("El respaldo viene sin datos que confirmar")


def _configuracion(c):
    for k in ("mes_extra_uf", "umbral_dias", "umbral_uf"):
        _numero(c["datos"][k], k)
    _numero(c["datos"]["peso_alza_materiales"], "peso del alza", 1)


REVISAR = {"gantt": lambda c: leer_partidas(c["datos"]), "contrato": _contrato, "presupuesto": _presupuesto, "respaldo": _respaldo, "configuracion": _configuracion,
           "anexo": lambda c: _numero(c["datos"]["aumento_plazo_dias"], "aumento de plazo", 730), "flujo_caja": lambda c: c["datos"]["pago"]["dias_avisados"]}


def preparar(d, leido):
    """El cuerpo para `datos`. Mismo nombre es una versión nueva; otro nombre convive, salvo que diga a cuál reemplaza."""
    try:
        REVISAR[d.tipo](d.contenido)
    except MALOS as e:
        raise ValueError(f"El documento {d.nombre} no se puede usar: {e or type(e).__name__}") from None
    vigentes, espera = leido["vigentes"], leido["por_revisar"]
    por_nombre = {v["nombre"]: v["id"] for v in vigentes if v["tipo"] in ("contrato", "anexo", d.tipo)}
    if faltan := set(d.reemplaza) - set(por_nombre):
        raise ValueError(f"Dice que reemplaza a un documento que no está vigente: {', '.join(sorted(faltan))}")
    anexo_de = None
    if d.tipo == "anexo":
        contratos = [v for v in vigentes if v["tipo"] == "contrato" and d.anexo_de in (None, v["nombre"])]
        if len(contratos) != 1:
            raise ValueError("No se sabe de qué contrato es el anexo")
        anexo_de = contratos[0]["id"]
    mismo = lambda v: (v["tipo"], v["nombre"]) == (d.tipo, d.nombre)
    confiable = d.confianza >= CONFIANZA_MINIMA
    return {"tipo": d.tipo, "nombre": d.nombre, "contenido": d.contenido, "original": d.original, "estado": "vigente" if confiable else "a_revisar",
            "sobre": next((v["id"] for v in vigentes if mismo(v)), None), "reemplaza_a": sorted({por_nombre[n] for n in d.reemplaza} | {v["id"] for v in espera if mismo(v)}),
            "anexo_de": anexo_de, "confianza": d.confianza, "fuente": d.fuente, "fecha": d.fecha.isoformat(), "motivo": "" if confiable else "Se leyó con poca confianza"}
