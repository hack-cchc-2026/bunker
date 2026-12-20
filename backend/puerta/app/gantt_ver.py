"""El Excel que se descarga, listo para verlo en la página: se abre el archivo ya escrito, así la ventana muestra lo mismo que se baja.

Marca lo que Bunker cambió comparando las columnas de antes y después de la misma hoja.
"""
from io import BytesIO

from openpyxl import load_workbook

FILAS, COLUMNAS = 60, 130
CAMBIOS = (("Inicio mejorado", "Inicio proyectado"), ("Término mejorado", "Término proyectado"),
           ("Inicio decidiendo a tiempo", "Inicio sin decidir"), ("Término decidiendo a tiempo", "Término sin decidir"))


def _texto(c):
    v = c.value
    if v is None:
        return ""
    if hasattr(v, "year"):
        return f"{v:%d-%m-%Y}"
    if isinstance(v, (int, float)) and "%" in c.number_format:
        return f"{v * 100:.{1 if '.0' in c.number_format else 0}f} %".replace(".", ",")
    if isinstance(v, (int, float)):
        return f"{v:,.2f}".rstrip("0").rstrip(".").replace(",", "x").replace(".", ",").replace("x", ".")
    return str(v)


def _hoja(h):
    cabezas = next((n for n in range(1, min(h.max_row, 12) + 1) if h.cell(n, 1).value in ("N°", "Partida", "Problema")), 0)
    lugar = {c.value: c.column for c in h[cabezas] if c.value} if cabezas else {}
    antes = {lugar[a]: lugar[b] for a, b in CAMBIOS if a in lugar and b in lugar}
    unidas = {(r.min_row, r.min_col): r.max_col - r.min_col + 1 for r in h.merged_cells.ranges}
    tapadas = {(r.min_row, k) for r in h.merged_cells.ranges for k in range(r.min_col + 1, r.max_col + 1)}
    ultima, filas, cambios = min(h.max_column, COLUMNAS), [], 0
    for n in range(1, h.max_row + 1):
        movida, fila = False, []
        for c in h[n][:ultima]:
            if (n, c.column) in tapadas:
                continue
            x = {"t": _texto(c)}
            if c.fill.fill_type == "solid" and isinstance(c.fill.fgColor.rgb, str):
                x["f"] = c.fill.fgColor.rgb[-6:]
            if c.font.b:
                x["n"] = 1
            if ancho := unidas.get((n, c.column)):
                x["a"] = ancho
            if n > cabezas and c.column in antes and c.value != (viejo := h.cell(n, antes[c.column])).value:
                x["antes"], movida = _texto(viejo), True
            fila.append(x)
        cambios += movida
        while fila and fila[-1] == {"t": ""}:
            fila.pop()
        if n <= cabezas + FILAS:
            filas.append(fila)
    anchos = [round(h.column_dimensions[h.cell(1, k).column_letter].width or 10, 1) for k in range(1, ultima + 1)]
    return {"nombre": h.title, "cabeza": cabezas, "filas": filas, "mas": max(0, h.max_row - cabezas - FILAS), "anchos": anchos, "cambios": cambios}


def ver(nombre, datos):
    hojas = [_hoja(h) for h in load_workbook(BytesIO(datos)).worksheets]
    return {"nombre": nombre, "hojas": hojas, "cambios": sum(h["cambios"] for h in hojas)}
