"""Días de atraso por partida: el avance real contra el programado. Sin IA.

El programa se toma parejo: a mitad de plazo, mitad del avance. De ahí sale un rango de días:
- mínimo: lo que ya se perdió, si desde hoy se avanza al ritmo programado;
- máximo: lo que se perderá, si se sigue al ritmo real.
"""
import math
from datetime import date

from bunker_shared.contratos import EfectoCaja, Evidencia, Hallazgo, severidad_por_monto

AVANCE_CON_RITMO = 10  # supuesto: con menos de 10 % de avance, el ritmo todavía no dice cuándo termina
TOPE_DIAS = 730  # el máximo que acepta el contrato común


def _numero(v, que, desde=0, hasta=math.inf):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not desde <= v <= hasta or math.isinf(v):
        raise ValueError(f"{que}: no es un número válido")
    return v


def atraso(inicio, termino, avance, hoy):
    """(mínimo, máximo, si alcanza a proyectar el ritmo), en días corridos. (0, 0, _) si va al día."""
    plazo, corridos = (termino - inicio).days + 1, (hoy - inicio).days
    if plazo < 1:
        raise ValueError("La partida termina antes de empezar")
    if corridos <= 0 or avance == 100:  # no le toca partir, o ya terminó
        return 0, 0, True
    perdidos = corridos - plazo * avance / 100
    minimo = min(TOPE_DIAS, math.floor(round(perdidos, 6)))
    if minimo < 1:  # menos de un día es ruido de la medición
        return 0, 0, True
    if avance < AVANCE_CON_RITMO:
        return minimo, minimo, False
    maximo = math.ceil(round(corridos / (avance / 100) - plazo, 6))
    return minimo, min(TOPE_DIAS, maximo), maximo <= TOPE_DIAS


def _dias(minimo, maximo, con_ritmo):
    if not con_ritmo:
        return f"al menos {minimo} día{'s' * (minimo > 1)}"
    return f"{minimo} día{'s' * (minimo > 1)}" if minimo == maximo else f"entre {minimo} y {maximo} días"


def revisar(datos):
    hoy, gasto = date.fromisoformat(datos["fecha"]), datos["gasto_general_dia_clp"]
    if gasto is not None:  # vacío: se avisan los días, sin inventar la plata
        _numero(gasto, "gasto general")
    vistas, hallazgos = set(), []
    for x in datos["partidas"]:
        id, nombre, critica = x["id"], x["nombre"], x["critica"]
        if not isinstance(id, str) or not id or "/" in id or id in vistas or not isinstance(critica, bool):
            raise ValueError("Una partida viene sin id, repetida o sin decir si es crítica")
        vistas.add(id)
        avance = _numero(x["avance_pct"], id, hasta=100)
        termino = date.fromisoformat(x["termino"])
        minimo, maximo, con_ritmo = atraso(date.fromisoformat(x["inicio"]), termino, avance, hoy)
        if not minimo:
            continue
        impacto = round(maximo * gasto) if critica and gasto is not None else None
        titulo = f"{nombre}: {_dias(minimo, maximo, con_ritmo)} de atraso"
        if critica:
            accion = f"Acordar cómo recuperar los días de {nombre.lower()} y confirmar la fecha de término de la obra"
        else:
            titulo += ", sin mover el término de la obra"
            accion = f"Revisar el avance de {nombre.lower()} en la próxima reunión de obra"
        hallazgos.append(Hallazgo(
            id=f"planificacion/{id}/atraso", causa="planificacion", partida=id, fecha=hoy, fecha_impacto=max(hoy, termino),
            titulo=titulo, impacto_clp=impacto,
            severidad="baja" if not critica else "media" if impacto is None else severidad_por_monto(impacto),
            evidencia=[Evidencia(tipo="documento", ref=f"planificacion/{id}/avance_pct", valor=avance)],
            accion_recomendada=accion, decide="Administrador de obra", confianza=0.8 if con_ritmo else 0.5,
            # Solo días: la plata la calcula el motor. El impacto es una referencia para la persona y no se suma.
            efecto_caja=EfectoCaja(dias_atraso_min=minimo, dias_atraso_max=maximo) if critica else EfectoCaja(),
        ))
    return hallazgos
