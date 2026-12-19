"""Material de más y material por acabarse. Sin IA: compara guías, bodega, avance y plazos de entrega."""
import math
from datetime import date, timedelta

from bunker_shared.contratos import Base, EfectoCaja, Evidencia, Hallazgo, pesos, severidad_por_monto
from pydantic import Field, model_validator

MARGEN = 0.05  # supuesto por validar: hasta 5 % sobre lo que corresponde al avance es una diferencia normal
DIAS_AVISO = 3  # supuesto por validar: avisa desde 3 días antes del último día para pedir


class Material(Base):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,39}$")
    nombre: str = Field(min_length=1, max_length=60)
    unidad: str = Field(min_length=1, max_length=20)
    partida: str = Field(min_length=1, max_length=80)
    avance: float = Field(ge=0, le=1)  # de la partida que usa el material: el avance general de la obra engaña
    presupuesto_total: float = Field(gt=0)  # cantidad para toda la obra, con su pérdida normal
    despachado: float = Field(ge=0)
    en_bodega: float = Field(ge=0)
    precio_clp: float = Field(gt=0)
    consumo_diario: float = Field(ge=0)  # por día corrido
    plazo_entrega_dias: int = Field(ge=0, le=365)
    pedido_llega: date | None = None  # fecha comprometida y cantidad suficiente; vacío si no hay pedido

    @model_validator(mode="after")
    def _cuadra(self):
        if self.en_bodega > self.despachado:
            raise ValueError("Hay más en bodega que lo despachado")
        return self


class Datos(Base):
    fecha: date
    materiales: list[Material] = Field(min_length=1)

    @model_validator(mode="after")
    def _sin_repetir(self):
        if len({m.id for m in self.materiales}) != len(self.materiales):
            raise ValueError("Hay un material repetido")
        return self


def _cantidad(x):
    return f"{x:,.1f}".removesuffix(".0").replace(",", "_").replace(".", ",").replace("_", ".")


def _n(x):
    """Sin el error de los decimales: 1 - 0,98 no da 0,02 justo y bastaba para avisar de más."""
    return round(x, 6)


def _dia(d):
    return d.strftime("%d-%m-%Y")


def _citar(m, fecha, *campos):
    return [Evidencia(tipo="documento", ref=f"materiales/{m.id}/{c}", valor=getattr(m, c), fecha=fecha) for c in campos]


def sobreconsumo(m, fecha):
    usado, corresponde = _n(m.despachado - m.en_bodega), _n(m.presupuesto_total * m.avance)
    if usado <= _n(corresponde * (1 + MARGEN)):
        return None
    de_mas = _n(usado - corresponde)
    costo = round(de_mas * m.precio_clp)
    return Hallazgo(
        id=f"materiales/{m.id}/sobreconsumo", causa="materiales", partida=m.partida, fecha=fecha,
        titulo=f"{m.nombre}: falta explicar {_cantidad(de_mas)} {m.unidad}, {pesos(costo)}",
        impacto_clp=costo, severidad=severidad_por_monto(costo),
        evidencia=_citar(m, fecha, "despachado", "en_bodega", "avance"),
        accion_recomendada=f"Salieron de bodega {_cantidad(usado)} {m.unidad} y al avance le corresponden {_cantidad(corresponde)}. "
                           "Antes de reponer, contar lo que queda en terreno y revisar cubicación, pérdidas y trabajos rehechos",
        decide="Administrador de obra", confianza=0.8,
        efecto_caja=EfectoCaja(costo_clp=costo, dias_atraso_min=0, dias_atraso_max=0))  # si además falta material, lo dice el quiebre


def quiebre(m, fecha):
    por_usar = _n(m.presupuesto_total * (1 - m.avance))
    if not m.consumo_diario or m.en_bodega >= por_usar:
        return None
    dias = _n(m.en_bodega / m.consumo_diario)
    if dias > 3650:  # casi no se usa: alcanza para años y la fecha podría no existir
        return None
    se_acaba = fecha + timedelta(days=math.floor(dias))
    ultimo = se_acaba - timedelta(days=m.plazo_entrega_dias)
    # Un pedido que ya debió llegar no cuenta: si hubiera llegado, estaría en bodega.
    if m.pedido_llega and fecha <= m.pedido_llega <= se_acaba:
        return None
    if fecha < ultimo - timedelta(days=DIAS_AVISO):
        return None
    tarde = fecha > ultimo
    if m.pedido_llega:
        estado = "ya debió llegar" if m.pedido_llega < fecha else "llega después"
        accion = f"Hay un pedido para el {_dia(m.pedido_llega)}, que {estado}. Confirmar la fecha y conseguir material para cubrir los días que faltan"
    elif tarde:
        accion = f"Un pedido normal llegaría el {_dia(fecha + timedelta(days=m.plazo_entrega_dias))}. Buscar hoy entrega urgente, otro proveedor o material de otra obra"
    else:
        accion = f"Pedir a más tardar el {_dia(ultimo)}: la entrega demora {m.plazo_entrega_dias} días"
    return Hallazgo(
        id=f"materiales/{m.id}/quiebre", causa="materiales", partida=m.partida, fecha=fecha, fecha_impacto=se_acaba,
        titulo=f"{m.nombre}: alcanza hasta el {_dia(se_acaba)}", severidad="critica" if tarde else "media",
        evidencia=_citar(m, fecha, "en_bodega"), accion_recomendada=accion, decide="Encargado de compras", confianza=0.8)


def revisar(datos):
    d = Datos.model_validate(datos)
    return [h for m in d.materiales for h in (sobreconsumo(m, d.fecha), quiebre(m, d.fecha)) if h]
