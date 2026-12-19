"""T68: quién es la empresa. Busca por RUT o nombre en la base del SII y mide cuánto pesa la obra en sus ventas.

La base no viene en el repositorio: es la tabla `empresas` de PostgreSQL (ver motor/README.md).
No predice quiebras. El SII publica un rango de ventas, no el monto: todo lo que sale de ahí es un rango.
"""
import re
import unicodedata

from macro import VARIABLES

# Rango de ventas anuales de cada tramo del SII, en UF. El 1 no informa ventas y el 13 no tiene techo.
TRAMOS = {1: None, 2: (0, 200), 3: (200, 600), 4: (600, 2400), 5: (2400, 5000), 6: (5000, 10000), 7: (10000, 25000),
          8: (25000, 50000), 9: (50000, 100000), 10: (100000, 200000), 11: (200000, 600000),
          12: (600000, 1000000), 13: (1000000, None)}
# Supuesto nuestro, sin validar con mentores: desde qué parte de las ventas de un año una obra pesa
PESO_ALTO, PESO_BAJO = 0.50, 0.25
CONTRATO = {"estado_pago", "retencion", "anticipo"}
CAMPOS = """rut, razon_social, segmento, tipo_proveedor, tamano, ventas_anuales, tramo_sii, trabajadores, region, comuna,
            actividad, inicio_actividades, lic_obras_ofertadas, lic_obras_ganadas, monto_adjudicado_clp"""
FUENTE = "SII, nómina pública de personas jurídicas 2025, y Mercado Público"


class SinBase(Exception):
    """La tabla de empresas no está cargada en esta base."""


def limpiar_rut(texto):
    """'76.991.882-5' o '769918825' -> '76991882-5'. ValueError si el dígito verificador no calza."""
    s = re.sub(r"[.\s-]", "", str(texto)).upper().lstrip("0")
    if not re.fullmatch(r"[0-9]{1,8}[0-9K]", s):
        raise ValueError("Escribe un RUT válido, por ejemplo 76.123.456-0")
    cuerpo, dv = s[:-1], s[-1]
    resto = 11 - sum(int(c) * (2 + i % 6) for i, c in enumerate(reversed(cuerpo))) % 11
    if dv != {11: "0", 10: "K"}.get(resto, str(resto)):
        raise ValueError("El RUT no es válido: revisa el dígito verificador")
    return f"{cuerpo}-{dv}"


def _exigir_base(con):
    if not con.execute("select to_regclass('empresas') as t").fetchone()["t"]:
        raise SinBase("La base de empresas no está cargada en este servidor")


def _ventas(tramo, uf):
    """Rango de ventas anuales en millones de pesos: (mínimo, máximo). None: sin dato o sin techo."""
    rango = TRAMOS.get(tramo)
    return (None, None) if not rango else tuple(None if x is None else round(x * uf / 1e6, 1) for x in rango)


def ficha(con, rut, uf=None):
    """Datos de una empresa, o LookupError si no está."""
    rut = limpiar_rut(rut)
    _exigir_base(con)
    f = con.execute(f"select {CAMPOS} from empresas where rut = %s", (rut,)).fetchone()
    if not f:
        raise LookupError(f"El RUT {rut} no está en la base. Solo trae personas jurídicas de la construcción")
    f = dict(f)
    adjudicado = f.pop("monto_adjudicado_clp")
    desde, hasta = _ventas(f["tramo_sii"], uf or VARIABLES["uf"]["valor_hoy"])
    return {**f, "adjudicado_mercado_publico": None if adjudicado is None else round(float(adjudicado) / 1e6, 1),
            "ventas_desde": desde, "ventas_hasta": hasta, "unidad": "millones de pesos", "fuente": FUENTE}


def _plano(texto):
    s = unicodedata.normalize("NFD", texto)
    return "".join(c for c in s if unicodedata.category(c) != "Mn").upper().strip()


def buscar(con, texto, limite=10):
    """Por RUT o por palabras del nombre, en cualquier orden. Primero las constructoras y las más grandes."""
    try:
        rut = limpiar_rut(texto)
    except ValueError:
        rut = None
    palabras = re.findall(r"[A-Z0-9]+", _plano(texto))
    if not rut and sum(map(len, palabras)) < 3:
        raise ValueError("Escribe al menos 3 letras del nombre, o el RUT completo")
    _exigir_base(con)
    filtro, datos = ("rut = %s", [rut]) if rut else (
        " and ".join(["translate(upper(razon_social), 'ÁÉÍÓÚÜÑ', 'AEIOUUN') like %s"] * len(palabras)),
        [f"%{p}%" for p in palabras])
    return con.execute("select rut, razon_social, segmento, tamano, ventas_anuales, trabajadores, region, comuna "
                       f"from empresas where {filtro} order by (segmento = 'Constructora') desc, tramo_sii desc, "
                       "razon_social, rut limit %s", (*datos, limite)).fetchall()


def cobro_anual(p):
    """Lo más que la obra cobra en 12 meses seguidos, en millones de pesos."""
    meses = {}
    for x in p["partidas"]:
        if x["sentido"] == "ingreso" and x["tipo"] in CONTRATO:
            for m, c in x["flujo"].items():
                meses[m] = meses.get(m, 0) + (c["proyectado"] if c.get("real") is None else c["real"])
    if not meses:
        raise ValueError("La obra no tiene cobros de contrato: solo se puede medir en una constructora o contratista")
    return round(max(sum(v for m, v in meses.items() if i <= m < i + 12) for i in meses), 1)


def peso_obra(f, p):
    """Qué parte de las ventas de un año de la empresa es esta obra. Ocupa todo el rango, no un punto medio."""
    cobro, desde, hasta = cobro_anual(p), f["ventas_desde"], f["ventas_hasta"]
    if desde is None:
        return {"nivel": "sin_dato", "cobro_12_meses": cobro, "parte_desde": None, "parte_hasta": None,
                "mensaje": "La empresa no informa ventas en el SII: no se puede medir cuánto pesa la obra."}
    menos = cobro / hasta if hasta else 0  # sin techo de ventas, la obra podría pesar casi nada
    mas = cobro / desde if desde else None
    nivel = "alto" if menos >= PESO_ALTO else "bajo" if mas is not None and mas < PESO_BAJO else "medio"
    pct = lambda x: f"{x * 100:.0f} %"  # noqa: E731
    if menos >= 1:
        dice = "Esta obra cobra en 12 meses más que todo lo que la empresa vende en un año, según su tramo del SII."
    elif not hasta:
        dice = f"Esta obra pesa a lo más {pct(mas)} de lo que la empresa vende en un año."
    elif mas is None:
        dice = f"Esta obra pesa al menos {pct(menos)} de lo que la empresa vende en un año."
    else:
        dice = f"Esta obra pesa entre {pct(menos)} y {pct(mas)} de lo que la empresa vende en un año."
    if nivel == "alto":
        dice += " Si este cobro se atrasa, hay pocas ventas de otras obras para cubrirlo."
    return {"nivel": nivel, "cobro_12_meses": cobro, "parte_desde": round(menos, 3),
            "parte_hasta": None if mas is None else round(mas, 3), "mensaje": dice}


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
    import datos
    with datos.conectar() as con:
        for e in buscar(con, " ".join(sys.argv[1:]) or "constructora"):
            print(f"{e['rut']:<11} {e['razon_social'][:45]:<45} {e['tamano']:<10} {e['ventas_anuales'] or 'sin ventas'}")
