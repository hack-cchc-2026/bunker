"""Control de calidad de los datos. Ningún valor llega al cálculo sin pasar por aquí. Sin IA, sin librerías.

  leer -> revisar (rango, frescura, salto, segunda fuente) -> válido | dudoso | vencido | sin_dato -> historia

Un dato dudoso queda en cuarentena: se sigue usando el último válido hasta que una persona lo acepte.
La historia solo crece: guarda qué se sabía y cuándo, para poder repetir una decisión pasada.
"""
import html
import http.client
import json
import math
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REGISTRO = json.loads((AQUI / "indicadores.json").read_text(encoding="utf-8"))
IND = {i["id"]: i for i in REGISTRO["indicadores"]}
FALLAS = (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration, AttributeError, http.client.HTTPException)


def _bajar(url, espera=8):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; monitor-indicadores)"})
    with urllib.request.urlopen(pedido, timeout=espera) as r:
        return r.read()


def _json(url):
    return json.loads(_bajar(url))


MESES = {m: n for n, m in enumerate("ene feb mar abr may jun jul ago sep oct nov dic".split(), 1)}


def _fecha_bcch(texto):
    """«18.Dic.2026» o «Nov.2026» (se toma el último día del mes)."""
    *dia, mes, ano = texto.strip().split(".")
    m, a = MESES[mes.lower()[:3]], int(ano)
    return date(a, m, int(dia[0])) if dia else date(a + m // 12, m % 12 + 1, 1) - timedelta(days=1)


def tabla_bcch(pagina, serie):
    """[(fecha, valor)] de una serie en un cuadro web del Banco Central. No es una API: si cambian la página, falla y se usa lo último válido."""
    cab = [re.sub("<.*?>", "", x).strip() for x in re.findall(r"<th[^>]*>(.*?)</th>", pagina, re.S)]
    fechas = [_fecha_bcch(x) for x in cab if re.fullmatch(r"(\d\d\.)?[A-Z][a-z]{2}\.\d{4}", x)]
    fila = next(f for f in re.findall(r"<tr.*?</tr>", pagina, re.S) if f'data-serie="{serie}"' in f)
    celdas = [re.sub("<.*?>", "", x).strip() for x in re.findall(r'<td class="ar col">(.*?)</td>', fila, re.S)]
    if not fechas or len(fechas) != len(celdas):
        raise ValueError("Las columnas no calzan con las fechas")
    num = lambda x: float(x.replace(".", "").replace(",", "."))
    return [(f, num(c)) for f, c in zip(fechas, celdas) if re.fullmatch(r"-?[\d.]+(,\d+)?", c)]


def _bcch(codigo):
    ruta, serie = codigo
    pagina = _bajar("https://si3.bcentral.cl/Siete/ES/Siete/Cuadro/" + ruta, 20).decode("utf-8")
    f, v = max(x for x in tabla_bcch(pagina, serie) if x[0] <= date.today())  # publica la UF y el dólar por adelantado
    return v, f.isoformat()


def _bcch_mes(codigo):
    """Igual que _bcch, para encuestas: el cuadro dice solo el mes, y la de este mes ya se puede usar."""
    ruta, serie = codigo
    hoy = date.today()
    f, v = max(x for x in tabla_bcch(_bajar("https://si3.bcentral.cl/Siete/ES/Siete/Cuadro/" + ruta, 20).decode("utf-8"), serie)
               if (x[0].year, x[0].month) <= (hoy.year, hoy.month))
    return v, min(f, hoy).isoformat()


def tabla_diaria(pagina, ano):
    """[(fecha, valor)] de la tabla día por mes de «Indicadores diarios» del Banco Central."""
    salida = []
    for fila, mes, texto in re.findall(r'id="gr_ctl(\d\d)_([A-Z][a-z]+)"[^>]*>([^<]*)<', pagina):
        if mes.lower()[:3] in MESES and re.fullmatch(r"[\d.]+(,\d+)?", texto.strip()):
            salida.append((date(ano, MESES[mes.lower()[:3]], int(fila) - 1), float(texto.strip().replace(".", "").replace(",", "."))))
    return salida


def _bcch_diario(codigo):
    base = "https://si3.bcentral.cl/indicadoressiete/secure/"
    inicio = _bajar(base + "IndicadoresDiarios.aspx", 20).decode("utf-8", "replace")
    enlace = html.unescape(re.search(rf'href="(Serie\.aspx\?gcode={codigo}&[^"]+)"', inicio)[1])
    hoy = date.today()
    f, v = max(x for x in tabla_diaria(_bajar(base + enlace, 20).decode("utf-8", "replace"), hoy.year) if x[0] <= hoy)
    return v, f.isoformat()


def _mindicador(codigo):
    x = _json(f"https://mindicador.cl/api/{codigo}")["serie"][0]
    return x["valor"], x["fecha"][:10]


def _uf_12m(_):
    """Inflación en 12 meses a partir de la UF, que la sigue con cerca de un mes de rezago."""
    x = _json("https://mindicador.cl/api/uf")["serie"][0]
    a, m, d = x["fecha"][:10].split("-")
    antes = _json(f"https://mindicador.cl/api/uf/{min(int(d), 28):02d}-{m}-{int(a) - 1}")["serie"][0]
    return round((x["valor"] / antes["valor"] - 1) * 100, 2), x["fecha"][:10]


def _usgs(_):
    """Magnitud máxima en Chile continental y su costa en 7 días; 0 si no hubo sobre 4,5."""
    hoy = datetime.now(timezone.utc).date()
    x = _json("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&orderby=magnitude&limit=1&minmagnitude=4.5"
              f"&starttime={hoy - timedelta(days=7)}&minlatitude=-56&maxlatitude=-17&minlongitude=-76&maxlongitude=-68")["features"]
    return (x[0]["properties"]["mag"] if x else 0), date.today().isoformat()


LECTORES = {"bcch": _bcch, "bcch_mes": _bcch_mes, "bcch_diario": _bcch_diario, "mindicador": _mindicador, "uf_12m": _uf_12m, "usgs": _usgs}


def leer(i, cual="lector"):
    """(valor, fecha del dato) desde la fuente, o None si no responde o no se lee por máquina."""
    lector = i.get(cual)
    if not lector:
        return None
    try:
        return LECTORES[lector["tipo"]](lector.get("codigo"))
    except FALLAS:
        return None


def revisar(i, valor, fecha, hoy=None, anterior=None, segunda=None):
    """Estado del dato y por qué. `anterior`: último valor válido. `segunda`: valor de otra fuente."""
    hoy = hoy or date.today()
    if valor is None:
        return "sin_dato", ["la fuente no respondió o el dato no se ha cargado"]
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        return "dudoso", ["no es un número"]
    try:
        dias = (hoy - date.fromisoformat(fecha)).days
    except (TypeError, ValueError):
        return "dudoso", ["no trae una fecha legible"]
    u, motivos = i["unidad"], []
    bajo, alto = i["rango"]
    if not bajo <= valor <= alto:
        motivos.append(f"{valor:g} {u} está fuera de lo posible ({bajo:g} a {alto:g})")
    if dias < 0:
        motivos.append(f"tiene fecha futura ({fecha})")
    salto = i.get("salto_max")
    if anterior is not None and salto:
        s = abs(valor - anterior) if i.get("salto_en") == "unidades" else abs(valor / anterior - 1) * 100 if anterior else math.inf
        if s > salto:
            motivos.append(f"saltó de {anterior:g} a {valor:g}; el máximo normal es {salto:g} {u if i.get('salto_en') == 'unidades' else '%'}")
    if segunda is not None:
        tol = i.get("tolerancia") or {"valor": 2, "en": "%"}
        dif = abs(valor - segunda) if tol["en"] == "unidades" else abs(valor - segunda) / max(abs(segunda), 1e-9) * 100
        if dif > tol["valor"]:
            motivos.append(f"otra fuente dice {segunda:g}")
    if motivos:
        return "dudoso", motivos
    if dias > i["max_dias"]:
        return "vencido", [f"el dato tiene {dias} días y sirve por {i['max_dias']}"]
    return "valido", []


class Historia:
    """Registro que solo crece, una línea por lectura o decisión."""

    def __init__(self, ruta):
        self.ruta = Path(ruta)

    def filas(self):
        return [json.loads(x) for x in self.ruta.read_text(encoding="utf-8").splitlines() if x] if self.ruta.exists() else []

    def ultimo_valido(self, variable, cuando=None):
        """Lo último que se podía usar. Con `cuando` (ISO, UTC), lo que se sabía en ese momento."""
        f = [x for x in self.filas() if x["variable"] == variable and x["estado"] == "valido" and (cuando is None or x["leido"] <= cuando)]
        return f[-1] if f else None

    def agregar(self, **fila):
        fila = {"leido": datetime.now(timezone.utc).isoformat(timespec="microseconds"), **fila}
        with self.ruta.open("a", encoding="utf-8") as f:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
        return fila


def registrar(h, variable, valor, fecha, hoy=None, segunda=None, fuente=None):
    """Revisa un valor, venga de una fuente o de la empresa, y lo guarda con su estado."""
    i, previo = IND[variable], h.ultimo_valido(variable)
    estado, motivos = revisar(i, valor, fecha, hoy, previo and previo["valor"], segunda)
    return h.agregar(variable=variable, valor=valor, fecha=fecha, fuente=fuente or i["fuente"], estado=estado, motivos=motivos)


def aceptar(h, variable, persona, motivo):
    """Una persona saca de cuarentena el último dato dudoso. Queda quién y por qué."""
    if not persona.strip() or not motivo.strip():
        raise ValueError("Falta quién acepta o por qué")
    f = [x for x in h.filas() if x["variable"] == variable]
    if not f or f[-1]["estado"] != "dudoso":
        raise LookupError(f"{variable} no tiene un dato dudoso pendiente")
    x = f[-1]
    if isinstance(x["valor"], bool) or not isinstance(x["valor"], (int, float)) or not math.isfinite(x["valor"]):
        raise ValueError("No se puede aceptar algo que no es un número")
    return h.agregar(**{k: x[k] for k in ("variable", "valor", "fecha", "fuente")}, estado="valido", motivos=x["motivos"], acepta=persona, porque=motivo)


def usar(h, variable, hoy=None):
    """El valor que entra al cálculo, con su advertencia si no es del día o hay otro en cuarentena."""
    hoy, i = hoy or date.today(), IND[variable]
    v = h.ultimo_valido(variable)
    f = [x for x in h.filas() if x["variable"] == variable]
    aviso = None
    if f and f[-1]["estado"] == "dudoso":
        aviso = "en cuarentena: " + "; ".join(f[-1]["motivos"])
    elif v and (hoy - date.fromisoformat(v["fecha"])).days > i["max_dias"]:
        aviso = f"vencido: es del {v['fecha']}"
    elif not v:
        aviso = "sin dato"
    return {"variable": variable, "valor": v and v["valor"], "fecha": v and v["fecha"], "aviso": aviso}


def poner_al_dia(h, agente=None, hoy=None):
    """Lee todas las fuentes automáticas. Si una falla, usa el respaldo; si fallan las dos, sigue con lo último válido."""
    usar_ = [i for i in IND.values() if i.get("lector") and agente in (None, i["agente"])]
    with ThreadPoolExecutor(8) as hilos:
        primeras, segundas = hilos.map(leer, usar_), hilos.map(lambda i: leer(i, "respaldo"), usar_)
        lecturas = list(zip(usar_, primeras, segundas))
    out = []
    for i, uno, dos in lecturas:
        valor, fecha = uno or dos or (None, None)
        fuente = i["fuente"] if uno or not dos else f"respaldo: {i['respaldo']['tipo']}"
        out.append(registrar(h, i["id"], valor, fecha, hoy, segunda=dos[0] if uno and dos else None, fuente=fuente))
    return out


def expectativas(hoy=None):
    """Lo que esperan los expertos, según el Banco Central. Es referencia: no entra sola al cálculo ni genera avisos."""
    salida = []
    for i in REGISTRO["expectativas"]:
        valor, fecha = leer(i) or (None, None)
        estado, motivos = revisar(i, valor, fecha, hoy)
        salida.append({**{k: i[k] for k in ("id", "nombre", "unidad", "parametro", "fuente")}, "valor": valor, "fecha": fecha, "estado": estado, "motivos": motivos})
    return salida


if __name__ == "__main__":  # estado de cada fuente, ahora. No guarda nada
    for i in IND.values():
        if not i.get("lector"):
            continue
        uno, dos = leer(i), leer(i, "respaldo")
        valor, fecha = uno or dos or (None, None)
        estado, motivos = revisar(i, valor, fecha, segunda=dos[0] if uno and dos else None)
        print(f"{i['nombre']:<34}{valor if valor is not None else '-':>9} {i['unidad']:<20}{fecha or '-':<12}{estado:<9}"
              f"{'respaldo OK' if dos else 'respaldo caído' if i.get('respaldo') else 'sin respaldo'}  {'; '.join(motivos)}")
    print("\nLo que esperan los expertos (referencia):")
    for x in expectativas():
        print(f"{x['nombre']:<34}{x['valor'] if x['valor'] is not None else '-':>9} {x['unidad']:<20}{x['fecha'] or '-':<12}{x['estado']}")
    print("\nA mano:", ", ".join(i["nombre"] for i in IND.values() if not i.get("lector")))
