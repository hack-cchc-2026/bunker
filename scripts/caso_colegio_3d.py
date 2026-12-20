"""El caso Colegio en 3D: la estructura va en 35 % y la entrega se corre 57 días. Datos inventados.

Es otra historia que la de proyecto=colegio, donde la obra se frena porque pagan tarde. Aquí no hay plata ni multas: el caso no las trae.
Ninguna fecha se escribe aquí: salen del Excel de la propuesta que ya se descarga en el simulador del caso (pantalla/mockup/demo-obra.json).

Uso: python scripts/caso_colegio_3d.py   # escribe pantalla/obra3d-datos-caso-colegio.json
"""
import base64
import io
import json
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ORIGEN, SALIDA = RAIZ / "pantalla/mockup/demo-obra.json", RAIZ / "pantalla/obra3d-datos-caso-colegio.json"
CASO = "35-20-base"  # estructura en 35 %, carpetas hasta 20 días antes, sin otros cambios
PARTIDAS = {"Fundaciones": "fundaciones", "Estructura": "estructura", "Cubierta": "techumbre", "Redes interiores": "redes", "Terminaciones": "terminaciones",
            "Preparar carpetas de entrega": "carpetas", "Revisión final": "revision"}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
hablada = lambda f: f"{f.day} de {MESES[f.month - 1]}"
corta = lambda f: f"{f.day} {MESES[f.month - 1][:3]} {f.year}"


def leer():
    """(hoy, tareas) desde la hoja «Programa mejorado»."""
    import openpyxl  # solo para generar: la página lee el JSON
    hoja = openpyxl.load_workbook(io.BytesIO(base64.b64decode(json.loads(ORIGEN.read_text(encoding="utf-8"))[CASO][5])), data_only=True)["Programa mejorado"]
    filas = [list(f) for f in hoja.iter_rows(values_only=True)]
    fecha = lambda v: v.date() if hasattr(v, "date") else date.fromisoformat(str(v)[:10])
    hoy = fecha(next(v for f in filas if f[0] == "Fecha de avance:" for v in f[1:] if v))
    i = next(i for i, f in enumerate(filas) if f[0] == "N°")
    col = {n: filas[i].index(n) for n in filas[i] if isinstance(n, str)}
    par = lambda f, cual: [fecha(f[col[f"{x} {cual}"]]) for x in ("Inicio", "Término")]
    return hoy, [{"id": PARTIDAS[f[col["Partida"]]], "nombre": f[col["Partida"]], "avance": float(f[col["% de avance"]]),
                  "plan": par(f, "original"), "sin_actuar": par(f, "proyectado"), "rescate": par(f, "mejorado")} for f in filas[i + 1:] if f[col["Partida"]]]


def recta(d, a, b, desde=0.0, hasta=1.0):
    return hasta if d >= b else desde if d <= a else desde + (hasta - desde) * (d - a).days / (b - a).days


def armar():
    hoy, tareas = leer()
    fin = lambda k: max(t[k][1] for t in tareas)
    plan, sin, con = fin("plan"), fin("sin_actuar"), fin("rescate")
    tarde, queda = (sin - plan).days, (con - plan).days
    lenta = next(t for t in tareas if 0 < t["avance"] < 1)

    def avance(t, k, d):
        a, b = t[k]
        if t["avance"] >= 1 or a >= hoy:
            return recta(d, a, b)
        return recta(d, a, hoy, 0, t["avance"]) if d <= hoy else recta(d, hoy, b, t["avance"], 1)

    def foto(k, d):
        return {"avance": {t["id"]: round(avance(t, k, d), 4) for t in tareas},
                "atraso_dias": round(recta(d, lenta["plan"][0], hoy, 0, tarde)) if d < hoy else queda if k == "rescate" else tarde,
                "multa_uf": 0, "caja_clp": 1, "caja_falta_clp": 0, "pago": "atrasado" if d >= hoy else "al_dia", "flujo": 1}  # la caja no se muestra

    cortes = sorted({f for t in tareas for k in ("plan", "sin_actuar", "rescate") for f in t[k]} | {hoy - timedelta(days=1), hoy, sin + timedelta(days=14)})
    iso = lambda par: [f.isoformat() for f in par]
    propuesta = next(t for t in tareas if t["sin_actuar"] != t["rescate"])
    gana = (sin - con).days
    return {
        "rotulo": "Simulación", "caso": "colegio", "obra": "Colegio", "pisos": 2, "tipo": "colegio", "parte": "pabellones", "alcanza": False, "uf_clp": 0, "uf_fecha": hoy.isoformat(),
        "mandante": f"Prometido: {hablada(plan)}", "partidas": {t["id"]: {"carpetas": "Carpetas", "redes": "Redes"}.get(t["id"], t["nombre"]) for t in tareas},
        "fechas": {"inicio": cortes[0].isoformat(), "hoy": hoy.isoformat(), "aviso": hoy.isoformat(), "entrega_plan": plan.isoformat(),
                   "entrega_sin_actuar": sin.isoformat(), "entrega_rescate": con.isoformat(), "fin": cortes[-1].isoformat()},
        "pago": {"pactado_dias": 0, "avisado_dias": 0}, "multa": {"uf_dia": 0, "tope_uf": 1, "por_confirmar": True},
        # Manda el término lo que, si se corre, corre la entrega: todo menos las redes, que tienen holgura frente a la cubierta.
        "tareas": [{"id": t["id"], "nombre": t["nombre"], "partida": t["id"], "pisos": [1, 2], "critica": t["id"] != "redes", "supuesta": False,
                    **{k: iso(t[k]) for k in ("plan", "sin_actuar", "rescate")}} for t in tareas],
        "dias": [{"fecha": d.isoformat(), "plan": {t["id"]: round(recta(d, *t["plan"]), 4) for t in tareas}, "sin_actuar": foto("sin_actuar", d), "rescate": foto("rescate", d)} for d in cortes],
        "textos": {"cambio": f"La estructura va en {lenta['avance']:.0%} y debía estar lista".replace("%", " %"), "atraso": f"Si nadie decide, la entrega se atrasa {tarde} días",
                   "freno": f"Sin decidir, termina el {hablada(sin)}", "boton": "Rescatar la obra",
                   "entrega": ["Va al día", f"Va para el {hablada(sin)}", f"Ahora, el {hablada(con)}"], "condicion": f"Quedan {queda} días de atraso por resolver"},
        "rescate": {"titulo": "Adelantar las carpetas: la obra sigue", "dice": f"Adelantar las carpetas: recupera {gana} días", "mensaje": f"Nueva entrega: {hablada(con)} de {con.year}.",
                    "costo_clp": 0, "multa_sin_uf": 0, "multa_con_uf": 0, "condicion": ""},
        "carta": None,
        "cierre": {"sin": ["Sin decidir:", corta(sin), f"{tarde} días después de lo prometido"], "con": ["Decidiendo a tiempo:", corta(con), f"{queda} días después de lo prometido", f"Recupera {gana} días"],
                   "letra": "Proyectado. El jefe de obra lo revisa y aprueba."},
        "ficha": {"datos": [["Entrega prometida", f"{hablada(plan)} de {plan.year}"], ["Sin decidir", f"{hablada(sin)} de {sin.year}"], ["Con la propuesta", f"{hablada(con)} de {con.year}"],
                            ["Estructura, al " + hablada(hoy), f"{lenta['avance']:.0%}; debía ir en 100 %".replace("35%", "35 %")]], "reparto": []},
        "supuestos": ["La obra, el programa y las cifras son inventados. Las fechas salen de la carta Gantt del caso.",
                      "Sin decidir: desde hoy cada partida avanza al ritmo del programa, pero todo parte más tarde porque la estructura está atrasada.",
                      f"La propuesta: «{propuesta['nombre']}» parte {gana} días antes, mientras se hacen las terminaciones. El Excel permite ese traslape.",
                      f"Adelantar las carpetas no recupera la estructura. Quedan {queda} días de atraso y el jefe de obra define cómo recuperarlos.",
                      "Este caso no trae datos de caja ni de multas. Por eso no se muestran.",
                      "Las carpetas y la revisión final no se ven en la obra: están en la carta Gantt."],
    }


def texto():
    return json.dumps(armar(), ensure_ascii=False, separators=(",", ":")).replace('{"fecha"', '\n{"fecha"') + "\n"


if __name__ == "__main__":
    SALIDA.write_text(texto(), encoding="utf-8")
    print("Listo:", SALIDA.name)
