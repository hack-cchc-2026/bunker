"""Lámina del pitch: la caja de la constructora con y sin Bunker. Las cifras salen del motor, ninguna está escrita aquí.

  python3 motor/grafico.py            docs/img/caja-con-y-sin-bunker.svg y .png
  python3 motor/grafico.py 90         lo mismo, si la inmobiliaria avisa que pagará a 90 días

«Con Bunker» es la opción que recomienda el Consejero, si la inmobiliaria la acepta: el plazo más largo,
de 15 en 15 días, con que la caja no queda bajo cero.
"""
import argparse
import base64
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from falta_caja import con_choques, fecha
from cierre import indicadores

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "img" / "caja-con-y-sin-bunker.svg"
PACTADO, PASO = 30, 15  # días
SIN, CON, TINTA, SUAVE, RAYA, FONDO = "#c2410c", "#008066", "#14211f", "#4a5955", "#dfe5de", "#ffffff"
MES = "ene feb mar abr may jun jul ago sep oct nov dic".split()


def constructora():
    p = next(x for x in json.loads((RAIZ / "datos" / "edificio-api.json").read_text(encoding="utf-8")) if x["rol"] == "constructora")
    for x in p["partidas"]:
        x["flujo"] = {c["mes"]: c for c in x["flujo"]}
    return p


def a_dias(p, dias):
    """Caja si la inmobiliaria paga a `dias`. Como en el motor, 30 días son un mes de 4 semanas."""
    return indicadores(con_choques(p, {"pago_atrasado": (dias - PACTADO) / 30 * 4}) if dias > PACTADO else p)


def comparar(p, avisado):
    sin = a_dias(p, avisado)
    if not sin["mes_sin_caja"] or round(sin["saldo_peor"]) == 0:
        raise ValueError(f"Con pago a {avisado} días la caja alcanza: no hay nada que comparar")
    sirven = [d for d in range(PACTADO, avisado, PASO) if not a_dias(p, d)["mes_sin_caja"]]
    if not sirven:
        raise ValueError("Ni con el plazo pactado alcanza la caja: un calendario de pago no lo resuelve")
    return {"avisado": avisado, "acordado": max(sirven), "sin": sin, "con": a_dias(p, max(sirven))}


def plata(n):
    return f"{'−' if round(n) < 0 else ''}${abs(round(n)):,}".replace(",", ".")


def _saldos(i, hasta):
    """Al terminar los pagos, la caja queda en su último saldo."""
    v = {m["mes"]: m["saldo"] for m in i["meses"]}
    return {m: v.get(m, v[max(v)]) for m in range(min(v), hasta + 1)}


def fuentes():
    """La tipografía va dentro del SVG, para que se vea igual en cualquier computador."""
    return "".join(f"@font-face{{font-family:{f};font-weight:{w};src:url(data:font/woff2;base64,"
                   f"{base64.b64encode((RAIZ / 'pantalla' / n).read_bytes()).decode()})}}"
                   for f, w, n in (("B", 400, "barlow-400.woff2"), ("B", 600, "barlow-600.woff2"), ("BC", 700, "barlow-condensed-700.woff2")))


def svg(p, avisado=75):
    c = comparar(p, avisado)
    sin, con, hoy = c["sin"], c["con"], p["mes_actual"]
    hasta = max(i["meses"][-1]["mes"] for i in (sin, con))
    desde = max(1, hoy - 2)
    a, b = ({m: v for m, v in _saldos(i, hasta).items() if m >= desde} for i in (sin, con))
    todos = [0, *a.values(), *b.values()]
    paso = next(s for s in (10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000) if (max(todos) - min(todos)) / s <= 6)
    tope = (max(todos) // paso + 1) * paso
    piso = (min(todos) // paso) * paso - paso / 2  # aire para el rótulo del peor mes
    izq, der, arr, aba = 130, 1540, 250, 780
    x = lambda m: izq + (m - desde) * (der - izq) / (hasta - desde)
    y = lambda v: arr + (tope - v) * (aba - arr) / (tope - piso)
    linea = lambda s, ms: "M" + "L".join(f"{x(m):.1f} {y(s[m]):.1f}" for m in ms)
    futuro = range(hoy, hasta + 1)
    t = lambda px, py, s, tam=24, peso=400, color=TINTA, ancla="start", extra="": (
        f'<text x="{px:.1f}" y="{py:.1f}" font-size="{tam}" font-weight="{peso}" fill="{color}" text-anchor="{ancla}"{extra}>{s}</text>')
    titulo = ' font-family="BC,Arial Narrow,Arial,sans-serif"'
    borde = f' stroke="{FONDO}" stroke-width="8" paint-order="stroke" stroke-linejoin="round"'
    marca = lambda m, v, color: f'<circle cx="{x(m):.1f}" cy="{y(v):.1f}" r="9" fill="{color}" stroke="{FONDO}" stroke-width="3"/>'
    # Zona sin caja: entre cero y la curva, con los cruces exactos.
    negativa = [(x(hoy), y(0))]
    for m in futuro:
        if m > hoy and (a[m - 1] < 0) != (a[m] < 0):
            negativa.append((x(m - 1 + a[m - 1] / (a[m - 1] - a[m])), y(0)))
        negativa.append((x(m), y(min(0, a[m]))))
    negativa.append((x(hasta), y(0)))

    s = [f'<rect width="1600" height="900" fill="{FONDO}"/>',
         t(60, 84, f"Sin actuar faltan {plata(-sin['saldo_peor'])} millones. Con Bunker, la caja no baja de {plata(con['saldo_peor'])}", 52, 700, extra=titulo),
         t(60, 130, f"Caja de la constructora a fin de cada mes, en millones de pesos. La inmobiliaria avisa que pagará "
                    f"a {avisado} días en vez de {PACTADO}.", 25, color=SUAVE)]
    px = 60
    for color, texto, ancho in ((SIN, f"Sin actuar: pago a {avisado} días", 390),
                                (CON, f"Con Bunker, si la inmobiliaria acepta pagar a {c['acordado']} días", 0)):
        s += [f'<path d="M{px} 182H{px + 44}" stroke="{color}" stroke-width="6" stroke-linecap="round"/>', t(px + 58, 191, texto, 25, 600)]
        px += ancho + 58
    v = int(piso // paso + 1) * paso
    while v <= tope:
        s += [f'<path d="M{izq} {y(v):.1f}H{der}" stroke="{TINTA if v == 0 else RAYA}" stroke-width="{2 if v == 0 else 1}"/>',
              t(izq - 14, y(v) + 8, plata(v), 24, color=SUAVE, ancla="end")]
        v += paso
    anio, mes0 = int(p["mes_inicio"][:4]), int(p["mes_inicio"][5:7]) - 1
    for m in range(desde, hasta + 1):
        n = mes0 + m - 1
        s.append(t(x(m), 816, MES[n % 12], 24, color=SUAVE, ancla="middle"))
        if m == desde or n % 12 == 0:
            s.append(t(x(m), 845, anio + n // 12, 24, 600, SUAVE, "middle"))
    s += [f'<path d="M{x(hoy):.1f} {arr}V{aba}" stroke="{SUAVE}" stroke-width="1.5" stroke-dasharray="6 4"/>',
          t(x(hoy) + 10, arr + 30, "Último mes cerrado", 24, color=SUAVE),
          f'<polygon points="{" ".join(f"{i:.1f},{j:.1f}" for i, j in negativa)}" fill="{SIN}" fill-opacity=".12"/>',
          f'<path d="{linea(a, range(desde, hoy + 1))}" fill="none" stroke="{TINTA}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>',
          f'<path d="{linea(a, futuro)}" fill="none" stroke="{SIN}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>',
          f'<path d="{linea(b, futuro)}" fill="none" stroke="{CON}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>',
          marca(hoy, a[hoy], TINTA), marca(sin["mes_peor"], sin["saldo_peor"], SIN), marca(con["mes_peor"], con["saldo_peor"], CON),
          marca(hasta, a[hasta], TINTA),
          t(x(sin["mes_peor"]), y(sin["saldo_peor"]) + 42, f"Faltan {plata(-sin['saldo_peor'])} millones en {fecha(p, sin['mes_peor'])}", 28, 600, ancla="middle", extra=borde),
          t(x(con["mes_peor"]), y(con["saldo_peor"]) - 26, f"Lo mínimo es {plata(con['saldo_peor'])} millones", 28, 600, ancla="middle", extra=borde),
          t(x(hasta), y(a[hasta]) - 24, f"{plata(sin['saldo_final'])} millones al final, si la obra no se detiene", 28, 600, ancla="end", extra=borde),
          t(60, 886, "Edificio ficticio, con supuestos sin validar. La curva sin actuar supone que los pagos siguen aunque falte caja, sin costo.", 25, color=SUAVE)]
    resumen = (f"Con pago a {avisado} días falta caja desde {fecha(p, sin['mes_sin_caja'])} y en {fecha(p, sin['mes_peor'])} faltan "
               f"{plata(-sin['saldo_peor'])} millones. Con un acuerdo a {c['acordado']} días la caja no baja de {plata(con['saldo_peor'])} millones.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" font-family="B,Arial,sans-serif" role="img">'
            f"<title>Caja de la constructora con y sin Bunker</title><desc>{resumen}</desc><style>{fuentes()}</style>{''.join(s)}</svg>\n"), resumen


def huella(origen):
    return hashlib.sha256(origen.read_bytes()).hexdigest()


def imagen(origen):
    """PNG para la presentación, con Chrome. El SVG se puede ver mal en programas que ignoran sus fuentes."""
    chrome = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chrome"))), None)
    if not chrome:
        return None
    destino = origen.with_suffix(".png")
    destino.unlink(missing_ok=True)  # si Chrome falla, que no quede la imagen anterior
    with tempfile.TemporaryDirectory() as perfil:
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1600,900",
                        f"--user-data-dir={perfil}", f"--screenshot={destino}", origen.as_uri()],
                       capture_output=True, timeout=60)
    if not destino.exists():
        return None
    # Guarda de qué SVG salió, para que una prueba avise si la imagen quedó vieja.
    png, dato = destino.read_bytes(), b"tEXtsvg-sha256\x00" + huella(origen).encode()
    destino.write_bytes(png[:33] + struct.pack(">I", len(dato) - 4) + dato + struct.pack(">I", zlib.crc32(dato)) + png[33:])
    return destino


if __name__ == "__main__":
    args = argparse.ArgumentParser(description="Dibuja la caja de la constructora con y sin Bunker")
    args.add_argument("dias", nargs="?", type=int, default=75, help="a cuántos días avisa que pagará la inmobiliaria")
    dias = args.parse_args().dias
    try:
        dibujo, resumen = svg(constructora(), dias)
    except ValueError as e:
        sys.exit(str(e))
    destino = SALIDA if dias == 75 else SALIDA.with_stem(f"{SALIDA.stem}-{dias}")  # no pisa la de la demo
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(dibujo, encoding="utf-8")
    png = imagen(destino)
    print(resumen, destino.relative_to(RAIZ), png.relative_to(RAIZ) if png else "No se pudo sacar el PNG: revisa que Chrome esté instalado", sep="\n")
