"""Días de atraso por partida: el avance real contra el programado. Sin IA.

El atraso se entrega como rango:
- mínimo: lo que ya se perdió, si desde hoy se avanza al ritmo programado;
- máximo: lo que se perderá, si se sigue igual de lento respecto del programa.
"""
import math
import re
from datetime import date

from bunker_shared.contratos import EfectoCaja, Evidencia, Hallazgo, severidad_por_monto

AVANCE_CON_RITMO = 10  # supuesto: con menos de 10 % de avance, el ritmo todavía no dice cuándo termina
MEDICION_VIGENTE = 31  # días. Supuesto: el avance se mide al menos una vez al mes
TOPE_DIAS = 730  # el máximo que acepta el contrato común
TOPE_GASTO = 1_000_000_000  # mil millones al día: un dato mayor es un error de unidad
ID = re.compile(r"[a-z0-9_]{1,60}")


def _numero(v, que, hasta=math.inf):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= hasta or math.isinf(v):
        raise ValueError(f"{que}: no es un número válido")
    return v


def atraso(inicio, termino, avance, medido, programado=None):
    """(mínimo, máximo) en días corridos a la fecha en que se midió el avance. (0, 0) si va al día.

    Sin avance programado, se supone parejo: a mitad de plazo, mitad del avance.
    """
    plazo, corridos = (termino - inicio).days + 1, (medido - inicio).days
    if plazo < 1:
        raise ValueError("La partida termina antes de empezar")
    if corridos < 0 and programado:
        raise ValueError("El programa pide avance antes de que la partida empiece")
    if corridos <= 0 or avance == 100:  # no le toca partir, o ya terminó
        return 0, 0
    if programado is None or medido >= termino:  # con el plazo cumplido, cada día que pasa suma
        programado = corridos / plazo * 100
    minimo = math.floor(round((programado - avance) / 100 * plazo, 6))
    if minimo < 1:  # menos de un día es ruido de la medición
        return 0, 0
    maximo = math.ceil(round((programado / max(avance, AVANCE_CON_RITMO) - 1) * plazo, 6))
    return min(TOPE_DIAS, minimo), min(TOPE_DIAS, max(minimo, maximo))


def _dias(minimo, maximo, seguro):
    exacto = f"{minimo} día{'s' * (minimo > 1)} de atraso"
    if minimo == maximo:
        return exacto if seguro else f"al menos {exacto}"
    return f"entre {minimo} y {maximo} días de atraso" if seguro else f"al menos {exacto}, y {maximo} o más si no mejora el ritmo"


def revisar(datos):
    hoy, medido, gasto = date.fromisoformat(datos["fecha"]), date.fromisoformat(datos["fecha_avance"]), datos["gasto_general_dia_clp"]
    if medido > hoy or not datos["partidas"]:
        raise ValueError("El avance viene con una fecha futura o sin partidas")
    if (hoy - medido).days > MEDICION_VIGENTE:  # con un dato viejo no se sabe si va al día: no se dice que está bien
        raise ValueError("La última medición del avance tiene más de un mes")
    if gasto is not None:  # vacío: se avisan los días, sin inventar la plata
        _numero(gasto, "gasto general", hasta=TOPE_GASTO)
    vistas, hallazgos = set(), []
    for x in datos["partidas"]:
        id, nombre, critica = x["id"], x["nombre"], x["critica"]
        if not ID.fullmatch(id) or id in vistas or not isinstance(nombre, str) or not 0 < len(nombre.strip()) <= 80 or not isinstance(critica, bool):
            raise ValueError("Una partida viene sin id o nombre válidos, repetida o sin decir si es crítica")
        vistas.add(id)
        avance, programado = _numero(x["avance_pct"], id, hasta=100), x.get("avance_programado_pct")
        if programado is not None:
            _numero(programado, id, hasta=100)
        termino = date.fromisoformat(x["termino"])
        minimo, maximo = atraso(date.fromisoformat(x["inicio"]), termino, avance, medido, programado)
        if not minimo:
            continue
        seguro = avance >= AVANCE_CON_RITMO and maximo < TOPE_DIAS
        impacto = round(maximo * gasto) if critica and gasto is not None else None
        titulo = f"{nombre}: {_dias(minimo, maximo, seguro)}"
        severidad = "media" if critica else "baja"  # el atraso de una partida crítica nunca baja de media
        if critica:
            if impacto is not None and severidad_por_monto(impacto) == "critica":
                severidad = "critica"
            accion = f"Acordar cómo recuperar los días de {nombre.lower()} y confirmar la fecha de término de la obra"
        else:
            titulo += ". El programa no la marca como crítica"
            accion = f"Revisar el avance de {nombre.lower()} en la próxima reunión de obra"
        hallazgos.append(Hallazgo(
            id=f"planificacion/{id}/atraso", causa="planificacion", partida=id, fecha=hoy, fecha_impacto=max(hoy, termino),
            titulo=titulo, impacto_clp=impacto,
            severidad=severidad,
            evidencia=[Evidencia(tipo="documento", ref=f"planificacion/{id}/avance_pct", valor=avance, fecha=medido)],
            accion_recomendada=accion, decide="Administrador de obra", confianza=0.8 if seguro else 0.5,
            # Solo días: la plata la calcula el motor. El impacto es una referencia para la persona y no se suma.
            efecto_caja=EfectoCaja(costo_clp=0, dias_atraso_min=minimo if critica else 0, dias_atraso_max=maximo if critica else 0),
        ))
    return hallazgos
