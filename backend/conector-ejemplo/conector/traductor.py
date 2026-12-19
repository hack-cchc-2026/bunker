"""Del formato del software externo al tema `contratos`. Código puro: no sabe de red ni de archivos.

Entra completo o no entra: ante cualquier duda, `Rechazada` dice por qué y nada cambia.
"""
import re
from collections import Counter
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from bunker_shared.contratos import Base, pesos
from pydantic import BeforeValidator, Field, ValidationError

CHILE = ZoneInfo("America/Santiago")
IVA = 0.19
REDONDEO = 1_000  # pesos


class Rechazada(ValueError):
    """La entrega no se puede usar. El mensaje es para una persona."""


def _monto(x):
    """'75.000.000' -> 75000000. Otra forma no se adivina: «75.00» podría ser 75 o 7.500."""
    if not isinstance(x, str) or not re.fullmatch(r"0|[1-9][0-9]{0,2}(\.[0-9]{3}){0,4}", x):
        raise ValueError("monto")
    return int(x.replace(".", ""))


def _momento(forma):
    def leer(x):
        d = datetime.strptime(x, forma) if isinstance(x, str) else None
        if d is None or d.strftime(forma) != x:
            raise ValueError("fecha")
        return d
    return leer


Monto = Annotated[int, BeforeValidator(_monto)]
Positivo = Annotated[Monto, Field(gt=0)]
Dia = Annotated[datetime, BeforeValidator(_momento("%d/%m/%Y"))]
Hora = Annotated[datetime, BeforeValidator(_momento("%d/%m/%Y %H:%M"))]
FolioEdp = Annotated[str, Field(pattern=r"^EDP-[0-9]{4}$")]


class Edp(Base):
    """Estado de pago presentado."""
    clase: Literal["EDP"]
    folio: FolioEdp
    num: int = Field(ge=1, le=999, strict=True)
    emision: Dia
    neto: Positivo
    total: Positivo


class Liquidacion(Base):
    """Cuánto retuvo el mandante."""
    clase: Literal["LIQ"]
    folio: str = Field(pattern=r"^LIQ-[0-9]{4}$")
    ref: FolioEdp
    emision: Dia
    retencion: Monto


class Abono(Base):
    """Pago recibido."""
    clase: Literal["ABO"]
    folio: str = Field(pattern=r"^ABO-[0-9]{4}$")
    ref: FolioEdp
    emision: Dia
    monto: Positivo


class Cuadratura(Base):
    documentos: int = Field(ge=0, strict=True)
    total_abonos: Monto


class Entrega(Base):
    sistema: Literal["SOFTWARE SIMULADO - DATOS INVENTADOS"]
    cod_obra: str
    generado: Hora
    moneda: Literal["CLP"]
    documentos: list[Annotated[Edp | Liquidacion | Abono, Field(discriminator="clase")]]
    cuadratura: Cuadratura


def traducir(entrega, obra, fecha, actual):
    """El tema `contratos` nuevo. `obra` y `fecha` (dd/mm/aaaa) son lo que se pidió; `actual`, lo que Bunker ya tiene."""
    e = _leer(entrega)
    edps, liquidaciones, abonos = ([d for d in e.documentos if d.clase == c] for c in ("EDP", "LIQ", "ABO"))
    _es_lo_pedido(e, obra, fecha)
    _cuadra(e, abonos)
    _calzan(e, edps, liquidaciones)
    filas, documentos = [], {}
    for d in edps:
        fila, origen = _estado_de_pago(d, next((x for x in liquidaciones if x.ref == d.folio), None), [x for x in abonos if x.ref == d.folio], e.generado)
        filas.append(fila)
        documentos |= origen
    generado = e.generado.replace(tzinfo=CHILE)
    _no_retrocede(generado, filas, actual)
    return {
        "actualizado": generado.isoformat(),
        "datos": {**actual["datos"], "fecha": generado.date().isoformat(), "estados_de_pago": filas},  # las condiciones las confirmó una persona: no se tocan
        # El software no es su propia segunda fuente. La cartola anterior no habla de lo pagado hoy, así que ese respaldo se retira.
        "respaldos": {ref: r for ref, r in actual["respaldos"].items() if not ref.endswith("/pagado_clp")},
        "origen": {"sistema": e.sistema, "documentos": documentos},
    }


def _leer(entrega):
    try:
        return Entrega.model_validate(entrega)
    except ValidationError as error:
        raise Rechazada(_explicar(error.errors()[0])) from None


def _explicar(error):
    """Dice dónde está el problema, sin repetir el texto que vino de afuera."""
    que = {"missing": "falta", "extra_forbidden": "hay un campo que no se conoce", "union_tag_invalid": "clase de documento que no se conoce",
           "union_tag_not_found": "falta la clase"}.get(error["type"], "no se entiende")
    lugar = error["loc"]
    partes = [f"documento {lugar[1] + 1}"] if len(lugar) > 1 and lugar[0] == "documentos" else []
    campo = lugar[-1] if lugar and isinstance(lugar[-1], str) and error["type"] != "extra_forbidden" else None
    return ", ".join(partes + ([f"«{campo}»"] if campo else [])) + (": " if partes or campo else "La entrega: ") + que


def _exigir(bien, motivo):
    if not bien:
        raise Rechazada(motivo)


def _es_lo_pedido(e, obra, fecha):
    _exigir(e.cod_obra == obra, "La entrega es de otra obra")
    _exigir(f"{e.generado:%d/%m/%Y}" == fecha, "La entrega es de otra fecha")


def _cuadra(e, abonos):
    _exigir(len(e.documentos) == e.cuadratura.documentos, f"Llegaron {len(e.documentos)} documentos y el software dice {e.cuadratura.documentos}")
    suma = sum(a.monto for a in abonos)
    _exigir(suma == e.cuadratura.total_abonos, f"Los abonos suman {pesos(suma)} y el software dice {pesos(e.cuadratura.total_abonos)}")


def _calzan(e, edps, liquidaciones):
    for que, valores in (("el folio", [d.folio for d in e.documentos]), ("el número de estado de pago", [d.num for d in edps]), ("la liquidación de", [x.ref for x in liquidaciones])):
        repetidos = [v for v, n in Counter(valores).items() if n > 1]
        _exigir(not repetidos, f"Viene repetido {que} {repetidos[0]}" if repetidos else "")
    emitidos = {d.folio: d.emision for d in edps}
    for d in e.documentos:
        _exigir(d.emision <= e.generado, f"{d.folio} tiene una fecha posterior a la entrega")
        if d.clase != "EDP":
            _exigir(d.ref in emitidos, f"{d.folio} es de {d.ref}, que no viene en la entrega")
            _exigir(d.emision >= emitidos[d.ref], f"{d.folio} es anterior a {d.ref}")


def _estado_de_pago(d, liquidacion, abonos, generado):
    """(fila del tema, de qué documentos salió cada dato)"""
    retenido, pagado = liquidacion and liquidacion.retencion, sum(a.monto for a in abonos)
    _exigir(d.total <= d.neto * (1 + IVA) + REDONDEO, f"{d.folio}: el total supera el neto con IVA")
    _exigir((retenido or 0) + pagado <= d.total + REDONDEO, f"{d.folio}: lo retenido y lo pagado superan el total")
    id, dia = f"ep-{d.num}", lambda x: x.date().isoformat()
    fila = {"id": id, "nombre": f"Estado de pago {d.num}", "presentado": dia(d.emision), "base_retencion_clp": d.neto, "total_clp": d.total,
            "retenido_clp": retenido, "retenido_al": liquidacion and dia(liquidacion.emision), "pagado_clp": pagado, "pagado_al": dia(generado)}
    de = {"presentado": [d.folio], "base_retencion_clp": [d.folio], "total_clp": [d.folio],
          "retenido_clp": [liquidacion.folio] if liquidacion else [], "pagado_clp": [a.folio for a in abonos]}
    return fila, {f"contratos/{id}/{dato}": folios for dato, folios in de.items()}


def _no_retrocede(generado, filas, actual):
    _exigir(generado >= datetime.fromisoformat(actual["actualizado"]), "La entrega es más antigua que los datos que ya hay")
    nuevas = {f["id"]: f for f in filas}
    for antes in actual["datos"]["estados_de_pago"]:
        ahora = nuevas.get(antes["id"])
        _exigir(ahora, f"Falta {antes['nombre']}, que Bunker ya conocía")
        _exigir(ahora["pagado_clp"] >= antes["pagado_clp"], f"{antes['nombre']}: lo pagado bajó. Que lo revise una persona")
