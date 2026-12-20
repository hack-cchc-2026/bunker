"""Qué exige cada documento antes de entrar. Uno que no se puede calcular no llega a ser vigente: el anterior sigue valiendo."""
from datetime import date

from bunker_shared.contratos import Base
from pydantic import Field, ValidationError

from .estimar_desvio import _numero, leer_partidas

CAMBIA_REGLAS = "Cambia la configuración o el contrato: lo aprueba una persona. Mientras tanto rige lo anterior"
CONFIANZA_MINIMA = 0.7  # supuesto: con menos, lo revisa una persona
MALOS = (ValueError, LookupError, TypeError, AttributeError, ArithmeticError)


class Documento(Base):
    tipo: str = Field(pattern=r"^(contrato|anexo|gantt|flujo_caja|presupuesto|configuracion|respaldo)$")  # un pronóstico no entra por aquí
    nombre: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,79}$")
    contenido: dict  # lo leído del documento
    confianza: float = Field(ge=0, le=1)
    fuente: str = Field(min_length=1, max_length=200)
    fecha: date
    reemplaza: list[str] = []  # nombres de otros documentos vigentes, además del que se llame igual
    anexo_de: str | None = None  # nombre del contrato; sin él, el único vigente


def abrir(ficha):
    """Una ficha ya leída. Si no calza, dice qué campos fallan, sin repetir su contenido."""
    if not isinstance(ficha, dict):
        raise ValueError("La ficha no tiene la forma de un documento")
    try:
        return Documento(**ficha)
    except ValidationError as e:
        raise ValueError("La ficha viene incompleta o con datos de más: " + ", ".join(sorted({str(x["loc"][0]) for x in e.errors() if x["loc"]}))) from None


def _contrato(c):
    date.fromisoformat(c["plazo"]["fecha_termino"])
    _numero(c["plazo"]["precio_uf"], "precio")
    c["datos"]["condiciones"].items()


def _presupuesto(c):
    for x in c["datos"]["partidas"]:
        for k in ("presupuesto_uf", "costo_real_uf", "materiales_por_comprar_uf"):
            _numero(x[k], f"{x['id']}, {k}")


def _respaldo(c):
    if set(c) != {"respaldos"}:
        raise ValueError("un respaldo trae solo los datos que respalda")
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
    suyos = ("contrato", "anexo") if d.tipo == "contrato" else (d.tipo,)  # solo un contrato refundido saca documentos de otro tipo
    por_nombre = {v["nombre"]: v["id"] for v in vigentes if v["tipo"] in suyos}
    if faltan := set(d.reemplaza) - set(por_nombre):
        raise ValueError(f"Dice que reemplaza a un documento que no está vigente: {', '.join(sorted(faltan))}")
    anexo_de = None
    if d.tipo == "anexo":
        contratos = [v for v in vigentes if v["tipo"] == "contrato" and d.anexo_de in (None, v["nombre"])]
        if len(contratos) != 1:
            raise ValueError("No se sabe de qué contrato es el anexo")
        anexo_de = contratos[0]["id"]
    mismo = lambda v: (v["tipo"], v["nombre"]) == (d.tipo, d.nombre)
    unica = d.tipo == "configuracion"  # hay una por obra: la nueva reemplaza a la que esté, se llame como se llame
    motivo = "" if d.confianza >= CONFIANZA_MINIMA else "Se leyó con poca confianza"
    if d.tipo in leido["ya_rigen"]:
        motivo = CAMBIA_REGLAS
    elif not motivo and any(mismo(v) for v in espera):
        motivo = "El anterior con ese nombre espera a una persona, y este también"
    return {"tipo": d.tipo, "nombre": d.nombre, "contenido": d.contenido, "estado": "a_revisar" if motivo else "vigente",
            "sobre": next((v["id"] for v in vigentes if mismo(v)), None), "reemplaza_a": sorted({por_nombre[n] for n in d.reemplaza} | {v["id"] for v in espera if mismo(v)} | {v["id"] for v in vigentes + espera if unica and v["tipo"] == d.tipo}),
            "anexo_de": anexo_de, "confianza": d.confianza, "fuente": d.fuente, "fecha": d.fecha.isoformat(), "motivo": motivo}


def preparar_lista(fichas, leido):
    """Los cuerpos de una lista, sin guardar nada. Una ficha mala bota la lista entera, y se dice cuáles fallan.

    Cada documento se revisa como si los anteriores ya estuvieran: un anexo puede venir con su contrato. Un id negativo nombra a otro de la misma lista."""
    leido, cuerpos, malos = {k: leido[k] for k in ("vigentes", "por_revisar", "ya_rigen")}, [], []
    for i, ficha in enumerate(fichas, 1):
        try:
            d = abrir(ficha)
            if any((d.tipo, d.nombre) == (c["tipo"], c["nombre"]) for c in cuerpos):
                raise ValueError(f"El documento {d.nombre} viene dos veces")
            c = preparar(d, leido)
        except ValueError as e:
            malos.append(f"Documento {i}: {e}")
            continue
        cuerpos.append(c)
        fila, salen = {"id": -len(cuerpos), "tipo": d.tipo, "nombre": d.nombre}, {*c["reemplaza_a"], c["sobre"]}
        vale = c["estado"] == "vigente"  # una que espera no saca a la vigente; sí a otra que esperaba
        leido = {"vigentes": [v for v in leido["vigentes"] if not vale or v["id"] not in salen] + [fila] * vale,
                 "por_revisar": [v for v in leido["por_revisar"] if v["id"] not in salen] + [fila] * (not vale), "ya_rigen": [*leido["ya_rigen"], *([d.tipo] if d.tipo in ("configuracion", "contrato") else [])]}
    if malos:
        raise ValueError(". ".join(malos))
    return cuerpos
