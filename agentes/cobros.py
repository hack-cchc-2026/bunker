"""Detecta los cobros atrasados y, sin que nadie lo pida, hace trabajar al Consejero.

Un cobro es un estado de pago presentado. Hay dos señales, y ninguna usa IA:
  - la inmobiliaria anunció una fecha de pago más tardía que el plazo vigente;
  - el plazo vigente venció y el cobro sigue sin pagarse.
Se revisa al anotar un cobro y todos los días, después del Vigía.
"""
from datetime import date, timedelta

import acciones
import consejero
import datos

VIVOS = ("espera_decision", "espera_respuesta")


def dias_de(cobro, hoy):
    """Días que tardará el pago, hacia arriba de 15 en 15. Sin anuncio, los que ya pasaron: es un mínimo."""
    dias = max(((c - cobro["presentado"]).days for c in (cobro["pago_anunciado"], hoy) if c))
    return -(-dias // acciones.PASO_DIAS) * acciones.PASO_DIAS


def _origen(p, c, hoy, dias, vigente):
    f = lambda d: d.strftime("%d-%m-%Y")
    if c["pago_anunciado"] and c["pago_anunciado"] >= hoy:
        senal = f"La inmobiliaria anunció que lo pagará el {f(c['pago_anunciado'])}"
        if c["cita"]:
            senal += f". Su correo dice: «{c['cita'].rstrip('.')}»"
    else:
        senal = f"Al {f(hoy)} sigue sin pagarse"
    # El consejo supone que los pagos que vienen se atrasan igual. Aquí va la otra cuenta: que se atrase solo este.
    vence, llega = c["presentado"] + timedelta(vigente), c["presentado"] + timedelta(dias)
    if c["pago_anunciado"] and c["pago_anunciado"] >= hoy:
        llega = c["pago_anunciado"]
    return {"solo": acciones.solo_un_cobro(p, float(c["monto"]), vence, llega), "cobro": c["id"], "dias": dias, "detectado": hoy.isoformat(), "cita": c["cita"],
            "texto": f"{c['id']}, presentado el {f(c['presentado'])} a {vigente} días. {senal}."}


def anotar(proyecto, id, monto, presentado, pago_anunciado=None, pagado=None, contratista=None, compra_partida=None, cita=None):
    """Guarda o corrige un cobro. No cambia la caja: eso lo hace el cierre de mes."""
    for d in (pago_anunciado, pagado):
        if d and d < presentado:
            raise ValueError("El pago no puede ser anterior a la presentación")
    with datos.conectar() as con:
        p = datos.leer(con, proyecto)
        if not p:
            raise LookupError(f"No existe el proyecto {proyecto}")
        if p["rol"] != "constructora":
            raise ValueError("Los cobros se siguen solo para la constructora")
        if contratista and not datos.leer(con, contratista):
            raise LookupError(f"No existe el proyecto {contratista}")
        con.execute("insert into bunker.cobros (proyecto, id, monto, presentado, pago_anunciado, pagado, contratista, compra_partida, cita) "
                    "values (%s, %s, %s, %s, %s, %s, %s, %s, %s) on conflict (proyecto, id) do update set monto = excluded.monto, "
                    "presentado = excluded.presentado, pago_anunciado = excluded.pago_anunciado, pagado = excluded.pagado, "
                    "contratista = excluded.contratista, compra_partida = excluded.compra_partida, "
                    "cita = excluded.cita",
                    (proyecto, id, monto, presentado, pago_anunciado, pagado, contratista, compra_partida, cita))


def revisar(grafo, proyecto, hoy=None, pedido_por=None):
    """Busca el peor atraso nuevo de la obra y pide un consejo. Un atraso ya consultado no se repite."""
    hoy = hoy or date.today()
    with datos.conectar() as con:
        # Una revisión a la vez: el reloj y la API no pueden pedir el mismo consejo dos veces.
        con.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"{proyecto}:cobros",))
        p = datos.leer(con, proyecto)
        if not p:
            raise LookupError(f"No existe el proyecto {proyecto}")
        vigente = int(next((s["valor"] for s in p["supuestos"] if s["id"] == "dias_pago"), 30))
        nuevos = []
        for c in con.execute("select * from bunker.cobros where proyecto = %s and pagado is null order by id", (proyecto,)):
            dias = dias_de(c, hoy)
            if dias > max(vigente, c["dias_consultados"] or 0):
                nuevos.append((dias, c))
        if not nuevos:
            return {"proyecto": proyecto, "resultado": "sin_novedad"}
        dias, c = max(nuevos, key=lambda n: n[0])
        vivo = con.execute("select id from bunker.avisos where proyecto = %s and propuesta->>'agente' = 'consejero' "
                           "and propuesta->>'seguimiento' = any(%s) and (propuesta->'evento'->>'dias_pago')::int >= %s "
                           "order by id desc limit 1", (proyecto, list(VIVOS), dias)).fetchone()
        if vivo:
            r = {"proyecto": proyecto, "resultado": "ya_consultado", "aviso": vivo["id"]}
        else:
            r = consejero.aconsejar(grafo, proyecto, min(dias, 365), contratista=c["contratista"],
                                    parametros={"compra_partida": c["compra_partida"]} if c["compra_partida"] else {},
                                    origen=_origen(p, c, hoy, dias, vigente), pedido_por=pedido_por)
        if r["resultado"] == "espera_respuesta":
            # Hay un acuerdo aprobado sin respuesta: se deja constancia y se vuelve a mirar cuando respondan.
            return {**r, "cobro": c["id"], "dias_pago": dias}
        # Se anota al final: si algo falla, mañana se vuelve a intentar.
        for d, otro in nuevos:
            con.execute("update bunker.cobros set dias_consultados = %s where proyecto = %s and id = %s",
                        (d, proyecto, otro["id"]))
    return {**r, "cobro": c["id"], "dias_pago": dias}


def mejorar(grafo, proyecto, cobro, hoy, pedido_por=None):
    """La inmobiliaria anunció una fecha mejor. Si el último caso espera decisión o se rechazó, se calcula con ella."""
    with datos.conectar() as con:
        con.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"{proyecto}:cobros",))
        p = datos.leer(con, proyecto)
        vigente = int(next((s["valor"] for s in p["supuestos"] if s["id"] == "dias_pago"), 30))
        a = con.execute("select propuesta->>'seguimiento' as paso, (propuesta->'evento'->>'dias_pago')::int as dias from bunker.avisos "
                        "where proyecto = %s and propuesta->>'agente' = 'consejero' order by id desc limit 1", (proyecto,)).fetchone()
        filas = {c["id"]: c for c in con.execute("select * from bunker.cobros where proyecto = %s and pagado is null", (proyecto,))}
        if cobro not in filas:
            return {"proyecto": proyecto, "resultado": "sin_novedad"}
        # Manda el cobro que más tarda: si otro sigue igual de atrasado, la alerta no cambia.
        c = max(filas.values(), key=lambda x: dias_de(x, hoy))
        dias = max(vigente, dias_de(c, hoy))
        if not a or a["paso"] not in ("espera_decision", "cerrado") or dias >= a["dias"]:
            r = {"proyecto": proyecto, "resultado": "sin_novedad"}
        elif dias <= vigente:  # pagan a tiempo: no hay atraso que comparar
            consejero.bloquear(con, proyecto)
            if con.execute("select 1 from bunker.avisos where proyecto = %s and propuesta->>'agente' = 'consejero' "
                           "and propuesta->>'seguimiento' = 'espera_respuesta'", (proyecto,)).fetchone():  # lo aprobaron mientras tanto
                r = {"proyecto": proyecto, "resultado": "sin_novedad"}
            else:
                consejero.cerrar_todo(con, proyecto)
                r = {"proyecto": proyecto, "resultado": "sin_problema", "aviso": None, "recomendada": None, "dias_pago": dias}
        else:
            r = {**consejero.aconsejar(grafo, proyecto, min(dias, 365), contratista=c["contratista"],
                                       parametros={"compra_partida": c["compra_partida"]} if c["compra_partida"] else {},
                                       origen=_origen(p, c, hoy, dias, vigente), pedido_por=pedido_por), "dias_pago": dias}
        # Desde la fecha nueva se cuenta otra vez: si después vuelve a atrasarse, avisa.
        con.execute("update bunker.cobros set dias_consultados = %s where proyecto = %s and id = %s and dias_consultados > %s",
                    (dias_de(filas[cobro], hoy), proyecto, cobro, dias_de(filas[cobro], hoy)))
    return r
