"""Cobranza del contratista: ¿alcanza para los sueldos? Si no, qué cobrar, a quién y cuál es el plan B. Sin IA.

Usa solo datos del contratista: su caja, sus facturas por cobrar y sus compromisos. No lee la caja de quien le debe.
Trabaja por fecha y en pesos. Prepara y recomienda: cobrar, pagar o ceder facturas lo hace una persona.
Todavía no está conectado a la API ni a la pantalla.

  python3 agentes/cobranza.py     recorre el ejemplo inventado
"""
import copy
from datetime import date, timedelta

# Supuestos del equipo, sin validar. Se pueden cambiar en cada consulta.
PARAMETROS = {"anticipo_pct": 90, "descuento_mensual_pct": 2.0, "dias_proveedor": 30}
SUELDOS = {"sueldos", "cotizaciones"}  # nunca se proponen más tarde
NOMBRES = {"cobrar": "Cobrar las facturas vencidas", "adelantar": "Adelantar facturas por vencer",
           "proveedores": "Acordar más plazo con proveedores de materiales"}
RESPUESTAS = ("pago", "fecha", "no")


def _dia(x):
    return x if isinstance(x, date) else date.fromisoformat(x)


def _pesos(n):
    return f"${n:,.0f}".replace(",", ".")


def _fecha(d):
    return _dia(d).strftime("%d-%m-%Y")


def validar(e):
    vistos = set()
    if type(e["caja"]) is not int:
        raise ValueError("La caja va en pesos enteros")
    for x in [*e["cobros"], *e["compromisos"]]:
        if type(x["monto"]) is not int or x["monto"] <= 0:
            raise ValueError(f"{x['id']}: el monto va en pesos enteros y mayor que cero")
        if x["id"] in vistos:
            raise ValueError(f"{x['id']}: está repetido")
        vistos.add(x["id"])
        _dia(x["vence"])


def esperada(c, hoy):
    """Cuándo se espera el cobro. None: ya venció y nadie dio una fecha nueva, así que no se cuenta con esa plata."""
    d = _dia(c.get("comprometida") or c["vence"])
    return d if d >= hoy else None


def revisar(e, hoy):
    """Saldo día a día. Lo que entra un día no cubre lo que se paga ese mismo día: puede llegar en la tarde."""
    validar(e)
    hoy, sale, entra = _dia(hoy), {}, {}
    for x in e["compromisos"]:
        sale.setdefault(max(hoy, _dia(x["vence"])), []).append(x)  # lo atrasado se debe hoy
    vencidas = [c for c in e["cobros"] if esperada(c, hoy) is None]
    for c in e["cobros"]:
        if c not in vencidas:
            entra.setdefault(esperada(c, hoy), []).append(c)
    saldo, peor, falta, sueldos = e["caja"], (e["caja"], hoy), None, None
    for d in sorted({*sale, *entra}):
        saldo -= sum(x["monto"] for x in sale.get(d, ()))
        if saldo < peor[0]:
            peor = (saldo, d)
        if saldo < 0:
            falta = falta or d
            if not sueldos and any(x["tipo"] in SUELDOS for x in sale.get(d, ())):
                sueldos = {"fecha": d.isoformat(), "falta": -saldo}
        saldo += sum(c["monto"] for c in entra.get(d, ()))
    por_cliente, total = {}, sum(c["monto"] for c in e["cobros"])
    for c in e["cobros"]:
        por_cliente[c["cliente"]] = por_cliente.get(c["cliente"], 0) + c["monto"]
    mayor = max(por_cliente, key=por_cliente.get, default=None)
    return {"falta_desde": falta and falta.isoformat(), "brecha": max(0, -peor[0]), "peor_fecha": peor[1].isoformat(),
            "saldo_final": saldo, "sueldos_en_riesgo": sueldos,
            "vencidas": [c["id"] for c in vencidas], "monto_vencido": sum(c["monto"] for c in vencidas),
            "mayor_cliente": mayor and {"cliente": mayor, "pct": round(por_cliente[mayor] / total * 100)}}


def _cobrar(e, hoy, r, par):
    """Pide las vencidas para antes del primer día sin caja."""
    if not r["vencidas"]:
        return None
    tope = max(hoy, _dia(r["falta_desde"]) - timedelta(days=1))
    nuevo = copy.deepcopy(e)
    for c in nuevo["cobros"]:
        if c["id"] in r["vencidas"]:
            c["comprometida"] = tope.isoformat()
    return nuevo, 0, {"facturas": r["vencidas"], "monto": r["monto_vencido"], "antes_de": tope.isoformat()}


def _adelantar(e, hoy, r, par):
    """Cede las facturas que vencen antes, que cuestan menos, hasta cubrir la brecha.

    Una factura que ya venció no se cede, aunque el cliente haya prometido una fecha nueva."""
    nuevo, costo, cedidas, recibe = copy.deepcopy(e), 0, [], 0
    falta = _dia(r["falta_desde"])
    vigentes = [c for c in e["cobros"] if _dia(c["vence"]) >= hoy and (esperada(c, hoy) or falta) >= falta]
    # Sin fecha esperada: el cliente prometió pagar antes y no cumplió. La factura aún no vence, así que se cede por su vencimiento.
    llega = lambda c: esperada(c, hoy) or _dia(c["vence"])
    for c in sorted(vigentes, key=llega):
        vence = llega(c)
        adelanto = c["monto"] * par["anticipo_pct"] // 100
        cobra = round(adelanto * par["descuento_mensual_pct"] / 100 * (vence - hoy).days / 30)
        nuevo["caja"] += adelanto - cobra
        resto = next(x for x in nuevo["cobros"] if x["id"] == c["id"])
        resto["monto"] -= adelanto
        if not resto["monto"]:
            nuevo["cobros"].remove(resto)
        costo, recibe = costo + cobra, recibe + adelanto - cobra
        cedidas.append(c["id"])
        if not revisar(nuevo, hoy)["falta_desde"]:
            break
    return (nuevo, costo, {"facturas": cedidas, "recibe": recibe}) if cedidas else None


def _proveedores(e, hoy, r, par):
    nuevo, movidos = copy.deepcopy(e), []
    for x in nuevo["compromisos"]:
        if x["tipo"] == "materiales" and max(hoy, _dia(x["vence"])) <= _dia(r["peor_fecha"]):
            x["vence"] = (max(hoy, _dia(x["vence"])) + timedelta(days=par["dias_proveedor"])).isoformat()
            movidos.append(x["id"])
    monto = sum(x["monto"] for x in nuevo["compromisos"] if x["id"] in movidos)
    return (nuevo, 0, {"compromisos": movidos, "monto": monto, "dias": par["dias_proveedor"]}) if movidos else None


CALCULO = {"cobrar": _cobrar, "adelantar": _adelantar, "proveedores": _proveedores}


def comparar(e, hoy, parametros=None, descartadas=()):
    """Opciones en orden: cobrar lo propio, después pagar por adelantarlo y, al final, pedirle plazo a un tercero."""
    hoy, par, r = _dia(hoy), {**PARAMETROS, **(parametros or {})}, revisar(e, hoy)
    opciones = []
    for id, calcular in CALCULO.items():
        hecho = r["falta_desde"] and id not in descartadas and calcular(e, hoy, r, par)
        if hecho:
            nuevo, costo, datos = hecho
            despues = revisar(nuevo, hoy)
            opciones.append({"id": id, "nombre": NOMBRES[id], "datos": datos, "costo": costo, "despues": despues,
                             "alcanza": not despues["falta_desde"]})
    return {"hoy": hoy.isoformat(), "situacion": r, "opciones": opciones,
            "recomendada": next((o["id"] for o in opciones if o["alcanza"]), None)}


def mensajes(e, opcion):
    """Un borrador por destinatario. A quien debe no se le cuenta que falta caja: es un dato del contratista."""
    d = opcion["datos"]
    if opcion["id"] == "cobrar":
        por_cliente = {}
        for c in e["cobros"]:
            if c["id"] in d["facturas"]:
                por_cliente.setdefault(c["cliente"], []).append(c)
        return {k: "Estas facturas están vencidas: " + "; ".join(f"{c['id']}, por {_pesos(c['monto'])}, venció el {_fecha(c['vence'])}" for c in v)
                + f". ¿Nos pueden confirmar el pago a más tardar el {_fecha(d['antes_de'])}, o decirnos qué falta para pagarlas?"
                for k, v in por_cliente.items()}
    if opcion["id"] == "adelantar":
        return {"Empresa de factoring": f"Queremos cotizar el adelanto de {', '.join(d['facturas'])}. ¿Qué porcentaje adelantan, cuánto cobran en total y qué pasa si el cliente no paga?"}
    return {"Proveedores": f"Necesitamos acordar {d['dias']} días más para {', '.join(d['compromisos'])}. ¿Lo pueden revisar con nosotros?"}


# --- Seguimiento: propuesta -> decide el dueño -> responde la otra parte -> se cierra o pasa al plan B
def abrir(e, hoy, parametros=None, descartadas=(), historia=()):
    c = comparar(e, hoy, parametros, descartadas)
    elegida = next((o for o in c["opciones"] if o["id"] == c["recomendada"]), None)
    estado = "sin_problema" if not c["situacion"]["falta_desde"] else "espera_decision" if elegida else "sin_opciones"
    return {"estado": estado, "empresa": copy.deepcopy(e), "comparacion": c, "parametros": parametros, "descartadas": list(descartadas),
            "opcion": elegida, "mensajes": mensajes(e, elegida) if elegida else {}, "historia": list(historia)}


def decidir(caso, persona, estado, motivo=None, mensajes_editados=None, opcion=None):
    """Aprobar no envía nada ni cambia la caja: deja el mensaje listo y espera la respuesta. La persona puede elegir otra opción."""
    if caso["estado"] != "espera_decision":
        raise ValueError("Este caso no espera una decisión")
    if estado not in ("aprobado", "editado", "rechazado") or not persona.strip():
        raise ValueError("Falta quién decide, o la decisión no existe")
    if estado == "rechazado" and not (motivo or "").strip():
        raise ValueError("Rechazar pide un motivo")
    if (estado == "editado") != bool(mensajes_editados):
        raise ValueError("Editar pide los mensajes nuevos, y solo editar los acepta")
    nuevo = copy.deepcopy(caso)
    if opcion:
        nuevo["opcion"] = next((o for o in nuevo["comparacion"]["opciones"] if o["id"] == opcion), None)
        if not nuevo["opcion"]:
            raise ValueError("Esa opción no está en la comparación")
        nuevo["mensajes"] = mensajes(caso["empresa"], nuevo["opcion"])
    if set(mensajes_editados or {}) - set(nuevo["mensajes"]):
        raise ValueError("Hay un mensaje para alguien que no está en la propuesta")
    nuevo["mensajes"].update(mensajes_editados or {})
    nuevo["estado"] = "cerrado" if estado == "rechazado" else "espera_respuesta"
    nuevo["historia"].append({"persona": persona, "hizo": estado, "opcion": nuevo["opcion"]["id"], "motivo": motivo})
    return nuevo


def responder(caso, hoy, persona, respuestas):
    """Respuesta de cada cliente a la cobranza: {cliente: {"tipo": "pago" | "fecha" | "no", "fecha": ...}}.

    Vuelve a calcular con lo que contestaron. Si todavía falta caja, propone otra salida sin repetir la cobranza.
    """
    if caso["estado"] != "espera_respuesta":
        raise ValueError("Este caso no espera una respuesta")
    if caso["opcion"]["id"] != "cobrar":
        raise ValueError("Por ahora solo se sigue la respuesta a una cobranza")
    if not persona.strip() or set(respuestas) != set(caso["mensajes"]):
        raise ValueError("Falta quién anota, o la respuesta de algún cliente")
    hoy, e = _dia(hoy), copy.deepcopy(caso["empresa"])
    for cliente, r in respuestas.items():
        if r.get("tipo") not in RESPUESTAS:
            raise ValueError(f"{cliente}: la respuesta debe ser una de {', '.join(RESPUESTAS)}")
        if r["tipo"] == "fecha" and _dia(r["fecha"]) < hoy:
            raise ValueError(f"{cliente}: la fecha prometida ya pasó")
        for c in [c for c in e["cobros"] if c["cliente"] == cliente and c["id"] in caso["opcion"]["datos"]["facturas"]]:
            if r["tipo"] == "pago":
                e["caja"] += c["monto"]
                e["cobros"].remove(c)
            elif r["tipo"] == "fecha":
                c["comprometida"] = _dia(r["fecha"]).isoformat()
    historia = [*caso["historia"], {"persona": persona, "hizo": "anotó la respuesta", "respuestas": copy.deepcopy(respuestas)}]
    return abrir(e, hoy, caso["parametros"], [*caso["descartadas"], "cobrar"], historia)


# Empresa inventada. No usa montos ni fechas de un cliente real.
EJEMPLO_HOY = "2027-01-18"
EJEMPLO = {
    "nombre": "Contratista eléctrico ficticio", "caja": 14_000_000,
    "cobros": [
        {"id": "Factura 101", "cliente": "Constructora A", "monto": 28_000_000, "vence": "2027-01-11"},
        {"id": "Factura 102", "cliente": "Constructora A", "monto": 30_000_000, "vence": "2027-02-10"},
        {"id": "Factura 87", "cliente": "Constructora B", "monto": 9_000_000, "vence": "2027-01-25"}],
    "compromisos": [
        {"id": "Cables de enero", "tipo": "materiales", "monto": 12_000_000, "vence": "2027-01-22"},
        {"id": "Sueldos de enero", "tipo": "sueldos", "monto": 21_000_000, "vence": "2027-01-29"},
        {"id": "Cotizaciones de enero", "tipo": "cotizaciones", "monto": 5_000_000, "vence": "2027-02-12"},
        {"id": "Tableros de febrero", "tipo": "materiales", "monto": 10_000_000, "vence": "2027-02-19"}]}


if __name__ == "__main__":
    def mostrar(caso):
        s = caso["comparacion"]["situacion"]
        if s["sueldos_en_riesgo"]:
            print(f"Sueldos en riesgo el {_fecha(s['sueldos_en_riesgo']['fecha'])}: faltan {_pesos(s['sueldos_en_riesgo']['falta'])}")
        for o in caso["comparacion"]["opciones"]:
            print(f"  {'>' if caso['opcion'] and o['id'] == caso['opcion']['id'] else ' '} {o['nombre']}: "
                  f"{'alcanza' if o['alcanza'] else 'faltan ' + _pesos(o['despues']['brecha'])}, costo {_pesos(o['costo'])}")
        for k, v in caso["mensajes"].items():
            print(f"  Para {k}: {v}")
        print(f"  Estado: {caso['estado']}\n")

    caso = abrir(EJEMPLO, EJEMPLO_HOY)
    mostrar(caso)
    caso = decidir(caso, "Dueño", "aprobado")
    print("La constructora A promete pagar el 5 de febrero, después de los sueldos.")
    mostrar(responder(caso, "2027-01-19", "Dueño", {"Constructora A": {"tipo": "fecha", "fecha": "2027-02-05"}}))
