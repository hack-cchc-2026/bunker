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
SIN_EFECTO = EfectoCaja(costo_clp=0, dias_atraso_min=0, dias_atraso_max=0)
DECIDE = "Administrador de contrato"
Pesos = Annotated[int, Field(ge=0, strict=True)]


class Condicion(Base):
    valor: float | None  # vacío: no está en el contrato o no se pudo leer una cifra única
    pagina: int | None = Field(default=None, ge=1)
    frase: str | None = None
    fecha: date  # del contrato o del anexo que la fija
    paginas_por_revisar: list[Annotated[int, Field(ge=1)]] = []  # las que la máquina no pudo leer: ahí puede haber otra cláusula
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
    retenido_al: date | None = None  # fecha de la liquidación del mandante
    pagado_clp: Pesos
    pagado_al: date  # hasta qué día se miró lo pagado

    @model_validator(mode="after")
    def _con_fecha(self):
        if (self.retenido_clp is None) != (self.retenido_al is None):
            raise ValueError("La retención lleva monto y fecha, o ninguno")
        return self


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


def _num(x):
    return f"{x:g}".replace(".", ",")


def _cita(c):
    return f" (página {c.pagina} del contrato)" if c.pagina else ""


def _leido(campo, c):
    return Evidencia(tipo="documento", ref=f"contratos/condiciones/{campo}", valor="sin cifra" if c.valor is None else c.valor, fecha=c.fecha,
                     pagina=c.pagina, cita=c.frase and c.frase[:600])


def _fila(e, dato, fecha):
    valor = getattr(e, dato)
    return Evidencia(tipo="fila", ref=f"contratos/{e.id}/{dato}", valor=valor.isoformat() if isinstance(valor, date) else valor, fecha=fecha)


def _vencido(e, plazo, pactado, hoy):
    vence = e.presentado + timedelta(days=plazo.valor)
    retenido = e.retenido_clp if e.retenido_clp is not None else pactado
    debe = e.total_clp - (retenido or 0) - e.pagado_clp
    if hoy <= vence or debe <= REDONDEO:
        return None
    monto = None if retenido is None else debe  # sin saber la retención no se sabe cuánto falta
    evidencia = [_fila(e, "pagado_clp", e.pagado_al), _fila(e, "presentado", e.presentado),
                 _fila(e, "total_clp", e.presentado), _leido("dias_pago", plazo)]
    if e.retenido_clp is not None:
        evidencia.append(_fila(e, "retenido_clp", e.retenido_al))
    dias = (hoy - vence).days
    return Hallazgo(
        id=f"contratos/{e.id}/vencido", causa="contratos", partida=f"estados_de_pago/{e.id}", fecha=hoy, fecha_impacto=vence,
        titulo=f"{e.nombre}: pago vencido hace {dias} {'día' if dias == 1 else 'días'}" + (f", faltan {pesos(monto)}" if monto else ""),
        impacto_clp=monto, severidad=severidad_por_monto(monto) if monto else "media", evidencia=evidencia,
        accion_recomendada=f"Cobrar por escrito al mandante y citar el plazo de {_num(plazo.valor)} días{_cita(plazo)}",
        decide=DECIDE, deriva_por=["pago", "contrato"], confianza=0.9, efecto_caja=SIN_EFECTO)  # la proyección ya trae los cobros


def _retencion(e, retencion, pactado, hoy):
    de_mas = (e.retenido_clp or 0) - pactado
    if de_mas <= REDONDEO:
        return None
    # Si ya se pagó, la caja real ya trae el descuento. Si no, la caja baja el día del cobro, y el contrato común no lleva fecha del costo:
    # ponerlo hoy adelantaría en falso el mes en que falta la caja. Va vacío, y el orquestador dice que falta contarlo.
    por_pagar = e.total_clp - e.retenido_clp - e.pagado_clp > REDONDEO
    return Hallazgo(
        id=f"contratos/{e.id}/retencion", causa="contratos", partida=f"estados_de_pago/{e.id}", fecha=hoy,
        titulo=f"{e.nombre}: retuvieron {pesos(de_mas)} más que lo pactado", impacto_clp=de_mas, severidad=severidad_por_monto(de_mas),
        evidencia=[_fila(e, "retenido_clp", e.retenido_al), _fila(e, "base_retencion_clp", e.presentado), _leido("retencion", retencion)],
        accion_recomendada=f"Pedir al mandante que corrija la retención al {_num(retencion.valor)} %{_cita(retencion)}",
        decide=DECIDE, deriva_por=["pago", "contrato"], confianza=0.9,
        efecto_caja=EfectoCaja(dias_atraso_min=0, dias_atraso_max=0) if por_pagar else SIN_EFECTO)


def _sin_confirmar(campo, c, hoy):
    """La frase del contrato es texto ajeno: va solo como cita en la evidencia, nunca en el título ni en la acción."""
    nombre, unidad, _ = CONDICIONES[campo]
    if c.valor is not None:
        leido = f"se leyó {_num(c.valor)} {unidad} y nadie lo ha confirmado"
    elif c.frase:
        leido = "está en el contrato, pero sin una cifra única"
    elif c.paginas_por_revisar:
        leido = "no se sabe si está, porque faltó leer una parte del contrato"
    else:
        leido = "no aparece en el contrato"
    por_revisar = sorted({*c.paginas_por_revisar, *([c.pagina] if c.pagina else [])})
    donde = f"{'la página' if len(por_revisar) == 1 else 'las páginas'} {', '.join(map(str, por_revisar))} del contrato" if por_revisar else "el contrato"
    falta = campo in NECESARIAS
    return Hallazgo(
        id=f"contratos/{campo}/sin_confirmar", causa="contratos", partida="contrato", fecha=hoy,
        titulo=f"{nombre}: {leido}", severidad="media" if falta else "baja",
        evidencia=[_leido(campo, c)],
        accion_recomendada=f"Revisar {donde} y confirmar o corregir el dato"
                           + (". Mientras tanto, los estados de pago no se comparan con esta condición" if falta else ""),
        decide=DECIDE, deriva_por=["contrato"], confianza=0.5)  # sin efecto_caja: no se sabe
