"""Carga una obra desde una planilla Excel y exporta una obra a ese mismo formato. Solo reglas, sin IA.

  python planilla.py plantilla ARCHIVO.xlsx      planilla con las partidas típicas, para llenar
  python planilla.py exportar OBRA ARCHIVO.xlsx  una obra que ya está en Bunker
  python planilla.py revisar ARCHIVO.xlsx        muestra qué entendió y qué falta; no guarda
  python planilla.py cargar ARCHIVO.xlsx         la crea como obra nueva; nunca pisa una que existe

Tres hojas: «Obra», «Proyectado» (todos los meses) y «Real» (solo los meses cerrados).
Una celda vacía es un error, no un cero: si en un mes no hay plata, se escribe 0.
"""
import io
import re
import sys
import unicodedata
import zipfile
from datetime import date

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import cierre
import datos
from aprobacion import Conflicto

TIPOS = {
    "estado_pago": "Estado de pago", "ventas": "Ventas", "retencion": "Retención", "credito": "Crédito", "aporte": "Aporte de socios",
    "materiales": "Materiales", "mano_obra": "Mano de obra", "subcontratos": "Subcontratos", "gastos_generales": "Gastos generales",
    "gastos_financieros": "Gastos financieros", "iva": "IVA", "multa": "Multa", "construccion": "Construcción", "terreno": "Terreno",
    "proyectistas": "Proyectistas", "publicidad": "Publicidad"}
ROLES, SENTIDOS = ("inmobiliaria", "constructora", "contratista"), ("ingreso", "egreso")
CAMPOS = ("Nombre", "Rol", "Último mes cerrado", "Caja inicial", "Nota")
FIJAS = ("Partida", "Tipo", "Ingreso o egreso")
MAX_BYTES, MAX_FILAS, MAX_MESES, MAX_MONTO, MIN_MONTO = 2_000_000, 300, 120, 1e9, 1e-6  # el mínimo es un peso
# La planilla más grande que se acepta pesa 3,2 MB abierta. Un archivo chico puede abrirse enorme y agotar la memoria.
MAX_ABIERTO, MAX_ESTILOS = 8_000_000, 1_000_000
ERRORES_EXCEL = {"#REF!", "#N/A", "#VALUE!", "#NAME?", "#DIV/0!", "#NUM!", "#NULL!"}
MUCHO = 100_000  # millones de pesos en un mes: casi siempre es una planilla escrita en pesos
TIPICAS = (("Estados de pago", "estado_pago", "ingreso"), ("Devolución de retención", "retencion", "ingreso"),
           ("Materiales", "materiales", "egreso"), ("Sueldos", "mano_obra", "egreso"), ("Subcontratos", "subcontratos", "egreso"),
           ("Gastos generales", "gastos_generales", "egreso"), ("IVA", "iva", "egreso"))
AYUDA = (
    "Cómo llenar esta planilla", "",
    "1. Montos en millones de pesos y siempre positivos. El signo lo da la columna «Ingreso o egreso».",
    "2. En «Proyectado», una fila por partida y una columna por mes, sin saltarse meses.",
    "3. Si en un mes no hay plata, escribe 0. Una celda vacía se toma como un dato que falta.",
    "4. En «Real» van las mismas partidas, solo con los meses ya cerrados.",
    "5. «Último mes cerrado» es un mes, como 2026-11, o la palabra «ninguno» si la obra aún no parte.",
    "6. Bunker muestra qué entendió antes de guardar. Nunca reemplaza una obra que ya existe.")


def _simple(t):
    """Sin tildes, mayúsculas ni signos: para comparar lo que escribió una persona."""
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", t))


POR_TIPO = {_simple(x): k for k, v in TIPOS.items() for x in (k, v)}


def _id_partida(nombre, sentido):  # igual que modelo/exportar.py
    return "".join(c if c.isalnum() else "_" for c in nombre.lower()) + ("_in" if sentido == "ingreso" else "_out")


def _mes(v):
    """Primer día del mes, o None si no se entiende o no es de este siglo."""
    if isinstance(v, date):  # incluye datetime
        return date(v.year, v.month, 1) if 2000 <= v.year <= 2100 else None
    m = re.fullmatch(r"\s*(\d{4})-(\d{1,2})(?:-\d{1,2})?\s*", str(v or ""))
    return date(int(m[1]), int(m[2]), 1) if m and 1 <= int(m[2]) <= 12 and 2000 <= int(m[1]) <= 2100 else None


def _vacio(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _sumar(inicio, n):
    n += inicio.year * 12 + inicio.month - 1
    return date(n // 12, n % 12 + 1, 1)


def _meses_entre(a, b):
    return (b.year - a.year) * 12 + b.month - a.month


# --- Escribir ---
def _hoja(wb, titulo, cab, filas):
    h = wb.create_sheet(titulo)
    h.append(cab)
    for f in filas:
        h.append([f"'{x}" if isinstance(x, str) and x[:1] == "=" else x for x in f])  # un nombre no puede ser una fórmula
    for c in h[1]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E4A"), Alignment(vertical="center")
        if isinstance(c.value, date):
            c.number_format = "yyyy-mm"
    h.column_dimensions["A"].width = 34
    return h


def _lista(h, rango, opciones):
    v = DataValidation(type="list", formula1=f'"{",".join(opciones)}"', allow_blank=True)
    h.add_data_validation(v)
    v.add(rango)


def _libro(obra, proyectado, real, meses, cerrados):
    wb = Workbook()
    wb.remove(wb.active)
    ayuda = wb.create_sheet("Ayuda")
    for t in AYUDA:
        ayuda.append([t])
    ayuda["A1"].font, ayuda.column_dimensions["A"].width = Font(bold=True, size=14), 110
    h = _hoja(wb, "Obra", ["Dato", "Valor"], obra)
    h.column_dimensions["B"].width = 60
    _lista(h, "B3", ROLES)
    if isinstance(h["B4"].value, date):
        h["B4"].number_format = "yyyy-mm"
    for titulo, filas, ms in (("Proyectado", proyectado, meses), ("Real", real, meses[:cerrados])):
        h = _hoja(wb, titulo, [*FIJAS, *ms], filas)
        h.freeze_panes = "D2"
        h.column_dimensions["B"].width = h.column_dimensions["C"].width = 20
        _lista(h, f"B2:B{MAX_FILAS}", TIPOS.values())
        _lista(h, f"C2:C{MAX_FILAS}", SENTIDOS)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def exportar(p):
    """Una obra en el formato de datos.leer → bytes de Excel."""
    fin = max((m for x in p["partidas"] for m in x["flujo"]), default=1)
    inicio, n = _mes(p["mes_inicio"]), p["mes_actual"]
    meses = [_sumar(inicio, i) for i in range(max(fin, n))]
    fijas = lambda x: [x["nombre"], TIPOS.get(x["tipo"], x["tipo"]), x["sentido"]]
    valor = lambda x, m, k: (x["flujo"].get(m) or {}).get(k) or 0
    return _libro(
        list(zip(CAMPOS, (p["nombre"], p["rol"], meses[n - 1] if n else "ninguno", p["caja_inicial"], p.get("nota") or ""))),
        [fijas(x) + [valor(x, m, "proyectado") for m in range(1, len(meses) + 1)] for x in p["partidas"]],
        [fijas(x) + [valor(x, m, "real") for m in range(1, n + 1)] for x in p["partidas"]], meses, n)


def plantilla(inicio=None, meses=12):
    """Planilla con las partidas típicas de una constructora y los montos por llenar."""
    inicio = (inicio or date.today()).replace(day=1)
    filas = [[n, TIPOS[t], s] for n, t, s in TIPICAS]
    return _libro(list(zip(CAMPOS, (None, "constructora", "ninguno", None, None))), filas, [], [_sumar(inicio, i) for i in range(meses)], 0)


# --- Leer ---
class _Lector:
    def __init__(self):
        self.errores = []

    def error(self, hoja, donde, mensaje):
        self.errores.append({"hoja": hoja, "celda": donde, "mensaje": mensaje})

    def numero(self, hoja, donde, v, que, negativo=False):
        if _vacio(v):
            return self.error(hoja, donde, f"{que}: está vacío. Si no hay plata, escribe 0. Si hay una fórmula, guarda el archivo en Excel antes de subirlo")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:  # v != v: NaN
            return self.error(hoja, donde, f"{que}: «{str(v)[:40]}» no es un número")
        if v < 0 and not negativo:
            return self.error(hoja, donde, f"{que}: el monto es negativo. Escríbelo positivo: el signo lo da «Ingreso o egreso»")
        if abs(v) > MAX_MONTO:
            return self.error(hoja, donde, f"{que}: el monto es demasiado grande. Va en millones de pesos")
        if 0 < abs(v) < MIN_MONTO:
            return self.error(hoja, donde, f"{que}: es menos de un peso. Va en millones de pesos")
        return float(v)

    def tabla(self, hoja, filas):
        """(meses, {(id): (partida, {mes: monto}, fila)}) de «Proyectado» o «Real»."""
        cab = filas[0] if filas else ()
        for i, c in enumerate(FIJAS):
            if _simple(cab[i] if i < len(cab) else "") != _simple(c):
                self.error(hoja, f"{get_column_letter(i + 1)}1", f"Aquí va el título «{c}»")
                return [], {}
        ancho = max((i + 1 for f in filas for i, v in enumerate(f) if v is not None), default=3)
        meses = []
        for i in range(3, ancho):
            m, donde = _mes(cab[i] if i < len(cab) else None), f"{get_column_letter(i + 1)}1"
            if not m:
                self.error(hoja, donde, "Aquí va un mes, como 2026-12")
                return [], {}
            if meses and m != _sumar(meses[0], len(meses)):
                self.error(hoja, donde, f"Los meses van seguidos: aquí corresponde {_sumar(meses[0], len(meses)):%Y-%m} y dice {m:%Y-%m}")
                return [], {}
            meses.append(m)
        if len(meses) > MAX_MESES:
            self.error(hoja, f"{get_column_letter(MAX_MESES + 4)}1", f"Hay más de {MAX_MESES} meses")
            return [], {}
        salida = {}
        for n, f in enumerate(filas[1:], 2):
            f = [*f, *[None] * (ancho - len(f))]
            if all(map(_vacio, f)):
                continue
            if len(salida) >= MAX_FILAS:
                self.error(hoja, f"A{n}", f"Hay más de {MAX_FILAS} partidas")
                break
            nombre, tipo, sentido = " ".join(str(f[0] or "").split()), POR_TIPO.get(_simple(f[1])), _simple(f[2])
            if not nombre or len(nombre) > 120:
                self.error(hoja, f"A{n}", "Falta el nombre de la partida" if not nombre else "El nombre es demasiado largo")
            elif nombre.upper() in ERRORES_EXCEL:
                self.error(hoja, f"A{n}", f"El nombre tiene un error de Excel: {nombre}")
            if not tipo:
                self.error(hoja, f"B{n}", f"Tipo «{str(f[1] or '')[:40]}» no existe. Usa uno de: {', '.join(TIPOS.values())}")
            if sentido not in SENTIDOS:
                self.error(hoja, f"C{n}", "Escribe «ingreso» o «egreso»")
            montos = {i: self.numero(hoja, f"{get_column_letter(i + 3)}{n}", f[i + 2], f"{nombre or 'Partida'}, {m:%Y-%m}") for i, m in enumerate(meses, 1)}
            if not (nombre and tipo and sentido in SENTIDOS):
                continue
            id = _id_partida(nombre, sentido)
            if id in salida:
                self.error(hoja, f"A{n}", f"«{nombre}» ({sentido}) ya está en la fila {salida[id][2]}")
                continue
            salida[id] = ({"id": id, "nombre": nombre, "sentido": sentido, "tipo": tipo}, montos, n)
        return meses, salida


HOJAS = ("Obra", "Proyectado", "Real")


class _NoSirve(ValueError):
    """Un motivo que ya se entiende: llega tal cual a quien subió el archivo, con su hoja y su celda si las hay."""
    def __init__(self, mensaje, hoja="", celda=""):
        super().__init__(mensaje)
        self.hoja, self.celda = hoja, celda


def _filas(titulo, hoja):
    """Las filas dentro del límite. Si hay algo escrito más allá es un error: no se ignora un dato en silencio."""
    hoja.reset_dimensions()  # el tamaño que declara el archivo puede ser falso
    alto, ancho, salida = MAX_FILAS * 2, MAX_MESES + 4, []
    for n, f in enumerate(hoja.iter_rows(min_row=1, values_only=True), 1):
        for i, v in enumerate(f, 1):
            if (n > alto or i > ancho) and not _vacio(v):
                raise _NoSirve(f"Hay datos fuera del límite de {MAX_FILAS} partidas y {MAX_MESES} meses. Bórralos o muévelos", titulo, f"{get_column_letter(i)}{n}")
        if n <= alto:
            salida.append(tuple(f[:ancho]))
    return salida


def _abrir(contenido):
    if len(contenido) > MAX_BYTES:
        raise _NoSirve("El archivo pesa más de 2 MB")
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_ABIERTO or any(
                    i.file_size > MAX_ESTILOS for i in z.infolist() if i.filename.lower().endswith("styles.xml")):
                raise _NoSirve("El archivo es demasiado grande al abrirlo")
        wb = load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
        hojas = {}
        for h in wb.worksheets:
            hojas.setdefault(_simple(h.title), []).append(h)
        for t in HOJAS:
            if len(hojas.get(_simple(t), ())) > 1:
                raise _NoSirve(f"Hay más de una hoja «{t}». Deja solo una")
        return {t: _filas(t, hojas[_simple(t)][0]) if _simple(t) in hojas else None for t in HOJAS}
    except _NoSirve:
        raise
    except ValueError as e:
        raise ValueError("No se pudo leer la planilla. Guárdala de nuevo como .xlsx") from e
    except Exception as e:  # archivo que no es Excel, dañado o con clave
        raise ValueError("No es una planilla Excel (.xlsx) que se pueda leer") from e


def leer(contenido, empresa=None):
    """(obra, errores, avisos). Con errores, la obra es None: nunca se entrega una obra a medias.

    Con empresa, el id parte con ella: dos empresas pueden usar el mismo nombre sin enterarse una de la otra.
    """
    L, avisos = _Lector(), []
    try:
        hojas = _abrir(contenido)
    except ValueError as e:
        L.error(getattr(e, "hoja", ""), getattr(e, "celda", ""), str(e))
        return None, L.errores, avisos
    for t, filas in hojas.items():
        if filas is None:
            L.error(t, "", f"Falta la hoja «{t}». Parte de la plantilla")
    if L.errores:
        return None, L.errores, avisos

    ficha = {}
    for n, f in enumerate(hojas["Obra"], 1):
        if f and _simple(f[0]) in map(_simple, CAMPOS):
            if _simple(f[0]) in ficha:
                L.error("Obra", f"A{n}", f"«{f[0]}» está repetido")
            ficha[_simple(f[0])] = (f[1] if len(f) > 1 else None, f"B{n}")
    dato = lambda c: ficha.get(_simple(c), (None, ""))
    for c in CAMPOS[:4]:
        if _simple(c) not in ficha:
            L.error("Obra", "", f"Falta la fila «{c}»")
    nombre, rol, nota = " ".join(str(dato("Nombre")[0] or "").split()), _simple(dato("Rol")[0]), str(dato("Nota")[0] or "").strip()
    if nombre.upper() in ERRORES_EXCEL:
        L.error("Obra", dato("Nombre")[1], f"El nombre tiene un error de Excel: {nombre}")
    elif not _simple(nombre) or len(nombre) > 80:
        L.error("Obra", dato("Nombre")[1], "Escribe el nombre de la obra, de hasta 80 letras")
    if rol not in ROLES:
        L.error("Obra", dato("Rol")[1], f"El rol debe ser uno de: {', '.join(ROLES)}")
    caja = L.numero("Obra", dato("Caja inicial")[1], dato("Caja inicial")[0], "Caja inicial", negativo=True)

    meses, proyectado = L.tabla("Proyectado", hojas["Proyectado"])
    if not L.errores and not meses:
        L.error("Proyectado", "D1", "Falta al menos un mes")
    if not L.errores and not proyectado:
        L.error("Proyectado", "A2", "Falta al menos una partida")
    valor, donde = dato("Último mes cerrado")
    ultimo, cerrados = _mes(valor), 0
    if _simple(valor) != "ninguno":
        if not ultimo:
            L.error("Obra", donde, "Escribe el último mes cerrado, como 2026-11, o «ninguno»")
        elif meses:
            cerrados = _meses_entre(meses[0], ultimo) + 1
            if not 1 <= cerrados <= len(meses):
                L.error("Obra", donde, f"{ultimo:%Y-%m} no está entre los meses de «Proyectado»")
                cerrados = 0
    real = {}
    if cerrados:
        meses_real, real = L.tabla("Real", hojas["Real"])
        if meses_real and meses_real != meses[:cerrados]:
            L.error("Real", "D1", f"Deben estar los meses cerrados, de {meses[0]:%Y-%m} a {ultimo:%Y-%m}, y ninguno más")
        elif not meses_real and not L.errores:
            L.error("Real", "D1", "Faltan los meses cerrados")
        for id, (x, _, n) in proyectado.items():
            if id not in real:
                L.error("Real", "", f"Falta la partida «{x['nombre']}» ({x['sentido']})")
            elif real[id][0]["tipo"] != x["tipo"]:
                L.error("Real", f"B{real[id][2]}", f"«{x['nombre']}» tiene otro tipo en «Proyectado»")
        for id, (x, _, n) in real.items():
            if id not in proyectado:
                L.error("Real", f"A{n}", f"«{x['nombre']}» ({x['sentido']}) no está en «Proyectado»")
    elif any(v is not None for f in hojas["Real"][1:] for v in f[3:]):
        if not L.errores:
            L.error("Real", "", "Hay montos reales, pero «Último mes cerrado» dice «ninguno»")
    for id, (x, montos, n) in proyectado.items():
        if None not in montos.values() and not any(montos.values()) and not any((real.get(id) or (0, {}))[1].values()):
            L.error("Proyectado", f"A{n}", f"«{x['nombre']}» está en 0 todos los meses: complétala o borra la fila")
    if L.errores:
        return None, L.errores, avisos

    grande = max(v for _, montos, _ in [*proyectado.values(), *real.values()] for v in montos.values())
    if max(grande, abs(caja)) >= MUCHO:
        avisos.append(f"Hay montos de {max(grande, abs(caja)):,.0f} millones. ¿La planilla está en pesos? Va en millones.".replace(",", "."))
    if len(nota) > 500:
        avisos.append("La nota se corta en 500 letras.")
    if cerrados == len(meses):
        avisos.append("Todos los meses están cerrados: no queda nada que proyectar.")
    for s in SENTIDOS:
        if not any(x["sentido"] == s for x, _, _ in proyectado.values()):
            avisos.append(f"No hay ninguna partida de {s}.")
    obra = {"id": f"{f'{empresa}--' if empresa else ''}{_simple(nombre).replace(' ', '-')}-{rol}", "empresa": empresa, "nombre": nombre, "rol": rol, "mes_inicio": meses[0].isoformat(),
            "mes_actual": cerrados, "caja_inicial": caja, "nota": nota[:500] or "Cargada desde una planilla.", "supuestos": [], "partidas": []}
    for id, (x, montos, _) in proyectado.items():
        r = real[id][1] if real else {}
        # El último mes se guarda siempre, aunque sea 0: si no, la obra parecería terminar antes.
        obra["partidas"].append({**x, "flujo": [{"mes": m, "proyectado": v, "real": r.get(m)} for m, v in montos.items()
                                                if v or r.get(m) or m == len(meses)]})
    return obra, [], avisos


def revisar(contenido, empresa=None):
    """Qué entendió, qué falta y cómo queda la caja. No guarda."""
    obra, errores, avisos = leer(contenido, empresa)
    if not obra:
        return {"lista": False, "errores": errores, "avisos": avisos, "obra": None, "partidas": [], "caja": None}
    en_dict = {**obra, "partidas": [{**x, "flujo": {c["mes"]: c for c in x["flujo"]}} for x in obra["partidas"]]}
    total = lambda x: round(sum(cierre.monto(c) for c in x["flujo"].values()), 1)
    with datos.conectar() as con:
        if _existe(con, obra["id"]):
            errores = [{"hoja": "Obra", "celda": "", "mensaje": f"Ya existe la obra {obra['id']}. Cambia el nombre: Bunker no reemplaza una obra"}]
    ultimo = _sumar(_mes(obra["mes_inicio"]), max(m for x in en_dict["partidas"] for m in x["flujo"]) - 1)
    return {"lista": not errores, "errores": errores, "avisos": avisos,
            "obra": {k: obra[k] for k in ("id", "nombre", "rol", "mes_inicio", "mes_actual", "caja_inicial", "nota")} | {"mes_final": ultimo.isoformat()},
            "partidas": [{k: x[k] for k in ("id", "nombre", "sentido", "tipo")} | {"total": total(x)} for x in en_dict["partidas"]],
            "caja": cierre.indicadores(en_dict)}


def _existe(con, id):
    return con.execute("select 1 from bunker.proyectos where id = %s", (id,)).fetchone()


def guardar(obra):
    """Crea la obra. El candado de crear_tablas evita que dos cargas a la vez se pisen."""
    with datos.conectar() as con:
        datos.crear_tablas(con)
        if _existe(con, obra["id"]):
            raise Conflicto(f"Ya existe la obra {obra['id']}. Cambia el nombre: Bunker no reemplaza una obra")
        datos.cargar(con, [obra])


def _consola(args):
    match args:
        case ["plantilla", archivo]:
            contenido = plantilla()
        case ["exportar", id, archivo]:
            with datos.conectar() as con:
                p = datos.leer(con, id)
            if not p:
                sys.exit(f"No existe la obra {id}")
            contenido = exportar(p)
        case ["revisar" | "cargar" as que, archivo]:
            with open(archivo, "rb") as f:
                contenido = f.read()
            with datos.conectar() as con:
                datos.crear_tablas(con)
            r = revisar(contenido)
            for e in r["errores"]:
                print("Corregir:", " ".join(x for x in (e["hoja"], e["celda"]) if x), "·", e["mensaje"])
            for a in r["avisos"]:
                print("Ojo:", a)
            if not r["lista"]:
                sys.exit("No se guardó nada.")
            o, c = r["obra"], r["caja"]
            print(f"{o['nombre']} ({o['rol']}), de {o['mes_inicio'][:7]} a {o['mes_final'][:7]}, {len(r['partidas'])} partidas. Meses cerrados: {o['mes_actual']}.")
            print(f"Peor saldo por venir: {c['saldo_peor']} millones." if c["saldo_peor"] is not None else "Sin meses por venir.")
            if que == "cargar":
                guardar(leer(contenido)[0])
                print("Creada:", o["id"])
            return
        case _:
            sys.exit(__doc__)
    with open(archivo, "xb") as f:  # no pisa un archivo que ya existe
        f.write(contenido)
    print("Listo:", archivo)


if __name__ == "__main__":
    try:
        _consola(sys.argv[1:])
    except (OSError, Conflicto) as e:
        sys.exit(f"No se pudo: {e}")
