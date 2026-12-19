"""Los correos que quedan listos cuando el gerente aprueba una salida de financiamiento. Sin IA: plantillas con las cifras del cálculo vigente.

Nada se envía. Lo que Bunker no sabe queda entre corchetes, para completarlo a mano.
"""
from bunker_shared.contratos import mes, pesos

FIRMA = "Saludos,\n[nombre]\n[cargo]\n[teléfono]"


def corresponde(aviso, f):
    """Si el cálculo de ahora todavía dice lo que decía el aviso aprobado. Si no, los correos pedirían otra cosa."""
    mejor = _recomendada(f)
    if len(f["opciones"]) == 1:  # la caja alcanza: ya no hay nada que pedir
        return False
    if mejor is None:
        return "ninguna salida alcanza" in aviso["texto"].lower()
    return mejor["nombre"].lower() in aviso["texto"].lower() and pesos(mejor["costo_clp"]) in aviso["texto"]


def preparar(obra, f):
    """[{para, asunto, texto}], en el orden del aviso: primero pedir el calendario; después, lo que haría falta si no lo aceptan."""
    mejor = _recomendada(f)
    usa = mejor["id"] if mejor else None
    return [_inmobiliaria(obra, f)] + ([_factoring(obra, f, mejor)] if usa in ("factoring", "mixta") else []) + ([_banco(obra, mejor)] if usa in ("linea", "mixta") else [])


def _recomendada(f):
    return next((o for o in f["opciones"] if o["id"] == f["recomendada"]), None)


def _correo(para, asunto, *parrafos):
    return {"para": para, "asunto": asunto, "texto": "\n\n".join(["Hola [nombre]:", *parrafos, FIRMA])}


def _inmobiliaria(obra, f):
    """No cuenta cómo está la caja de la constructora: eso le quita fuerza para negociar."""
    pactados, avisados = f["dias_pactados"], f["dias_avisados"]
    calendario = "un calendario de pago por escrito, con la fecha y el monto de cada estado de pago, partiendo por los que ya están presentados."
    if avisados > pactados:
        pedido = (f"En {obra} pactamos pagos a {pactados} días. Nos avisaron que los harán a {avisados} días, es decir, {avisados - pactados} días después de lo pactado.",
                  f"Les pedimos volver al plazo de {pactados} días. Si no es posible, les pedimos {calendario}")
    else:
        pedido = (f"En {obra} pactamos pagos a {pactados} días. Les pedimos {calendario}",)
    return _correo("Inmobiliaria", f"{obra}: calendario de pago", *pedido,
                   "¿Nos pueden responder a más tardar el [fecha]? Si prefieren, lo vemos en una reunión. Mientras no acordemos otra cosa por escrito, para nosotros sigue vigente el plazo pactado.")


def _factura(x):
    cuando = f"cobro previsto en {mes(x['mes'])}"
    if "presentada" in x:
        cuando += ", ya presentada" if x["presentada"] else ", todavía sin presentar"
    return f"- {x['nombre']}: {pesos(x['monto_clp'])}, {cuando}. Factura N.º [número]"


def _factoring(obra, f, mejor):
    facturas = mejor.get("ceder")
    detalle = ("\n".join(["Facturas por cotizar:", *map(_factura, facturas)]) + "\n\nLos montos y los meses salen de nuestro plan de la obra. Valen los de cada factura." if facturas
               else "Facturas por cotizar:\n- [número, monto y fecha de cada factura]")
    return _correo("Empresa de factoring", f"{obra}: cotización de factoring",
                   f"Estamos evaluando ceder facturas de {obra} y queremos una cotización por escrito. Es solo una consulta: todavía no decidimos cederlas.",
                   f"Quien paga: [nombre de la inmobiliaria]\nPlazo de pago que avisó: {f['dias_avisados']} días", detalle,
                   "Por favor, indiquen:\n1. Qué tasa mensual cobran.\n2. Qué comisión y otros gastos cobran.\n3. Qué porcentaje de cada factura adelantan y en cuántos días lo depositan.\n"
                   "4. Si es con responsabilidad: si la inmobiliaria no paga, ¿tendríamos que devolver el adelanto?\n5. Hasta qué fecha vale la cotización.")


def _banco(obra, mejor):
    monto = mejor["deuda_clp"] if mejor["id"] == "mixta" else mejor["recibe_clp"]
    return _correo("Banco", f"{obra}: cupo y tasa de la línea de crédito",
                   f"Estamos evaluando usar nuestra línea de crédito N.º [número de la línea] en {obra}, por hasta {pesos(monto)}. Es solo una consulta: todavía no pedimos girar.",
                   "Por favor, confirmen por escrito:\n1. Qué cupo tenemos aprobado y cuánto está disponible hoy.\n2. Qué tasa mensual está vigente y qué comisiones se suman.\n"
                   "3. Hasta cuándo está vigente la línea y en qué plazo hay que pagar lo que se use.")
