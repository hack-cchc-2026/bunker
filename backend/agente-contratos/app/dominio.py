"""Pagos, retenciones y plazos contra lo que dice el contrato. Sin IA: aquí solo entra lo que una persona confirmó."""
from datetime import date, timedelta
from typing import Annotated

from bunker_shared.contratos import Base, EfectoCaja, Evidencia, Hallazgo, pesos, severidad_por_monto
from pydantic import Field, model_validator

# Las mismas que lee agentes/contrato.py: nombre, unidad y rango creíble.
CONDICIONES = {
    "dias_pago": ("Plazo de pago", "días", (1, 180)),
    "anticipo": ("Anticipo", "% del contrato", (0, 50)),
    "retencion": ("Retención de cada estado de pago", "%", (0, 20)),
    "multa": ("Multa por día de atraso", "% del contrato", (0, 2)),
    "tope_multa": ("Tope de las multas", "% del contrato", (0, 30)),
}
NECESARIAS = ("dias_pago", "retencion")  # sin estas no se puede comparar
REDONDEO = 1_000  # pesos: una diferencia menor es redondeo, no un problema
DECIDE = "Administrador de contrato"
Pesos = Annotated[int, Field(ge=0, strict=True)]


class Condicion(Base):
    valor: float | None  # vacío: no está en el contrato o no se pudo leer una cifra única
    pagina: int | None = Field(default=None, ge=1)
    frase: str | None = None
    confirmada_por: str | None = Field(default=None, min_length=1, max_length=80)  # cargo, no el nombre

    @model_validator(mode="after")
    def _con_cifra(self):
        if self.confirmada_por is not None and (self.valor is None or not self.confirmada_por.strip()):
            raise ValueError("Una condición confirmada necesita cifra y cargo")
        return self


class EstadoDePago(Base):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")
    nombre: str = Field(min_length=1, max_length=60)
    presentado: date
    base_retencion_clp: Pesos  # el avance del mes, sin IVA
    total_clp: Pesos  # con IVA y con el anticipo ya descontado, antes de retener
    retenido_clp: Pesos | None  # vacío: el mandante aún no dice cuánto retiene
    pagado_clp: Pesos


class Datos(Base):
    fecha: date
    condiciones: dict[str, Condicion]
    estados_de_pago: list[EstadoDePago]

    @model_validator(mode="after")
    def _completos(self):
        if set(self.condiciones) - set(CONDICIONES) or set(NECESARIAS) - set(self.condiciones):
            raise ValueError("Faltan condiciones o hay una que no se conoce")
        for campo, c in self.condiciones.items():
            menor, mayor = CONDICIONES[campo][2]
            if c.confirmada_por and not menor <= c.valor <= mayor:
                raise ValueError("Una condición confirmada está fuera de rango")
        ids = [e.id for e in self.estados_de_pago]
        if len(set(ids)) != len(ids):
            raise ValueError("Hay dos estados de pago con el mismo id")
        return self


def revisar(datos):
    d = Datos.model_validate(datos)
    plazo, retencion = (d.condiciones[c] if d.condiciones[c].confirmada_por else None for c in NECESARIAS)
    hallazgos = [_sin_confirmar(campo, c, d.fecha) for campo, c in d.condiciones.items() if not c.confirmada_por]
    for e in d.estados_de_pago:
        pactado = retencion and round(e.base_retencion_clp * retencion.valor / 100)
        if plazo and (h := _vencido(e, plazo, pactado, d.fecha)):
            hallazgos.append(h)
        if retencion and (h := _retencion(e, retencion, pactado, d.fecha)):
            hallazgos.append(h)
    return hallazgos


def _cita(c):
    return f" (página {c.pagina} del contrato)" if c.pagina else ""


def _leido(campo, c):
    return Evidencia(tipo="documento", ref=f"contratos/condiciones/{campo}", valor=c.valor)


def _fila(e, dato, valor):
    return Evidencia(tipo="fila", ref=f"contratos/{e.id}/{dato}", valor=valor)


def _vencido(e, plazo, pactado, hoy):
    vence = e.presentado + timedelta(days=plazo.valor)
    retenido = e.retenido_clp if e.retenido_clp is not None else pactado
    debe = e.total_clp - (retenido or 0) - e.pagado_clp
    if hoy <= vence or debe <= REDONDEO:
        return None
    monto = None if retenido is None else debe  # sin saber la retención no se sabe cuánto falta
    evidencia = [_fila(e, "pagado_clp", e.pagado_clp), _fila(e, "presentado", e.presentado.isoformat()),
                 _fila(e, "total_clp", e.total_clp), _leido("dias_pago", plazo)]
    if e.retenido_clp is not None:
        evidencia.append(_fila(e, "retenido_clp", e.retenido_clp))
    dias = (hoy - vence).days
    return Hallazgo(
        id=f"contratos/{e.id}/vencido", causa="contratos", partida="estados_de_pago", fecha=hoy, fecha_impacto=vence,
        titulo=f"{e.nombre}: pago vencido hace {dias} {'día' if dias == 1 else 'días'}" + (f", faltan {pesos(monto)}" if monto else ""),
        impacto_clp=monto, severidad=severidad_por_monto(monto) if monto else "media", evidencia=evidencia,
        accion_recomendada=f"Cobrar por escrito al mandante y citar el plazo de {plazo.valor:g} días{_cita(plazo)}",
        decide=DECIDE, confianza=0.9, efecto_caja=EfectoCaja())  # la proyección ya trae los cobros


def _retencion(e, retencion, pactado, hoy):
    de_mas = (e.retenido_clp or 0) - pactado
    if de_mas <= REDONDEO:
        return None
    # La proyección descuenta solo lo pactado. Si el estado de pago ya se pagó, la caja real ya trae el descuento.
    por_pagar = e.total_clp - e.retenido_clp - e.pagado_clp > REDONDEO
    return Hallazgo(
        id=f"contratos/{e.id}/retencion", causa="contratos", partida="estados_de_pago", fecha=hoy,
        titulo=f"{e.nombre}: retuvieron {pesos(de_mas)} más que lo pactado", impacto_clp=de_mas, severidad=severidad_por_monto(de_mas),
        evidencia=[_fila(e, "retenido_clp", e.retenido_clp), _fila(e, "base_retencion_clp", e.base_retencion_clp), _leido("retencion", retencion)],
        accion_recomendada=f"Pedir al mandante que corrija la retención al {retencion.valor:g} %{_cita(retencion)}",
        decide=DECIDE, confianza=0.9, efecto_caja=EfectoCaja(costo_clp=de_mas if por_pagar else 0))


def _sin_confirmar(campo, c, hoy):
    """La frase del contrato es texto ajeno: no pasa al aviso."""
    nombre, unidad, _ = CONDICIONES[campo]
    leido = "sin una cifra única" if c.valor is None else f"se leyó {c.valor:g} {unidad}"
    falta = campo in NECESARIAS
    return Hallazgo(
        id=f"contratos/{campo}/sin_confirmar", causa="contratos", partida="contrato", fecha=hoy,
        titulo=f"{nombre}: {leido} y nadie lo ha confirmado", severidad="media" if falta else "baja",
        evidencia=[Evidencia(tipo="documento", ref=f"contratos/condiciones/{campo}", valor="sin cifra" if c.valor is None else c.valor)],
        accion_recomendada=f"Revisar {f'la página {c.pagina} del' if c.pagina else 'el'} contrato y confirmar o corregir el dato"
                           + (". Mientras tanto, los estados de pago no se comparan con esta condición" if falta else ""),
        decide=DECIDE, confianza=0.5)
