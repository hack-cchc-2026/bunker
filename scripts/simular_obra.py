"""La obra del Edificio T3 en el tiempo: el plan, qué pasa si nadie decide y qué pasa con el rescate. Datos inventados.

Con una carta Gantt por la entrada, entrega la simulación de esa carta: python scripts/simular_obra.py --archivos < pedido.json

Uso: python scripts/simular_obra.py   # escribe pantalla/obra3d-datos.json, con el pago a 75 días, y un archivo más por cada plazo de PLAZOS
"""
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CASO = RAIZ / "backend/datos/ejemplos/constructora-piloto/edificio"
for carpeta in ("backend/bunker-shared", "modelo"):
    sys.path.insert(0, str(RAIZ / carpeta))

import gantt_3d  # noqa: E402
import parametros  # noqa: E402
import proyectos_3d  # noqa: E402
from bunker_shared import motor  # noqa: E402

PISOS, PISO_CORTE = 14, 8
DIAS_AVISADOS = 75
PLAZOS = (60, DIAS_AVISADOS, 90)  # con más días la regla simple da atrasos que ya no son creíbles
DIAS_TRAMITE = 30  # supuesto prudente y sin fuente: lo que demoran el banco y el factoring en entregar la plata
COBRO = {"estado_pago", "retencion"}  # lo que paga la inmobiliaria
OBRA = {"materiales", "mano_obra", "subcontratos"}  # lo que se gasta solo si la obra avanza
PARTIDA = {"obra_gruesa": "obra_gruesa", "instalacion_electrica": "instalaciones", "tabiques": "terminaciones", "terminaciones": "terminaciones"}
DEPENDE = {"terminaciones": ["obra_gruesa"], "tabiques_9_14": ["tabiques", "obra_gruesa"],
           "instalacion_electrica_9_14": ["instalacion_electrica", "obra_gruesa"], "terminaciones_9_14": ["terminaciones", "tabiques_9_14"]}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def archivo(avisado, proyecto=None):
    """El T3 con el pago a 75 días es obra3d-datos.json. Los demás llevan el proyecto y el plazo en el nombre."""
    return RAIZ / f"pantalla/obra3d-datos{f'-{proyecto}' if proyecto else ''}{'' if avisado == DIAS_AVISADOS and not proyecto else f'-{avisado}'}.json"


SALIDA = archivo(DIAS_AVISADOS)


def agente(nombre):
    """El dominio de un agente. Todos se llaman `app`: se cargan por ruta."""
    spec = importlib.util.spec_from_file_location(nombre.replace("-", "_"), RAIZ / f"backend/{nombre}/app/dominio.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def leer(nombre):
    return json.loads((CASO / f"{nombre}.json").read_text(encoding="utf-8"))["datos"]


def dia(d, n):
    return d + timedelta(days=round(n))


def hablada(d):
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def miles(n):
    return f"{n:,.0f}".replace(",", ".")


def fin_de_mes(p, mes):
    return dia(motor.fecha_de(p, mes + 1), -1)


def interpolar(puntos, x):
    if x <= puntos[0][0]:
        return puntos[0][1]
    for (x0, y0), (x1, y1) in zip(puntos, puntos[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return puntos[-1][1]


# --- caja y freno

def flujo(p, tipos, sentido):
    """Millones proyectados por mes."""
    por_mes = {}
    for x in p["partidas"]:
        if x["tipo"] in tipos and x["sentido"] == sentido:
            for m, c in x["flujo"].items():
                por_mes[m] = por_mes.get(m, 0) + c["proyectado"]
    return por_mes


def frenar(p, demora_dias, extra=None):
    """[{mes, ritmo, caja, cobro, hecho}] desde hoy, en millones: la obra avanza solo lo que puede pagar.

    Cada mes entran los cobros y se pagan los gastos generales y el IVA. Con lo que queda se paga la obra del mes: si alcanza para la
    mitad, avanza la mitad. Lo no hecho se corre: no se paga ni se cobra todavía. `extra` es plata de afuera por mes.
    """
    obra, generales, iva, cobro = flujo(p, OBRA, "egreso"), flujo(p, {"gastos_generales"}, "egreso"), flujo(p, {"iva"}, "egreso"), flujo(p, {"estado_pago"}, "ingreso")
    retenido, retenemos = flujo(p, {"retencion"}, "ingreso"), flujo(p, {"retencion"}, "egreso")
    hoy, ultimo, demora = p["mes_actual"], max(obra), demora_dias / 30
    caja = next(m["saldo"] for m in motor.falta_caja.indicadores(p)["meses"] if m["mes"] == hoy)
    entra, devuelve, debe_iva, salida, hecho = {}, {}, {hoy + 1: iva[hoy + 1]}, [], float(hoy + 1)  # `hecho`: en qué mes del programa va la obra
    motor.repartir(entra, hoy + 1 + demora, cobro[hoy + 1])
    termino, mes = None, hoy
    while mes < 60 and (termino is None or mes < termino + 6):
        mes += 1
        caja += entra.get(mes, 0) + (extra or {}).get(mes, 0) - debe_iva.get(mes, 0) - devuelve.get(mes, 0)
        if hecho < max(generales) + 1 - 1e-9:
            caja -= generales[min(mes, max(generales))]
        resto, partio = 1.0, hecho
        while resto > 1e-9 and hecho < ultimo + 1 - 1e-9:
            k = int(hecho + 1e-9)
            paso = min(resto, k + 1 - hecho)
            alcanza = min(1, max(0, caja) / (obra[k] * paso))
            paso *= alcanza
            caja, hecho, resto = caja - obra[k] * paso, hecho + paso, resto - paso
            debe_iva[mes + 1] = debe_iva.get(mes + 1, 0) + iva.get(k + 1, 0) * paso
            motor.repartir(entra, mes + 1 + demora, cobro.get(k + 1, 0) * paso)
            if alcanza < 1:
                break
        ritmo = 1 if hecho >= ultimo + 1 - 1e-9 else hecho - partio
        if termino is None and hecho >= ultimo + 1 - 1e-9:
            termino = mes
            for m, monto in retenido.items():
                motor.repartir(entra, m + mes - ultimo + demora, monto)
            for m, monto in retenemos.items():
                devuelve[m + mes - ultimo] = monto
        salida.append({"mes": mes, "ritmo": ritmo, "caja": caja, "cobro": entra.get(mes, 0), "hecho": hecho})
    return salida


# --- programa

def programa(inicio, entrega, hoy):
    """Las tareas del programa más lo que falta para los 14 pisos. `medido` es (programado, real) a hoy."""
    tareas = {}
    for x in leer("planificacion")["partidas"]:
        tareas[x["id"]] = {"id": x["id"], "nombre": x["nombre"], "partida": PARTIDA[x["id"]], "pisos": [9, PISOS] if x["id"] == "obra_gruesa" else [1, PISO_CORTE],
                           "critica": x["critica"], "supuesta": False, "plan": [date.fromisoformat(x["inicio"]), date.fromisoformat(x["termino"])],
                           "medido": (x["avance_programado_pct"] / 100, x["avance_pct"] / 100)}

    def supuesta(id, nombre, pisos, critica, plan):
        tareas[id] = {"id": id, "nombre": f"{nombre}, pisos {pisos[0]} al {pisos[1]}", "partida": PARTIDA[id.rsplit("_", 2)[0]], "pisos": pisos,
                      "critica": critica, "supuesta": True, "plan": plan, "medido": (1, 1) if plan[1] < hoy else (0, 0)}

    supuesta("obra_gruesa_1_8", "Obra gruesa", [1, PISO_CORTE], True, [inicio, dia(tareas["obra_gruesa"]["plan"][0], -1)])
    for id, nombre in (("tabiques", "Tabiques"), ("instalacion_electrica", "Instalación eléctrica"), ("terminaciones", "Terminaciones")):
        (desde, hasta), critica = tareas[id]["plan"], tareas[id]["critica"]
        plazo = round(((hasta - desde).days + 1) / PISO_CORTE * (PISOS - PISO_CORTE))  # el mismo ritmo por piso
        plan = [dia(entrega, 1 - plazo), entrega] if id == "terminaciones" else [dia(hasta, 1), dia(hasta, plazo)]
        supuesta(f"{id}_9_14", nombre, [PISO_CORTE + 1, PISOS], critica, plan)
    return tareas


def programa_de(proyecto, hoy):
    """Las tareas de un proyecto de scripts/proyectos_3d.py. Lo que ya debía terminar se da por terminado."""
    tareas = {}
    for x in proyectos_3d.proyecto(proyecto)["tareas"]:
        plan = [date.fromisoformat(x["inicio"]), date.fromisoformat(x["termino"])]
        medido = (x["avance_programado_pct"] / 100, x["avance_pct"] / 100) if x["avance_pct"] is not None else (1, 1) if plan[1] < hoy else (0, 0)
        tareas[x["id"]] = {**{k: x[k] for k in ("id", "nombre", "partida", "pisos", "critica", "depende")}, "supuesta": True, "plan": plan, "medido": medido}
    return tareas


def curva(t, hoy):
    """Avance programado: parejo, pasando por el valor que el programa pide a hoy."""
    a, b = ((x - hoy).days for x in t["plan"])
    return [(a, 0), (0, t["medido"][0]), (b, 1)] if a < 0 < b else [(a, 0), (b, 1)]


class Escenario:
    """La obra desde hoy. `trabajado[n]` son los días de programa hechos en n días, con el ritmo de cada mes."""

    def __init__(self, ritmo, tareas, hoy, atraso_hoy):
        self.hoy, self.atraso_hoy, self.trabajado = hoy, atraso_hoy, [0]
        for n in range(1, 1000):
            self.trabajado.append(self.trabajado[-1] + ritmo(dia(hoy, n)))
        self.partida, self.curvas, self.fechas = {}, {}, {}
        for t in tareas.values():
            self.curvas[t["id"]] = curva(t, hoy)
            self._ubicar(t)
        self.entrega = max(f[1] for f in self.fechas.values())

    def _ubicar(self, t):
        """Día del programa en que va hoy cada tarea, y sus fechas nuevas."""
        id, (a, b) = t["id"], ((x - self.hoy).days for x in t["plan"])
        if b < 0:
            self.partida[id], self.fechas[id] = 0, t["plan"]
        elif a < 0:
            self.partida[id] = interpolar([(y, x) for x, y in self.curvas[id]], t["medido"][1])
            self.fechas[id] = [t["plan"][0], self._cuando(self.partida[id], b)]
        else:  # no ha partido: hereda el atraso de aquello de lo que depende
            self.partida[id] = -max(0, *(-round(self.partida[x]) for x in t.get("depende") or DEPENDE[id]))
            self.fechas[id] = [self._cuando(self.partida[id], x) for x in (a, b)]

    def _cuando(self, partida, meta):
        n = next((n for n, w in enumerate(self.trabajado) if partida + w >= meta - 0.5), None)
        if n is None:
            raise ValueError("Con ese pago la obra no termina en un plazo que se pueda simular")
        return dia(self.hoy, n)

    def avance(self, t, d):
        id, n, (inicio, termino) = t["id"], (d - self.hoy).days, self.fechas[t["id"]]
        if d >= termino or d <= inicio:
            return float(d >= termino)
        if n > 0:
            return interpolar(self.curvas[id], self.partida[id] + self.trabajado[n])
        return interpolar([((inicio - self.hoy).days, 0), (min(0, (termino - self.hoy).days), t["medido"][1])], n)

    def atraso(self, d, parte):
        """Días de atraso de la ruta crítica. `parte` es cuándo empezó la tarea crítica que hoy va atrasada."""
        n = (min(d, self.entrega) - self.hoy).days
        if n <= 0:
            return int(max(0, self.atraso_hoy * (d - parte).days / (self.hoy - parte).days))
        return round(self.atraso_hoy + n - self.trabajado[n])


# --- salida

en_dias = lambda n: f"{n} día" if n == 1 else f"{n} días"


def carta(dias, entrega_plan, hoy, avisado, nombre, para=None):
    return {"para": f"[Nombre y cargo], {para or f'inmobiliaria del {nombre}'}", "asunto": f"{nombre}: solicitud de aumento de plazo de {en_dias(dias)}",
            "texto": f"""[Ciudad], {hablada(hoy)}

Estimados:

Recibimos su aviso: los estados de pago del {nombre} se pagarán a {avisado} días y no a 30, como se pactó.

Ese cambio nos obliga a reprogramar la obra.

Por eso solicitamos un aumento de plazo de {en_dias(dias)} {'corrido' if dias == 1 else 'corridos'} [revisar con el contrato]. La fecha de entrega pasaría del {hablada(entrega_plan)} al {hablada(dia(entrega_plan, dias))}.

Adjuntaremos el programa actualizado. Agradecemos una respuesta por escrito antes del [fecha] y quedamos disponibles para revisarlo en una reunión.

Saluda atentamente,
[Nombre y cargo]
[Constructora]"""}


GASTOS = {"p_hormigon": "Hormigón", "p_acero": "Acero", "p_terminaciones": "Terminaciones", "p_mano_obra": "Mano de obra", "p_subcontratos": "Subcontratos", "p_electrico": "Electricidad"}


def ficha(otro, valor, entrega, meses, pago, tareas):
    """«Supuestos de esta simulación»: lo que entró al cálculo, en palabras. Sale de los mismos valores, para que no se contradigan."""
    numero = lambda n: f"{round(n, 2):g}".replace(".", ",")
    uf_dia, tope = valor["contrato_uf"] * valor["multa"] / 100, valor["contrato_uf"] * valor["tope_multa"] / 100
    partidas = (otro or {}).get("partidas")
    reparto = [(p["nombre"], p["pct"]) for p in partidas.values()] if partidas else [(n, valor[k]) for k, n in GASTOS.items()]
    reparto += [("Gastos generales", valor["p_generales"])]
    reparto += [("Margen previsto", 100 - sum(x for _, x in reparto))]
    largo = otro["tamano"] if partidas else f"{otro['pisos']} casas, en {len({t['pisos'][0] for t in tareas.values()})} etapas" if otro and otro["tipo"] == "casas" else f"{otro['pisos'] if otro else PISOS} pisos"
    return {"datos": [["Tamaño", largo], ["Plazo de obra", f"{meses} meses, hasta el {hablada(entrega)}"], ["Presupuesto", f"{miles(valor['contrato_uf'])} UF sin IVA"],
                      ["Caja inicial", f"{miles(valor['caja_constructora_uf'])} UF"], ["Pago pactado", f"A {pago['dias_pactados']} días"], ["Pago avisado", f"A {pago['dias_avisados']} días"],
                      ["Multa por atraso", f"{numero(uf_dia)} UF por día, con tope de {miles(tope)} UF"]],
            "reparto": [[n, round(x, 2)] for n, x in reparto]}


def caso(avisado=DIAS_AVISADOS, proyecto=None):
    """El caso con el pago a esos días, como lo ve el agente de financiamiento."""
    if proyecto:
        datos = proyectos_3d.financiamiento(proyecto, caso()["proyecto"]["supuestos"])  # el mismo valor de la UF
        datos["pago"]["dias_avisados"] = avisado
        return datos
    datos = leer("financiamiento")
    datos["pago"]["dias_avisados"] = avisado
    obras = json.loads((RAIZ / "datos/edificio-api.json").read_text(encoding="utf-8"))
    datos["proyecto"] = next(o for o in obras if o["rol"] == datos["proyecto"]["proyecto_del_edificio"])
    return datos


def cierres(proyecto):
    """Caja al cierre de cada mes, en millones, según el motor."""
    return {m["mes"]: m["saldo"] for m in motor.falta_caja.indicadores(proyecto)["meses"]}


def cajas_del_motor(p, datos):
    """(salida recomendada, caja con pago tardío, caja con esa salida, el proyecto con esa salida), con la obra a ritmo normal."""
    financiamiento = agente("agente-financiamiento")
    c = financiamiento.comparar(datos)
    mejor = next(o for o in c["opciones"] if o["id"] == c["recomendada"])
    meses = {x["mes"] for x in mejor.get("ceder", [])}  # vacío si basta la línea del banco
    ceder = {m for m in motor.meses_de_cobro(p, datos["horizonte_meses"]) if motor.fecha_de(p, m).isoformat() in meses}
    con = financiamiento.con_factoring(p, datos, ceder)[0]
    con = motor.con_linea(con, datos["linea"]["tasa_mensual_pct"], datos["linea_roja_clp"], datos["horizonte_meses"])[0]
    return mejor, cierres(motor.atrasar(p, datos["pago"]["dias_avisados"] - datos["pago"]["dias_pactados"])), cierres(con), con


def grilla(clave):
    """Los tres plazos de una obra de la grilla, en un solo archivo. Una línea por plazo, para que pese poco."""
    return "{\n" + ",\n".join(f'"{plazo}":' + json.dumps(simular(plazo, clave), ensure_ascii=False, separators=(",", ":")) for plazo in PLAZOS) + "\n}\n"


def archivo_grilla(clave):
    return RAIZ / f"pantalla/obra3d-datos-grilla-{clave}.json"


def simular(avisado=DIAS_AVISADOS, proyecto=None, gantt=None):
    """Los dos futuros de la obra si avisan que pagarán a `avisado` días. Sin `proyecto`, es el Edificio T3. `gantt` es la carta que subió una persona."""
    otro, datos = proyectos_3d.proyecto(proyecto) if proyecto else None, caso(avisado, proyecto)
    plan = {"fecha": proyectos_3d.HOY, "fecha_avance": proyectos_3d.MEDIDO, "partidas": [x for x in otro["tareas"] if x["avance_pct"] is not None]} if otro else leer("planificacion")
    nombre, pisos = (otro["nombre"], otro["pisos"]) if otro else ("Edificio T3", PISOS)
    p, hoy = motor.preparar(datos["proyecto"]), date.fromisoformat(plan["fecha"])
    uf = next(s for s in p["supuestos"] if s["id"] == "uf")
    valor = otro["parametros"] if otro else {x[0]: x[4] for x in parametros.P}  # la columna «valor de hoy» del caso
    inicio = date.fromisoformat(p["mes_inicio"])
    entrega = fin_de_mes(p, max(m for x in p["partidas"] if x["tipo"] == "mano_obra" for m in x["flujo"]))  # el último mes con cuadrillas

    tareas = gantt_3d.tareas(gantt["partidas"]) if gantt else programa_de(proyecto, hoy) if otro else programa(inicio, entrega, hoy)
    if gantt:
        inicio, entrega = min(inicio, *(t["plan"][0] for t in tareas.values())), max(t["plan"][1] for t in tareas.values())
    medir = lambda x: agente("agente-planificacion").atraso(date.fromisoformat(x["inicio"]), date.fromisoformat(x["termino"]), x["avance_pct"],
                                                           date.fromisoformat(plan["fecha_avance"]), x["avance_programado_pct"])[0]
    atrasada = max((x for x in plan["partidas"] if x["critica"]), key=medir)
    propio, parte = 0 if gantt else medir(atrasada), date.fromisoformat(atrasada["inicio"])

    mejor, normal, rescatada, con = cajas_del_motor(p, datos)
    ayuda = {m: rescatada[m] - normal[m] for m in normal}
    ayuda = {m: x - ayuda.get(m - 1, 0) for m, x in ayuda.items()}  # por mes, no acumulada
    demora = avisado - datos["pago"]["dias_pactados"]
    frenada, sigue = ({m["mes"]: m for m in frenar(p, demora, x)} for x in (None, ayuda))
    parte_caja = date.fromisoformat(p["mes_inicio"])
    mes_de = lambda d: (d.year - parte_caja.year) * 12 + d.month - parte_caja.month + 1
    ritmo = lambda corrida, d: corrida[mes_de(d)]["ritmo"] if mes_de(d) in corrida else 1
    plata = dia(hoy, DIAS_TRAMITE)
    ritmos = {"sin_actuar": lambda d: ritmo(frenada, d), "rescate": lambda d: ritmo(frenada if d <= plata else sigue, d)}
    casos = {k: gantt_3d.Programa(r, tareas, hoy, "lento" if k == "sin_actuar" else "mejorado", entrega) if gantt else Escenario(r, tareas, hoy, propio) for k, r in ritmos.items()}
    linea = lambda cierre: [(fin_de_mes(p, m).toordinal(), motor.a_pesos(v)) for m, v in sorted(cierre.items())]
    caja = {"sin_actuar": linea({**{m: v for m, v in normal.items() if m <= p["mes_actual"]}, **{m: x["caja"] for m, x in frenada.items()}}), "rescate": linea(rescatada)}
    sin_plata = [x for x in caja["sin_actuar"] if x[0] <= plata.toordinal()] + [(plata.toordinal(), interpolar(caja["sin_actuar"], plata.toordinal()))]
    caja["rescate"] = sin_plata + [x for x in caja["rescate"] if x[0] > plata.toordinal()]  # sube recién cuando llega la plata
    faltaria = lambda k, d: 0 if k == "rescate" and d >= plata else max(0, -round(interpolar(linea(normal), d.toordinal())))

    de_la_linea = {k: next((x["flujo"] for x in con["partidas"] if x["id"] == f"linea_{k}_1"), {}) for k in ("giro", "pago")}
    deuda, cupo = {}, datos["linea"]["cupo_clp"] / motor.MILLON
    for m in range(p["mes_actual"] + 1, max(rescatada) + 1):
        giro, pago = (de_la_linea[k].get(m, {"proyectado": 0})["proyectado"] for k in ("giro", "pago"))
        deuda[m] = deuda.get(m - 1, 0) + giro - pago
    disponible = lambda d: round(interpolar(linea({m: cupo - x for m, x in deuda.items()}), d.toordinal())) if d >= plata else 0

    cobros = {"plan": flujo(p, COBRO, "ingreso"), "sin_actuar": {m: x["cobro"] for m, x in frenada.items()}, "rescate": flujo(con, COBRO, "ingreso")}
    quedan = [x for m, x in cobros["plan"].items() if m > p["mes_actual"]]

    def entra(k, d):
        """Lo que paga la inmobiliaria ese mes contra lo que tocaba en el plan. Sin cobros en el plan, contra el promedio."""
        m = mes_de(d)
        return 1 if d < hoy else round(min(1, cobros[k].get(m, 0) / cobros["plan"].get(m, sum(quedan) / len(quedan))), 4)
    fin = dia(max(e.entrega for e in casos.values()), 14)

    precio, pct = valor["contrato_uf"], valor["multa"] if otro else leer("contratos")["condiciones"]["multa"]["valor"]
    uf_dia, tope = precio * pct / 100, precio * valor["tope_multa"] / 100
    multa = lambda dias: round(min(uf_dia * max(0, dias), tope))
    pide = (casos["rescate"].entrega - entrega).days - propio  # solo lo que causó el cambio de pago

    def foto(k, d):
        e, x = casos[k], d.toordinal()
        return {"avance": {t["id"]: round(e.avance(t, d), 4) for t in tareas.values()}, "atraso_dias": e.atraso(d, parte),
                "multa_uf": multa((min(d, e.entrega) - entrega).days), "caja_clp": round(interpolar(caja[k], x)),
                "caja_falta_clp": faltaria(k, d), "pago": "atrasado" if d >= hoy and demora > 0 else "al_dia", "flujo": entra(k, d),
                **({"linea_disponible_clp": disponible(d)} if k == "rescate" else {})}

    cortes = {dia(inicio, n) for n in range(0, (fin - inicio).days + 1, 14 if otro and (otro.get("escala") or otro.get("partidas")) else 7)} | {dia(hoy, -1), hoy, dia(plata, -1), plata, entrega, fin} | {e.entrega for e in casos.values()}
    for m in range(1, 60):  # el motor cierra por mes: ahí la cifra es exacta. El flujo cambia el día 1
        cortes |= {d for d in (motor.fecha_de(p, m), fin_de_mes(p, m)) if d <= fin}
    dias = [{"fecha": d.isoformat(), "plan": {t["id"]: round(interpolar([((x - hoy).days, i) for i, x in enumerate(t["plan"])] if gantt else curva(t, hoy), (d - hoy).days), 4) for t in tareas.values()},
             "sin_actuar": foto("sin_actuar", d), "rescate": foto("rescate", d)} for d in sorted(cortes)]

    iso = lambda par: [x.isoformat() for x in par]
    tarde = (casos["sin_actuar"].entrega - entrega).days
    cuanto, total = f"{round(tarde / 30)} meses" if tarde >= 45 else f"{tarde} días", multa(tarde)
    multas = f"llega al tope de {miles(tope)}" if total >= tope else f"cerca de {miles(min(tope, round(total, -3 if total >= 2000 else -1)))}"
    cede, (hoyo, espera) = mejor.get("facturas", 0), [-min(x for _, x in c) / motor.MILLON for c in (caja["sin_actuar"], caja["rescate"])]
    quien, lento = ("Banco y factoring", "El banco y el factoring demoran") if cede else ("Línea del banco", "El banco demora")
    alcanza, solo_factoring = mejor["id"] == "caja_propia", mejor["id"] == "factoring"
    if solo_factoring:
        quien, lento = "Factoring", "El factoring demora"
    pide_plazo = pide > 0 and not alcanza  # sin días que pedir no hay carta
    millones = f"{mejor['costo_clp'] / motor.MILLON:.1f}".replace(".", ",")
    salida = {
        "rotulo": "Simulación", "obra": nombre, "pisos": pisos, "uf_clp": uf["valor"], "uf_fecha": uf["fecha"],
        "fechas": {"inicio": inicio.isoformat(), "hoy": hoy.isoformat(), "aviso": hoy.isoformat(), "entrega_plan": entrega.isoformat(),
                   "entrega_sin_actuar": casos["sin_actuar"].entrega.isoformat(), "entrega_rescate": casos["rescate"].entrega.isoformat(), "fin": fin.isoformat()},
        "pago": {"pactado_dias": datos["pago"]["dias_pactados"], "avisado_dias": avisado},
        "multa": {"uf_dia": uf_dia, "tope_uf": tope, "por_confirmar": True},
        "tareas": [{**{k: t[k] for k in ("id", "nombre", "partida", "pisos", "critica", "supuesta")}, "plan": iso(t["plan"]),
                    **{k: iso(e.fechas[t["id"]]) for k, e in casos.items()}} for t in tareas.values()],
        "dias": dias,
        "textos": {"atraso": f"Si nadie decide, la entrega se atrasa unos {cuanto}.",
                   "multa": f"Multa: {multas} UF, proyectada y por confirmar."},
        "rescate": {"titulo": f"{quien}: la obra sigue",
                    "mensaje": f"La obra retoma su ritmo. Nueva entrega: {hablada(casos['rescate'].entrega)}.",
                    "costo_clp": mejor["costo_clp"], "multa_sin_uf": multa(propio + pide), "multa_con_uf": multa(propio),
                    "condicion": f"Solo si aceptan {en_dias(pide)} más, la multa baja de {miles(multa(propio + pide))} a {miles(multa(propio))} UF. Aún no responde." if pide_plazo else "No hace falta pedir más plazo."},
        "carta": carta(pide, entrega, hoy, avisado, nombre, otro and otro.get("mandante", {}).get("para")) if pide_plazo else None,
        "ficha": ficha(otro, valor, entrega, mes_de(entrega), datos["pago"], tareas),
        "supuestos": [
            "La obra, el programa y las cifras son supuestos.",
            f"Unos {cuanto} de atraso, con una regla simple: se avanza lo que se puede pagar.",
            f"La obra ya traía {propio} días de atraso y {f'pierde {pide} más hasta que llega la plata' if pide else 'no pierde más con el rescate'}. No contamos días recuperados.",
            "Multa que se arriesga si no se pide a tiempo el aumento de plazo. Depende del contrato.",
            "Freno: la obra avanza solo lo que puede pagar. Cada mes se pagan primero los gastos generales y el IVA. Si lo que queda cubre la mitad de la obra del mes, avanza la mitad. Lo no hecho se corre: no se paga ni se cobra todavía. Los días perdidos no se recuperan.",
            f"«En caja» es la plata con la obra frenada. Lo que falta para seguir al ritmo normal es otra pregunta: cuánto se necesitaría con pagos a {avisado} días. No se suman. Ninguna descuenta el atraso que la obra ya trae ni la multa.",
            *([f"Sin decidir, en los meses más justos ni con la obra detenida alcanza para los gastos generales y el IVA: faltan hasta ${miles(hoyo)} millones."] if hoyo >= 0.5 else []),
            *([f"Con el rescate también faltan hasta ${miles(espera)} millones mientras llega la plata. Hay que cubrirlos aparte: el costo no los incluye."] if espera >= 0.5 else []),
            "Las cifras de caja son de cierre de mes. Entre cierres se dibuja una recta.",
            "El último avance medido se usa como el de hoy.",
            "Una tarea que no ha partido hereda el mayor atraso de las tareas de las que depende. No se usan holguras.",
            f"El programa no cubre toda la obra: llega al piso {PISO_CORTE} en tabiques, electricidad y terminaciones. Los pisos {PISO_CORTE + 1} al {PISOS} siguen el mismo ritmo por piso, y las terminaciones cierran el día de la entrega.",
            f"La obra gruesa de los pisos 1 al {PISO_CORTE} se da por terminada. Sus fechas son supuestas.",
            f"La fecha de entrega es supuesta: {hablada(entrega)}, el último día de la obra en el modelo de caja.",
            f"Multa por confirmar: {str(pct).replace('.', ',')} % diario de {miles(precio)} UF, el precio del contrato sin IVA. Son {miles(uf_dia)} UF por día desde la entrega. El tope de {valor['tope_multa']} % es supuesto: el contrato del caso no trae tope.",
            "Desde el aviso los pagos van atrasados hasta el final. Los puntos que caen al estanque muestran lo que paga la inmobiliaria cada mes, comparado con el plan. Sin actuar también bajan porque la obra frenada cobra menos."
            + (" En el rescate bajan más cuando paga una factura cedida, porque esa plata va al factoring." if cede else ""),
            *([f"La cuenta es mensual: reparte cada pago a {avisado} días entre dos meses. Si llega entero en el segundo, falta más plata y hay que recalcular el rescate."] if demora % 30 else []),
            f"Rescate: usar la línea del banco{f' y ceder {cede} facturas cuando se presenten' if cede else ', sin ceder facturas'}. Cuesta ${millones} millones y en los meses más justos la caja queda en ${miles(max(0, mejor['caja_minima_clp']))}: ahí cubre la línea del banco, hasta su cupo.",
            f"{lento} {DIAS_TRAMITE} días en entregar la plata, hasta el {hablada(plata)}. Es un supuesto prudente y sin fuente. {'Hasta entonces la obra se frena igual: de ahí ' + ('sale el día que se pide' if pide == 1 else f'salen los {pide} días que se piden') if pide else 'La obra no pierde días mientras llega'}. El costo del rescate y los cierres de mes no incluyen esa demora.",
        ],
    }
    if gantt:
        return con_gantt(salida, gantt, casos, entrega, mejor, avisado, multa)
    if not otro:
        return {**salida, "alcanza": True, "carta": None, "textos": {**salida["textos"], "atraso": "La caja alcanza: pagar más tarde no frena la obra."}} if alcanza else salida
    # Los otros proyectos: qué son, qué se supuso y, si la caja alcanza, que no hay nada que rescatar.
    salida |= {"proyecto": proyecto, "tipo": otro["tipo"], "alcanza": alcanza}
    fuera = ("El programa no cubre", "La obra gruesa de los pisos", *(("Rescate:", "El banco", "La obra ya traía", "Freno:", "«En caja»", "Multa que se arriesga") if alcanza else ()))
    salida["supuestos"] = [x for x in salida["supuestos"] if not x.startswith(fuera)] + [
        f"El contrato, el presupuesto, el programa, la caja y la línea de este proyecto son propios. La caja parte con {miles(valor['caja_constructora_uf'])} UF y el contrato es de {miles(precio)} UF.",
        "La plata de cada mes sale del mismo modelo del Edificio T3 y las salidas, del agente de financiamiento."]
    if partidas := otro.get("partidas"):
        dueno = otro["mandante"]
        salida |= {"partidas": {k: p["nombre"] for k, p in partidas.items()}, "parte": otro["parte"], "mandante": dueno["nombre"]}
        salida["supuestos"] = [x.replace("la inmobiliaria", dueno["texto"]) for x in salida["supuestos"]]
        salida["supuestos"].insert(1, f"Es una obra privada: paga {dueno['texto']}. Cada partida se gasta pareja entre el inicio y el término de sus tareas.")
    if otro.get("escala"):
        base = proyectos_3d.PROYECTOS[otro["escala"]]
        salida["supuestos"].append(f"Es una escala de «{base['nombre']}»: contrato, caja inicial y línea crecen en proporción al tamaño, el presupuesto en % es el mismo y la obra dura {otro['meses']} meses.")
    if alcanza:
        salida["textos"]["atraso"] = "La caja alcanza: pagar más tarde no frena la obra."
        salida["supuestos"].insert(1, f"Con pagos a {avisado} días, en el peor mes la caja queda en ${miles(mejor['caja_minima_clp'] / motor.MILLON)} millones. No hace falta pedir plata.")
        salida["supuestos"] = [x for x in salida["supuestos"] if "regla simple" not in x]
    return salida


def con_gantt(d, gantt, casos, entrega, mejor, avisado, multa):
    """Cambia lo que se dice cuando el programa viene de un archivo: se decide el plan mejorado y, si la caja no alcanza, también la plata."""
    sin, con, demora = casos["sin_actuar"].entrega, casos["rescate"].entrega, avisado > d["pago"]["pactado_dias"]
    falta, gana, tarde = mejor["id"] != "caja_propia", (sin - con).days, (sin - entrega).days
    frente = (entrega - con).days
    al_plan = f"{en_dias(frente)} antes del plan" if frente > 0 else f"{en_dias(-frente)} después del plan" if frente else "en la fecha del plan"
    corta = lambda f: f"{f.day} {MESES[f.month - 1][:3]} {f.year}"
    costo = f"${mejor['costo_clp'] / motor.MILLON:.1f} millones".replace(".", ",")
    cuando = f"termina el {hablada(sin)}"
    d["textos"] |= {"atraso": f"Si nadie decide, {cuando}", "cambio": f"Tu Gantt, con pago a {avisado} días" if demora else "Esta es la obra de tu Gantt",
                    "freno": f"Sin decidir, {cuando}", "boton": "Mejorar el plan y la caja" if falta else "Usar el plan mejorado"}
    d["rescate"] |= {"titulo": f"{d['rescate']['titulo'].split(':')[0] if falta else 'Plan mejorado'}: la obra sigue",
                     "dice": f"Plan mejorado y {d['rescate']['titulo'].split(':')[0].lower()}: cuesta {costo}" if falta else f"Plan mejorado: {al_plan}"}
    d["cierre"] = {"sin": ["Sin decidir:", corta(sin), f"{en_dias(tarde)} después del plan" if tarde > 0 else "en la fecha del plan"],
                   "con": ["Decidiendo a tiempo:", corta(con), al_plan, f"{costo} de financiamiento" if falta else "Sin pedir plata"],
                   "letra": f"Multas: {miles(multa(tarde))} UF contra {miles(multa((con - entrega).days))} UF. Proyectado, por confirmar."}
    d["alcanza"] = gana <= 0 and not falta
    d["archivo"] = gantt["archivo"]
    d["supuestos"] = [f"Las partidas, las fechas y el avance salen de tu archivo «{gantt['archivo']}».",
                      "Sin decidir: cada partida en curso sigue al ritmo que lleva. Decidiendo: se usan las fechas del plan mejorado, que revisa y aprueba el jefe de obra.",
                      "El gasto de cada mes sale de los datos de la obra, no de tu archivo. Si el plan mejorado adelanta partidas, esa plata también se necesita antes.",
                      "Lo que el archivo no ubica en un piso se dibuja en el primero, y la cubierta arriba.",
                      *(x for x in d["supuestos"] if x.startswith(("Freno:", "«En caja»", "Las cifras de caja", "Multa que se arriesga", "Rescate:", "El banco")) and (falta or not x.startswith(("Rescate:", "El banco"))))]
    return d


def texto(d):
    """Una línea por tarea y por fecha, para que los cambios se lean en git."""
    partes = []
    for k, v in d.items():
        if k in ("tareas", "dias"):
            v = "[\n" + ",\n".join("  " + json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in v) + "\n ]"
        else:
            v = json.dumps(v, ensure_ascii=False, indent=1).replace("\n", "\n ")
        partes.append(f" {json.dumps(k)}: {v}")
    return "{\n" + ",\n".join(partes) + "\n}\n"


if __name__ == "__main__" and "--archivos" in sys.argv:
    pedido = json.load(sys.stdin)
    try:
        print(json.dumps(simular(pedido["dias"], gantt=pedido.get("gantt")), ensure_ascii=False))
    except ValueError as e:
        sys.exit(str(e))
elif __name__ == "__main__":
    for plazo in PLAZOS:
        archivo(plazo).write_text(texto(simular(plazo)), encoding="utf-8")
        for proyecto in proyectos_3d.PROYECTOS:
            archivo(plazo, proyecto).write_text(texto(simular(plazo, proyecto)), encoding="utf-8")
        print(f"Listo: pago a {plazo} días")
    for clave in (*proyectos_3d.CLAVES, *proyectos_3d.OTRAS):
        archivo_grilla(clave).write_text(grilla(clave), encoding="utf-8")
    print(f"Listo: {len(proyectos_3d.CLAVES)} obras de la grilla y {len(proyectos_3d.OTRAS)} con partidas propias")
