"""Cifras finales de la demo y lámina del problema y del valor. Todo sale del motor y del modelo: aquí no hay montos escritos.

  python3 scripts/cifras.py     docs/cifras.md y docs/img/problema-y-valor.svg y .png
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
for carpeta in ("api", "motor", "agentes", "modelo"):
    sys.path.insert(0, str(RAIZ / carpeta))

import acciones  # noqa: E402
import edificio  # noqa: E402
import grafico  # noqa: E402
from grafico import CON, FONDO, RAYA, SIN, SUAVE, TINTA, plata  # noqa: E402
from parametros import HOY  # noqa: E402

DOC, LAMINA = RAIZ / "docs" / "cifras.md", RAIZ / "docs" / "img" / "problema-y-valor.svg"
EVENTO = {"dias_pactados": 30, "dias_pago": 75}
COMPRA = {"compra_partida": "materiales__terminaciones_out"}
TASAS = (0.6, 0.8, 1.0, 1.5)  # % mensual
MAXIMA_GRANDE, FUENTE_TASA = acciones.TASA_LEGAL["anual_sobre"], acciones.TASA_LEGAL["enlace"]

# Un supuesto cambia y el resto queda igual. Valores elegidos por el equipo para tensionar, no son pronósticos.
CAMBIOS = [
    ("Caja propia al partir: la mitad", {"caja_constructora_uf": HOY["caja_constructora_uf"] / 2}),
    ("Caja propia al partir: el doble", {"caja_constructora_uf": HOY["caja_constructora_uf"] * 2}),
    ("Sin anticipo", {"anticipo": 0}),
    ("Anticipo de 5 %", {"anticipo": 5}),
    ("Anticipo de 20 %", {"anticipo": 20}),
    ("Retención de 10 %", {"retencion": 10}),
    ("Gastos generales de 12 % del contrato", {"p_generales": 12}),
    ("Gastos generales de 14 % del contrato", {"p_generales": 14}),
    ("Más mano de obra propia y menos subcontratos (25 % y 20 %)", {"p_mano_obra": 25, "p_subcontratos": 20}),
]


def obras():
    salida = {}
    for p in json.loads((RAIZ / "datos" / "edificio-api.json").read_text(encoding="utf-8")):
        for x in p["partidas"]:
            x["flujo"] = {c["mes"]: c for c in x["flujo"]}
        salida[p["rol"]] = p
    return salida


def opciones(**parametros):
    o = obras()
    return acciones.comparar(o["constructora"], EVENTO, o["contratista"], {**COMPRA, **parametros})


def aguanta(base=None):
    """Plazo de pago más largo con que la constructora no queda bajo cero."""
    peor = lambda d: edificio.resumen(edificio.simular({"dias_pago": d}, base={**HOY, **(base or {})}), "constructora")["peor"]
    return next(d - 1 for d in range(30, 181) if peor(d) < 0)


def sensibilidad():
    filas = []
    for nombre, base in [("Caso de la demo", {})] + CAMBIOS:
        r = edificio.resumen(edificio.simular({"dias_pago": EVENTO["dias_pago"]}, base={**HOY, **base}), "constructora")
        filas.append((nombre, r["peor"], aguanta(base)))
    return filas


def pago_entero(meses):
    """Peor caja si cada estado de pago llega entero, `meses` después, en vez de repartirse entre dos meses."""
    return edificio.resumen(edificio.simular({"dias_pago": 30 * meses}), "constructora")["peor"]


def un_cobro():
    """Peor caja si se atrasa solo el estado de pago 10 y los demás llegan a tiempo."""
    p = obras()["constructora"]
    tarde = acciones.a_plazo(p, EVENTO, EVENTO["dias_pago"])
    i = p["mes_actual"] + 1  # el cobro que llegaba el próximo mes
    cobro = next(x for x in p["partidas"] if x["id"] == "estados_de_pago_in")["flujo"]
    monto, corrida = cobro[i]["proyectado"], (EVENTO["dias_pago"] - EVENTO["dias_pactados"]) / 30
    enteros, parte = int(corrida), corrida % 1
    cobro[i]["proyectado"] = 0
    for mes, peso in ((i + enteros, 1 - parte), (i + enteros + 1, parte)):
        cobro[mes]["proyectado"] += monto * peso
    r = acciones.resumen(p)
    assert r["meses"][i - 1]["saldo"] == acciones.resumen(tarde)["meses"][i - 1]["saldo"]  # el primer mes coincide
    return r


def linea(tasa):
    return next(x for x in opciones(tasa_linea_mensual_pct=tasa)["opciones"] if x["id"] == "linea")


def documento():
    r, filas = opciones(), sensibilidad()
    o = {x["id"]: x for x in r["opciones"]}
    tarde, antes = r["sin_actuar"], r["antes"]
    demas = filas[1:]
    m = lambda n: plata(n) + " millones"
    caminos = [("Seguir igual, con pago a 75 días", tarde, r["contratista_hoy"], "—")] + [
        (x["nombre"], x["constructora"], x["contratista"], "Sin costo financiero" if not x["costo"] else
         f"Ahorra {m(-x['costo'])}" if x["costo"] < 0 else m(x["costo"])) for x in r["opciones"]]
    cortos = [(n, a) for n, _, a in demas if a < o["calendario"]["datos"]["dias_pago"]]
    return "\n".join([
        "# Cifras finales de la demo", "",
        "Lo genera `scripts/cifras.py` desde el motor y el modelo. No editar a mano. Una prueba avisa si queda viejo.", "",
        "**El edificio es ficticio y sus supuestos no están validados.** Los montos muestran cómo decide el agente. "
        "No son un promedio del rubro ni un ahorro medido en una empresa.", "",
        "## Lo que se dice en la demo", "",
        "| Cifra | Valor | De dónde sale |", "|---|---|---|",
        f"| Caja mínima si pagan a 30 días | {m(antes['saldo_peor'])}, {antes['mes_peor']} | `api/cierre.py` |",
        f"| Lo que falta si pagan a 75 días | {m(-tarde['saldo_peor'])}, {tarde['mes_peor']} | Motor y `modelo/`, por separado |",
        f"| Primer mes sin caja | {tarde['sin_caja']} | `api/cierre.py` |",
        f"| Caja al final, aun pagando tarde | {m(tarde['saldo_final'])}, si la obra no se detiene | `api/cierre.py` |",
        f"| Plazo más largo que aguanta la constructora | {aguanta()} días | `modelo/edificio.py` |",
        f"| Plazo que propone el agente | {o['calendario']['datos']['dias_pago']} días: el más largo, de 15 en 15, sin quedar bajo cero | `agentes/acciones.py` |",
        f"| Mejora del peor mes si la inmobiliaria acepta | {m(o['calendario']['constructora']['saldo_peor'] - tarde['saldo_peor'])} | Resta de los dos peores meses |", "",
        "## Cada camino, para las dos empresas", "",
        "| Camino | Peor caja de la constructora | Peor caja del contratista eléctrico | Costo para la constructora |", "|---|---|---|---|",
        *(f"| {n} | {m(c['saldo_peor'])} | {m(k['saldo_peor'])} | {costo} |" for n, c, k, costo in caminos), "",
        f"- Los {m(-tarde['saldo_peor'])} suponen que **todos** los estados de pago que siguen se pagan a {EVENTO['dias_pago']} días, como dice el correo de la demo. "
        f"Si se atrasa solo el estado de pago 10, la caja baja hasta {m(un_cobro()['saldo_peor'])} en {un_cobro()['mes_peor']}, pero alcanza. "
        "Bunker todavía no calcula ese caso aparte: aplica el plazo nuevo a todos los cobros que siguen y lo dice en pantalla.",
        f"- La línea es de {m(o['linea']['datos']['monto'])} y no de {m(-tarde['saldo_peor'])}, porque también cubre los intereses de los primeros meses.",
        "- Seguir igual supone que todos los pagos se hacen aunque falte caja. Con saldo negativo eso no ocurre: alguien deja de cobrar.",
        "- Al contratista se le simula solo el atraso que le traspasa la constructora.", "",
        "## Impacto: cómo decirlo", "",
        f"- **Sí:** «En este edificio, el acuerdo evita que falten {m(-tarde['saldo_peor'])} y evita pagar {m(o['linea']['costo'])} por una línea de crédito».",
        f"- **No:** «Bunker ahorra {m(-tarde['saldo_peor'])}». Es plata que falta en un mes, no una pérdida: la caja final es la misma con el acuerdo.",
        "- **No:** sumar las dos cifras. Son dos salidas al mismo problema.", "",
        "## ¿Y si un supuesto está mal?", "",
        "Cambiamos un supuesto a la vez, con pago a 75 días.", "",
        "| Supuesto | Peor caja de la constructora | Aguanta hasta |", "|---|---|---|",
        *(f"| {n} | {m(peor)} | {a} días |" for n, peor, a in filas), "",
        (f"**Falta caja en los {len(demas)} casos.** " if all(p < 0 for _, p, _ in demas) else "**No en todos los casos falta caja.** ")
        + f"El monto va de {m(min(-p for _, p, _ in demas))} a {m(max(-p for _, p, _ in demas))}: lo firme es el problema, no la cifra exacta.",
        f"En {len(cortos)} casos no aguantaría {o['calendario']['datos']['dias_pago']} días: "
        + "; ".join(f"{n[0].lower() + n[1:]} ({a} días)" for n, a in cortos) + ". Ahí el agente tendría que proponer un plazo más corto.", "",
        "## El límite de los 45 días", "",
        f"**No decir «con el acuerdo la caja nunca baja de {m(o['calendario']['constructora']['saldo_peor'])}».** "
        "La cuenta es mensual y reparte un pago a 45 días por mitades entre dos meses. Un pago real llega entero:", "",
        "| Cada pago llega | Peor caja de la constructora |", "|---|---|",
        f"| Mitad un mes después y mitad dos meses después (así calcula la demo) | {m(o['calendario']['constructora']['saldo_peor'])} |",
        f"| Entero, un mes después | {m(pago_entero(1))} |",
        f"| Entero, dos meses después | {m(pago_entero(2))} |", "",
        "- El edificio no trae el día de cada pago, así que no sabemos cuál de los casos ocurriría.",
        "- Por eso conviene acordar la fecha de cada pago, y no solo un número de días.",
        "- La cuenta mensual tampoco muestra si falta caja unos días dentro de un mismo mes.", "",
        "## La línea de crédito según la tasa", "",
        "| Tasa mensual | Costo | ¿Se puede cobrar por ese monto? |", "|---|---|---|",
        *(f"| {str(t).replace('.', ',')} % | {m(linea(t)['costo'])} | "
          f"{'Sí' if t <= acciones.tasa_maxima(linea(t)['datos']['monto']) else 'No: supera el máximo legal'} |" for t in TASAS), "",
        f"- La demo usa {str(acciones.PARAMETROS['tasa_linea_mensual_pct']).replace('.', ',')} % mensual, un supuesto del equipo. "
        + "La línea equivale a unas " + f"{round(o['linea']['datos']['monto'] * 1e6 / edificio.UF_HOY, -2):,.0f} UF.".replace(",", "."),
        f"- Sobre 5.000 UF, el máximo es {str(MAXIMA_GRANDE).replace('.', ',')} % anual, cerca de {MAXIMA_GRANDE / 12:.2f} % mensual, ".replace(".", ",").replace("5,000", "5.000")
        + f"para operaciones en pesos de 90 días o más ([CMF, 15-12-2026]({FUENTE_TASA})). Cambia cada mes.",
        "- El costo es solo interés. No incluye impuesto de timbres, comisiones ni garantías.",
        "- La recomendación no cambia con ninguna de estas tasas.", ""])


def svg():
    r = opciones()
    o, tarde = {x["id"]: x for x in r["opciones"]}, r["sin_actuar"]
    t = lambda x, y, s, tam=26, peso=400, color=TINTA, ancla="start", extra="": (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam}" font-weight="{peso}" fill="{color}" text-anchor="{ancla}"{extra}>{s}</text>')
    titulo = ' font-family="BC,Arial Narrow,Arial,sans-serif"'
    dias = o["calendario"]["datos"]["dias_pago"]
    filas = [("Seguir igual", f"La inmobiliaria paga a {EVENTO['dias_pago']} días", tarde, r["contratista_hoy"], None),
             ("Pagar más tarde a contratistas", f"{o['traspaso']['datos']['semanas']} semanas después", o["traspaso"]["constructora"], o["traspaso"]["contratista"], o["traspaso"]["costo"]),
             ("Usar una línea de crédito", f"Por {plata(o['linea']['datos']['monto'])} millones", o["linea"]["constructora"], o["linea"]["contratista"], o["linea"]["costo"]),
             ("Acordar un calendario de pago", f"A {dias} días. Es la que recomienda Bunker", o["calendario"]["constructora"], o["calendario"]["contratista"], o["calendario"]["costo"])]
    s = [f'<rect width="1600" height="900" fill="{FONDO}"/>',
         t(60, 92, "La obra termina con plata, pero se queda sin caja en el camino", 56, 700, extra=titulo),
         t(60, 142, f"Si la inmobiliaria paga a {EVENTO['dias_pago']} días, a la constructora le faltan {plata(-tarde['saldo_peor'])} millones en {tarde['mes_peor']}.", 28, color=SUAVE),
         t(60, 180, f"Si igual pudiera seguir, terminaría con {plata(tarde['saldo_final'])} millones en caja.", 28, color=SUAVE)]
    cols = (("Constructora", 800), ("Contratista eléctrico", 1160))
    s += [t(60, 268, "Qué puede hacer", 28, 600)] + [t(x, 268, n, 28, 600, ancla="middle") for n, x in cols] + [t(1540, 268, "Cuánto cuesta", 28, 600, ancla="end"),
          t(980, 304, "Caja en el peor mes", 24, color=SUAVE, ancla="middle")]
    alto, arriba = 122, 326
    for i, (nombre, detalle, c, k, costo) in enumerate(filas):
        y = arriba + i * alto
        ultima = i == len(filas) - 1
        s.append(f'<rect x="36" y="{y}" width="1528" height="{alto}" fill="{CON}" fill-opacity=".1"/>' if ultima else f'<path d="M60 {y + alto}H1540" stroke="{RAYA}" stroke-width="2"/>')
        s += [t(60, y + 54, nombre, 32, 600), t(60, y + 92, detalle, 24, color=SUAVE)]
        for (_, x), caja in zip(cols, (c, k)):
            v = caja["saldo_peor"]
            s += [t(x, y + 60, plata(v), 50, 700, SIN if v < 0 else CON, "middle", titulo),
                  t(x, y + 96, "Le falta caja" if v < 0 else "Alcanza justo" if round(v) == 0 else "Alcanza", 24, color=SUAVE, ancla="middle")]
        s += [t(1540, y + 60, "—" if costo is None else plata(costo), 50, 700, TINTA, "end", titulo)]
        if costo == 0:
            s.append(t(1540, y + 96, "Sin costo financiero", 24, color=SUAVE, ancla="end"))
    s.append(t(60, 868, "Millones de pesos. Edificio ficticio, con supuestos sin validar. El calendario depende de que la inmobiliaria acepte.", 25, color=SUAVE))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" font-family="B,Arial,sans-serif" role="img">'
            f"<title>El problema y el valor de cada salida</title><style>{grafico.fuentes()}</style>{''.join(s)}</svg>\n")


if __name__ == "__main__":
    DOC.write_text(documento(), encoding="utf-8")
    LAMINA.write_text(svg(), encoding="utf-8")
    png = grafico.imagen(LAMINA)
    print(DOC.relative_to(RAIZ), LAMINA.relative_to(RAIZ), png.relative_to(RAIZ) if png else "Sin PNG: falta Chrome", sep="\n")
