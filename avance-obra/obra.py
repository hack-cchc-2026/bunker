"""La obra: medidas del plano, plan y valores. Es la única fuente para el modelo 3D, las fotos y la comparación.

Medidas en metros, tomadas de las láminas (planta 1:50). x: izquierda a derecha. y: desde la ventana hacia el pasillo. z: altura.
Los VALORES y los DÍAS del plan son inventados. El espesor de los muros existentes es supuesto.
"""
import math

ANCHO, FONDO, ALTO = 4.74, 5.01, 2.60
OBRA = {
    "nombre": "Habilitación de dos salas",
    "fuente": "Planos de una licitación pública de Mercado Público",
    "supuestos": "Valores, plan de 10 días y fotos de ejemplo son inventados.",
    "dias": 10,
}

# Lo que ya estaba: se dibuja siempre y no se paga.
EXISTENTE = [
    [-.15, -.15, 0, 0, FONDO + .12, ALTO],              # muro izquierdo
    [ANCHO, -.15, 0, ANCHO + .15, 1.98, ALTO],          # muro derecho de la sala grande
    [3.99, 2.58, 0, 4.17, FONDO + .12, ALTO],           # muro derecho de la sala chica
    [3.80, 2.36, 0, 4.172, 2.73, ALTO + .004],          # pilar
    [ANCHO, 1.98, 0, ANCHO + .15, 2.58, ALTO],
    [0, FONDO, 0, .10, FONDO + .12, ALTO],              # muro del pasillo, con sus vanos
    [.90, FONDO, 0, 1.20, FONDO + .12, ALTO], [.10, FONDO, 2.0, .90, FONDO + .12, ALTO],
    [1.20, FONDO, 0, 2.76, FONDO + .12, 1.0], [1.20, FONDO, 2.1, 2.76, FONDO + .12, ALTO],
    [2.76, FONDO, 0, 3.12, FONDO + .12, ALTO], [3.12, FONDO, 2.0, 3.92, FONDO + .12, ALTO],
    [3.92, FONDO, 0, 3.99, FONDO + .12, ALTO],
    [0, -.15, 0, ANCHO, 0, .60], [0, -.15, 2.40, ANCHO, 0, ALTO],   # antepecho y dintel de la ventana
]

# tipo define qué etapas se pueden ver. plan: [día en que parte, día en que termina].
ELEMENTOS = [
    dict(id="t1", nombre="Tabique del pasillo interior", tipo="tabique", cajas=[[1.00, 2.46, 0, 1.12, FONDO, ALTO]], valor=980_000, plan=[1, 5]),
    dict(id="t2", nombre="Tabique entre las dos salas", tipo="tabique", cajas=[[1.12, 2.46, 0, 3.80, 2.58, ALTO]], valor=1_040_000, plan=[1, 5]),
    dict(id="t3", nombre="Cierre de la ventana al pasillo", tipo="tabique", cajas=[[1.20, FONDO, 1.0, 2.76, FONDO + .12, 2.1]], valor=420_000, plan=[2, 6]),
    dict(id="t4", nombre="Cierre del vano junto al pilar", tipo="tabique", cajas=[[4.17, 2.46, 0, ANCHO, 2.58, ALTO]], valor=310_000, plan=[2, 6]),
    dict(id="t5", nombre="Sobretabique acústico", tipo="tabique", cajas=[[4.62, 0, 0, ANCHO, 1.98, ALTO]], valor=890_000, plan=[4, 9]),
    dict(id="p1", nombre="Puerta del pasillo", tipo="puerta", cajas=[[.10, FONDO + .03, 0, .90, FONDO + .08, 2.0]], valor=260_000, plan=[8, 9]),
    dict(id="p2", nombre="Puerta acústica", tipo="puerta", cajas=[[.10, 2.48, 0, .90, 2.54, 2.0]], valor=740_000, plan=[8, 10]),
    dict(id="p3", nombre="Puerta de la sala chica", tipo="puerta", cajas=[[3.12, FONDO + .03, 0, 3.92, FONDO + .08, 2.0]], valor=260_000, plan=[8, 9]),
    dict(id="v1", nombre="Ventana termopanel", tipo="ventana", cajas=[[0, -.11, .60, ANCHO, -.04, 2.40]], valor=1_150_000, plan=[3, 5]),
    dict(id="pv", nombre="Piso vinílico", tipo="piso", cajas=[[0, 0, 0, ANCHO, 2.46, .01], [1.12, 2.58, 0, 3.99, FONDO, .01]], valor=690_000, plan=[7, 8]),
    dict(id="ci", nombre="Cielo acústico", tipo="oculto", cajas=[[0, 0, ALTO, ANCHO, FONDO, ALTO + .03]], valor=820_000, plan=[9, 10]),
    dict(id="el", nombre="Canalización eléctrica y de red", tipo="oculto", cajas=[], valor=640_000, plan=[3, 6]),
]

# Cuánto del valor se reconoce en cada etapa visible (supuesto, se acuerda en el contrato).
ETAPAS = {
    "tabique": {"falta": 0, "estructura": .40, "placa": .80, "terminado": 1},
    "puerta": {"falta": 0, "terminado": 1},
    "ventana": {"falta": 0, "terminado": 1},
    "piso": {"falta": 0, "terminado": 1},
    "oculto": {},
}

# La cámara fija de las fotos de ejemplo. fov horizontal en grados.
CAMARA = dict(pos=[1.1, -5.0, 9.2], mira=[2.35, 2.25, .8], fov=44.0, ancho=1280, alto=960)
# Puntos para calzar una foto propia: las 4 esquinas de arriba de la obra, en este orden.
ANCLAS = [[-.15, -.15, ALTO], [ANCHO + .15, -.15, ALTO], [4.17, FONDO + .12, ALTO], [-.15, FONDO + .12, ALTO]]
ANCLAS_NOMBRE = ["adelante izquierda", "adelante derecha", "atrás derecha", "atrás izquierda"]

# Lo que se construyó de verdad en las fotos de ejemplo (la respuesta correcta; el comparador no la recibe).
REAL = {
    1: {},
    5: dict(t1="placa", t2="placa", t3="estructura", t4="estructura", v1="terminado"),
    10: dict(t1="terminado", t2="terminado", t3="placa", t4="terminado", t5="estructura", v1="terminado", pv="terminado", p1="terminado"),
}


def avance_plan(e, dia):
    a, b = e["plan"]
    return min(1, max(0, (dia - a + 1) / (b - a + 1)))


def fov_y(c=CAMARA):
    return 2 * math.atan(math.tan(math.radians(c["fov"]) / 2) * c["alto"] / c["ancho"])
