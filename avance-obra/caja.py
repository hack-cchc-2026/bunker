"""Une el avance de la obra con las ventas, el crédito y la caja, mes a mes. Todo sale de ../modelo/edificio.py, sin cambiarlo.
   python caja.py   prueba todas las combinaciones de eventos contra los pagos del modelo."""
import functools, itertools, math, random, sys
from collections import defaultdict
from pathlib import Path
AQUI = Path(__file__).parent; sys.path.insert(0, str(AQUI.parent / "modelo"))
import edificio as E
from parametros import HOY

# Eventos desde enero de 2027. Son supuestos: cuánto atrasa la lluvia o cuánto bajan las ventas no está medido.
EVENTOS = {"lluvia": ("Lluvia", {"atraso_obra": 1}), "pago": ("Pago a 75 días", {"dias_pago": 75}), "ventas": ("Venta lenta", {"velocidad": 1.3, "desistimiento": 25}),
           "credito": ("Banco presta menos", {"credito": 60}), "tasa": ("Sube la tasa", {"tpm": 6.25, "hipotecaria": 5.1})}
# Lo que se puede mover: grupo, nombre, unidad, mínimo, máximo y paso. El valor de partida es el del modelo.
CONTROLES = {"g_petroleo": ("Materiales", "Combustible", "%", -40, 100, 5), "g_hormigon": ("Materiales", "Cemento y hormigón", "%", -20, 60, 5), "g_sobretasa_acero": ("Materiales", "Sobretasa al acero", "%", 0, 60, 5), "g_flete": ("Materiales", "Flete marítimo", "%", -40, 150, 10), "g_terminaciones": ("Materiales", "Terminaciones", "%", -20, 60, 5),
             "g_dolar": ("Economía", "Dólar", "%", -25, 40, 1), "ipc": ("Economía", "Inflación al año", "%", 0, 15, .25), "tpm": ("Economía", "Tasa del Banco Central", "%", 1, 12, .25), "hipotecaria": ("Economía", "Crédito hipotecario", "%", 2, 9, .1),
             "velocidad": ("Ventas y banco", "Ventas al mes", "deptos", 0, 6, .1), "desistimiento": ("Ventas y banco", "Compradores que se arrepienten", "%", 0, 50, 1), "credito": ("Ventas y banco", "Obra que financia el banco", "%", 40, 90, 1),
             "dias_pago": ("Obra", "Días que demora el pago", "días", 15, 120, 5), "atraso_obra": ("Obra", "Atraso por lluvia", "meses", 0, 4, 1), "a_sueldos": ("Obra", "Alza de sueldos al año", "%", 0, 20, .1)}
MESES = 28


def avance(atraso=0):
    """La misma cuenta de avance que hace el modelo, que no la entrega: parte de la obra hecha en cada mes."""
    fin, hoy, out, directo = E.OBRA + atraso, E.HOY_MES, defaultdict(float), sum(HOY["p_" + k] for k in E.PERFIL); est = (fin - hoy) / (E.OBRA - hoy)
    for k, p in E.PERFIL.items():
        for i, w in enumerate(p, 1):
            w *= HOY["p_" + k] / directo / sum(p)
            if i <= hoy:
                out[i] += w; continue
            a, b = hoy + (i - 1 - hoy) * est, hoy + (i - hoy) * est
            for m in range(math.floor(a) + 1, math.ceil(b - 1e-9) + 1):
                out[m] += w * max(0, min(b, m) - max(a, m - 1)) / (b - a)
    return out


def cobrado(av, dias):
    """Qué parte de la obra ya está pagada a fin de cada mes (sin contar anticipo ni retención)."""
    v = lambda m: dias if m >= E.DESDE else HOY["dias_pago"]; out = defaultdict(float)
    for m, x in av.items():
        d = v(m if m + v(m) / 30 < E.DESDE else max(m, E.DESDE)) / 30; e = math.floor(m + d + 1e-9); r = m + d - e
        out[e] += x * (1 - r); out[e + 1] += x * r
    return out


def departamentos(s, ev):
    """Departamentos con promesa firme y ya escriturados. Repite la regla de ventas del modelo a partir de lo que gasta en publicidad."""
    q = defaultdict(float); uf = {}; R = s["recepcion"]; v = lambda m: ev.get("desistimiento", HOY["desistimiento"]) if m >= E.DESDE else HOY["desistimiento"]
    for m, de, a, con, x in s["pagos"]:
        if con == "Administración": uf[m] = x / HOY["admin_uf"]
        if con in ("Publicidad y comisiones", "Escrituras"): q[con, m] += x
    MUF = lambda m: uf[min(m, max(uf))]; extra = max(0, v(99) - HOY["desistimiento"]) / 100; firme, esc, cobro = defaultdict(float), defaultdict(float), 0
    for m in range(1, E.FIN - 4):
        n = q["Publicidad y comisiones", m] / (HOY["precio_uf"] * HOY["publicidad"] / 100 * MUF(m)) * (1 - v(m) / 100) * (1 - (extra if m < E.DESDE else 0)); firme[m] = n
        for t, p in ([(R + i, p) for i, p in enumerate((.25, .35, .25, .15), 1)] if m < R else [(m + 2, 1)]):
            esc[t] += n * p; cobro += n * p * HOY["precio_uf"] * (1 - HOY["pie"] / 100 if m < R else 1) * MUF(t)
    total = sum(x for (c, _), x in q.items() if c == "Escrituras"); return firme, esc, cobro / total


def suma(d, tope=None):
    s, out = 0, [0]
    for m in range(1, MESES + 1):
        s += d[m]; out.append(round(min(tope, s) if tope else s, 5 if tope == 1 else 2))
    return out


def limpiar(p):
    """Deja solo controles conocidos, dentro de su rango y distintos de hoy."""
    out = {k: min(CONTROLES[k][4], max(CONTROLES[k][3], float(v))) for k, v in p.items() if k in CONTROLES}
    if any(math.isnan(float(v)) for v in p.values()):
        raise ValueError("Valor no válido")
    return tuple(sorted((k, v) for k, v in out.items() if v != HOY[k]))


@functools.lru_cache(512)
def calcular(p=(), revisar=False):
    ev = dict(p); s = E.simular(ev); atraso = ev.get("atraso_obra", 0); dias = ev.get("dias_pago", HOY["dias_pago"]); av = avance(atraso); co = cobrado(av, dias)
    ep, tablas, ventas, interes = defaultdict(float), {a: defaultdict(lambda: [0.0] * (MESES + 1)) for a in ("constructora", "inmobiliaria")}, defaultdict(float), defaultdict(float)
    for m, de, a, con, x in s["pagos"]:
        if a == "constructora" and con == "Estados de pago": ep[m] += x
        if con in ("Pies", "Escrituras"): ventas[m] += x
        if con == "Devolución de pies": ventas[m] -= x
        if con == "Intereses": interes[m] += x
        if m <= MESES:
            for yo, t in tablas.items():
                if yo in (de, a): t[con.split(":")[0]][m] += x if a == yo else -x
    t = sum(ep.values()); assert abs(sum(av.values()) - 1) < 1e-6; assert not revisar or max(abs(ep[m] / t - co[m]) for m in range(1, 36)) < .04, (p, max(abs(ep[m] / t - co[m]) for m in range(1, 36)))
    firme, esc, calza = departamentos(s, ev); assert not revisar or abs(calza - 1) < .03, (p, calza); out = dict(cambios=ev, contratista=round(min(E.caja(s, 'contratista', MESES)[m] for m in range(E.DESDE, MESES + 1)), 1), margen=round(E.caja(s, 'constructora', E.FIN)[E.FIN] - s['caja_inicial']['constructora'], 1), recepcion=s["recepcion"], hecho=suma(av, 1), cobrado=suma(co, 1), firmes=suma(firme), entregados=suma(esc), ventas=suma(ventas), intereses=suma(interes), deuda=[0] + [round(x, 1) for x in s["deuda"][:MESES]], actores={})
    for yo, t in tablas.items():
        c = E.caja(s, yo, MESES); ini = s["caja_inicial"][yo]
        # Un concepto que entra y sale (las retenciones) se separa, para que los totales de ingresos y egresos sean reales
        filas = [[k, [round(g * x, 1) if g * x > 0 else 0 for x in v], g] for g in (1, -1) for k, v in t.items() if any(g * x >= .05 for x in v)]
        out["actores"][yo] = dict(caja=[round(ini, 1)] + [round(c[m], 1) for m in range(1, MESES + 1)], filas=filas)
        for m in range(1, MESES + 1 if revisar else 1): assert abs(c[m] - (c[m - 1] if m > 1 else ini) - sum(g * v[m] for _, v, g in filas)) < 1.5, (p, yo, m)
    return out


def inicio():
    return dict(hoy=E.HOY_MES, fechas=["inicio"] + [E.fecha(m) for m in range(1, MESES + 1)], plan=suma(avance(), 1), unidades=HOY["unidades"], eventos=EVENTOS, controles={k: dict(zip(('grupo', 'nombre', 'unidad', 'min', 'max', 'paso'), v), hoy=HOY[k]) for k, v in CONTROLES.items()}, base=calcular())


if __name__ == "__main__":
    todas = [c for n in range(len(EVENTOS) + 1) for c in itertools.combinations(EVENTOS, n)]
    for c in todas:
        p = limpiar({k: v for i in c for k, v in EVENTOS[i][1].items()}); r = calcular(p, True)
        if len(c) < 2:
            print(f"{'+'.join(c) or 'sin eventos':12} deptos {r['firmes'][-1]:.1f}; intereses {r['intereses'][-1]:,.0f} de {r['ventas'][-1]:,.0f}; peor caja constructora {min(r['actores']['constructora']['caja'][11:]):,.0f}, inmobiliaria {min(r['actores']['inmobiliaria']['caja'][11:]):,.0f}; constructora gana {r['margen']:,.0f}")
    random.seed(1)
    for _ in range(300):
        calcular(limpiar({k: random.uniform(c[3], c[4]) if k != "atraso_obra" else random.randint(0, 4) for k, c in CONTROLES.items() if random.random() < .5}), True)
    print(len(todas), "combinaciones de eventos y 300 mezclas al azar cuadran")
