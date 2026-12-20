"""Escribe el Excel que se descarga: el programa con sus barras, qué cambió y un resumen. Sirve para editarlo y volver a subirlo.

Todo texto entra como texto: una celda que parte con =, +, - o @ nunca queda como fórmula.
"""
from datetime import date, timedelta
from io import BytesIO

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
fondo = lambda c: PatternFill("solid", fgColor=c)
TINTA, VERDE, CLARO, NARANJA, LISTA, ANTES, LINEA = "14312C", "1F8A70", "E8F3EF", "E8702A", "9DB0AA", "D9D9D9", "DCE5E1"
BORDE, HOY = Border(bottom=Side("thin", color=LINEA)), Side("medium", color="D62828")
BARRAS = 110  # columnas de barras, como mucho


def poner(h, fila, columna, valor, **estilo):
    c = h.cell(fila, columna)
    if isinstance(valor, str):
        c.value, c.data_type = "".join(x for x in valor if x >= " " or x == "\n")[:2000], "s"  # «s»: texto, aunque parezca fórmula
        c.quotePrefix = valor[:1] in "=+-@\t"
    else:
        c.value = valor
        if hasattr(valor, "year"):
            c.number_format = "dd-mm-yyyy"
    for k, v in estilo.items():
        setattr(c, k, v)
    return c


def titulos(h, fila, nombres, anchos):
    for i, (n, a) in enumerate(zip(nombres, anchos), 1):
        poner(h, fila, i, n, font=Font(bold=True, color="FFFFFF"), fill=fondo(TINTA), alignment=Alignment(wrap_text=True, vertical="center", horizontal="left" if a > 20 else "center"))
        h.column_dimensions[get_column_letter(i)].width = a
    h.row_dimensions[fila].height = 44


def cabeza(h, titulo, g, detalle):
    poner(h, 1, 1, titulo, font=Font(bold=True, size=18, color=TINTA))
    poner(h, 2, 1, "Obra:", font=Font(bold=True))
    poner(h, 2, 2, g["obra"] or g["archivo"])
    poner(h, 3, 1, detalle, font=Font(italic=True, color="5A6B66"))


def _barras(h, juegos, fila0, columna0, hoy=None):
    """Cada fila, una partida: `juegos` dice de qué color va cada celda. Cada columna son uno o más días. Parte poco antes de hoy: importa lo que falta."""
    desde, hasta = min(a for f in juegos for a, _, _ in f), max(b for f in juegos for _, b, _ in f)
    if hoy and hoy < hasta:
        desde = max(desde, hoy - timedelta(days=45))
    desde -= timedelta(days=desde.weekday())
    paso = next(p for p in (1, 7, 14, 28, 91, 364, 3640) if (hasta - desde).days // p < BARRAS)
    dia, n = lambda i: desde + timedelta(days=i * paso), (hasta - desde).days // paso + 1
    mes_de = lambda i: (dia(i).year, dia(i).month)
    inicio = 0
    for i in range(n):
        letra = get_column_letter(columna0 + i)
        h.column_dimensions[letra].width = 2.7 if paso < 28 else 4
        poner(h, fila0, columna0 + i, dia(i).day if paso < 28 else "", font=Font(size=7, color="FFFFFF"), fill=fondo(TINTA), alignment=Alignment(horizontal="center", vertical="center"))
        if i == n - 1 or mes_de(i + 1) != mes_de(i):
            poner(h, fila0 - 1, columna0 + inicio, f"{MESES[dia(inicio).month - 1]} {dia(inicio).year}" if i - inicio > 2 or paso > 7 else MESES[dia(inicio).month - 1] if i > inicio else "", font=Font(size=8, bold=True, color=TINTA), fill=fondo(CLARO), alignment=Alignment(horizontal="center"))
            if i > inicio:
                h.merge_cells(start_row=fila0 - 1, end_row=fila0 - 1, start_column=columna0 + inicio, end_column=columna0 + i)
            inicio = i + 1
    tintas = {}
    for k, tramos in enumerate(juegos):
        for a, b, color in tramos:
            for i in range(max(0, (a - desde).days // paso), (b - desde).days // paso + 1):
                h.cell(fila0 + 1 + k, columna0 + i).fill = tintas.setdefault(color, fondo(color))
    if hoy and desde <= hoy <= hasta:
        i = (hoy - desde).days // paso
        for fila in range(fila0 + 1, fila0 + 1 + len(juegos)):
            h.cell(fila, columna0 + i).border = Border(left=HOY)
        h.cell(fila0, columna0 + i).fill = fondo("D62828")


def _guardar(wb):
    for h in wb.worksheets:
        h.sheet_view.showGridLines = False
        h.page_setup.orientation, h.page_setup.fitToHeight, h.sheet_properties.pageSetUpPr.fitToPage = "landscape", 0, True
    wb.properties.creator = "Bunker"
    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


def programa(g, r, resumen):
    """`g`: lo leído. `r`: lo que devolvió mejorar. `resumen`: los pares que también se ven en la pantalla."""
    wb = Workbook()
    h = wb.active
    h.title = "Programa mejorado"
    invento = "DATOS INVENTADOS. " if g["inventado"] else ""
    cabeza(h, "Programa mejorado", g, f"{invento}Propuesta de Bunker. La revisa y aprueba el jefe de obra.")
    poner(h, 4, 1, "Fecha de avance:", font=Font(bold=True))
    poner(h, 4, 3, r["medido"], alignment=Alignment(horizontal="left"))
    unidad = {"sin unidad": "", "": ""}.get(r["unidad"], f" ({r['unidad']})")
    nombres = ["N°", "Partida", "Inicio original", "Término original", "Inicio proyectado", "Término proyectado", "Inicio mejorado", "Término mejorado", "Días de diferencia", "Por qué", "% de avance", "Duración (días corridos)", "Predecesoras", "Traslape máximo (días)", f"Costo{unidad}"]
    titulos(h, 7, nombres, [6, 36, 12, 12, 13, 13, 12, 12, 11, 46, 9, 11, 15, 11, 12])
    numero, juegos = {f["id"]: i for i, f in enumerate(r["filas"], 1)}, []
    for i, f in enumerate(r["filas"], 1):
        fila = 7 + i
        espera = [f"{numero[d]}{f'FC{n:+d}d' if n else ''}" for d, n in f["espera"]] + [f"¿{x.strip('¿?')}?" for x in f["faltan"]]  # con «¿?» no se confunde con un número nuevo
        valores = [i, f["nombre"], *f["original"], *f["proyectado"], *f["mejorado"], (f["mejorado"][1] - f["proyectado"][1]).days, f["por"], f["avance"] / 100, round(f["dura"], 2) if f["dura"] % 1 else int(f["dura"]),
                   (int(espera[0]) if len(espera) == 1 and espera[0].isdigit() else "; ".join(espera)) if espera else None, f["traslape"], f["costo"]]
        for k, v in enumerate(valores, 1):
            poner(h, fila, k, v, border=BORDE, alignment=Alignment(vertical="center", wrap_text=k in (2, 10), horizontal="left" if k in (2, 10) else "center"))
        h.row_dimensions[fila].height = 32 if max(len(f["por"]) / 46, len(f["nombre"]) / 34) > 1 else 20
        h.cell(fila, 11).number_format, h.cell(fila, 15).number_format, h.cell(fila, 2).font = "0%" if f["avance"] % 1 == 0 else "0.0%", "#,##0", Font(bold=f["manda_despues"])
        for k in (7, 8):
            h.cell(fila, k).fill, h.cell(fila, k).font = fondo(CLARO), Font(bold=True, color=TINTA)
        (a, b), (c, d) = f["proyectado"], f["mejorado"]
        juegos.append([(a, b, ANTES), (c, d, LISTA if f["avance"] == 100 else NARANJA if f["manda_despues"] else VERDE)])
    n = len(r["filas"])
    _barras(h, juegos, 7, 17, r["medido"])
    h.column_dimensions["P"].width = 2
    for k, (color, que) in enumerate(((VERDE, "Mejorado"), (NARANJA, "Manda el término"), (LISTA, "Terminada"), (ANTES, "Antes"), ("D62828", "Fecha de avance"))):
        poner(h, 4, 17 + k * 8, "", fill=fondo(color))
        poner(h, 4, 18 + k * 8, que, font=Font(size=9))
    for signo, color in (("lessThan", "1F8A70"), ("greaterThan", "B4531A")):
        h.conditional_formatting.add(f"I8:I{7 + n}", CellIsRule(operator=signo, formula=["0"], font=Font(bold=True, color=color)))
    h.sheet_view.zoomScale = 80  # la tabla y las barras caben juntas
    h.freeze_panes, h.auto_filter.ref = "C8", f"A7:O{7 + n}"

    q = wb.create_sheet("Qué cambió")
    cabeza(q, "Qué cambió", g, f"{invento}Primero los problemas que encontré, después cada partida que se movió.")
    titulos(q, 5, ["Problema", "Partida", "Qué pasa", "Días", "Días que le cuesta a la entrega", "Qué propongo"], [24, 38, 62, 10, 16, 58])
    fila = 6
    for x in r["problemas"]:
        for k, v in enumerate((x["tipo"].capitalize(), x["partida"], x["que"], x["dias"] or None, x["entrega"] or None, x["propone"]), 1):
            poner(q, fila, k, v, border=BORDE, alignment=Alignment(wrap_text=True, vertical="top", horizontal="center" if k in (4, 5) else "left"))
        fila += 1
    if not r["problemas"]:
        poner(q, fila, 1, "No encontré problemas")
        fila += 1
    fila += 1
    for k, v in enumerate(("Partida que se movió", "", "Por qué", "Días", "", "Fechas"), 1):
        poner(q, fila, k, v, font=Font(bold=True, color="FFFFFF"), fill=fondo(TINTA))
    for f in (movidas := [f for f in r["filas"] if f["mejorado"] != f["proyectado"]]):
        fila += 1
        de, a = f["proyectado"], f["mejorado"]
        for k, v in enumerate((None, f["nombre"], f["por"], (a[1] - de[1]).days, None, f"De {de[0]:%d-%m-%Y} a {de[1]:%d-%m-%Y} → de {a[0]:%d-%m-%Y} a {a[1]:%d-%m-%Y}"), 1):
            poner(q, fila, k, v, border=BORDE, alignment=Alignment(wrap_text=True, vertical="top", horizontal="center" if k == 4 else "left"))
    if not movidas:
        poner(q, fila + 1, 1, "No moví ninguna partida")
    q.freeze_panes = "A6"

    s = wb.create_sheet("Resumen")
    cabeza(s, "Resumen", g, f"{invento}Propuesta de Bunker. La revisa y aprueba el jefe de obra.")
    fila = 5
    for bloque, pares in resumen:
        poner(s, fila, 1, bloque, font=Font(bold=True, size=13, color="FFFFFF"), fill=fondo(TINTA))
        s.cell(fila, 2).fill = fondo(TINTA)
        for a, b in pares:
            fila += 1
            poner(s, fila, 1, a, font=Font(bold=True), alignment=Alignment(vertical="top", wrap_text=True), border=BORDE)
            poner(s, fila, 2, b, alignment=Alignment(vertical="top", horizontal="left", wrap_text=True), border=BORDE)
        fila += 2
    s.column_dimensions["A"].width, s.column_dimensions["B"].width = 34, 100
    return _guardar(wb)


def simulacion(d):
    """La carta Gantt de una obra de la simulación en 3D, con sus tres juegos de fechas. `d` es el mismo JSON que dibuja la página."""
    wb, hoy = Workbook(), date.fromisoformat(d["fechas"]["hoy"])
    g = {"obra": d["obra"], "archivo": ""}
    tareas = sorted(({**t, **{k: [date.fromisoformat(f) for f in t[k]] for k in ("plan", "sin_actuar", "rescate")}} for t in d["tareas"]), key=lambda t: (t["plan"], t["nombre"]))
    avance = max((x for x in d["dias"] if x["fecha"] <= hoy.isoformat()), key=lambda x: x["fecha"])["sin_actuar"]["avance"]
    futuros = (("plan", "Plan inicial", LISTA), ("sin_actuar", "Sin decidir", NARANJA), ("rescate", "Decidiendo a tiempo", VERDE))
    h = wb.active
    h.title = "Carta Gantt"
    cabeza(h, "Carta Gantt de la simulación", g, "DATOS INVENTADOS. Es una simulación de Bunker, no el programa de una obra real.")
    poner(h, 4, 1, "Fecha de avance:", font=Font(bold=True))
    poner(h, 4, 3, hoy, alignment=Alignment(horizontal="left"))
    titulos(h, 7, ["N°", "Partida", "Inicio programado", "Término programado", "Inicio sin decidir", "Término sin decidir", "Inicio decidiendo a tiempo", "Término decidiendo a tiempo", "Días tarde, sin decidir", "Días tarde, decidiendo a tiempo", "% de avance", "Manda el término"], [6, 46, 14, 14, 13, 13, 14, 14, 13, 14, 10, 11])
    for i, t in enumerate(tareas, 1):
        tarde = [(t[k][1] - t["plan"][1]).days for k in ("sin_actuar", "rescate")]
        for k, v in enumerate((i, t["nombre"], *t["plan"], *t["sin_actuar"], *t["rescate"], *tarde, round(avance[t["id"]], 4), "Sí" if t["critica"] else ""), 1):
            poner(h, 7 + i, k, v, border=BORDE, alignment=Alignment(vertical="center", horizontal="left" if k == 2 else "center"))
        h.cell(7 + i, 11).number_format = "0%"
    h.freeze_panes = "C8"

    b = wb.create_sheet("Barras")
    cabeza(b, "Las tres versiones del programa", g, f"Cada partida tiene tres barras. La línea roja es hoy, {hoy:%d-%m-%Y}.")
    titulos(b, 7, ["Partida", "Versión", "Inicio", "Término"], [42, 21, 12, 12])
    b.column_dimensions["E"].width = 2
    filas = [(t, k, n, color) for t in tareas for k, n, color in futuros]
    for i, (t, k, n, _) in enumerate(filas):
        for c, v in enumerate((t["nombre"] if i % 3 == 0 else None, n, *t[k]), 1):
            poner(b, 8 + i, c, v, font=Font(bold=c == 1), **({"border": BORDE} if i % 3 == 2 else {}))
    _barras(b, [[(*t[k], color)] for t, k, _, color in filas], 7, 6, hoy)
    b.freeze_panes = "C8"

    s = wb.create_sheet("Supuestos")
    cabeza(s, "Supuestos", g, "Todo es inventado. Los mismos supuestos que muestra la página.")
    for i, x in enumerate([*(f"{a}: {v}" for a, v in d["ficha"]["datos"]), *d["supuestos"], "Esta carta no trae predecesoras: la simulación no las publica. Las fechas sí son las de la simulación."], 5):
        poner(s, i, 1, x, alignment=Alignment(wrap_text=True, vertical="top"))
    s.column_dimensions["A"].width = 130
    return _guardar(wb)
