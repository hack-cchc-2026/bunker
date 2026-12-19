"""Simulación diaria de tres cuentas. Cada transferencia se registra una sola vez."""
from copy import deepcopy
from datetime import date

from plazos import desde_fuentes

ROLES = ("inmobiliaria", "constructora", "contratista")
FOCOS = ("escritura", "obra", "remuneraciones")


def preparar(datos):
    actores = datos["actores"]
    if set(actores) != set(ROLES) or len({a["banco"]["cuenta"] for a in actores.values()}) != 3:
        raise ValueError("Se requieren tres cuentas distintas")
    fin = date.fromisoformat(datos["fin"])
    corte = date.fromisoformat(datos["corte"])
    externos, focos, ids = {}, {}, set()
    for rol, foco in zip(ROLES, FOCOS):
        a = actores[rol]
        if date.fromisoformat(a["banco"]["corte"]) != corte:
            raise ValueError("Cortes incompatibles")
        externos[rol] = desde_fuentes(a["banco"], a["erp"], datos["fin"])["serie"]
        focos[rol] = 0
        for doc in a["erp"]["documentos"]:
            if doc.get("interno"):
                raise ValueError("Registrar transferencias internas solo en obligaciones")
            if not isinstance(doc["id"], str) or not doc["id"].strip():
                raise ValueError("Documento sin ID")
            ids.add(doc["id"])
            if doc.get("tipo") == foco and doc["total_clp"] > doc["liquidado_clp"]:
                if date.fromisoformat(doc["fecha_prevista"]) <= fin:
                    focos[rol] += doc["total_clp"] - doc["liquidado_clp"]
    pendientes = []
    for o in datos["obligaciones"]:
        if not isinstance(o["id"], str) or not o["id"].strip() or o["id"] in ids:
            raise ValueError("Obligación repetida o sin ID")
        ids.add(o["id"])
        if (o["de"], o["a"]) not in tuple(zip(ROLES, ROLES[1:])):
            raise ValueError("Contrapartes inválidas")
        total, abonado = o["total_clp"], o["liquidado_clp"]
        if type(total) is not int or type(abonado) is not int or not 0 <= abonado <= total:
            raise ValueError("Monto o abono inválido")
        vence = date.fromisoformat(o["vence"])
        if total > abonado:
            prevista = date.fromisoformat(o["prevista"])
            if prevista <= corte:
                raise ValueError("Revisar fecha prevista del saldo pendiente")
            pendientes.append(dict(o, prevista=prevista.isoformat(), vence=vence.isoformat(),
                                    saldo=total - abonado))
    return externos, focos, sorted(pendientes, key=lambda o: (o["vence"], o["id"]))


def simular(datos, limitados=()):
    """Sin límite se honra la fecha prevista y se muestra el financiamiento faltante.
    Con límite se abona hasta agotar la caja positiva tras los movimientos externos.
    """
    if not set(limitados) <= set(ROLES[:2]):
        raise ValueError("Pagador desconocido")
    externos, focos, obligaciones = preparar(datos)
    caja = {r: datos["actores"][r]["banco"]["saldo_disponible_clp"] for r in ROLES}
    vistas = {r: dict(rol=r, tipo_externo=f, externo_clp=focos[r], serie=[], pagos=[],
                      por_cobrar_vencido_clp=0, por_pagar_vencido_clp=0,
                      por_cobrar_clp=0, por_pagar_clp=0) for r, f in zip(ROLES, FOCOS)}
    for i, fila in enumerate(externos[ROLES[0]]):
        dia = fila["fecha"]
        for rol in ROLES:
            caja[rol] += externos[rol][i]["neto_clp"]
        for de in ROLES[:2]:
            for o in obligaciones:
                if o["de"] != de or not o["saldo"] or o["prevista"] > dia:
                    continue
                pago = min(o["saldo"], max(0, caja[de])) if de in limitados else o["saldo"]
                if not pago:
                    continue
                o["saldo"] -= pago
                caja[de] -= pago
                caja[o["a"]] += pago
                for rol, valor in ((de, -pago), (o["a"], pago)):
                    vistas[rol]["pagos"].append(dict(id=o["id"], fecha=dia, monto_clp=valor,
                        atraso_dias=max(0, (date.fromisoformat(dia)-date.fromisoformat(o["vence"])).days)))
        for rol in ROLES:
            vencido = sum(o["saldo"] for o in obligaciones if o["de"] == rol and o["vence"] < dia)
            cobrar = sum(o["saldo"] for o in obligaciones if o["a"] == rol and o["vence"] < dia)
            vistas[rol]["serie"].append(dict(fecha=dia, saldo_clp=caja[rol],
                vencido_pagar_clp=vencido, vencido_cobrar_clp=cobrar))
    for o in obligaciones:
        for rol, lado in ((o["de"], "pagar"), (o["a"], "cobrar")):
            vistas[rol][f"por_{lado}_clp"] += o["saldo"]
            if o["vence"] < dia:
                vistas[rol][f"por_{lado}_vencido_clp"] += o["saldo"]
    for v in vistas.values():
        serie = v["serie"]
        minimo = min(serie, key=lambda x: x["saldo_clp"])
        v.update(primer_deficit=next((x["fecha"] for x in serie if x["saldo_clp"] < 0), None),
                 brecha_clp=max(0, -minimo["saldo_clp"]), fecha_minimo=minimo["fecha"],
                 saldo_final_clp=serie[-1]["saldo_clp"])
    return vistas


def consultar(leer, rol, cambios=None, limitados=()):
    """Herramienta de solo lectura. El sistema anfitrión autoriza el rol y la fuente."""
    if rol not in ROLES:
        raise ValueError("Rol inválido")
    base = leer()
    propuesta = deepcopy(base)
    por_id = {o["id"]: o for o in propuesta["obligaciones"]}
    for clave, prevista in (cambios or {}).items():
        if clave not in por_id or por_id[clave]["liquidado_clp"] == por_id[clave]["total_clp"]:
            raise ValueError("Obligación inexistente o pagada")
        por_id[clave]["prevista"] = prevista
    antes = simular(base, limitados)[rol]
    despues = simular(propuesta, limitados)[rol]
    return dict(version=base["version"], corte=base["corte"], fin=base["fin"],
                escenario="simulación", limites_de_caja=sorted(limitados),
                base=antes, proyeccion=despues,
                cambio_brecha_clp=despues["brecha_clp"] - antes["brecha_clp"])
