"""Control de promesas de cobranza con el registro actualizado del contratista.

Ejecutar al conciliar los cobros y antes de pagar remuneraciones. El llamador
guarda la salida y pasa el control anterior para evitar avisos repetidos.
"""
from datetime import date

import cobranza


def controlar(empresa, hoy, anterior=None):
    """Los cobros abiertos siguen pendientes aunque exista una fecha prometida.

    Requiere caja y compromisos conciliados al inicio de hoy. Una factura
    ausente no constituye evidencia de pago. Nunca se genera un envío.
    """
    hoy = date.fromisoformat(hoy) if isinstance(hoy, str) else hoy
    cobranza.validar(empresa)
    pendientes = []
    for factura in empresa["cobros"]:
        if not factura.get("comprometida"):
            continue
        fecha = cobranza._dia(factura["comprometida"])
        estado = "vencida" if fecha < hoy else "vence_hoy" if fecha == hoy else "pendiente"
        pendientes.append({"id": factura["id"], "fecha": fecha.isoformat(),
                           "monto": factura["monto"], "estado": estado})
    pendientes.sort(key=lambda f: (f["fecha"], f["id"]))
    vencidas = any(f["estado"] == "vencida" for f in pendientes)
    caso = cobranza.abrir(empresa, hoy, descartadas=("cobrar",) if vencidas else ())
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
