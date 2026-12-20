"""Dibuja las hojas extra_*.png de la oficina a partir de las char_*.png (MIT, ver pantalla/oficina/ORIGEN.md).

    python scripts/dibujar_extras.py [CARPETA]      necesita Pillow, que no es dependencia de Bunker

Cada hoja tiene 3 filas (frente, espalda, lado) y 19 cuadros de 24 × 40. El lado es el frente reflejado. Todo se pinta respecto de la
cabeza, que se busca en cada cuadro: así el peinado y la ropa acompañan al personaje cuando camina, se sienta o muestra un papel.
"""
import sys
from pathlib import Path

from PIL import Image

OFICINA = Path(__file__).resolve().parents[1] / "pantalla" / "oficina"
ANCHO, ALTO, CUADROS = 24, 40, 19
FRENTE, ESPALDA, LADO = range(3)
BORDE, BLANCO_OJO = "1a1426", "f4f0ea"
# Colores de cada hoja de partida: luz, medio y sombra. `ojos`: la fila de los ojos en el primer cuadro.
BASES = {
    0: dict(ojos=11, pelo="b07444 8a5532 5e361f", piel="f7c79c d9946b b8714f", ropa="49b3a6 368c81 266359", cuello="ffffff", pliegue="2a4b45", pantalon="4a5a78 36405a"),
    1: dict(ojos=11, pelo="4a3e45 2b2328 17121a", piel="c98f62 a46e48 87553a", ropa="5a7fd6 3f5cae 2c4080", cuello="", pliegue="8fa6e8", pantalon="2f3650 232839"),
    2: dict(ojos=11, pelo="b4682f 8a4320 5c2a12", piel="fbd9c0 e0aa8a c4876a", ropa="f0e8da d8cdb8 b2a68e", cuello="f6e8d0", pliegue="a0352f 99302c", pantalon="3b3030 2a2222"),
    9: dict(ojos=10, pelo="", piel="7a4a30 5c3522 402212", ropa="8ba35a 6a8540 4c612c", cuello="", pliegue="", pantalon="38342e 28241f"),
    10: dict(ojos=12, pelo="3c302a 241c18 120c0a", piel="e8bc92 c89668 a4744a", ropa="4868b0 334c8c 223668", cuello="ffffff", pliegue="1c2a4c", pantalon="2e2e3a 20202a"),
}
CLARA, MEDIA, TRIGUENA = "f7cfae d9a27c b9795a", "eebb90 cf9468 a96f4a", "dda273 b97d52 925c3a"
NEGRO, CANO, RUBIO, CASTANO = "4a4048 2a2329 17121a", "ffffff d5d8de a3a8b4", "f3d28a d3a653 9c7433", "94643c 6b4426 452a17"
PERSONAS = [   # en el orden de `EXTRAS`, en pantalla/agentes.js
    dict(base=0, pelo=NEGRO, piel=MEDIA, ropa="3d3d4a 2a2a35 1c1c25", camisa="ffffff", barba="candado", manga=True),
    dict(base=10, pelo=NEGRO, piel=MEDIA, ropa="3a4058 2a2f45 1d2133", camisa="f3ecdd", barba="corta", manga=True, lentes="2a1e1a", corbata="6fb4f0", rayas="4d5573"),
    dict(base=10, pelo=CANO, piel=CLARA, ropa="38508a 263a69 18264a", camisa="a9cdf2", manga=True, acolchado="152243"),
    dict(base=2, pelo=RUBIO, piel=CLARA, ropa="fffaf0 ece2cf c4b79f", camisa="cfc3ad", manga=True, largo=10),
    dict(base=1, pelo=NEGRO, piel=MEDIA, ropa="f0524c cf2e30 961c24", cuello="7d1520", largo=4),
    dict(base=2, pelo=NEGRO, piel=CLARA, ropa="454a5c 2e3242 1f2230", cuello="555b70", manga=True, lentes="20202c", largo=8, parche="e23b3b"),
    dict(base=1, pelo="dfe2e8 a9afba 7b818e", piel=CLARA, ropa="ffffff e6ebf2 b9c3d2", cuello="cdd6e2", manga=True, reloj="1f2230"),
    dict(base=2, pelo="453a40 2b2328 17121a", piel=MEDIA, ropa="3f3b49 2a2733 1b1923", aros="e0a04c", largo=9, ondas=True),
    dict(base=9, pelo="3a3036 2a2227 1b1519", piel=CLARA, ropa="3a3846 282633 1a1822", barba="grande"),
    dict(base=1, pelo=NEGRO, piel=TRIGUENA, ropa="5f6672 474d58 31353e", camisa="ffffff", barba="candado", manga=True, lentes="1c2440"),
    dict(base=0, pelo=CASTANO, piel=CLARA, ropa="8fc6ee 64a3d6 3f78aa", cuello="d8edfb", manga=True),
]


def rgba(hexa):
    return tuple(bytes.fromhex(hexa)) + (255,)


def tres(texto):
    return [rgba(x) for x in texto.split()]


class Cuadro:
    """Un cuadro de la hoja. Se lee la hoja de partida y se pinta en la nueva, en coordenadas del frente y relativas a la cabeza."""

    def __init__(self, base, nueva, familia, fila, n, dx, dy, ojos):
        self.base, self.nueva, self.familia, self.fila, self.n = base, nueva, familia, fila, n
        self.dx, self.dy, self.ojos = dx, dy, ojos
        self.sentado = dy >= 5
        # La hoja de papel en alto tapa el pelo: no se pinta encima.
        blancos = [(x, y) for x in range(ANCHO) for y in range(ALTO) if n >= 17 and self.leer(x, y) == rgba(BLANCO_OJO)]
        lejos = [(x, y) for x, y in blancos if not self.es_ojo(x, y)]
        self.papel = (min(x for x, _ in lejos) - 1, min(y for _, y in lejos) - 1, max(x for x, _ in lejos) + 1, max(y for _, y in lejos) + 1) if lejos else None

    def leer(self, x, y):
        return self.base.getpixel((self.n * ANCHO + x, self.fila * ALTO + y))

    def lugar(self, x, y):
        """De la posición en el primer cuadro de frente, con y = 0 en los ojos, a la de este cuadro."""
        return (ANCHO - 1 - x if self.fila == LADO else x) + self.dx, y + self.ojos + self.dy

    def es_ojo(self, x, y):
        return (x, y) in {self.lugar(a, b) for a in (6, 11) for b in (0, 1)}

    def que(self, x, y):
        """Familia del punto en la hoja de partida: pelo, piel, ropa…"""
        x, y = self.lugar(x, y)
        return self.familia.get(self.leer(x, y)) if 0 <= x < ANCHO and 0 <= y < ALTO else None

    def poner(self, x, y, color, solo=None):
        a, b = self.lugar(x, y)
        if not (0 <= a < ANCHO and 0 <= b < ALTO) or (solo and (self.que(x, y) or ("", 0))[0] not in solo):
            return
        if self.papel and self.papel[0] <= a <= self.papel[2] and self.papel[1] <= b <= self.papel[3]:
            return
        self.nueva.putpixel((self.n * ANCHO + a, self.fila * ALTO + b), color)


def buscar_cabeza(base, fila, n, ojos):
    """Cuánto se movió la cabeza respecto del primer cuadro de la fila."""
    def punto(cuadro, x, y):
        return base.getpixel((cuadro * ANCHO + x, fila * ALTO + y)) if 0 <= x < ANCHO and 0 <= y < ALTO else (0, 0, 0, 0)
    cabeza = [(x, y, punto(0, x, y)) for x in range(ANCHO) for y in range(ojos + 5) if punto(0, x, y)[3]]
    return max(((dx, dy) for dy in range(-3, 13) for dx in range(-3, 4)), key=lambda d: sum(punto(n, x + d[0], y + d[1]) == c for x, y, c in cabeza))


def colores(p, b):
    """(color de partida → color nuevo, color de partida → familia y tono)."""
    cambio, familia = {}, {}
    for clave in ("piel", "ropa", "pelo"):
        for i, (viejo, nuevo) in enumerate(zip(tres(b[clave]), tres(p[clave]))):
            cambio[viejo], familia[viejo] = nuevo, (clave, i)
    for clave in ("cuello", "pliegue"):
        for viejo in tres(b[clave]):
            cambio[viejo], familia[viejo] = rgba(p.get("cuello") or p["ropa"].split()[0]) if clave == "cuello" else tres(p["ropa"])[2], (clave, 0)
    for viejo, nuevo in zip(tres(b["pantalon"]), tres("34384a 262a39")):
        cambio[viejo], familia[viejo] = nuevo, ("pantalon", 0)
    return cambio, familia


def vestir(c, p):
    luz, medio, sombra = tres(p["ropa"])
    tela = ("ropa", "cuello", "pliegue")
    for y in range(6, 17):
        for x in range(ANCHO):
            que = c.que(x, y)
            if not que:
                continue
            # Manga larga: los brazos de las hojas de partida van desnudos. Las manos quedan.
            brazo = x <= 8 or x >= 16
            if p.get("manga") and que[0] == "piel" and brazo and y < (12 if c.sentado else 13) and not (c.n >= 17 and x >= 13 and y < 9):
                c.poner(x, y, medio if que[1] == 0 else sombra)
                if p.get("parche") and x <= 8 and y in (9, 10):
                    c.poner(x, y, rgba(p["parche"]))
            elif p.get("reloj") and que[0] == "piel" and brazo and y == (12 if c.sentado else 13):
                c.poner(x, y, rgba(p["reloj"]))
            if que[0] not in tela:
                continue
            if p.get("rayas") and x % 3 == 1:
                c.poner(x, y, rgba(p["rayas"]))
            if p.get("acolchado") and y % 3 == 2:
                c.poner(x, y, rgba(p["acolchado"]))
    if c.fila == ESPALDA:
        return
    if p.get("camisa"):   # el blazer abierto: camisa al centro y solapas oscuras
        for y in range(6, 15):
            ancho = (9, 13) if y < 9 else (10, 12) if y < 12 else (11, 11)
            for x in range(ancho[0], ancho[1] + 1):
                c.poner(x, y, rgba(p["camisa"]), tela)
            for x in (ancho[0] - 1, ancho[1] + 1):
                c.poner(x, y, sombra, tela)
    if p.get("corbata"):
        for y in range(6, 14):
            for x in ((10, 11, 12) if y in (6, 10, 11) else (11,)):
                c.poner(x, y, rgba(p["corbata"]), tela)


def cara(c, p):
    piel, pelo = tres(p["piel"]), tres(p["pelo"])
    if c.fila == ESPALDA:
        return
    if p["base"] == 10:   # su barba de partida se borra: cada persona lleva la suya
        for y in range(3, 6):
            for x in range(5, 17):
                if (c.que(x, y) or ("",))[0] == "pelo":
                    c.poner(x, y, piel[0])
        for x in (10, 11):
            c.poner(x, 3, piel[2])
    tipo, oscuro, suave = p.get("barba"), pelo[1], pelo[0]
    de_cara = ("piel", "pelo")
    if tipo:
        puntos = [(x, 3) for x in (8, 9, 12, 13)] + [(x, 4) for x in range(8, 14)] + [(x, 5) for x in range(9, 13)]
        if tipo in ("corta", "grande"):
            puntos += [(x, y) for y in (2, 3, 4) for x in (5, 6, 14, 15, 16)] + [(7, 4), (15, 1), (16, 1)]
        if tipo == "grande":
            puntos += [(x, y) for y in (2, 3, 4, 5) for x in range(5, 17) if (x, y) not in ((10, 3), (11, 3))]
        for x, y in puntos:
            c.poner(x, y, suave if tipo == "corta" and x not in range(8, 13) else oscuro, de_cara)
        if tipo == "grande":
            for x, y in [(x, 6) for x in range(8, 14)] + [(x, 7) for x in range(9, 13)]:
                c.poner(x, y, oscuro)
            c.poner(10, 3, piel[2])
            c.poner(11, 3, piel[2])
    if p.get("lentes"):
        marco = rgba(p["lentes"])
        for x in (5, 6, 7, 8, 10, 11, 12, 13):
            for y in (-1, 2):
                c.poner(x, y, marco)
        for x in (5, 8, 9, 10, 13, 14, 15):
            c.poner(x, 0, marco)
        for x in (5, 8, 10, 13):
            c.poner(x, 1, marco)


def rapado(c, p):
    """Pelo muy corto sobre la cabeza calva de partida."""
    pelo = tres(p["pelo"])
    for y in range(-8, 3):
        for x in range(ANCHO):
            que = c.que(x, y)
            if not que or que[0] != "piel":
                continue
            if c.fila == ESPALDA:
                alto = y <= 2
            else:
                alto = y <= -4 or (y <= -3 and x >= 11) or (x >= 14 and y <= 0)
            if alto:
                c.poner(x, y, pelo[0] if que[1] == 0 and y <= -6 and x < 11 else pelo[1] if que[1] == 0 else pelo[2])


def melena(c, p):
    """Alarga el pelo hacia abajo, por delante de los hombros y por toda la espalda."""
    largo, borde = p["largo"], rgba(BORDE)
    luz, medio, sombra = tres(p["pelo"])
    desde = 3
    if largo < 6:   # solo la nuca
        if c.fila == ESPALDA:
            for y in range(1, 1 + largo):
                for x in range(7 + (y > 3), 18 - (y > 3)):
                    c.poner(x, y, sombra if y == largo else medio)
        else:
            for y in range(1, largo + 1):
                for x in range(16, 19 if y < largo else 18):
                    c.poner(x, y, sombra if x == 18 else medio)
                c.poner(19 if y < largo else 18, y, borde)
            c.poner(16, largo + 1, borde)
            c.poner(17, largo + 1, borde)
        return
    if c.fila == ESPALDA:
        for y in range(desde, desde + largo - 1):
            fin = y == desde + largo - 2
            onda = p.get("ondas") and y % 4 < 2
            a, z = 6 - bool(onda) + fin, 20 + bool(onda) - fin
            for x in range(a, z + 1):
                c.poner(x, y, sombra if x > z - 4 or fin else luz if x in (a + 3, a + 4) and y < 6 else medio)
            c.poner(a - 1, y, borde)
            c.poner(z + 1, y, borde)
        for x in range(8, 20):
            c.poner(x, desde + largo - 1, borde)
        return
    for izq, der, tonos, hasta in ((2, 4, (medio, medio, luz), largo - 2), (16, 18, (medio, sombra, sombra), largo)):
        for y in range(desde, desde + hasta):
            onda = int(bool(p.get("ondas") and y % 4 < 2)) * (-1 if izq < 10 else 1)
            for x, tono in zip(range(izq, der + 1), tonos):
                c.poner(x + onda, y, tono)
            c.poner(izq - 1 + onda, y, borde)
            c.poner(der + 1 + onda, y, borde)
        for x in range(izq, der + 1):
            c.poner(x, desde + hasta, borde)


def aros(c, p):
    if c.fila != ESPALDA:
        for x in (5, 15):
            for y in (3, 4, 5, 6):
                c.poner(x, y, rgba(p["aros"]))


def dibujar(p):
    b = BASES[p["base"]]
    base = Image.open(OFICINA / f"char_{p['base']}.png").convert("RGBA")
    cambio, familia = colores(p, b)
    nueva = Image.new("RGBA", base.size)
    for x in range(base.width):
        for y in range(base.height):
            viejo = base.getpixel((x, y))
            zapato = familia.get(viejo, ("",))[0] == "pelo" and y % ALTO > 33   # comparten color con el pelo
            nueva.putpixel((x, y), viejo if zapato else cambio.get(viejo, viejo))
    for fila in range(3):
        for n in range(CUADROS):
            c = Cuadro(base, nueva, familia, fila, n, *buscar_cabeza(base, fila, n, b["ojos"]), b["ojos"])
            vestir(c, p)
            if p["base"] == 9:
                rapado(c, p)
            cara(c, p)
            if p.get("largo"):
                melena(c, p)
            if p.get("aros"):
                aros(c, p)
    return nueva


if __name__ == "__main__":
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else OFICINA
    for i, persona in enumerate(PERSONAS, 1):
        dibujar(persona).save(destino / f"extra_{i}.png", optimize=True)
    print(f"{len(PERSONAS)} hojas en {destino}")
