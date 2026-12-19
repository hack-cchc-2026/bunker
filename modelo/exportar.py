"""Crea datos/edificio.xlsx, datos/edificio-api.json (formato de api/ejemplo.json) y docs/lista-de-variables.md."""
import json
from collections import defaultdict
from pathlib import Path
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from edificio import ACTORES, DESDE, FIN, HASTA, USUARIOS, caja, fecha, resumen, simular
from parametros import ESCENARIOS, HOY, P, PESOS, PLAN, SENSIBILIDAD
R = Path(__file__).resolve().parent.parent
MESES = range(DESDE, HASTA + 1)
COLOR = {"ROJO": "F8B4B4", "AMARILLO": "FDE68A", "VERDE": "BBF7D0"}
NOM = {a: a.replace("_", " ").capitalize() for a in ACTORES} | {"sii": "SII (IVA)", "banco": "Banco"}
casos = {"plan_marzo": ("Plan de marzo, sin actualizar", simular(base=PLAN, observado=False))}
casos |= {k: (n, simular(c)) for k, (n, c) in ESCENARIOS.items()}
wb = Workbook()


def hoja(titulo, nota, cab, filas, anchos):
    h = wb.create_sheet(titulo)
    h.append([nota]); h.append([]); h.append(cab)
    h["A1"].font = Font(italic=True)
    for c in h[3]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1D4ED8"), Alignment(wrap_text=True, vertical="center")
    for f in filas:
        h.append(f)
    for fila in h.iter_rows(min_row=4):
        for c in fila:
            if isinstance(c.value, float):
                c.number_format = "#,##0.0" if abs(c.value) < 10 else "#,##0"
            if c.value in COLOR:
                c.fill = PatternFill("solid", fgColor=COLOR[c.value])
    for i, a in enumerate(anchos):
        h.column_dimensions["ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i]].width = a
    h.freeze_panes = "B4"
    return h


N = "Edificio ficticio. Montos en millones de pesos. "
hoja("Variables", "Lista para revisar. Escribe en la última columna lo que falta o está mal.", ["Grupo", "Variable", "Unidad", "Plan de marzo", "Hoy", "¿Cambió?", "Fuente", "Corrección de Benjamín"],
     [[p[5], p[1], p[2], p[3], p[4], "sí" if p[3] != p[4] else "", p[6], ""] for p in P], [24, 52, 18, 13, 10, 10, 48, 40])
filas = []
for k, (n, s) in casos.items():
    for a in USUARIOS:
        r = resumen(s, a)
        filas.append([n, NOM[a], r["riesgo"], r["mes_sin_caja"] and fecha(r["mes_sin_caja"]) or "no falta", r["peor"], fecha(r["peor_mes"]), r["final"], r["deuda"] or None, r["resultado"]])
hoja("Escenarios", N + "Los cambios parten en enero de 2027.", ["Escenario", "Actor", "Riesgo", "Falta caja desde", "Peor saldo", "Peor mes", "Saldo dic 2027", "Deuda banco dic 2027", "Resultado del contrato"], filas, [70, 16, 12, 16, 12, 12, 14, 16, 16])
for a in USUARIOS:
    h = hoja("Caja " + a, N + "Saldo a fin de mes.", ["Escenario"] + [fecha(m) for m in MESES], [[n] + [caja(s, a)[m] for m in MESES] for n, s in casos.values()], [60] + [10] * 12)
    g = LineChart(); g.title, g.height, g.width = "Saldo de caja, $ millones", 10, 26
    g.add_data(Reference(h, min_col=1, max_col=13, min_row=4, max_row=3 + len(casos)), from_rows=True, titles_from_data=True)
    g.set_categories(Reference(h, min_col=2, max_col=13, min_row=3)); g.x_axis.delete = g.y_axis.delete = False
    h.add_chart(g, f"A{6 + len(casos)}")
s = casos["hoy"][1]
det = defaultdict(lambda: defaultdict(float))
for m, de, a, c, x in s["pagos"]:
    if m in MESES:
        det[(de, a, c)][m] += x
hoja("Pagos entre actores", N + "Escenario «como está hoy»: quién le paga a quién cada mes.", ["Paga", "Recibe", "Concepto"] + [fecha(m) for m in MESES] + ["Total"],
     [[NOM[d], NOM[a], c] + [v[m] for m in MESES] + [sum(v.values())] for (d, a, c), v in sorted(det.items())], [18, 18, 30] + [9] * 13)
hoja("Neto todos los actores", N + "Escenario «como está hoy». Positivo: recibe más de lo que paga. No es su caja total: solo este edificio.", ["Actor"] + [fecha(m) for m in MESES] + ["Total"],
     [[NOM[a]] + [caja(s, a)[m] - caja(s, a)[m - 1] for m in MESES] + [caja(s, a)[HASTA] - caja(s, a)[DESDE - 1]] for a in ACTORES], [20] + [9] * 13)
ref = {a: resumen(s, a)["peor"] for a in USUARIOS}
nombre = {p[0]: p[1] for p in P}
hoja("Sensibilidad", N + "Se mueve una variable a la vez. Cuánto cambia el peor saldo de cada actor.", ["Variable", "Hoy", "Prueba"] + [NOM[a] for a in USUARIOS],
     [[nombre[k], HOY[k], x] + [resumen(simular({k: x}), a)["peor"] - ref[a] for a in USUARIOS] for k, x in SENSIBILIDAD], [55, 10, 10, 14, 14, 14])
hoja("Pesos", "TODO SUPUESTO. Parte de cada cambio global que llega al precio del material: 0,7 = si el dólar sube 10 %, sube 7 %.", ["Material", "Variable", "Peso"],
     [[k, nombre[g], w] for k, v in PESOS.items() for g, w in v.items()], [20, 45, 10])
del wb["Sheet"]
wb.save(R / "datos/edificio.xlsx")

# --- formato de la API
TIPO = {"Giros del crédito": "credito", "Pago del crédito": "credito", "Intereses": "gastos_financieros", "Aporte de socios": "aporte", "Terreno": "terreno", "Proyectistas y permisos": "proyectistas",
        "Administración": "gastos_generales", "Gastos generales": "gastos_generales", "Publicidad y comisiones": "publicidad", "Pies": "ventas", "Escrituras": "ventas", "Devolución de pies": "ventas",
        "Sueldos": "mano_obra", "IVA": "iva", "Multa por atraso": "multa", "Cables": "materiales", "Tableros y artefactos": "materiales", "Cables comprados por anticipado": "materiales"}


def tipo(c, rol, entra):
    if c in TIPO:
        return TIPO[c]
    if c.startswith("Materiales"):
        return "materiales"
    if rol == "inmobiliaria":
        return "construccion"
    if "retención" in c:
        return "retencion"  # al devolverla es una deuda ya fijada: no sube con los costos
    return "estado_pago" if entra else "subcontratos"


# La proyección ya usa los precios de diciembre: con los de marzo, un reajuste contaría la misma alza dos veces.
SUPUESTOS = (("dolar", "Dólar", "CLP", 1012.70), ("libra_cobre", "Cobre", "dólares por libra", 5.25),
             ("tpm", "Tasa del Banco Central", "%", 4.75), ("uf", "UF", "CLP", 41574.08))
api = []
for a in USUARIOS:
    part = defaultdict(lambda: defaultdict(float))
    for m, de, hacia, c, x in s["pagos"]:
        if a in (de, hacia):
            part[(c, hacia == a)][m] += x
    api.append({"id": f"edificio-t3-{a}", "nombre": "Edificio T3", "rol": a, "mes_inicio": "2026-03-01", "mes_actual": 9, "caja_inicial": round(s["caja_inicial"][a], 2),
        "nota": "Edificio ficticio (T3). Supuestos sin validar con mentores. Montos en millones de pesos, con IVA.",
        "supuestos": [{"id": i, "nombre": n, "unidad": u, "valor": v, "valor_hoy": v, "fecha": "2026-12-18", "fuente": "mindicador.cl", "fecha_hoy": "2026-12-18", "fuente_hoy": "mindicador.cl"}
                      for i, n, u, v in SUPUESTOS],
        "partidas": [{"id": "".join(ch if ch.isalnum() else "_" for ch in c.lower()) + ("_in" if e else "_out"), "nombre": c, "sentido": "ingreso" if e else "egreso", "tipo": tipo(c, a, e),
                      "flujo": [{"mes": m, "proyectado": round(x, 2), "real": round(x, 2) if m <= 9 else None} for m, x in sorted(v.items())]} for (c, e), v in part.items()]})
(R / "datos/edificio-api.json").write_text(json.dumps(api, ensure_ascii=False, indent=1) + "\n")

# --- lista para revisar
o = [f"# Lista de variables para revisar\n\n{len(P)} parámetros que hoy mueven el modelo, más las variables de mercado que se vigilan. Edificio ficticio: donde dice «Supuesto», el número es inventado.\n"]
g0 = None
for p in P:
    if p[5] != g0:
        g0 = p[5]
        o.append(f"\n## {g0}\n\n| ✓ | Variable | Unidad | Plan marzo | Hoy | Fuente |\n|---|---|---|---|---|---|")
    o.append(f"| ☐ | {p[1]} | {p[2]} | {p[3]} | {p[4]} | {p[6]} |")
usadas = {"cables", "velocidad_venta", "desistimientos", "dias_pago", "avance_fisico", "anticipo", "retenciones_garantias", "cemento", "hormigon", "acero", "metales_no_ferrosos", "pinturas", "remuneraciones", "tpm", "tasa_hipotecaria", "uf", "ipc", "dolar", "petroleo", "cobre", "flete_maritimo", "sobretasa_acero", "conflictos", "permisos_recepcion", "iva_mes", "precio_vivienda"}
vs = json.loads((R / "datos/variables.json").read_text())["variables"]
assert usadas <= {v["id"] for v in vs}
o.append("\n## Se vigilan, pero todavía no entran al cálculo\n")
o += [f"- ☐ **{v['nombre']}** ({v['grupo']}): {v['valor_hoy']}" for v in vs if v["id"] not in usadas]
(R / "docs/lista-de-variables.md").write_text("\n".join(o) + "\n")
print(len(P), "parámetros;", len(vs), "variables en catálogo;", sum(v["id"] not in usadas for v in vs), "fuera del cálculo")
