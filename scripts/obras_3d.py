"""Otras obras privadas para el 3D: un puente de acceso a un loteo, un hospital, un colegio y un galpón. Todo es inventado.

Cada obra tiene sus propias partidas. Una partida es una parte del contrato (`pct`), repartida en lo que se compra y se contrata para hacerla
(`en`, por pesos). De ahí sale todo: el presupuesto por tipo de gasto y en qué mes se gasta, según las fechas de sus tareas.
La plata la calcula después el mismo modelo del Edificio T3, con las mismas reglas de caja, pago y atraso.
"""
from datetime import date, timedelta

TIPOS = ("hormigon", "acero", "terminaciones", "mano_obra", "subcontratos", "electrico")


def _p(nombre, pct, **en):
    return {"nombre": nombre, "pct": pct, "en": en}


def _t(id, nombre, pisos, inicio, termino, critica, depende=(), programado=None, real=None):
    """Una tarea. La partida es lo que va antes del número en `id`. `programado` y `real`: su avance a hoy, en %, si está en curso."""
    return {"id": id, "nombre": nombre, "partida": id.rsplit("_", 1)[0], "pisos": pisos, "inicio": inicio, "termino": termino, "critica": critica,
            "depende": list(depende), "avance_programado_pct": programado, "avance_pct": real}


# `pisos`: en cuántas partes iguales se cuenta el avance (tramos, sectores, pabellones o marcos); `parte` es cómo se llaman.
OBRAS = {
    "puente": {
        "nombre": "Puente de acceso a un loteo", "tipo": "puente", "pisos": 4, "parte": "tramos", "meses": 14,
        "tamano": "80 metros de largo, en 4 tramos", "mandante": {"nombre": "Inmobiliaria", "texto": "la inmobiliaria", "para": "inmobiliaria del loteo"},
        "contrato_uf": 46000, "caja_uf": 2200, "generales": 10, "multa": 0.05, "cupo_clp": 80_000_000,
        "partidas": {
            "fundaciones": _p("Fundaciones", 15, hormigon=5, acero=2, mano_obra=3, subcontratos=5),
            "pilas": _p("Pilas", 14, hormigon=5, acero=3, mano_obra=4, subcontratos=2),
            "vigas": _p("Vigas", 25, hormigon=6, acero=6, mano_obra=4, subcontratos=9),
            "tablero": _p("Tablero", 18, hormigon=6, acero=3, mano_obra=6, subcontratos=3),
            "terminaciones": _p("Terminaciones", 10, terminaciones=3, mano_obra=2, subcontratos=3, electrico=2)},
        "tareas": [
            _t("fundaciones_1", "Fundaciones, tramos 1 y 2", [1, 2], "2026-03-01", "2026-05-31", True),
            _t("fundaciones_2", "Fundaciones, tramos 3 y 4", [3, 4], "2026-06-01", "2026-08-15", True, ["fundaciones_1"]),
            _t("pilas_1", "Pilas y estribo, tramos 1 y 2", [1, 2], "2026-06-01", "2026-08-31", False, ["fundaciones_1"]),
            _t("pilas_2", "Pilas y estribo, tramos 3 y 4", [3, 4], "2026-08-16", "2026-11-15", True, ["fundaciones_2"]),
            _t("vigas_1", "Vigas, tramos 1 y 2", [1, 2], "2026-09-01", "2026-11-15", False, ["pilas_1"]),
            _t("vigas_2", "Vigas, tramos 3 y 4", [3, 4], "2026-11-16", "2027-01-31", True, ["pilas_2", "vigas_1"], 42, 37),
            _t("tablero_1", "Tablero, tramos 1 y 2", [1, 2], "2026-11-16", "2027-01-31", False, ["vigas_1"], 42, 40),
            _t("tablero_2", "Tablero, tramos 3 y 4", [3, 4], "2027-02-01", "2027-03-31", True, ["vigas_2", "tablero_1"]),
            _t("terminaciones_1", "Barandas y pavimento, tramos 1 y 2", [1, 2], "2027-02-01", "2027-03-31", False, ["tablero_1"]),
            _t("terminaciones_2", "Barandas y pavimento, tramos 3 y 4", [3, 4], "2027-04-01", "2027-04-30", True, ["tablero_2", "terminaciones_1"]),
        ]},
}


def _por_mes(tarea):
    """La parte de una tarea que se hace en cada mes de la obra (1 es marzo de 2026), pareja entre sus fechas."""
    a, b = (date.fromisoformat(tarea[k]) for k in ("inicio", "termino"))
    dias, por = (b - a).days + 1, {}
    for n in range(dias):
        d = a + timedelta(days=n)
        m = (d.year - 2026) * 12 + d.month - 2
        por[m] = por.get(m, 0) + 1 / dias
    return por


def proyecto(id):
    """La obra en el formato de proyectos_3d: parámetros del modelo, reparto del trabajo por mes, línea y tareas."""
    x = OBRAS[id]
    presupuesto, perfil = dict.fromkeys(TIPOS, 0), {k: [0.0] * x["meses"] for k in TIPOS}
    for clave, p in x["partidas"].items():
        for tipo, peso in p["en"].items():
            monto = p["pct"] * peso / sum(p["en"].values())
            presupuesto[tipo] += monto
            for t in x["tareas"]:
                if t["partida"] == clave:
                    parte = (t["pisos"][1] - t["pisos"][0] + 1) / x["pisos"]
                    for m, hecho in _por_mes(t).items():
                        perfil[tipo][m - 1] += monto * parte * hecho
    return {**x, "parametros": {"contrato_uf": x["contrato_uf"], "anticipo": 10, "retencion": 5, "multa": x["multa"], "tope_multa": 5, "caja_constructora_uf": x["caja_uf"],
                                **{f"p_{k}": round(v, 4) for k, v in presupuesto.items()}, "p_generales": x["generales"]},
            "perfil": {k: [round(v, 4) for v in p] for k, p in perfil.items()}, "linea": {"tasa_mensual_pct": 0.9, "cupo_clp": x["cupo_clp"]}}
