"""Ventas de la inmobiliaria: precio, velocidad de venta y tasa. Sin IA, base de datos ni red.

Recibe un proyecto en el formato de cierre.py, no lo modifica y solo mueve meses futuros.
Los porcentajes y límites de este archivo son supuestos del equipo, por validar con mentores.

Cómo se mueve cada cosa:
- Precio: cambia todo lo que falta cobrar por ventas. Las partidas no dicen cuánto corresponde a
  promesas ya firmadas (cuyo precio no cambia), así que el efecto queda exagerado.
- Velocidad: con -50 % se vende la mitad cada mes y lo que falta demora el doble. El total no cambia.
  El pago del crédito se mueve igual que las escrituras, porque se paga con ellas. La administración
  sigue hasta la última venta, a su promedio mensual.
  Son los supuestos de venta_lenta en motor/riesgos.py. No se llama a ese código porque no acepta vender
  más rápido y junta cada venta en una semana: quedan meses vacíos entremedio y la TIR deja de existir.
- Intereses: donde cambia la deuda, se cobran sobre ella a la tasa que trae la proyección (intereses
  futuros / deuda futura). motor/riesgos.py los alarga a su promedio; aquí solo si no hay deuda que medir.
- IVA: se paga el mes siguiente a la escritura y se mueve con ella. Con el precio cambia en 19/119 de la diferencia.
- Más rápido tiene un tope: nadie escritura antes de la entrega. Lo previsto desde la entrega no se
  adelanta más allá de ella, tampoco el pago del crédito. Intereses, administración y publicidad
  terminan con la última venta. Si estaba previsto que siguieran después, siguen los mismos meses.
- Un gasto de un solo mes (una comisión, por ejemplo) no se repite ni se elimina. Tampoco los pagos
  financieros sueltos, como la comisión de apertura y la de cierre en una misma partida.
- Tasa: puntos anuales sobre la deuda del crédito al partir cada mes. Una baja no deja intereses negativos.
- Construcción y giros del crédito no cambian. Al vender más lento tampoco se alarga la publicidad.
"""
import copy
import math
import sys
from pathlib import Path

from cierre import flujo_mensual, indicadores, monto, tir_anual

sys.path.append(str(Path(__file__).resolve().parents[1] / "motor"))
from riesgos import ROLES  # noqa: E402

LIMITES = {"precio_pct": (-90, 100), "velocidad_pct": (-90, 900), "tasa_puntos": (-20, 50)}
PASOS_PRECIO = (-15, -10, -5, 0, 5, 10, 15)
VELOCIDAD_RAZONABLE = 100  # hasta vender al doble de lo previsto
INTERESES_ALTOS = 30  # % del margen antes de intereses
IVA_EN_PRECIO = 19 / 119  # parte de IVA en un precio que ya lo incluye
SUPUESTOS = (
    "Todos estos son supuestos del equipo, por validar con mentores.",
    "El precio cambia todo lo que falta cobrar, también lo ya prometido: el efecto real es menor.",
    "Al vender más lento o más rápido, el total vendido no cambia: solo cambia cuándo se cobra.",
    "El crédito se paga con las escrituras y se mueve con ellas. El banco podría exigirlo antes.",
    "Los intereses siguen a la deuda al partir cada mes, con la tasa que trae la proyección. "
    "Sin deuda en los datos, siguen a su promedio hasta la última venta.",
    "El IVA se paga el mes siguiente a la escritura. Si cambia el precio, cambia en 19/119 de la diferencia: "
    "se asume que el precio incluye IVA.",
    "Al vender más lento, la administración sigue a su promedio hasta la última venta. La publicidad no se alarga.",
    "No se recalcula el IVA a favor que se arrastra entre meses. El tratamiento del IVA no está validado con un contador.",
    "Un gasto de un solo mes, como una comisión, no se repite ni se elimina. Los gastos financieros sin un ritmo "
    "regular (cada mes o cada tres meses, por ejemplo) se tratan como comisiones sueltas, no como intereses.",
    "Los gastos previstos para después de la última venta se mueven con ella.",
    "La construcción y los giros del crédito no cambian con las ventas.",
    "Nadie escritura antes de la entrega. Se toma como entrega el primer pago del crédito o el último de la construcción.",
)
REGLAS_SEMAFORO = (
    "Rojo: la caja queda negativa en algún mes futuro.",
    "Rojo: la TIR es menor que 0. Amarillo: la TIR está bajo el umbral o no se puede calcular.",
    "Rojo: los intereses se comen todo el margen, o no hay margen. "
    f"Amarillo: se llevan más de {INTERESES_ALTOS} % del margen antes de intereses.",
    "Manda el peor color. Verde: no se cumple ninguna.",
)


def _numero(nombre, v, minimo, maximo):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not minimo <= v <= maximo:
        raise ValueError(f"{nombre} debe ser un número entre {minimo} y {maximo}")


def _revisar(p):
    if p.get("rol") != "inmobiliaria":
        raise ValueError("El módulo de ventas es solo para proyectos de inmobiliaria")


def _es_pago(x):
    return x["tipo"] == "credito" and x["sentido"] == "egreso"


def _meses(p, cual):
    return [m for x in p["partidas"] if cual(x) for m, c in x["flujo"].items() if monto(c) > 0]


def _es_iva(x):
    return x["tipo"] == "iva" and x["sentido"] == "egreso"


def _deuda(p):
    """Deuda del crédito al partir cada mes."""
    deuda, salida = 0, {}
    for mes in range(1, max(m for x in p["partidas"] for m in x["flujo"]) + 1):
        salida[mes] = max(0, round(deuda, 6))
        deuda += sum(monto(x["flujo"][mes]) * (-1 if _es_pago(x) else 1)
                     for x in p["partidas"] if x["tipo"] == "credito" and mes in x["flujo"])
    return salida


def _son_sueltos(gasto):
    """Los intereses se pagan mes a mes o cada cierto número fijo de meses; las comisiones, sin un ritmo. {mes: monto}"""
    meses = sorted(gasto)
    saltos = [b - a for a, b in zip(meses, meses[1:])]
    ritmo = max(map(saltos.count, saltos), default=0)
    # Con dos pagos separados no se puede hablar de ritmo.
    return saltos.count(1) < len(saltos) / 2 and (ritmo < 2 or ritmo <= len(saltos) / 2)


def _supuestos(p):
    """Los de siempre y, si al mover las ventas alguna partida se toma por comisiones, cuál."""
    sueltas = []
    for x in p["partidas"]:
        gasto = {m: monto(c) for m, c in x["flujo"].items() if monto(c) > 0}
        if x["tipo"] == "gastos_financieros" and len(gasto) > 1 and _son_sueltos(gasto):
            sueltas.append(f"«{x['nombre']}»")
    return [*SUPUESTOS, *([f"En este proyecto se trató como comisiones sueltas: {', '.join(sueltas)}. Si son intereses, "
                           "vender más lento cuesta más de lo que se muestra."] if sueltas else [])]


def _mover_ventas(p, velocidad):
    hoy, deuda_antes = p["mes_actual"], _deuda(p)
    mueve = lambda x: x["tipo"] == "ventas" or _es_pago(x)
    hitos = [min(_meses(p, _es_pago), default=None),
             max(_meses(p, lambda x: x["tipo"] == "construccion"), default=None)]
    hitos = [h for h in hitos if h is not None]
    if velocidad > 1 and not hitos:
        raise ValueError("Sin construcción ni pago de crédito no se sabe cuándo es la entrega")
    fin_antes = max(_meses(p, mueve))
    for x in p["partidas"]:
        if not mueve(x) and not _es_iva(x):
            continue
        desfase = 1 if _es_iva(x) else 0  # el IVA sigue a la venta del mes anterior
        futuro = {m - desfase: c for m, c in x["flujo"].items() if m - desfase > hoy}
        x["flujo"] = {m: c for m, c in x["flujo"].items() if m - desfase <= hoy}
        for m, c in futuro.items():
            # Lo vendido durante el mes m ocupa ahora el tramo (desde, hasta], más corto o más largo
            desde, hasta = (round(hoy + (t - hoy) / velocidad, 9) for t in (m - 1, m))
            tope = max((h for h in hitos if h <= m), default=0)
            for mes in range(math.floor(desde) + 1, math.ceil(hasta) + 1):
                parte = (min(mes, hasta) - max(mes - 1, desde)) / (hasta - desde)
                celda = x["flujo"].setdefault(max(mes, tope) + desfase, {"proyectado": 0, "real": None})
                celda["proyectado"] += monto(c) * parte
    fin, deuda = max(_meses(p, mueve)), _deuda(p)
    deuda_futura = sum(d for m, d in deuda_antes.items() if m > hoy)
    siguen = ROLES["inmobiliaria"]["sigue_a_ventas"]
    for x in p["partidas"]:
        gasto = {m: monto(c) for m, c in x["flujo"].items() if monto(c) > 0}
        if x["tipo"] not in ("publicidad", *siguen) or len(gasto) < 2:  # un gasto único no se repite ni se elimina
            continue
        if x["tipo"] == "gastos_financieros" and _son_sueltos(gasto):
            continue
        sigue_deuda = x["tipo"] == "gastos_financieros" and deuda_futura
        if fin < fin_antes:
            # Lo que venía después de la última venta se adelanta con ella: si no, queda un hueco entremedio.
            # Los intereses no: abajo se calculan de nuevo según la deuda de cada mes.
            adelanto = 0 if sigue_deuda else fin_antes - fin
            x["flujo"] = {m - adelanto if m > fin_antes else m: c
                          for m, c in x["flujo"].items() if not fin < m <= fin_antes}
        elif x["tipo"] in siguen and not sigue_deuda and max(gasto) > hoy:  # lo que ya terminó no revive
            for i in range(1, fin - fin_antes + 1):
                x["flujo"][max(gasto) + i] = {"proyectado": sum(gasto.values()) / len(gasto), "real": None}
        if sigue_deuda:
            tasa = sum(v for m, v in gasto.items() if m > hoy and deuda_antes[m]) / deuda_futura
            for m, d in deuda.items():
                if m > hoy and d != deuda_antes.get(m, 0):
                    x["flujo"][m] = {"proyectado": d * tasa, "real": None}


def _cambiar_precio(p, pct):
    hoy, dif = p["mes_actual"], 0
    for x in p["partidas"]:
        if x["tipo"] == "ventas":
            for m, c in x["flujo"].items():
                if m > hoy:
                    cambio = c["proyectado"] * pct / 100
                    c["proyectado"] += cambio
                    dif += cambio if x["sentido"] == "ingreso" else -cambio
    iva = [c for x in p["partidas"] if _es_iva(x)
           for m, c in x["flujo"].items() if m - 1 > hoy]  # el del mes que viene es de ventas ya cerradas
    total = sum(c["proyectado"] for c in iva)
    for c in iva:
        c["proyectado"] *= max(0, 1 + dif * IVA_EN_PRECIO / total) if total else 1


def _cambiar_tasa(p, puntos):
    intereses = [x for x in p["partidas"] if x["tipo"] == "gastos_financieros"]
    if not intereses:
        intereses = [{"id": "intereses_tasa", "nombre": "Intereses por cambio de tasa", "sentido": "egreso",
                      "tipo": "gastos_financieros", "flujo": {}}]
        p["partidas"] += intereses
    for mes, deuda in _deuda(p).items():
        extra = deuda * puntos / 100 / 12
        if mes > p["mes_actual"] and extra:
            total = sum(monto(x["flujo"][mes]) for x in intereses if mes in x["flujo"])
            if total:
                for x in intereses:
                    if mes in x["flujo"]:
                        x["flujo"][mes]["proyectado"] *= max(0, 1 + extra / total)
            elif extra > 0:
                intereses[0]["flujo"][mes] = {"proyectado": extra, "real": None}


def _corto(p):
    ind = indicadores(p)
    return {k: ind[k] for k in ("mes_sin_caja", "mes_peor", "saldo_peor", "tir_anual_pct", "roi_pct", "ingresos")}


def simular(proyecto, precio_pct=0, velocidad_pct=0, tasa_puntos=0):
    """Antes y después de cambiar precio (%), velocidad de venta (%) y tasa (puntos anuales).

    velocidad_pct=-30: cada mes se vende 30 % menos, y lo que falta demora 1/0,7 veces lo previsto.
    """
    _revisar(proyecto)
    cambios = {"precio_pct": precio_pct, "velocidad_pct": velocidad_pct, "tasa_puntos": tasa_puntos}
    for k, v in cambios.items():
        _numero(k, v, *LIMITES[k])
    hoy, nuevo = proyecto["mes_actual"], copy.deepcopy(proyecto)
    es_venta = lambda x: x["tipo"] == "ventas"
    if (precio_pct or velocidad_pct) and max(_meses(proyecto, es_venta), default=0) <= hoy:
        raise ValueError("No quedan ventas futuras que mover")
    if velocidad_pct:
        _mover_ventas(nuevo, 1 + velocidad_pct / 100)
    if precio_pct:
        _cambiar_precio(nuevo, precio_pct)
    if tasa_puntos:
        _cambiar_tasa(nuevo, tasa_puntos)
    return {"cambios": cambios, "antes": _corto(proyecto), "despues": _corto(nuevo),
            "supuestos": _supuestos(proyecto) if velocidad_pct else list(SUPUESTOS), "proyecto": nuevo}


def tabla_precio(proyecto):
    """Tres precios abajo, el actual y tres arriba, a la misma velocidad de venta."""
    return {"filas": [{"precio_pct": x, **simular(proyecto, precio_pct=x)["despues"]} for x in PASOS_PRECIO],
            "supuestos": list(SUPUESTOS)}


def venta_necesaria(proyecto, baja_precio_pct):
    """Cuánto más rápido hay que vender para que bajar el precio convenga.

    Conviene si la TIR queda al menos igual que hoy y la falta de caja no empeora. Se pide la TIR porque
    una rebaja puede no dejar la caja en rojo y aun así regalar margen; y se mira la caja porque una
    TIR igual no sirve si en el camino falta plata. Una TIR igual no asegura la misma utilidad en pesos.
    Prueba de 1 a VELOCIDAD_RAZONABLE, de a 1 %. La TIR se compara sin redondear: con un decimal, una rebaja
    muy chica parecería gratis.
    """
    _numero("baja_precio_pct", baja_precio_pct, 0, -LIMITES["precio_pct"][0])
    if not baja_precio_pct:
        raise ValueError("baja_precio_pct debe ser mayor que 0")
    tir = lambda p: tir_anual(list(flujo_mensual(p, operacional=True).values()), 6)
    falta = lambda r: max(0, -r["saldo_peor"])
    sin_acelerar = simular(proyecto, precio_pct=-baja_precio_pct)
    hoy = sin_acelerar["antes"]
    salida = {"baja_precio_pct": baja_precio_pct, "compensa": None, "velocidad_pct": None, "hoy": hoy,
              "con_rebaja": sin_acelerar["despues"], "con_rebaja_y_velocidad": None,
              "velocidad_maxima_pct": VELOCIDAD_RAZONABLE, "supuestos": _supuestos(proyecto)}
    tir_hoy = tir(proyecto)
    if tir_hoy is None:
        return {**salida, "mensaje": "No se puede responder: la TIR de hoy no existe o no es única, "
                                     "y sin ella no hay con qué comparar la rebaja."}
    sin_tir = 0
    for v in range(1, VELOCIDAD_RAZONABLE + 1):
        s = simular(proyecto, precio_pct=-baja_precio_pct, velocidad_pct=v)
        r, tir_nueva = s["despues"], tir(s["proyecto"])
        if tir_nueva is None:
            sin_tir += 1
        elif tir_nueva >= tir_hoy and falta(r) <= falta(hoy):
            return {**salida, "compensa": True, "velocidad_pct": v, "con_rebaja_y_velocidad": r,
                    "mensaje": f"Bajar el precio {baja_precio_pct:g} % conviene solo si se vende al menos {v} % más rápido."}
    mensaje = (f"Bajar el precio {baja_precio_pct:g} % no conviene: ni vendiendo {VELOCIDAD_RAZONABLE} % más rápido "
               "se recupera la TIR de hoy sin empeorar la caja. Por rápido que se venda, se escritura recién en la entrega.")
    if sin_tir:
        mensaje += f" En {sin_tir} de las {VELOCIDAD_RAZONABLE} velocidades probadas la TIR no se puede calcular."
    return {**salida, "compensa": False, "con_rebaja_y_velocidad": r, "mensaje": mensaje}


def semaforo(proyecto, umbral_tir):
    """Verde, amarillo o rojo según REGLAS_SEMAFORO. umbral_tir: TIR anual mínima, en %."""
    _revisar(proyecto)
    _numero("umbral_tir", umbral_tir, 0, 1000)
    ind, motivos = indicadores(proyecto), []
    avisar = lambda regla, color, mensaje: motivos.append({"regla": regla, "color": color, "mensaje": mensaje})
    if ind["mes_sin_caja"]:
        avisar("caja", "rojo", f"La caja queda negativa desde el mes {ind['mes_sin_caja']}. "
                               f"Lo peor es el mes {ind['mes_peor']}, con {ind['saldo_peor']} millones.")
    tir = ind["tir_anual_pct"]
    if tir is None:
        avisar("tir", "amarillo", "La TIR no se puede calcular: no existe o no es única.")
    elif tir < umbral_tir or tir < 0:
        avisar("tir", "rojo" if tir < 0 else "amarillo",
               f"La TIR es {tir} % anual, bajo el umbral de {umbral_tir:g} %.")
    intereses = sum(monto(c) for x in proyecto["partidas"] if x["tipo"] == "gastos_financieros"
                    for c in x["flujo"].values())
    margen = ind["ingresos"] - ind["egresos"] + intereses  # antes de intereses
    peso = round(intereses / margen * 100, 1) if margen > 0 else None
    if peso is None:
        avisar("intereses", "rojo", "El proyecto no deja margen, ni siquiera antes de pagar intereses.")
    elif peso >= 100:
        avisar("intereses", "rojo", f"Los intereses equivalen al {peso} % del margen: se lo comen completo.")
    elif peso > INTERESES_ALTOS:
        avisar("intereses", "amarillo", f"Los intereses se llevan el {peso} % del margen.")
    colores = {m["color"] for m in motivos}
    return {"color": "rojo" if "rojo" in colores else "amarillo" if colores else "verde",
            "motivos": motivos, "reglas": list(REGLAS_SEMAFORO), "umbral_tir": umbral_tir,
            "tir_anual_pct": tir, "intereses_sobre_margen_pct": peso}
