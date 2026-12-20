"""Crea las tres cartas Gantt inventadas para probar la subida, con errores de planificación como los de una obra real. Siempre salen iguales.

  python backend/puerta/ejemplos/crear_gantt.py
"""
import io
import re
import zipfile
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

AVANCE = date(2026, 12, 18)
# (partida, inicio, término, % de avance, predecesoras, costo, traslape máximo)
CARTAS = {
    "Carta Gantt Edificio T3 - con tiempos muertos.xlsx": {
        "obra": "Edificio T3", "titulos": ("N°", "Partida", "Inicio", "Término", "% avance", "Predecesoras", "Costo (UF)", "Traslape máximo (días)"), "partidas": [
            ("Obra gruesa, pisos 1 al 8", "2026-03-01", "2026-10-04", 100, "", 39000, None),
            ("Obra gruesa, pisos 9 al 14", "2026-10-05", "2027-01-29", 58, "1", 27000, None),
            ("Instalación eléctrica, pisos 1 al 8", "2026-11-02", "2027-03-31", 28, "1", 5200, None),
            ("Tabiques, pisos 1 al 8", "2026-11-16", "2027-03-15", 29, "1", 7800, None),
            ("Impermeabilización de cubierta", "2027-03-01", "2027-03-20", 0, "2", 1900, 0),
            ("Ventanas y fachada", "2027-03-01", "2027-05-14", 0, "2", 9800, 0),
            ("Ascensores", "2027-03-22", "2027-05-20", 0, "5", 6100, 0),
            ("Tabiques, pisos 9 al 14", "2027-03-16", "2027-06-13", 0, "2", 5900, 0),
            ("Instalación eléctrica, pisos 9 al 14", "2027-04-01", "2027-06-14", 0, "2", 3900, 0),
            ("Terminaciones, pisos 1 al 8", "2027-04-12", "2027-06-10", 0, "3; 4", 11200, 10),
            ("Terminaciones, pisos 9 al 14", "2027-06-28", "2027-08-06", 0, "8; 9", 8400, 5),
            ("Espacios comunes", "2027-06-21", "2027-07-20", 0, "7; 10", 3100, 5),
            ("Obras exteriores", "2027-05-31", "2027-07-31", 0, "6", 4200, 0),
            ("Pruebas de instalaciones", "2027-08-09", "2027-08-15", 0, "11; 12", 600, 0),
            ("Inspección final", "2027-08-18", "2027-08-24", 0, "13; 14", 250, 0),
            ("Entrega del edificio", "2027-08-25", "2027-08-31", 0, "15", 400, 0)]},
    "Carta Gantt Hospital - partidas fuera de orden.xlsx": {
        "obra": "Hospital privado", "titulos": ("Id", "Nombre de tarea", "Comienzo", "Fin", "% completado", "Predecesoras"), "partidas": [
            ("Fundaciones, primera ala", "2026-03-01", "2026-04-30", 100, ""),
            ("Fundaciones, centro y segunda ala", "2026-05-01", "2026-07-15", 100, "1FC"),
            ("Estructura, primera ala", "2026-05-01", "2026-08-15", 100, "1FC"),
            ("Estructura, centro y segunda ala", "2026-08-16", "2026-12-31", 87, "2FC;3FC"),
            ("Gases, clima y electricidad, primera ala", "2026-09-01", "2026-12-31", 86, "3FC"),
            ("Inspección de redes, primera ala", "2027-02-08", "2027-02-14", 0, "5FC"),
            ("Terminaciones, primera ala", "2027-01-04", "2027-04-03", 0, "6FC"),
            ("Gases, clima y electricidad, centro y segunda ala", "2027-01-11", "2027-04-30", 0, "4FC;6FC"),
            ("Ascensores montacamillas", "2027-01-04", "2027-03-18", 0, "4FC"),
            ("Terminaciones, centro y segunda ala", "2027-04-15", "2027-07-16", 0, "8FC"),
            ("Puertas y revestimientos de pabellones", "2027-05-03", "2027-06-16", 0, "8FC;25FC"),
            ("Equipamiento, primera ala", "2027-04-05", "2027-05-31", 0, "7FC"),
            ("Equipamiento, centro y segunda ala", "2027-07-19", "2027-08-14", 0, "10FC;12FC"),
            ("Pruebas y certificación clínica", "2027-08-10", "2027-08-24", 0, "9FC;11FC;13FC"),
            ("Recepción y entrega", "2027-08-25", "2027-08-31", 0, "14FC")]},
    "Carta Gantt Puente - compras tarde y caja apretada.xlsx": {
        "obra": "Puente de acceso a un loteo", "titulos": ("Ítem", "Actividad", "Fecha inicio", "Fecha término", "Avance real (%)", "Depende de", "Presupuesto (UF)", "Traslape máximo (días)"), "partidas": [
            ("Fundaciones, tramos 1 y 2", "2026-03-01", "2026-05-31", 100, "", 3600, None),
            ("Fundaciones, tramos 3 y 4", "2026-06-01", "2026-08-15", 100, "1", 3300, None),
            ("Pilas y estribo, tramos 1 y 2", "2026-06-01", "2026-08-31", 100, "1", 3200, None),
            ("Pilas y estribo, tramos 3 y 4", "2026-08-16", "2026-11-15", 100, "2", 3200, None),
            ("Vigas, tramos 1 y 2", "2026-09-01", "2026-11-15", 100, "3", 5200, None),
            ("Vigas, tramos 3 y 4", "2026-11-16", "2027-01-31", 37, "4, 5", 5200, None),
            ("Tablero, tramos 1 y 2", "2026-11-16", "2027-01-31", 40, "5", 3600, None),
            ("Fabricación de apoyos y juntas", "2027-02-01", "2027-04-01", 0, "4", 1500, 0),
            ("Tablero, tramos 3 y 4", "2027-04-02", "2027-05-30", 0, "6, 7, 8", 3600, 0),
            ("Compra de barandas metálicas", "2027-04-19", "2027-06-02", 0, "7", 900, 0),
            ("Montaje de barandas", "2027-06-03", "2027-06-24", 0, "9, 10", 600, 0),
            ("Muros de acceso", "2027-03-01", "2027-04-04", 0, "4", 3900, 0),
            ("Defensas del cauce", "2027-03-01", "2027-03-31", 0, "4", 3400, 0),
            ("Iluminación del puente", "2027-03-01", "2027-04-04", 0, "7", 1800, 0),
            ("Pavimento de accesos", "2027-05-31", "2027-06-24", 0, "9, 12", 1400, 0),
            ("Prueba de carga", "2027-06-28", "2027-07-04", 0, "11, 15", 250, 0),
            ("Recepción y entrega", "2027-07-05", "2027-07-15", 0, "13, 14, 16", 300, 0)]}}


def excel(carta, avance=AVANCE):
    wb = Workbook()
    h = wb.active
    h.title = "Carta Gantt"
    raya = Side("thin", color="BFBFBF")
    h["A1"], h["A2"], h["B2"] = "CARTA GANTT DE OBRA", "Obra:", carta["obra"]
    h["A3"], h["C3"], h["D3"] = "Fecha de avance:", avance, "DATOS INVENTADOS para probar Bunker. No es una obra real"
    h["A1"].font, h["D3"].font, h["C3"].number_format = Font(bold=True, size=16), Font(bold=True, color="C00000"), "dd-mm-yyyy"
    h["A2"].font = h["A3"].font = Font(bold=True)
    h.append([])
    h.append(carta["titulos"])
    for i, (nombre, inicio, termino, a, espera, *mas) in enumerate(carta["partidas"], 1):
        h.append([i, nombre, date.fromisoformat(inicio), date.fromisoformat(termino), a / 100, int(espera) if espera.isdigit() else espera or None, *mas])
    for fila in h.iter_rows(min_row=5, max_col=len(carta["titulos"])):
        for c in fila:
            c.border, c.alignment = Border(raya, raya, raya, raya), Alignment(horizontal="left" if c.column == 2 else "center", vertical="center", wrap_text=True)
            if c.row == 5:
                c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="305496")
            elif c.column in (3, 4, 5, 7):
                c.number_format = {5: "0%", 7: "#,##0"}.get(c.column, "dd-mm-yyyy")
    for letra, ancho in zip("ABCDEFGH", (7, 48, 13, 13, 11, 15, 13, 13)):
        h.column_dimensions[letra].width = ancho
    h.row_dimensions[5].height, h.freeze_panes = 34, "C6"
    wb.properties.creator, wb.properties.created = "Datos inventados", datetime(2026, 12, 19)
    crudo, salida = io.BytesIO(), io.BytesIO()
    wb.save(crudo)
    with zipfile.ZipFile(crudo) as de, zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as a:  # sin la hora en que se creó: dos veces da los mismos bytes
        for x in de.infolist():
            datos = de.read(x)
            if x.filename == "docProps/core.xml":
                datos = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>2026-12-19T00:00:00Z", datos)
            a.writestr(zipfile.ZipInfo(x.filename, (2026, 12, 19, 0, 0, 0)), datos, zipfile.ZIP_DEFLATED)
    return salida.getvalue()


if __name__ == "__main__":
    for nombre, carta in CARTAS.items():
        (Path(__file__).parent / nombre).write_bytes(excel(carta))
        print(nombre)
