"""Control de promesas de cobranza con el registro actualizado del contratista.

Ejecutar al conciliar los cobros y antes de pagar remuneraciones. El llamador
guarda la salida y pasa el control anterior para evitar avisos repetidos.
"""
from copy import deepcopy
from datetime import date, timedelta

import cobranza


def controlar(empresa, hoy, anterior=None, incumplidas=(), sin_respuesta=False, descartadas=()):
    """Los cobros abiertos siguen pendientes aunque exista una fecha prometida.

    Requiere caja y compromisos conciliados al inicio de hoy. Una factura
    ausente no constituye evidencia de pago. Nunca se genera un envío.
    incumplidas: facturas que pagaron solo en parte el día prometido. Ya no se espera el resto.
    sin_respuesta: la cobranza se aprobó y el cliente no contestó. No se propone otra vez lo mismo.
    descartadas: otras salidas que hoy no se pueden recomendar.
    """
    hoy = date.fromisoformat(hoy) if isinstance(hoy, str) else hoy
    cobranza.validar(empresa)
    empresa, pendientes = deepcopy(empresa), []
    for factura in empresa["cobros"]:
        if not factura.get("comprometida"):
            continue
        fecha = cobranza._dia(factura["comprometida"])
        estado = "vencida" if fecha < hoy or factura["id"] in incumplidas else "vence_hoy" if fecha == hoy else "pendiente"
        pendientes.append({"id": factura["id"], "fecha": fecha.isoformat(),
                           "monto": factura["monto"], "estado": estado})
        if estado == "vencida":  # el resto deja de contar como plata segura
            factura["comprometida"] = min(fecha, hoy - timedelta(days=1)).isoformat()
    pendientes.sort(key=lambda f: (f["fecha"], f["id"]))
    vencidas = any(f["estado"] == "vencida" for f in pendientes)
    caso = cobranza.abrir(empresa, hoy, descartadas=(*descartadas, *(("cobrar",) if vencidas or sin_respuesta else ())))
    situacion = caso["comparacion"]["situacion"]
    if situacion["brecha"]:
        accion = "revisar_alternativa" if caso["opcion"] else "escalar_a_finanzas"
    elif pendientes:
        accion = "conciliar" if pendientes[0]["fecha"] <= hoy.isoformat() else "vigilar_promesa"
    else:
        accion = "sin_alerta"
    resumen = {"empresa": empresa["nombre"], "promesas": pendientes, "accion": accion,
               "brecha": situacion["brecha"], "desde": situacion["falta_desde"],
               "opcion": caso["comparacion"]["recomendada"]}
    avisar = accion not in ("sin_alerta", "vigilar_promesa") and resumen != (anterior or {}).get("resumen")
    return {"resumen": resumen, "avisar": avisar, "caso": caso}
