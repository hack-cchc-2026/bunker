"""La carpeta `entrada` ordenada por tema. Solo estos cinco nombres exactos y un nivel: lo demás se ignora y se avisa. Los archivos sueltos en `entrada` siguen valiendo.

La carpeta es una pista, no una confirmación: si lo leído es otro tipo de documento, lo revisa una persona.
"""
import re
import unicodedata

POR_CLASIFICAR = "5-por-clasificar"
TEMAS = {"1-contratos": ("contrato", "anexo", "configuracion", "respaldo"),  # los supuestos van con el contrato: los dos los cambia solo una persona
         "2-pagos-y-caja": ("flujo_caja", "presupuesto", "respaldo"), "3-materiales": ("respaldo",), "4-programa": ("gantt", "respaldo"), POR_CLASIFICAR: ()}
REPETIDO = "repetido"


def _simple(nombre):
    """Como queda el nombre al registrarlo: «Gantt 1.json» y «gantt-1.JSON» serían el mismo documento."""
    return re.sub(r"[^a-z0-9_.-]+", "-", "".join(c for c in unicodedata.normalize("NFKD", nombre.lower()) if not unicodedata.combining(c)))


def _base(x):
    return x.rsplit("/", 1)[-1]


def de_marca(marca):
    """(carpeta o None, si había otro distinto con su nombre). La marca de un archivo suelto queda como siempre."""
    *antes, _ = marca.split("/")
    return next((x for x in antes if x in TEMAS), None), REPETIDO in antes


def con_tema(archivos):
    """Agrega `tipos`, qué documentos caben en su carpeta (None: cualquiera), y `duda`, por qué lo mira una persona diga lo que diga. La carpeta y la duda van también en la marca: si alguien lo resuelve, se vuelve a mirar."""
    salida = []
    for a in archivos:
        carpeta = a["carpeta"]
        otras = sorted({b["carpeta"] or "entrada" for b in archivos if b["carpeta"] != carpeta and b["marca"] != a["marca"] and _simple(b["nombre"]) == _simple(a["nombre"])})
        duda = (f"Hay otro archivo con el mismo nombre y distinto contenido en {' y '.join(otras)}. Una persona tiene que dejar solo el que vale" if otras
                else f"Está en {POR_CLASIFICAR}. Una persona tiene que moverlo a la carpeta de su tema" if carpeta == POR_CLASIFICAR else None)
        salida.append(a | {"marca": "/".join([*filter(None, (carpeta, otras and REPETIDO)), a["marca"]]), "tipos": carpeta and list(TEMAS[carpeta]), "duda": duda})
    return salida


def pendientes(archivos, ya, espera_por_carpeta):
    """Los que faltan por procesar. `ya`: lo registrado, en orden. El mismo archivo en otra carpeta no entra de nuevo, salvo que todavía no haya entrado porque la carpeta dejaba una duda."""
    exactas, vistos, salida = {(f["archivo"], f["marca"]) for f in ya}, {}, []
    for a in archivos:
        clave, carpeta = (a["nombre"], _base(a["marca"])), a["carpeta"]
        if (a["id"], a["marca"]) in exactas or vistos.setdefault(clave, carpeta) != carpeta:
            continue

        def mismo(f):
            o = f["original"] or {}
            return _base(f["marca"]) == clave[1] and (_base(f["archivo"]) == _base(a["id"]) or (o.get("nombre"), o.get("huella")) == (a["nombre"][:200], clave[1]) and de_marca(f["marca"])[0] != carpeta)
        antes = [f for f in ya if mismo(f)]
        if not antes or espera_por_carpeta(antes[-1]["version_id"]):
            salida.append(a)
    return salida


def no_cabe(marca, tipo):
    """Lo que `datos` exige al guardar, aunque quien escribe no lo haya mirado."""
    carpeta, repetido = de_marca(marca)
    return repetido or (carpeta is not None and tipo not in TEMAS[carpeta])
