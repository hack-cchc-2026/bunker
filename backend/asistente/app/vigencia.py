"""Dice si un dato que usó la respuesta está viejo. No bloquea, no cambia ninguna cifra y no consulta nada: mira lo que Alba ya leyó para contestar.

Nunca dice que un dato está al día. La fecha es la de la última entrega del tema, y un correo de pago renueva la de los temas con pago aunque lo demás siga igual.
"""
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from . import dominio

# Días que dura cada tema. PROPUESTOS POR EL EQUIPO, POR VALIDAR CON CADA EMPRESA.
# Un contrato no está: no vence por antigüedad, vale hasta que se modifique o termine.
VENCE = {"materiales": 7, "planificacion": 7, "caja": 1, "financiamiento": 7}
NOMBRE = {"planificacion": "planificación"}
MAXIMO = 3  # para que se pueda escuchar


def hoy():
    return datetime.now(ZoneInfo("America/Santiago")).date()


def plazo(tema):
    """`levantar.py` lo alarga, porque los ejemplos tienen una fecha fija."""
    return float(os.environ.get("BUNKER_DATOS_VIGENTES_DIAS") or VENCE[tema])


class Testigo:
    """Los vecinos de siempre, y recuerda lo último que leyó de la bandeja en este mensaje."""

    def __init__(self, vecinos):
        self._vecinos, self._avisos, self._obras, self._temas = vecinos, [], [], []

    def __getattr__(self, nombre):
        return getattr(self._vecinos, nombre)

    def avisos(self):
        self._avisos = self._vecinos.avisos()
        return self._avisos

    def semaforo(self):
        self._obras = self._vecinos.semaforo()
        return self._obras

    def miro(self, clave, obra=None):
        """Buscó avisos de un tema, en una obra o en todas. Importa también si no encontró: «no tengo avisos» con datos viejos dice poco."""
        self._temas.append((clave.split("/")[0], obra and obra["obra_id"]))

    def usados(self, texto, tarjeta):
        """{(obra, tema)} de los que habla la respuesta: por su tarjeta, por los avisos que nombra o por el tema que buscó."""
        pares, dicho = set(), texto.lower()
        tipo, datos = (tarjeta or {}).get("tipo"), (tarjeta or {}).get("datos")
        nombres = {o["obra_id"]: o["nombre"] for o in self._obras}
        if tipo in ("financiamiento", "tpm"):
            pares.add((datos.get("obra_id"), "financiamiento"))
        if tipo == "aviso":
            pares.add((datos["obra_id"], datos["clave"].split("/")[0]))
        if tipo == "semaforo":
            pares |= {(o["obra_id"], t) for o in datos for t in VENCE}
        for a in self._avisos:
            titulo = dominio.hablado(a["titulo"]).rstrip(".").lower()
            formas = [titulo, titulo.split(": ", 1)[-1]] if a["clave"].startswith("caja/") else [titulo]
            suya = nombres.get(a["obra_id"], a["obra_id"]).lower() in dicho or tipo == "aviso" and datos["obra_id"] == a["obra_id"]
            if a["estado"] != "resuelto" and suya and any(f in dicho for f in formas):
                pares.add((a["obra_id"], a["clave"].split("/")[0]))
        pares |= {(o, tema) for tema, obra in self._temas for o in ([obra] if obra else nombres)}
        return {(o, t) for o, tema in pares for t in (VENCE if tema == "meta" else [tema]) if t in VENCE}  # «meta» junta todos los temas

    def viejos(self, texto, tarjeta, dia):
        """[(fecha, obra, [temas])], lo más viejo primero."""
        usados, grupos = self.usados(texto, tarjeta), {}
        for o in self._obras:
            for tema, al in (o.get("datos_por_tema") or {}).items():
                fecha = datetime.fromisoformat(al).date()
                if (o["obra_id"], tema) in usados and (dia - fecha).days > plazo(tema):
                    grupos.setdefault((fecha, o["nombre"]), []).append(NOMBRE.get(tema, tema))
        return [(fecha, obra, sorted(temas)) for (fecha, obra), temas in sorted(grupos.items())]


def nota(viejos, dia, con_obra=True):
    """«Ojo: los datos de materiales son del 10-10-2026, hace 70 días. Confírmalos antes de decidir.»"""
    if not viejos:
        return ""
    partes = [f"los datos de {dominio.lista(temas)}{f' de {obra}' if con_obra else ''} son del {fecha:%d-%m-%Y}, hace {(dia - fecha).days} días" for fecha, obra, temas in viejos[:MAXIMO]]
    mas = len(viejos) - MAXIMO
    return f"Ojo: {'; '.join(partes)}{'; y hay más datos viejos' if mas > 0 else ''}. Confírmalos antes de decidir."


def agregar(testigo, texto, tarjeta=None):
    """La respuesta con su advertencia. Si termina en pregunta, la pregunta queda al final: es lo que se contesta."""
    dia = hoy()
    n = nota(testigo.viejos(texto, tarjeta, dia), dia, len(testigo._obras) > 1)
    if not n:
        return texto
    pregunta = re.fullmatch(r"(.*[.?!]) (¿[^.?!]*\?|[^.?!]*: ¿[^.?!]*\?)", texto, re.S)
    return f"{pregunta[1]} {n} {pregunta[2]}" if pregunta else f"{texto} {n}"
