"""Encuentra los problemas de una carta Gantt y propone un programa mejor. Solo reglas que se pueden explicar: sin IA, sin red y sin reloj.

No acorta ninguna partida, no supone más cuadrillas y nunca entrega un término peor que el proyectado. Los días son corridos.
La cuenta de fechas y holguras es la misma del pronóstico de Bunker: bunker_shared.programa.
"""
import re
from datetime import date, timedelta

from bunker_shared.programa import atraso, cronograma, desfase, leer_partidas, por_hacer

MUERTO = 3  # supuesto: menos de 3 días entre dos partidas es un fin de semana o el orden normal de la obra
CARGADO = 1.5  # supuesto: un mes está cargado si junta una vez y media el gasto de un mes promedio
COLCHON = 7  # días de holgura que siempre se dejan al correr una partida
PRUEBA = 7  # días del traslape que se pregunta
COMPRA = re.compile(r"\b(?:compra|orden de compra|fabricaci[oó]n|suministro|adquisici[oó]n|pedido|importaci[oó]n|procurement|purchase)", re.I)
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
UN = timedelta(days=1)
dias = lambda n: "1 día" if n == 1 else f"{n} días"
corta = lambda f: f"{f.day} de {MESES[f.month - 1]}"
mes = lambda m: f"{MESES[m[1] - 1]} de {m[0]}"


def plata(n, unidad):
    cifra = f"{n:,.0f}" if n >= 100 or n == int(n) else f"{n:,.1f}"
    cifra = cifra.replace(",", "_").replace(".", ",").replace("_", ".")
    return {"pesos": f"${cifra}", "millones": f"${cifra} millones"}.get(unidad, f"{cifra} {unidad}".replace(" sin unidad", ""))


class Plan:
    """Las partidas con sus reglas de espera y las cuentas que se repiten sobre ellas."""

    def __init__(self, g):
        self.x, self.mas, self.medido = leer_partidas(g), {p["id"]: p for p in g["partidas"]}, date.fromisoformat(g["fecha_avance"])
        self.escrito = {}  # enlaces que las fechas del Excel no respetan: {(partida, espera): días que se adelantó}
        for id, x in self.x.items():
            for d in list(x["desfase"]):
                natural = (x["inicio"] - self.x[d]["termino"]).days - 1
                if x["avance"] > 0:
                    del x["desfase"][d]  # ya partió: eso es un hecho
                elif natural < x["desfase"][d]:
                    if x["desfase"][d] == 0 and -natural <= (self.mas[id]["traslape"] or 0):
                        x["desfase"][d] = natural  # el Excel ya permite ese traslape
                    elif self.x[d]["avance"] < 100:
                        self.escrito[id, d] = x["desfase"][d] - natural
        self.abiertas = [id for id, x in self.x.items() if x["avance"] < 100]
        self.sin_partir = [id for id in self.abiertas if not self.x[id]["avance"]]
        self.siguen = {id: [] for id in self.x}
        for id, x in self.x.items():
            for d in x["espera"]:
                self.siguen[d].append(id)

    def fechas(self, piso=None, peor=False):
        return cronograma(self.x, peor, piso)

    def inicio(self, id, c):
        x = self.x[id]
        return min(x["inicio"], self.medido) if x["avance"] else c[id][0] - timedelta(days=por_hacer(x) - 1)

    def libre(self, id, c, sin=None):
        """El primer día en que podría partir, según lo que espera y la fecha del avance."""
        return max([self.medido, *(c[d][0] + timedelta(days=desfase(self.x, self.x[id], d) + 1) for d in self.x[id]["espera"] if d != sin)])

    def ultima(self, id, c):
        """La partida que espera y que la deja partir al final."""
        return max(self.x[id]["espera"], key=lambda d: c[d][0] + timedelta(days=desfase(self.x, self.x[id], d)), default=None)

    def anteriores(self, id):
        vistas, faltan = set(), list(self.x[id]["espera"])
        while faltan:
            if (d := faltan.pop()) not in vistas:
                vistas.add(d)
                faltan += self.x[d]["espera"]
        return vistas

    def gasto(self, c):
        """Lo que falta gastar, por mes: el costo de cada partida se reparte parejo en los días que le quedan."""
        meses = {}
        for id in self.abiertas:
            costo, desde, hasta = (self.mas[id]["costo"] or 0) * (1 - self.x[id]["avance"] / 100), max(self.medido, self.inicio(id, c)), c[id][0]
            largo = (hasta - desde).days + 1
            while costo and desde <= hasta:
                fin = min(hasta, (desde.replace(day=28) + timedelta(days=4)).replace(day=1) - UN)
                k = desde.year, desde.month
                meses[k] = meses.get(k, 0) + costo * ((fin - desde).days + 1) / largo
                desde = fin + UN
        return meses


final = lambda c: max(f for f, _ in c.values())


def ciclo(g):
    """Los nombres de las partidas que se esperan entre ellas, o nada."""
    espera, nombre, vistas = {p["id"]: p["depende_de"] for p in g["partidas"]}, {p["id"]: p["nombre"] for p in g["partidas"]}, set()
    for id in espera:
        camino, en = [(id, iter(espera[id]))], {id}
        while camino and id not in vistas:
            d = next(camino[-1][1], None)
            if d is None:
                vistas.add(camino[-1][0])
                en.discard(camino.pop()[0])
            elif d in en:
                ids = [i for i, _ in camino]
                return [nombre[i] for i in [d, *reversed(ids[ids.index(d):])]]
            elif d not in vistas:
                camino.append((d, iter(espera[d])))
                en.add(d)
    return []


def cumple(p, c, piso_real):
    """Comprueba el resultado aparte de quien lo calculó: duraciones, esperas, traslapes permitidos y que no termine después."""
    for id, x in p.x.items():
        if x["avance"] == 100:
            assert c[id][0] == (x["terminada_el"] or x["termino"]), "movió una partida terminada"
            continue
        parte = p.inicio(id, c)
        if x["avance"]:
            assert c[id][0] >= min(x["termino"], p.medido + timedelta(days=por_hacer(x) - 2)), "acortó una partida en curso"
            continue
        assert parte >= p.medido and (c[id][0] - parte).days + 1 == por_hacer(x), "una partida parte en el pasado o cambió de duración"
        for d in x["espera"]:
            permitido = p.x[id]["desfase"].get(d, min(0, (x["inicio"] - p.x[d]["termino"]).days - 1))
            assert (parte - c[d][0]).days - 1 >= permitido, "una partida parte antes que lo que espera"
            assert d not in x["desfase"] or permitido >= -max(p.mas[id]["traslape"] or 0, -p.declarado[id, d]), "traslapa más de lo permitido"
    assert final(c) <= final(piso_real), "termina después que el proyectado"


def mejorar(g):
    """Todo lo que se muestra y se escribe en el Excel. `g` es lo que entregó gantt_leer."""
    p = Plan(g)
    x, mas, medido = p.x, p.mas, p.medido
    p.declarado = {(id, d): v for id in x for d, v in x[id]["desfase"].items()}
    plan, real, lento = max(v["termino"] for v in x.values()), p.fechas(), p.fechas(peor=True)
    piso_real = {id: x[id]["termino"] + timedelta(days=atraso(x[id], False)) for id in x}
    pronto = {id: medido + timedelta(days=por_hacer(x[id]) - 1) for id in x}
    nombre = lambda id: x[id]["nombre"]

    # Una compra que frena a otra partida y que nada impide pedir antes.
    tardias = {}
    for id in p.sin_partir:
        if not COMPRA.search(nombre(id)) or mas[id]["fija"] or (p.inicio(id, real) - p.libre(id, real)).days < MUERTO:
            continue
        for s in p.siguen[id]:
            if not x[s]["avance"] and p.ultima(s, real) == id and (p.inicio(s, real) - p.libre(s, real, sin=id)).days >= MUERTO and p.inicio(s, real) == p.libre(s, real):
                tardias.setdefault(id, s)

    # 1. Cada partida parte apenas terminan las que espera. Sin predecesoras, o si falta una, no se sabe qué la frena: se queda en su fecha.
    mueve = [id for id in p.sin_partir if not mas[id]["fija"] and (x[id]["espera"] or id in tardias)]
    piso = piso_real | {id: pronto[id] for id in mueve} | {id: min(piso_real[id], pronto[id]) for id in p.abiertas if x[id]["avance"]}
    meta = final(p.fechas(piso))

    # 2. Si sigue atrasada, traslapa solo donde el Excel lo permite y solo lo necesario.
    tope = {}
    for id in p.sin_partir:
        for d in x[id]["espera"]:
            if (t := mas[id]["traslape"]) and x[id]["desfase"].get(d) is not None and -t < x[id]["desfase"][d] <= 0 and x[d]["avance"] < 100:
                tope.setdefault(id, {})[d] = min(t, x[d]["plazo"] - 1, por_hacer(x[id]))

    def traslapar(id, n):
        for d, t in tope[id].items():
            x[id]["desfase"][d] = min(p.declarado[id, d], -min(n, t))
    if meta > plan and tope:
        for id in tope:
            traslapar(id, 10**6)
        meta = max(plan, final(p.fechas(piso)))
        _, usa = p.fechas(piso), {}
        for id in reversed(tope):
            bajo, alto = 0, max(tope[id].values())
            while bajo < alto:
                traslapar(id, medio := (bajo + alto) // 2)
                bajo, alto = (bajo, medio) if final(p.fechas(piso)) <= meta else (medio + 1, alto)
            traslapar(id, bajo)
    # 3. Solo se mueve lo que adelanta la entrega: el resto se queda en su fecha y no adelanta gastos.
    if meta >= final(real):
        piso = dict(piso_real)
        for id in tope:
            traslapar(id, 0)
    else:
        for id in reversed([i for i in x if i in mueve]):
            piso[id] = piso_real[id]
            if final(p.fechas(piso)) > meta:
                piso[id] = pronto[id]
    c = p.fechas(piso)
    traslapadas = {id: n for id in tope if (n := max(p.declarado[id, d] - x[id]["desfase"][d] for d in tope[id])) > 0}

    # 4. Con costos, corre partidas con holgura para que los pagos no se junten en un mes. Nunca toca la entrega.
    gastos = [p.gasto(real), p.gasto(c)]
    cargado = lambda m: max(m, key=m.get) if len(m) > 2 and max(m.values()) >= CARGADO * sum(m.values()) / len(m) else None
    quieto = piso
    corridas, cual, peor = {}, cargado(gastos[0]), lambda m: (max(m.values(), default=0))
    if cual or cargado(gastos[1]):
        vueltas, cuantas = (12, 12) if len(p.abiertas) <= 200 else (3, 4)  # en una carta muy larga, solo las que más pesan
        for _ in range(vueltas):
            m = p.gasto(c)
            pico, mejor = max(m, key=m.get), None
            toca = [id for id in p.sin_partir if mas[id]["costo"] and id not in corridas and id not in tardias and c[id][1] >= COLCHON + 7 and (p.inicio(id, c).year, p.inicio(id, c).month) <= pico <= (c[id][0].year, c[id][0].month)]
            for id in sorted(toca, key=lambda i: -mas[i]["costo"] / por_hacer(x[i]))[:cuantas]:
                for n in range(7, c[id][1] - COLCHON + 1, 7 * (1 + c[id][1] // 70)):
                    otra = piso | {id: c[id][0] + timedelta(days=n)}
                    alto = peor(p.gasto(cx := p.fechas(otra)))
                    if final(cx) <= final(c) and alto < (mejor[0] if mejor else m[pico] * .97):
                        mejor = alto, id, n, otra, cx
            if not mejor:
                break
            _, id, n, piso, nueva = mejor
            corridas[id] = n, pico, c[id][1]
            c = nueva
        if corridas and max(p.gasto(c).values()) > max(gastos[0].values()) * .97:  # no alcanza a notarse: no se mueve por mover
            corridas, piso, c = {}, quieto, p.fechas(quieto)
    gastos[1] = p.gasto(c)
    cumple(p, c, real)
    ganados = (final(real) - final(c)).days

    # Los problemas, cada uno con lo que le cuesta a la entrega: cuánto más tarde terminaría si fuera el único sin arreglar.
    problemas, preguntas = [], []
    anotar = lambda tipo, id, que, propone, n, entrega=0: problemas.append({"tipo": tipo, "id": id, "partida": nombre(id) if id else "", "que": que, "propone": propone, "dias": n, "entrega": entrega})
    vuelve = lambda id, n: (final(p.fechas(piso | {id: c[id][0] + timedelta(days=n)})) - final(c)).days
    motivo, cortas = {}, []
    for id in mueve:
        hueco = (p.inicio(id, real) - p.libre(id, real)).days
        if piso[id] != pronto[id] or id in corridas:
            continue
        if hueco < MUERTO:
            cortas += [hueco] if hueco > 0 else []
            continue
        d, frena = p.ultima(id, real), len(p.siguen[id])
        ajenas = p.anteriores(id)
        fila = next((y for y in x if y not in ajenas and y != id and 0 <= (x[id]["inicio"] - x[y]["termino"]).days - 1 < MUERTO and id not in p.anteriores(y)), None) if d else None
        de_mas = f". Frena a {frena} partidas" if frena > 1 else ""
        desde = f"apenas termine «{nombre(d)}»" if d and p.libre(id, c) > medido else "ya"
        if id in tardias:
            anotar("compra tardía", id, f"Se pide {dias(hueco)} más tarde de lo que se puede y frena a «{nombre(tardias[id])}»{de_mas}", f"Pedirla el {corta(p.inicio(id, c))}, no el {corta(p.inicio(id, real))}", hueco, vuelve(id, hueco))
            motivo[id] = f"Se pide antes, porque frena a «{nombre(tardias[id])}»"
        elif fila:
            anotar("en fila sin necesidad", id, f"Parte después de «{nombre(fila)}», pero según las predecesoras no depende de ella{de_mas}", f"Partir {desde}, en paralelo. Confirma que no usan la misma cuadrilla", hueco, vuelve(id, hueco))
            motivo[id] = f"No depende de «{nombre(fila)}»: parte {desde}"
        else:
            anotar("tiempo muerto", id, f"Espera {dias(hueco)} sin motivo{f' después de «{nombre(d)}»' if d else ''}{de_mas}", f"Partir {desde}", hueco, vuelve(id, hueco))
            motivo[id] = f"Parte {desde}. Antes esperaba {dias(hueco)} sin motivo"
    if cortas and ganados and not problemas:
        anotar("tiempo muerto", None, f"Hay {len(cortas)} {'esperas cortas' if len(cortas) > 1 else 'espera corta'}, de 1 o 2 días, entre partidas que van una tras otra", "Partir apenas termine la anterior. Puede ser un fin de semana: confírmalo", sum(cortas))
    for (id, d), n in p.escrito.items():
        guarda, x[id]["desfase"][d] = x[id]["desfase"][d], p.declarado[id, d] - n
        corre = (final(real) - final(p.fechas())).days
        x[id]["desfase"][d] = guarda
        anotar("parte antes de tiempo", id, f"Parte {dias(n)} antes de lo que permite «{nombre(d)}», que tiene que terminar primero", f"Ponerla después: el {corta(p.inicio(id, c))}", n, max(0, corre))
        motivo.setdefault(id, f"Partía antes de que terminara «{nombre(d)}»")
    for f in g["faltan"]:
        anotar("predecesora que falta", f["id"], f"Espera a «{f['dice']}», que {f['porque']}", "Escribir cuál es. Mientras tanto no la adelanté", 0)
    for id in p.abiertas:
        if (n := atraso(x[id], False)) >= MUERTO:
            corre = (final(real) - final(p.fechas(piso_real | {id: x[id]["termino"]}))).days
            va, toca = round(x[id]["avance"]), round(min(100, x[id]["programado"]))
            anotar("atraso por avance", id, f"Va en {va} % y debería ir en {toca} %" if va else f"Debió partir el {corta(x[id]['inicio'])} y va en 0 %", "Mover fechas no recupera esto: el jefe de obra define cómo", n, max(0, corre))
    if cual:
        antes, ahora, quienes = gastos[0][cual], max(gastos[1].values()), [f"«{nombre(i)}»" for i in corridas]
        veces = f"{antes / (sum(gastos[0].values()) / len(gastos[0])):.1f}".replace(".", ",")
        mas_de_dos = f" y {len(quienes) - 2} más" if len(quienes) > 2 else ""
        propone = f"Correr {' y '.join(quienes[:2])}{mas_de_dos}, que {'tienen' if len(quienes) > 1 else 'tiene'} holgura. El mes más cargado baja a {plata(ahora, g['unidad'])}" if quienes else \
            f"No encontré cómo bajarlo sin atrasar la entrega{f'. Al adelantar la obra, un mes llega a {plata(ahora, g["unidad"])}: revísalo con finanzas' if ahora > antes * 1.03 else ''}"
        anotar("gastos juntos", None, f"{mes(cual).capitalize()} junta {plata(antes, g['unidad'])}: {veces} veces un mes promedio", propone, 0)
    problemas.sort(key=lambda q: (-q["entrega"], -q["dias"], q["tipo"] != "gastos juntos"))

    # Lo que el Excel no permite afirmar se pregunta.
    if g["con_predecesoras"]:
        for id in p.sin_partir:
            if not x[id]["espera"] and not mas[id]["fija"] and id not in tardias and x[id]["inicio"] > medido + timedelta(days=MUERTO):
                y = next((y for y in x if 0 <= (x[id]["inicio"] - x[y]["termino"]).days - 1 < MUERTO and y != id and id not in p.anteriores(y)), None)
                preguntas.append(f"«{nombre(id)}» no dice a quién espera{f'. ¿De verdad va después de «{nombre(y)}»?' if y else '. ¿Puede partir antes?'}")
        opciones = []
        if final(c) > plan:
            for id in p.sin_partir:
                for d in x[id]["espera"]:
                    if c[id][1] == 0 and mas[id]["traslape"] is None and x[id]["desfase"].get(d) == 0 and (p.inicio(id, c) - c[d][0]).days == 1 and min(x[d]["plazo"] - 1, por_hacer(x[id])) >= PRUEBA:
                        guarda = x[id]["desfase"][d]
                        x[id]["desfase"][d] = -PRUEBA
                        gana = (final(c) - final(p.fechas(piso | {i: pronto[i] for i in mueve}))).days
                        x[id]["desfase"][d] = guarda
                        if gana > 0:
                            opciones.append((-x[d]["plazo"], f"¿«{nombre(id)}» puede partir {PRUEBA} días antes de que termine «{nombre(d)}»? La entrega se adelantaría {dias(gana)}"))
        preguntas = [q for _, q in sorted(opciones)[:2]] + preguntas

    # Lo que esta propuesta no resuelve.
    tipo = lambda t: [q for q in problemas if q["tipo"] == t]
    quedan = []
    if final(c) > plan:
        quedan.append(f"{'Aun así termina' if ganados else 'Termina'} {dias((final(c) - plan).days)} después de lo que dice tu Excel")
    if tipo("en fila sin necesidad") or traslapadas:
        quedan.append("El jefe de obra tiene que confirmar que hay gente para hacer partidas a la vez")
    if q := tipo("atraso por avance"):
        quedan.append(f"{' y '.join(f'«{w['partida']}» ({dias(w['dias'])})' for w in q[:2])}{f' y {len(q) - 2} más' if len(q) > 2 else ''} {'van atrasadas' if len(q) > 1 else 'va atrasada'}, y mover fechas no lo recupera")
    quedan += [f"Falta escribir a quién espera «{q['partida']}»: dice «{f['dice']}» y {f['porque']}" for q, f in list(zip(tipo("predecesora que falta"), g["faltan"]))[:2]]
    if g["unidad"] and max(gastos[1].values(), default=0) > max(gastos[0].values(), default=0) * 1.03:
        quedan.append(f"Adelantar la obra junta más pagos: el mes más cargado sube de {plata(max(gastos[0].values()), g['unidad'])} a {plata(max(gastos[1].values()), g['unidad'])}")

    # Por qué quedó así cada partida.
    filas = []
    for id, v in x.items():
        r, m = [(p.inicio(id, k), k[id][0]) if v["avance"] < 100 else (v["inicio"], k[id][0]) for k in (real, c)]
        d, mueve_dias = p.ultima(id, c), (m[0] - r[0]).days
        if v["avance"] == 100:
            por = "Terminada"
        elif v["avance"]:
            por = f"En curso: le quedan {dias(por_hacer(v))}" + (f". Va {dias(n)} atrasada" if (n := atraso(v, False)) else "")
        elif mas[id]["fija"]:
            por = "Falta su predecesora: no la pongo antes de la fecha que escribiste"
        elif id in corridas:
            por = f"Tiene {dias(corridas[id][2])} de holgura: se corre {dias(corridas[id][0])} para no juntar pagos en {mes(corridas[id][1])}"
        elif id in traslapadas and mueve_dias < 0:
            por = f"Se traslapa {dias(traslapadas[id])} con «{nombre(d)}». El Excel permite hasta {mas[id]['traslape']}"
        elif id in motivo:
            por = motivo[id]
        elif mueve_dias < 0:
            por = f"Se adelanta, porque «{nombre(d)}» termina antes"
        elif mueve_dias > 0:
            por = f"Se corre, porque «{nombre(d)}» termina después"
        elif m[0] > v["inicio"]:
            por = f"Se atrasa, porque «{nombre(d)}» termina después" if d and p.libre(id, c) == m[0] else "Ya debería haber partido"
        else:
            por = "Se mantiene"
        filas.append({"id": id, "clave": mas[id]["clave"], "nombre": v["nombre"], "avance": v["avance"], "original": [v["inicio"], v["termino"]], "proyectado": list(r), "mejorado": list(m), "lento": [v["inicio"] if v["avance"] else p.inicio(id, lento), lento[id][0]] if v["avance"] < 100 else list(r), "dura": v["dura"], "holgura": c[id][1],
                      "manda": real[id][1] == 0 and v["avance"] < 100, "manda_despues": c[id][1] == 0 and v["avance"] < 100, "espera": [(d, desfase(x, v, d)) for d in v["espera"]], "fija": mas[id]["fija"], "faltan": [f["dice"] for f in g["faltan"] if f["id"] == id],
                      "traslape": mas[id]["traslape"], "costo": mas[id]["costo"], "por": por})
    filas.sort(key=lambda f: next(i for i, q in enumerate(g["partidas"]) if q["id"] == f["id"]))
    return {"medido": medido, "plan": plan, "real": final(real), "lento": final(lento), "mejor": final(c), "ganados": ganados, "imposible": bool(p.escrito) and final(real) > plan, "filas": filas, "problemas": problemas, "quedan": quedan, "en_fila": bool(tipo("en fila sin necesidad")), "preguntas": preguntas[:5],
            "cambia": any(f["mejorado"] != f["proyectado"] for f in filas), "mes_cargado": [max(m.values(), default=0) for m in gastos] if g["unidad"] else None, "unidad": g["unidad"]}
