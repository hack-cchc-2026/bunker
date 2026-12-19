"""Otras obras ficticias para probar el modelo, el motor y el Consejero fuera del edificio de la demo (T70).

Las expectativas de casos.py se escribieron y se guardaron en un commit antes de correrlas.
Todo es inventado. El modelo siempre usa una obra de 18 meses: aquí cambian el tamaño, la caja y el contrato, no el plazo.
"""
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
for carpeta in ("modelo", "motor", "api", "agentes"):
    sys.path.insert(0, str(RAIZ / carpeta))

from edificio import simular  # noqa: E402
from parametros import HOY  # noqa: E402


def _escala(k, **otros):
    """Mismo edificio, `k` veces más grande en todo lo que se mide en UF o en departamentos."""
    iguales = ("unidades", "terreno_uf", "proyectos_uf", "preventa", "velocidad", "admin_uf", "aporte_uf",
               "contrato_uf", "caja_constructora_uf", "caja_contratista_uf")
    return {**HOY, **{i: HOY[i] * k for i in iguales}, **otros}


OBRAS = {
    "demo": ("Edificio de la demo", HOY),
    "chica": ("Obra chica, con la mitad de caja propia", _escala(.1, caja_constructora_uf=150, caja_contratista_uf=95)),
    "grande": ("Edificio grande, con poco anticipo", _escala(3, anticipo=5)),
    "sana": ("Obra sana, con caja de sobra", _escala(1, caja_constructora_uf=30000, caja_contratista_uf=10000)),
}


def proyecto(sim, actor, nombre):
    """El libro de pagos de un actor, en el formato del motor. Igual que modelo/exportar.py, con noviembre ya cerrado."""
    partidas = defaultdict(lambda: defaultdict(float))
    for m, de, a, concepto, x in sim["pagos"]:
        if actor in (de, a):
            partidas[concepto, a == actor][m] += x

    def tipo(c, entra):
        if c.startswith(("Materiales", "Cables", "Tableros")):
            return "materiales"
        if "retención" in c:
            return "retencion"
        fijos = {"Sueldos": "mano_obra", "IVA": "iva", "Gastos generales": "gastos_generales", "Multa por atraso": "multa"}
        return fijos.get(c) or ("estado_pago" if entra else "subcontratos")

    return {"id": f"{nombre}-{actor}", "nombre": nombre, "rol": actor, "mes_inicio": "2026-03-01", "mes_actual": 9,
            "caja_inicial": sim["caja_inicial"][actor], "supuestos": [],
            "partidas": [{"id": f"{c}_{'in' if e else 'out'}", "nombre": c, "sentido": "ingreso" if e else "egreso", "tipo": tipo(c, e),
                          "flujo": {m: {"proyectado": x, "real": x if m <= 9 else None} for m, x in sorted(f.items())}}
                         for (c, e), f in partidas.items()]}


def obra(clave, **cambios):
    return simular(cambios, base=OBRAS[clave][1])
