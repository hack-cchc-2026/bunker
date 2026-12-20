"""Cuenta una respuesta de Alba ya terminada, para el registro de eventos. No guarda lo que escribió el gerente ni lo que se le contestó."""
import re

from bunker_shared.registro import evento

DICE = {("notificaciones", "consulto"): "Leyó la bandeja de avisos", ("notificaciones", "decidio"): "Registró la decisión",
        ("buzon", "consulto"): "Miró el plazo de pago vigente", ("buzon", "correos"): "Leyó los correos que llegaron", ("biblioteca", "consulto"): "Abrió los documentos de la obra",
        ("orquestador", "consulto"): "Pidió la comparación de salidas"}


def _consultas(consultas):
    """Una línea por servicio, en el orden en que los buscó. Si una de varias consultas falla, se cuenta la falla."""
    juntas = {}
    for c in consultas:
        x = juntas.setdefault((c["quien"], c["que"]), {"inicio": c["inicio"], "estados": []})
        x["fin"] = c["fin"]
        x["estados"].append(c["estado"])
    return [evento(*clave, DICE[clave], estado=next((e for e in ("falla", "duda") if e in x["estados"]), "ok"), inicio=x["inicio"], fin=x["fin"]) for clave, x in juntas.items()]


def de_respuesta(paso, mensaje, consultas, inicio):
    tarjeta = mensaje["tarjeta"] or {}
    tipo, datos = tarjeta.get("tipo"), tarjeta.get("datos")
    return [evento("alba", "entendio", como=paso["como"], tema=paso["tema"], ia_en_documentos=paso.get("ia_en_documentos", False)), *_consultas(consultas),
            evento("alba", "fin", inicio=inicio, tarjeta=tipo, borradores=len(datos) if tipo == "borradores" else 0,
                   **({"correo": tarjeta["correo"]["estado"]} if tarjeta.get("correo") else {}),  # solo si salió: la dirección no se anota
                   pide_confirmar=tipo == "aviso" and bool(datos.get("confirmar")))]


def de_saludo(mensaje, consultas, inicio):
    """Este texto lo armó Alba con los avisos: se muestra su primera frase."""
    return [evento("alba", "hablo"), *_consultas(consultas), evento("alba", "fin", re.split(r"(?<=[.?!])\s", mensaje["texto"])[0], inicio=inicio)]
