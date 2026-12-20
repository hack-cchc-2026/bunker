"""Recorre todos los campos de un documento y los cambia de a uno. Un campo que se agregue al ejemplo queda cubierto sin tocar las pruebas."""
from datetime import date, timedelta


def otro(x):
    """Un valor distinto y del mismo tipo."""
    if isinstance(x, bool) or x is None:
        return not x
    if isinstance(x, (int, float)):
        return x + 1 if x < 100 else x - 1
    try:
        return (date.fromisoformat(x) - timedelta(days=1)).isoformat()
    except ValueError:
        return x + " x"


def cambios_de(x, ruta=()):
    """(campo, función que lo cambia): otro valor, quitarlo, y uno desconocido en cada nivel."""
    for k in list(x) if isinstance(x, dict) else range(len(x)):
        aqui = (*ruta, k)
        if isinstance(x[k], (dict, list)):
            yield from cambios_de(x[k], aqui)
        else:
            yield aqui, lambda y, k=k: y.__setitem__(k, otro(y[k]))
        yield aqui, lambda y, k=k: y.__delitem__(k)
    yield (*ruta, "desconocido"), (lambda y: y.__setitem__("desconocido", 1)) if isinstance(x, dict) else (lambda y: y.append({"id": "desconocido"}))


def aplicar(x, donde, cambiar):
    for k in donde[:-1]:
        x = x[k]
    cambiar(x)
