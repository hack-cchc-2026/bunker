"""Crea los tres PDF inventados para probar la subida de archivos. Sin bibliotecas: es un PDF simple, con texto de verdad.

  python backend/puerta/ejemplos/crear.py
"""
import textwrap
from pathlib import Path

ROTULO = "Documento inventado para probar Bunker."
EJEMPLOS = {
    "carta-de-pago-75-dias.pdf": [["# Cambio en el plazo de pago", "Estimados:", "Desde este mes pagaremos los estados de pago del Edificio T3 a 75 días corridos, no a 30. Incluye los ya presentados.", "Saludos cordiales."]],
    "contrato-edificio-t3.pdf": [
        ["# Contrato de construcción a suma alzada", "Entre la inmobiliaria, en adelante el Mandante, y la constructora, en adelante la Constructora.",
         "PRIMERO. Objeto. La Constructora ejecutará el Edificio T3 según los planos y especificaciones del proyecto.",
         "SEGUNDO. Estados de pago. La Constructora presentará un estado de pago cada mes."],
        ["# Pagos y multas", "TERCERO. Plazo de pago. El Mandante pagará cada estado de pago a los 45 (cuarenta y cinco) días corridos contados desde su presentación.",
         "CUARTO. Retención. De cada estado de pago se retendrá un 5% (cinco por ciento) como garantía de la correcta ejecución.",
         "QUINTO. Multas. Por cada día de atraso en la entrega de la obra, la Constructora pagará una multa equivalente al 0,1% del precio del contrato."]],
    "no-se-entiende.pdf": [["# Sobre lo conversado", "Estimados:", "Tal como hablamos, vamos a ver el tema más adelante y les contaremos cómo sigue. Depende de varias cosas.", "Quedamos atentos."]],
}


def pdf(paginas, rotulo=ROTULO):
    """Una lista de párrafos por página. Los que parten con «# » van de título."""
    hojas = []
    for parrafos in paginas:
        y, dibujo = 720, []
        for p in (*parrafos, rotulo):
            letra, alto, ancho = ("/N", 18, 52) if p.startswith("# ") else ("/L", 9, 100) if p == rotulo else ("/L", 12, 80)
            for renglon in textwrap.wrap(p.removeprefix("# "), ancho):
                limpio = renglon.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
                dibujo.append(f"BT {letra} {alto} Tf 72 {y} Td ({limpio}) Tj ET")
                y -= alto * 1.5
            y -= 16
        hojas.append("\n".join(dibujo).encode("cp1252", "replace"))
    fuente = "<</Type/Font/Subtype/Type1/BaseFont/{}/Encoding/WinAnsiEncoding>>"
    objetos = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Count %d/Kids[%s]>>" % (len(hojas), b" ".join(b"%d 0 R" % (5 + 2 * i) for i in range(len(hojas)))),
               fuente.format("Helvetica").encode(), fuente.format("Helvetica-Bold").encode()]
    for i, h in enumerate(hojas):
        objetos += [b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</L 3 0 R/N 4 0 R>>>>/Contents %d 0 R>>" % (6 + 2 * i), b"<</Length %d>>stream\n%s\nendstream" % (len(h), h)]
    salida, posiciones = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    inicio = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1) + b"".join(b"%010d 00000 n \n" % p for p in posiciones)
    return bytes(salida + b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, inicio))


if __name__ == "__main__":
    for nombre, paginas in EJEMPLOS.items():
        (Path(__file__).parent / nombre).write_bytes(pdf(paginas))
        print(nombre)
