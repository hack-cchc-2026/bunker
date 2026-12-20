"""La carta Gantt que sube una persona, como programa del Edificio T3 en 3D.

Trae tres juegos de fechas que ya calculó la puerta: las del archivo, las que salen si todo sigue igual de lento y las mejoradas.
Aquí solo se ubican en el edificio y se corren con la obra frenada por la caja.
"""
import re
import unicodedata
from datetime import date, timedelta

PISOS = 14
GRUESA = r"obra gruesa|hormigon|fundacion|excavacion|moldaje|enfierradura|losas?\b|estructura|movimiento de tierra"
REDES = r"instalacion|electric|sanitari|ascensor|climatiza|\bgas\b|bombas|corrientes debiles"


def normal(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


def partida(nombre):
    t = normal(nombre)
    return "obra_gruesa" if re.search(GRUESA, t) else "instalaciones" if re.search(REDES, t) else "terminaciones"


def pisos(nombre):
    """Los pisos que dice el nombre. Si no dice: la cubierta va arriba, la fachada en todos y lo demás en el primero."""
    t = normal(nombre)
    if m := re.search(r"pisos? (\d{1,2})(?: ?(?:al?|y|-) ?(?:piso )?(\d{1,2}))?", t):
        a, b = sorted(int(x) for x in (m[1], m[2] or m[1]))
        if 1 <= a and b <= PISOS:
            return [a, b]
    if re.search(r"cubierta|techumbre|\btecho", t):
        return [PISOS, PISOS]
    return [1, PISOS] if partida(nombre) == "obra_gruesa" or re.search(r"fachada|ventana", t) else [1, 1]


def tareas(partidas):
    """Las filas del archivo, con el formato de las tareas de la simulación."""
    fecha = lambda par: [date.fromisoformat(x) for x in par]
    if not any(partida(p["nombre"]) == "obra_gruesa" for p in partidas):
        raise ValueError("Con ese programa no puedo dibujar el edificio: no trae la obra gruesa")
    return {p["id"]: {"id": p["id"], "nombre": p["nombre"], "partida": partida(p["nombre"]), "pisos": pisos(p["nombre"]), "critica": p["manda"], "supuesta": False,
                      "avance": p["avance"] / 100, "plan": fecha(p["original"]), "lento": fecha(p["lento"]), "mejorado": fecha(p["mejorado"])} for p in partidas}


class Programa:
    """La obra desde hoy con las fechas `juego`. Si la caja frena la obra, lo que falta se corre los mismos días."""

    def __init__(self, ritmo, tareas, hoy, juego, plan):
        self.hoy, self.trabajado, self.fechas = hoy, [0], {}
        for n in range(1, 1200):
            self.trabajado.append(self.trabajado[-1] + ritmo(hoy + timedelta(days=n)))
        self.programa = {t["id"]: t["plan"] if t["avance"] >= 1 else t[juego] for t in tareas.values()}
        for id, par in self.programa.items():
            self.fechas[id] = [self._cuando(x) for x in par]
        self.entrega = max(f[1] for f in self.fechas.values())
        fin = max(f[1] for f in self.programa.values())
        self.corre, self.dura = (fin - plan).days, max(1, (fin - hoy).days)

    def _cuando(self, d):
        meta = (d - self.hoy).days
        if meta <= 0:
            return d
        n = next((n for n, w in enumerate(self.trabajado) if w >= meta - .5), None)
        if n is None:
            raise ValueError("Con ese pago y ese programa la obra no termina en un plazo que se pueda simular")
        return self.hoy + timedelta(days=n)

    def avance(self, t, d):
        (a, b), hecho = self.fechas[t["id"]], t["avance"]
        if d >= b or d <= a:
            return float(d >= b)
        if d <= self.hoy:
            return hecho * (d - a).days / max(1, (self.hoy - a).days)
        desde, hasta = ((x - self.hoy).days for x in self.programa[t["id"]])
        desde = max(0, desde)
        return min(1, hecho + (1 - hecho) * max(0, self.trabajado[(d - self.hoy).days] - desde) / max(1, hasta - desde))

    def atraso(self, d, _=None):
        n = (min(d, self.entrega) - self.hoy).days
        return 0 if n <= 0 else max(0, round(self.corre * min(1, self.trabajado[n] / self.dura) + n - self.trabajado[n]))
