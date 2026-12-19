"""T3 y T8: un edificio ficticio y la caja mensual de todos sus actores. Sin IA, sin librerías.

parámetros -> libro de pagos (mes, paga, recibe, concepto, monto) -> caja de cada actor.
Como todo pago sale de alguien y llega a alguien, la plata del sistema siempre cuadra.
Mes 1 = marzo de 2026. Mes 10 = diciembre de 2026. El horizonte es enero a diciembre de 2027 (11 a 22).
Los escenarios cambian las variables desde el mes 11: lo ocurrido no se toca. Montos en millones de pesos.
"""
import math
from collections import defaultdict
from parametros import ESCENARIOS, HOY, PESOS, PLAN, SENSIBILIDAD, VENTAS_POR_PUNTO_HIPOTECARIO
HOY_MES, DESDE, HASTA, FIN, OBRA = 10, 11, 22, 40, 18
UF_MARZO, UF_HOY = 39796.31, 41574.08
ACTORES = ["inmobiliaria", "constructora", "contratista", "banco", "compradores", "proveedores", "otros_contratistas", "trabajadores", "sii", "otros"]
# Cuándo se ejecuta cada partida de la obra (peso por mes)
PERFIL = {
 "hormigon": [1,3,6,9,11,12,12,12,11,10,8,5,0,0,0,0,0,0],
 "acero": [2,4,8,11,12,13,13,12,10,8,5,2,0,0,0,0,0,0],
 "terminaciones": [0,0,0,0,0,0,0,2,4,6,9,12,14,15,14,11,8,5],
 "mano_obra": [3,4,5,6,7,7,7,7,7,7,7,6,6,6,5,4,4,2],
 "subcontratos": [4,5,5,4,4,4,5,5,6,7,8,8,8,8,7,6,4,2],
 "electrico": [0,0,0,0,0,0,1,4,7,10,13,14,14,13,11,7,4,2],
}


def simular(cambios=None, base=HOY, desde=DESDE, observado=True):
    """Entrega el libro de pagos. `cambios` rige desde el mes `desde`.
    observado=False: ignora lo que pasó entre marzo y diciembre, como un plan que nadie actualizó."""
    cambios = cambios or {}
    if set(cambios) - set(base):
        raise ValueError(f"Parámetros desconocidos: {sorted(set(cambios) - set(base))}")
    v = lambda k, m: cambios.get(k, base[k]) if m >= desde else base[k]
    b, pagos = base, []

    def pagar(mes, de, a, concepto, monto):
        """Un mes con decimales reparte el monto entre los dos meses vecinos."""
        if monto < 0:
            return pagar(mes, a, de, concepto, -monto)
        ent, resto = math.floor(mes), mes - math.floor(mes)
        for m, parte in ((ent, 1 - resto), (ent + 1, resto)):
            if parte > 1e-9 and monto > 1e-9:
                pagos.append((m, de, a, concepto, monto * parte))

    # --- precios
    crece = lambda k: [1.0] + [0.0] * FIN
    uf, idx = [0, 1.0], defaultdict(lambda: [0, 1.0])
    for m in range(2, FIN + 1):
        tasa = v("ipc", m) / 100 if (m > HOY_MES or not observado) else None
        uf.append(uf[-1] * ((1 + tasa) ** (1 / 12) if tasa is not None else (UF_HOY / UF_MARZO) ** (1 / 9)))
        for k in ("hormigon", "acero", "cables", "metales", "terminaciones", "sueldos"):
            # Hasta hoy, el alza observada; de aquí en adelante los materiales suben con la inflación
            a = v("a_" + k, m) if (m <= HOY_MES or k == "sueldos" or not observado) else v("ipc", m)
            idx[k].append(idx[k][-1] * (1 + a / 100) ** (1 / 12))
    MUF = [UF_MARZO * x / 1e6 for x in uf]  # millones de pesos por UF
    choque = lambda k, m: math.prod(1 + w * v(g, m) / 100 for g, w in PESOS.get(k, {}).items())
    costo = lambda k, m: MUF[1] * idx[k][m] * choque(k, m)  # pesos de hoy por UF de presupuesto

    # --- avance: un atraso estira lo que falta de la obra
    atraso = v("atraso_obra", desde)
    fin_obra = OBRA + atraso
    estira = (fin_obra - HOY_MES) / (OBRA - HOY_MES)

    def programa(perfil):
        out, total = defaultdict(float), sum(perfil)
        for i, w in enumerate(perfil, 1):
            if i <= HOY_MES:
                out[i] += w / total
                continue
            x0, x1 = HOY_MES + (i - 1 - HOY_MES) * estira, HOY_MES + (i - HOY_MES) * estira
            for m in range(math.floor(x0) + 1, math.ceil(x1 - 1e-9) + 1):
                out[m] += w / total * max(0, min(x1, m) - max(x0, m - 1)) / (x1 - x0)
        return out
    prog = {k: programa(p) for k, p in PERFIL.items()}
    directo = sum(b["p_" + k] for k in PERFIL)
    fin = math.ceil(fin_obra - 1e-9)
    avance = {m: sum(b["p_" + k] * prog[k][m] for k in PERFIL) / directo for m in range(1, fin + 1)}
    recepcion = fin_obra + v("meses_recepcion", desde)
    R = math.ceil(recepcion - 1e-9)

    # --- obra
    C = b["contrato_uf"]
    iva, deb = 0.19, {"constructora": defaultdict(float), "contratista": defaultdict(float), "inmobiliaria": defaultdict(float)}
    giro_total = []

    def paga_obra(mes, monto, concepto):
        pagar(mes, "inmobiliaria", "constructora", concepto, monto)
        giro = monto * b["credito"] / 100 if mes < desde else monto * v("credito", DESDE) / 100
        pagar(mes, "banco", "inmobiliaria", "Giros del crédito", giro)

    ant = C * b["anticipo"] / 100 * MUF[1]
    paga_obra(1, ant * (1 + iva), "Anticipo")
    deb["constructora"][1] += ant * iva
    deb["inmobiliaria"][1] -= ant * iva
    ret_c = ret_e = ret_o = 0
    Ce = C * b["p_electrico"] / 100 * MUF[1]  # el eléctrico cerró su precio en pesos, sin reajuste (supuesto)
    for m in range(1, fin + 1):
        # Si el mandante cambia su plazo, también se corre lo que ya facturó la constructora y sigue sin cobrar
        demora = v("dias_pago", m if m + v("dias_pago", m) / 30 < desde else max(m, desde)) / 30
        abajo = 1 + max(0, demora - 1) * v("traspaso", m if m + 1 < desde else max(m, desde)) / 100
        ep = avance[m] * C * MUF[m]
        neto = ep * (1 - b["anticipo"] / 100)
        r = ep * b["retencion"] / 100
        ret_c += avance[m] * C * b["retencion"] / 100
        paga_obra(m + demora, neto * (1 + iva) - r, "Estados de pago")
        deb["constructora"][m] += neto * iva
        deb["inmobiliaria"][m] -= neto * iva
        for k in ("hormigon", "acero", "terminaciones"):
            x = C * b["p_" + k] / 100 * prog[k][m] * costo(k, m)
            pagar(m + abajo, "constructora", "proveedores", "Materiales: " + k, x * (1 + iva))
            deb["constructora"][m] -= x * iva
        pagar(m, "constructora", "trabajadores", "Sueldos", C * b["p_mano_obra"] / 100 * prog["mano_obra"][m] * costo("sueldos", m))
        pagar(m, "constructora", "otros", "Gastos generales", C * b["p_generales"] / 100 / OBRA * MUF[m])
        for quien, x in (("otros_contratistas", C * b["p_subcontratos"] / 100 * prog["subcontratos"][m] * MUF[m]), ("contratista", Ce * prog["electrico"][m])):
            r = x * b["retencion"] / 100
            pagar(m + abajo, "constructora", quien, "Subcontratos" if quien != "contratista" else "Subcontrato eléctrico", x * (1 + iva) - r)
            deb["constructora"][m] -= x * iva
            if quien == "contratista":
                ret_e += r
                deb["contratista"][m] += x * iva
            else:
                ret_o += r
        # El contratista paga sus materiales al contado (supuesto)
        guardado = v("acopio_cables", m) / 100 if m >= desde else 0  # cables comprados antes, al precio de hoy
        for k, concepto, x in (("metales", "Tableros y artefactos", b["e_materiales"]), ("cables", "Cables", b["e_cables"] * (1 - guardado))):
            x *= Ce / 100 * prog["electrico"][m] * idx[k][m] * choque(k, m)
            pagar(m, "contratista", "proveedores", concepto, x * (1 + iva))
            deb["contratista"][m] -= x * iva
        pagar(m, "contratista", "trabajadores", "Sueldos", Ce * b["e_mano_obra"] / 100 * prog["electrico"][m] * idx["sueldos"][m])
        if prog["electrico"][m]:  # si la obra se alarga, estos gastos siguen corriendo
            pagar(m, "contratista", "otros", "Gastos generales", Ce * b["e_generales"] / 100 / sum(z > 0 for z in PERFIL["electrico"]) * uf[m])
    falta = sum(prog["electrico"][m] for m in range(desde, fin + 1))
    x = Ce * b["e_cables"] / 100 * falta * v("acopio_cables", desde) / 100 * idx["cables"][HOY_MES]
    pagar(desde, "contratista", "proveedores", "Cables comprados por anticipado", x * (1 + iva))
    deb["contratista"][desde] -= x * iva
    multa = min(v("multa", desde) * atraso * 30, b["tope_multa"]) / 100 * C * MUF[R]
    pagar(recepcion, "constructora", "inmobiliaria", "Multa por atraso", multa)
    pagar(recepcion + 1, "inmobiliaria", "constructora", "Devolución de retención", ret_c * MUF[R])
    pagar(recepcion + 1, "constructora", "contratista", "Devolución de retención", ret_e)
    pagar(recepcion + 1, "constructora", "otros_contratistas", "Devolución de retención", ret_o)

    # --- inmobiliaria
    pagar(1, "otros", "inmobiliaria", "Aporte de socios", b["aporte_uf"] * MUF[1])
    pagar(1, "inmobiliaria", "otros", "Terreno", b["terreno_uf"] * MUF[1])
    for m in range(1, 7):
        pagar(m, "inmobiliaria", "otros", "Proyectistas y permisos", b["proyectos_uf"] / 6 * MUF[m])
    vendidas, brutas, stock = {}, {}, b["unidades"]
    caidas = defaultdict(float)
    for m in range(1, FIN - 4):
        vel = v("velocidad", m) * max(0, 1 + VENTAS_POR_PUNTO_HIPOTECARIO * (v("hipotecaria", m) - b["hipotecaria"]))
        n = min(stock, (b["preventa"] if m == 1 else 0) + vel)
        stock -= n
        brutas[m] = n
        firmes = n * (1 - v("desistimiento", m) / 100)
        vendidas[m] = firmes
        caidas[m] = n - firmes
        stock += caidas[m]  # el departamento que se cae vuelve a la venta
    # ventas pasadas también pueden caerse si hoy empeora el desistimiento
    extra = max(0, v("desistimiento", desde) - b["desistimiento"]) / 100
    for m in range(1, desde):
        caidas[m] += vendidas[m] * extra
        vendidas[m] *= 1 - extra
    precio, pie = b["precio_uf"], b["pie"] / 100
    entrega = [.25, .35, .25, .15]  # escrituras en los 4 meses tras la recepción
    cobro_esc = defaultdict(float)
    for m, n in vendidas.items():
        if m < R:
            # El calendario del pie se firma con la fecha original: un atraso de la obra no lo cambia
            cuotas = range(m, max(m + 1, OBRA + math.ceil(b["meses_recepcion"])))
            for c in cuotas:
                pagar(c, "compradores", "inmobiliaria", "Pies", n * precio * pie / len(cuotas) * MUF[c])
                pagar(c, "compradores", "inmobiliaria", "Pies", caidas[m] * precio * pie / len(cuotas) * MUF[c])
            pagar(R, "inmobiliaria", "compradores", "Devolución de pies", caidas[m] * precio * pie * MUF[R])
            for i, e in enumerate(entrega, 1):
                cobro_esc[R + i] += n * e * precio * (1 - pie) * MUF[min(R + i, FIN)]
                deb["inmobiliaria"][R + i] += n * e * (precio - b["terreno_uf"] / b["unidades"]) * .19 / 1.19 * MUF[min(R + i, FIN)]
        else:
            t = m + 2
            cobro_esc[t] += n * precio * MUF[min(t, FIN)]
            deb["inmobiliaria"][t] += n * (precio - b["terreno_uf"] / b["unidades"]) * .19 / 1.19 * MUF[min(t, FIN)]
    for m in range(1, FIN - 1):
        if m < R + 12:
            pagar(m, "inmobiliaria", "otros", "Administración", b["admin_uf"] * MUF[m])
        pagar(m, "inmobiliaria", "otros", "Publicidad y comisiones", brutas.get(m, 0) * precio * b["publicidad"] / 100 * MUF[m])
    # --- crédito: interés sobre lo girado; las escrituras lo pagan
    giros = defaultdict(float)
    for m, de, a, c, x in pagos:
        if c == "Giros del crédito":
            giros[m] += x
    deuda = []
    d = 0.0
    for m in range(1, FIN + 1):
        pagar(m, "inmobiliaria", "banco", "Intereses", d * (v("tpm", m) + v("spread", m)) / 1200)
        pagar(m, "compradores", "inmobiliaria", "Escrituras", cobro_esc[m])
        d += giros[m]
        abono = min(d, cobro_esc[m] * b["prorrata"] / 100)
        pagar(m, "inmobiliaria", "banco", "Pago del crédito", abono)
        d -= abono
        deuda.append(d)
    # --- IVA: débito menos crédito; lo que sobra a favor se arrastra
    for quien, meses in deb.items():
        favor = 0.0
        for m in range(1, FIN):
            x = meses[m] + favor
            favor = min(0, x)
            pagar(m + 1, quien, "sii", "IVA", max(0, x))
    return {"pagos": [p for p in pagos if p[0] <= FIN], "deuda": deuda, "recepcion": R, "fin_obra": fin_obra, "parametros": {**base, **cambios},
            "vendidas": sum(n for m, n in vendidas.items() if m <= HASTA), "caja_inicial": {a: b.get(f"caja_{a}_uf", 0) * MUF[1] for a in ACTORES}}


def caja(sim, actor, hasta=HASTA):
    """Saldo acumulado a fin de cada mes."""
    neto = defaultdict(float)
    for m, de, a, _, x in sim["pagos"]:
        neto[m] += x * ((a == actor) - (de == actor))
    saldo, out = sim["caja_inicial"][actor], {}
    for m in range(1, hasta + 1):
        saldo += neto[m]
        out[m] = saldo
    return out


def resumen(sim, actor):
    s = caja(sim, actor)
    h = {m: s[m] for m in range(DESDE, HASTA + 1)}
    sale = sum(x for m, de, _, c, x in sim["pagos"] if de == actor and m in h and c != "Pago del crédito") / 12
    peor = min(h, key=h.get)
    deuda = sim["deuda"][HASTA - 1] if actor == "inmobiliaria" else 0
    # Rojo: falta caja. Amarillo: el peor mes no cubre un mes de gastos, o la deuda supera la caja al cierre
    riesgo = "ROJO" if h[peor] < 0 else "AMARILLO" if h[peor] < sale or deuda > h[HASTA] else "VERDE"
    return {"actor": actor, "parte": s[HOY_MES], "peor_mes": peor, "peor": h[peor], "final": h[HASTA],
            "mes_sin_caja": next((m for m in h if h[m] < 0), None), "meses_en_rojo": sum(x < 0 for x in h.values()), "gasto_mes": sale, "deuda": deuda, "riesgo": riesgo,
            "resultado": caja(sim, actor, FIN)[FIN] - sim["caja_inicial"][actor] if actor != "inmobiliaria" else None}


def fecha(m):
    n = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    return f"{n[(m + 1) % 12]} {2026 + (m + 1) // 12}"


USUARIOS = ["inmobiliaria", "constructora", "contratista"]
if __name__ == "__main__":
    casos = [("plan_marzo", "Plan de marzo, sin actualizar", simular(base=PLAN, observado=False))] + [(k, n, simular(c)) for k, (n, c) in ESCENARIOS.items()]
    for k, n, s in casos:
        print(f"\n{n}  | fin obra {fecha(math.ceil(s['fin_obra']))}, recepción {fecha(s['recepcion'])}, vendidas {s['vendidas']:.0f}, deuda dic {s['deuda'][HASTA-1]:,.0f}")
        for a in USUARIOS:
            r = resumen(s, a)
            print(f"  {a:<13}{r['riesgo']:<9} parte {r['parte']:>7,.0f}  peor {r['peor']:>8,.0f} ({fecha(r['peor_mes'])})  final {r['final']:>8,.0f}  sin caja: {r['mes_sin_caja'] and fecha(r['mes_sin_caja'])}  resultado {r['resultado'] or 0:,.0f}")
    print("\nSensibilidad: cambio en el peor saldo, $ millones")
    ref = {a: resumen(simular(), a)["peor"] for a in USUARIOS}
    for k, x in SENSIBILIDAD:
        s = simular({k: x})
        print(f"  {k:<20}{HOY[k]:>6} -> {x:<6}" + "".join(f"{resumen(s, a)['peor'] - ref[a]:>10,.0f}" for a in USUARIOS))
