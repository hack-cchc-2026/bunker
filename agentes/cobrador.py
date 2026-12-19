"""Cobrador: agente que sigue las facturas de un contratista sin que nadie se lo pida. Sin IA.

  percibe   lee las cartolas que llegan a una carpeta y calza cada abono con su factura
  decide    revisa cada día si una promesa se cumplió y si alcanza para los sueldos (cobranza.py, seguimiento.py)
  actúa     deja un aviso con la salida recomendada y el mensaje escrito; lo actualiza o lo cierra cuando cambia
No envía, no paga y no firma: eso lo decide una persona. No repite un aviso si nada cambió.

  python cobrador.py CARPETA             revisa una vez, con la fecha de hoy
  python cobrador.py CARPETA --cada 300  queda mirando la carpeta, cada 300 segundos
"""
import argparse
import csv
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import cobranza  # noqa: E402
import datos  # noqa: E402
from seguimiento import controlar  # noqa: E402

ESPERA_DIAS = 2  # supuesto: si el cliente no contesta en 2 días, se pasa a otra salida
B = "bunker_cobranza"
_pesos, _fecha = cobranza._pesos, cobranza._fecha


def preparar(con):
    con.execute(Path(__file__).with_name("cobrador.sql").read_text(encoding="utf-8"))


def anotar(con, empresa, dia, quien, hizo):
    con.execute(f"insert into {B}.registro (empresa, dia, quien, hizo) values (%s, %s, %s, %s)", (empresa, dia, quien, hizo))


def cargar(con, id, e):
    """Crea una empresa. Formato de cobranza.EJEMPLO."""
    cobranza.validar(e)
    con.execute(f"insert into {B}.empresas values (%s, %s, %s)", (id, e["nombre"], e["caja"]))
    for c in e["cobros"]:
        con.execute(f"insert into {B}.facturas values (%s, %s, %s, %s, %s, %s)", (id, c["id"], c["cliente"], c["monto"], c["vence"], c.get("comprometida")))
    for c in e["compromisos"]:
        con.execute(f"insert into {B}.compromisos values (%s, %s, %s, %s, %s)", (id, c["id"], c["tipo"], c["monto"], c["vence"]))


def _bloquear(con, id):
    con.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"{id}:cobrador",))
    e = con.execute(f"select * from {B}.empresas where id = %s", (id,)).fetchone()
    if not e:
        raise LookupError(f"No existe la empresa {id}")
    return e


def _saldos(con, id, tabla, signo):
    """Documentos con lo que falta por pagar, y la fecha del último abono."""
    return con.execute(
        f"select d.*, d.monto - coalesce(sum(m.monto * {signo}), 0)::bigint as saldo, max(m.fecha) as ultimo from {B}.{tabla} d "
        f"left join {B}.movimientos m on m.empresa = d.empresa and m.documento = d.id where d.empresa = %s "
        "group by d.empresa, d.id order by d.vence, d.id", (id,)).fetchall()


def leer(con, id):
    """La empresa según la base: caja = saldo inicial más todos los movimientos de la cartola."""
    e = con.execute(f"select nombre, (caja_inicial + coalesce((select sum(monto) from {B}.movimientos where empresa = %s), 0))::bigint as caja "
                    f"from {B}.empresas where id = %s", (id, id)).fetchone()
    cobros, incumplidas = [], []
    for f in _saldos(con, id, "facturas", 1):
        if f["saldo"]:
            x = {"id": f["id"], "cliente": f["cliente"], "monto": f["saldo"], "vence": f["vence"].isoformat()}
            if f["comprometida"]:
                x["comprometida"] = f["comprometida"].isoformat()
                if f["ultimo"] and f["ultimo"] >= f["comprometida"]:
                    incumplidas.append(f["id"])  # llegó el día prometido y pagó solo una parte
            cobros.append(x)
    compromisos = [{"id": c["id"], "tipo": c["tipo"], "monto": c["saldo"], "vence": c["vence"].isoformat()}
                   for c in _saldos(con, id, "compromisos", -1) if c["saldo"]]
    sueltos = con.execute(f"select coalesce(sum(monto), 0)::bigint as n from {B}.movimientos where empresa = %s and documento is null and monto > 0", (id,)).fetchone()["n"]
    return {"nombre": e["nombre"], "caja": e["caja"], "cobros": cobros, "compromisos": compromisos, "por_identificar": sueltos}, incumplidas


def _documento(con, id, glosa, monto):
    """El documento que nombra la glosa. Si nombra ninguno, varios, o el monto no cabe, lo identifica una persona."""
    tabla, signo = ("facturas", 1) if monto > 0 else ("compromisos", -1)
    calzan = [d for d in _saldos(con, id, tabla, signo)
              if d["saldo"] and re.search(rf"(?<!\w){re.escape(d['id'])}(?!\w)", glosa, re.I)]
    return calzan[0]["id"] if len(calzan) == 1 and abs(monto) <= calzan[0]["saldo"] else None


def importar(con, id, archivo, hoy):
    """Cartola en CSV: id;fecha;glosa;monto. Se puede leer dos veces: lo ya anotado no se repite. Si una fila está mala, no entra ninguna."""
    _bloquear(con, id)
    nuevos = 0
    with open(archivo, encoding="utf-8-sig", newline="") as f:
        for n, x in enumerate(csv.DictReader(f, delimiter=";"), 2):
            try:
                mov, fecha, glosa, monto = x["id"].strip(), date.fromisoformat(x["fecha"].strip()), x["glosa"].strip(), int(x["monto"])
                if not mov or not monto or fecha > hoy:
                    raise ValueError("falta el número, el monto es cero o la fecha es futura")
            except (KeyError, TypeError, AttributeError, ValueError) as err:
                raise ValueError(f"{Path(archivo).name}, fila {n}: {err}") from None
            antes = con.execute(f"select fecha, glosa, monto from {B}.movimientos where empresa = %s and id = %s", (id, mov)).fetchone()
            if antes:
                if (antes["fecha"], antes["glosa"], antes["monto"]) != (fecha, glosa, monto):
                    raise ValueError(f"{Path(archivo).name}, fila {n}: el movimiento {mov} ya está, con otros datos")
                continue
            doc = _documento(con, id, glosa, monto)
            con.execute(f"insert into {B}.movimientos values (%s, %s, %s, %s, %s, %s)", (id, mov, fecha, glosa, monto, doc))
            anotar(con, id, hoy, "cobrador", f"leyó en la cartola {_pesos(abs(monto))} {'que entran' if monto > 0 else 'que salen'}: {doc or 'por identificar'}")
            nuevos += 1
    return nuevos


OTRO = "Otro movimiento"  # un aporte, una comisión: no es de ninguna factura ni compromiso


def identificar(con, id, movimiento, documento, persona, hoy):
    """Una persona dice de qué factura o compromiso es un movimiento suelto, o que es OTRO. Un rechazo del banco vuelve a abrir la factura."""
    _bloquear(con, id)
    if not persona.strip():
        raise ValueError("Falta quién lo identifica")
    m = con.execute(f"select monto, documento from {B}.movimientos where empresa = %s and id = %s", (id, movimiento)).fetchone()
    if not m:
        raise LookupError(f"No existe el movimiento {movimiento}")
    if m["documento"]:
        raise RuntimeError(f"El movimiento {movimiento} ya es de {m['documento']}")
    if documento == OTRO:
        con.execute(f"update {B}.movimientos set documento = %s where empresa = %s and id = %s", (OTRO, id, movimiento))
        return anotar(con, id, hoy, persona, f"identificó el movimiento {movimiento}: no es de una factura ni de un compromiso")
    for tabla, signo in (("facturas", 1), ("compromisos", -1)):
        for d in _saldos(con, id, tabla, signo):
            if d["id"] == documento:
                if not 0 <= d["saldo"] - signo * m["monto"] <= d["monto"]:
                    raise ValueError(f"{_pesos(abs(m['monto']))} no calza con lo que falta de {documento}")
                con.execute(f"update {B}.movimientos set documento = %s where empresa = %s and id = %s", (documento, id, movimiento))
                return anotar(con, id, hoy, persona, f"identificó el movimiento {movimiento}: {documento}")
    raise LookupError(f"No existe {documento}")


def prometer(con, id, factura, fecha, persona, hoy):
    """Una persona anota la fecha que prometió el cliente. Una promesa no es un pago: la caja no cambia."""
    _bloquear(con, id)
    if not persona.strip() or cobranza._dia(fecha) < hoy:
        raise ValueError("Falta quién anota, o la fecha ya pasó")
    if not con.execute(f"update {B}.facturas set comprometida = %s where empresa = %s and id = %s returning id", (fecha, id, factura)).fetchone():
        raise LookupError(f"No existe {factura}")
    anotar(con, id, hoy, persona, f"anotó que {factura} se pagará el {_fecha(fecha)}")


def _sin_contar_dos_veces(e, hoy, incumplidas):
    """Un abono sin identificar ya está en la caja y puede ser de un cobro que todavía se espera. Se descuenta de los que
    llegan primero: es el caso más prudente, sea de la factura que sea. De una promesa incumplida no se descuenta: esa plata ya no se espera."""
    resto, cobros = e.get("por_identificar", 0), []
    llega = lambda c: None if c["id"] in incumplidas else cobranza.esperada(c, hoy)
    for c in sorted(e["cobros"], key=lambda c: str(llega(c) or "9999")):
        quita = min(resto, c["monto"]) if llega(c) else 0
        resto -= quita
        if c["monto"] > quita:
            cobros.append({**c, "monto": c["monto"] - quita})
    orden = [c["id"] for c in e["cobros"]]
    return {**e, "cobros": sorted(cobros, key=lambda c: orden.index(c["id"]))}


def _situacion(e, hoy, incumplidas, sin_respuesta):
    """Lo que ve el agente hoy. Lo vencido conserva su fecha: si corriera con el día, cada mañana parecería un aviso nuevo."""
    # Con un abono sin identificar no se recomienda nada: podría cobrarse o cederse una factura que ya pagaron.
    sueltos = e.get("por_identificar", 0) > 0
    e = _sin_contar_dos_veces(e, hoy, incumplidas)
    r = controlar(e, hoy, None, incumplidas, sin_respuesta, tuple(cobranza.CALCULO) if sueltos else ())
    if sueltos and r["resumen"]["brecha"]:
        r["resumen"]["accion"] = "identificar"
    s = r["caso"]["comparacion"]["situacion"]["sueldos_en_riesgo"]
    vencidos = [c for c in e["compromisos"] if cobranza._dia(c["vence"]) < hoy]
    if r["resumen"]["desde"] == hoy.isoformat() and vencidos:
        r["resumen"]["desde"] = min(c["vence"] for c in vencidos)
    r["resumen"]["sueldos"] = s and {"falta": s["falta"], "fecha": min([c["vence"] for c in vencidos if c["tipo"] in cobranza.SUELDOS] + [s["fecha"]])}
    return r


def _texto(r):
    partes = [f"{p['id']}: prometieron pagar el {_fecha(p['fecha'])} y faltan {_pesos(p['monto'])}." for p in r["promesas"] if p["estado"] == "vencida"]
    partes += [f"{p['id']}: hoy prometieron pagar {_pesos(p['monto'])}. Todavía no aparece en la cartola." for p in r["promesas"] if p["estado"] == "vence_hoy"]
    if r["brecha"]:
        s = r["sueldos"]
        partes.append(f"Faltan {_pesos(s['falta'])} para los sueldos del {_fecha(s['fecha'])}." if s
                      else f"Faltan {_pesos(r['brecha'])} desde el {_fecha(r['desde'])}.")
        partes.append("Antes de elegir una salida, hay que decir de qué factura es el abono sin identificar." if r["accion"] == "identificar" else f"Recomiendo: {cobranza.NOMBRES[r['opcion']].lower()}." if r["opcion"] else "Ninguna salida alcanza por sí sola: lo tiene que ver Finanzas.")
    if n := r["por_identificar"]:
        partes.append(f"Hay {n} movimiento{'s' if n > 1 else ''} por identificar en la cartola. Mientras tanto, no lo{'s' if n > 1 else ''} cuento como plata extra.")
    return " ".join(partes)


def revisar(con, id, hoy):
    """Un paso del agente. Devuelve el aviso nuevo, o None si no hay nada nuevo que decir."""
    _bloquear(con, id)
    e, incumplidas = leer(con, id)
    ultimo = con.execute(f"select * from {B}.avisos where empresa = %s order by id desc limit 1", (id,)).fetchone()
    # Cobranza aprobada, sin promesa ni pago después de ESPERA_DIAS: se pasa a otra salida.
    pedida = con.execute(f"select * from {B}.avisos where empresa = %s and estado in ('aprobado','editado') and caso->'opcion'->>'id' = 'cobrar' "
                         "order by id desc limit 1", (id,)).fetchone()
    calladas = pedida and hoy >= pedida["decidido_dia"] + timedelta(days=ESPERA_DIAS) and any(
        c["id"] in pedida["caso"]["opcion"]["datos"]["facturas"] and "comprometida" not in c for c in e["cobros"])
    r = _situacion(e, hoy, incumplidas, bool(calladas))
    sueltos = con.execute(f"select count(*) as n from {B}.movimientos where empresa = %s and documento is null", (id,)).fetchone()["n"]
    resumen = {**r["resumen"], "por_identificar": sueltos}
    if not r["avisar"] and not sueltos:
        if ultimo and ultimo["estado"] == "pendiente":
            con.execute(f"update {B}.avisos set estado = 'cerrado', decidido_por = 'cobrador', decidido_dia = %s, motivo = 'Ya no hace falta' where id = %s", (hoy, ultimo["id"]))
            anotar(con, id, hoy, "cobrador", f"cerró el aviso {ultimo['id']}: ya no hace falta")
        return None
    if ultimo and ultimo["resumen"] == resumen and ultimo["estado"] not in ("cerrado", "reemplazado"):
        return None
    if ultimo and ultimo["estado"] == "pendiente":
        con.execute(f"update {B}.avisos set estado = 'reemplazado', decidido_por = 'cobrador', decidido_dia = %s, motivo = 'Cambió la situación' where id = %s", (hoy, ultimo["id"]))
    texto = _texto(resumen)
    a = con.execute(f"insert into {B}.avisos (empresa, dia, resumen, caso, mensaje) values (%s, %s, %s, %s, %s) returning *",
                    (id, hoy, Jsonb(resumen), Jsonb(r["caso"]), texto)).fetchone()
    anotar(con, id, hoy, "cobrador", f"dejó el aviso {a['id']}: {texto}")
    return a


def decidir(con, aviso, persona, estado, hoy, motivo=None, mensajes=None, opcion=None):
    """Una persona aprueba, corrige o rechaza. Aprobar no envía nada ni cambia la caja."""
    f = con.execute(f"select empresa from {B}.avisos where id = %s", (aviso,)).fetchone()
    if not f:
        raise LookupError(f"No existe el aviso {aviso}")
    _bloquear(con, f["empresa"])
    a = con.execute(f"select * from {B}.avisos where id = %s", (aviso,)).fetchone()
    if a["estado"] != "pendiente":
        raise RuntimeError(f"El aviso {aviso} ya está {a['estado']}")
    e, incumplidas = leer(con, a["empresa"])
    if _situacion(e, hoy, incumplidas, "cobrar" in a["caso"]["descartadas"])["resumen"] != {k: v for k, v in a["resumen"].items() if k != "por_identificar"}:
        raise RuntimeError("La caja o las facturas cambiaron desde el aviso: hay que revisar de nuevo")
    caso = cobranza.decidir(a["caso"], persona, estado, motivo, mensajes, opcion)
    con.execute(f"update {B}.avisos set estado = %s, caso = %s, decidido_por = %s, decidido_dia = %s, motivo = %s where id = %s",
                (estado, Jsonb(caso), persona, hoy, motivo, aviso))
    anotar(con, a["empresa"], hoy, persona, f"{estado}: {cobranza.NOMBRES[caso['opcion']['id']].lower()}")
    return caso


def vuelta(carpeta, hoy):
    """Todas las empresas una vez: CARPETA/<empresa>/*.csv. La falla de una no detiene a las demás."""
    fallas = []
    with datos.conectar() as con:
        ids = [x["id"] for x in con.execute(f"select id from {B}.empresas order by id")]
    for id in ids:
        for archivo in sorted((Path(carpeta) / id).glob("*.csv")):
            try:
                with datos.conectar() as con:
                    importar(con, id, archivo, hoy)
            except Exception as err:  # una cartola mala se informa y no frena la revisión
                fallas.append(f"{id}: {err}")
        try:
            with datos.conectar() as con:
                a = revisar(con, id, hoy)
            if a:
                print(f"{hoy} {id}: {a['mensaje']}", flush=True)
        except Exception as err:
            fallas.append(f"{id}: {err}")
    for x in fallas:
        print(f"ERROR {x}", file=sys.stderr, flush=True)
    return not fallas


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("carpeta")
    p.add_argument("--cada", type=float, help="segundos entre vueltas")
    p.add_argument("--ensayo-desde", type=date.fromisoformat, help="solo para ensayar: parte ese día y cada vuelta es un día más")
    p.add_argument("--ejemplo", action="store_true", help="crea, si falta, la empresa inventada electrica-ejemplo")
    o = p.parse_args()
    with datos.conectar() as con:
        preparar(con)
        if o.ejemplo and not con.execute(f"select 1 from {B}.empresas where id = 'electrica-ejemplo'").fetchone():
            cargar(con, "electrica-ejemplo", cobranza.EJEMPLO)
            prometer(con, "electrica-ejemplo", "Factura 101", "2027-01-28", "Dueño", cobranza._dia(cobranza.EJEMPLO_HOY))
    hoy, bien = o.ensayo_desde or date.today(), vuelta(o.carpeta, o.ensayo_desde or date.today())
    while o.cada:
        time.sleep(o.cada)
        hoy = hoy + timedelta(days=1) if o.ensayo_desde else date.today()
        vuelta(o.carpeta, hoy)
    sys.exit(not bien)
