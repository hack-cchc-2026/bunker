"""Cuándo falta caja, cuánto y qué conviene hacer. Sin IA: las cifras salen del motor y la salida, del comparador."""
from bunker_shared import motor
from bunker_shared.contratos import EfectoCaja, Evidencia, Hallazgo, pesos, severidad_por_monto


def meta(datos, costo_clp=0, dias_atraso=0):
    """La meta que cuida el orquestador, en el peor atraso entre 0 y `dias_atraso`.

    No basta con mirar el último día: un atraso largo corre los pagos fuera del horizonte y la falta de caja desaparece de la vista.
    """
    return min((_meta(datos, costo_clp, d) for d in [*range(0, dias_atraso, 7), dias_atraso]), key=lambda m: m["peor_saldo_clp"])


def _meta(datos, costo_clp, dias_atraso):
    """¿La caja cruza la línea roja dentro del horizonte?"""
    p, pago = motor.preparar(datos["proyecto"]), datos["pago"]
    de_mas = max(0, pago["dias_avisados"] - pago["dias_pactados"])
    meses = motor.proyectar(p, de_mas, costo_clp, dias_atraso)[:datos["horizonte_meses"]]
    roja = datos["linea_roja_clp"]
    cruza = next((m for m in meses if m["saldo_clp"] < roja), None)
    peor = min(meses, key=lambda m: m["saldo_clp"])
    return {"cumple": cruza is None, "linea_roja_clp": roja, "horizonte_meses": datos["horizonte_meses"],
            "cruza_en": cruza and motor.fecha_de(p, cruza["mes"]).isoformat(),
            "peor_mes": motor.fecha_de(p, peor["mes"]).isoformat(), "peor_saldo_clp": peor["saldo_clp"]}


def revisar(datos):
    m, pago = meta(datos), datos["pago"]
    if m["cumple"]:
        return []
    falta = m["linea_roja_clp"] - m["peor_saldo_clp"]
    accion = "El pago no viene atrasado: la falta tiene otra causa. Revisar el plan de caja con gerencia"
    if pago["dias_avisados"] > pago["dias_pactados"]:
        accion = "Ninguna salida alcanza por sí sola: revisar el caso con gerencia"
        contratista = datos.get("contratista")
        salida = motor.recomendar(motor.preparar(datos["proyecto"]), contratista and motor.preparar(contratista),
                                  pago["dias_pactados"], pago["dias_avisados"])
        if salida:
            accion = salida["nombre"]
            if salida["id"] == "calendario":
                accion += f": que los estados de pago se paguen a {salida['datos']['dias_pago']} días, con fechas fijas"
                entero = salida["entero"]
                if entero and entero["saldo_peor"] < 0:
                    accion += f". Si un pago llega entero en el segundo mes, podrían faltar {pesos(motor.a_pesos(-entero['saldo_peor']))}"
    return [Hallazgo(
        id="caja/falta", causa="caja", partida="estados_de_pago", fecha=datos["fecha"], fecha_impacto=m["cruza_en"],
        titulo=f"Faltará caja: en el peor mes faltan {pesos(falta)}", impacto_clp=falta, severidad=severidad_por_monto(falta),
        evidencia=[Evidencia(tipo="documento", ref="caja/pago/dias_avisados", valor=pago["dias_avisados"], fecha=pago["fecha_aviso"])],
        accion_recomendada=accion, decide="Gerente de finanzas", confianza=0.9,
        deriva_por=["pago"],
        efecto_caja=EfectoCaja(costo_clp=0, dias_atraso_min=0, dias_atraso_max=0),  # ya está en la proyección: sumarlo otra vez sería contarlo dos veces
    )]
