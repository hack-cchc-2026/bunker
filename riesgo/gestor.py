"""Gestor de riesgo: tres vigilantes (macro, micro y local) convierten datos en efecto sobre la caja de cada actor.

  dato curado -> parámetro del edificio -> caja de 2027 -> cuánta holgura consume -> nivel -> acción y quién decide

El nivel no depende de una opinión sobre la variable, sino de la caja:
  holgura = peor saldo del año, como está hoy.   consumo = parte de esa holgura que se pierde.
No envía, no paga y no cambia la proyección: propone.
  python3 gestor.py             informe con los datos del ejemplo
  python3 gestor.py --en-vivo   lee antes las fuentes automáticas
"""
import math
import sys
import tempfile
from datetime import date
from functools import lru_cache
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "modelo")]
import curar  # noqa: E402
from edificio import USUARIOS, fecha, resumen, simular  # noqa: E402
from parametros import HOY  # noqa: E402

LIM = curar.REGISTRO["limites"]
AGENTES = curar.REGISTRO["agentes"]
ORDEN = ["verde", "amarillo", "rojo"]


@lru_cache(maxsize=4096)
def _cajas(cambios):
    s = simular(dict(cambios))
    return {a: resumen(s, a) for a in USUARIOS}


def cajas(cambios=None):
    return _cajas(tuple(sorted((cambios or {}).items())))


def a_parametro(i, valor):
    """Del dato de la fuente al parámetro del modelo. «pct»: cambio contra el valor con que se calibró."""
    if i["convierte"] == "pct":
        return round((valor / i["base"] - 1) * 100, 4)
    return valor


def nivel(base, nuevo):
    """Nivel de un cambio para un actor, según la holgura que se come."""
    if base["peor"] <= 0:
        return ("rojo" if nuevo["peor"] < base["peor"] - 1e-6 else "verde"), None
    consumo = (base["peor"] - nuevo["peor"]) / base["peor"] * 100
    if nuevo["peor"] < 0:
        return "rojo", consumo
    # Un atraso de la recepción no baja el peor mes del año: deja la deuda sin pagar y pocas ventas cobradas al cierre.
    descubierta = lambda r: r["deuda"] > max(r["final"], 0)
    if descubierta(nuevo) and not descubierta(base):
        return "amarillo", consumo
    return ("amarillo" if consumo >= LIM["amarillo_consumo_pct"] else "verde"), consumo


def efecto(cambios, ref=None):
    """Qué le hace a cada actor un conjunto de cambios, contra la situación de referencia."""
    base, nuevo, out = cajas(ref), cajas({**(ref or {}), **cambios}), {}
    for a in USUARIOS:
        n, c = nivel(base[a], nuevo[a])
        out[a] = {"nivel": n, "holgura": round(base[a]["peor"], 1), "peor": round(nuevo[a]["peor"], 1), "mes_peor": fecha(nuevo[a]["peor_mes"]),
                  "cambio": round(nuevo[a]["peor"] - base[a]["peor"], 1), "consumo_pct": c if c is None else round(c),
                  "deuda_cierre": round(nuevo[a]["deuda"], 1), "caja_cierre": round(nuevo[a]["final"], 1),
                  "sin_caja_desde": nuevo[a]["mes_sin_caja"] and fecha(nuevo[a]["mes_sin_caja"])}
    return out


def peor_nivel(ef):
    return max((e["nivel"] for e in ef.values()), key=ORDEN.index)


def punto_de_quiebre(i, actor, ref=None):
    """Prueba inversa: desde qué valor de la variable el actor se queda sin caja. None: no llega dentro de lo posible.

    Recorre el rango desde hoy hacia el lado malo y afina en el primer tramo que cruza cero.
    """
    k, ref = i["parametro"], ref or {}
    hoy = ref.get(k, HOY[k])
    fin = a_parametro(i, i["rango"][1 if i["malo"] == "sube" else 0])
    falta = lambda x: cajas({**ref, k: x})[actor]["peor"] < 0
    if falta(hoy):
        return hoy
    bajo = hoy
    for n in range(1, 25):
        alto = hoy + (fin - hoy) * n / 24
        if falta(alto):
            for _ in range(20):
                medio = (bajo + alto) / 2
                bajo, alto = (bajo, medio) if falta(medio) else (medio, alto)
            return alto
        bajo = alto
    return None


def a_unidad(i, x):
    """Vuelve del parámetro a la unidad de la fuente, para mostrarlo."""
    return i["base"] * (1 + x / 100) if i["convierte"] == "pct" else x


def revisar(agente, h, hoy=None):
    """Lo que entrega un vigilante: una señal por indicador, de la más grave a la más leve. Formato común para el Vigía."""
    if agente not in AGENTES:
        raise ValueError(f"Agente desconocido: {agente}")
    out = []
    for i in curar.IND.values():
        if i["agente"] != agente:
            continue
        d = curar.usar(h, i["id"], hoy)
        s = {"agente": agente, "indicador": i["id"], "nombre": i["nombre"], "unidad": i["unidad"], "valor": d["valor"], "fecha": d["fecha"],
             "calidad": d["aviso"] or "válido", "como_afecta": i["como_afecta"], "fuente": i["fuente"], "decide": None, "accion": None}
        if i.get("parametro") and d["valor"] is not None:
            x = a_parametro(i, d["valor"])
            ef = efecto({i["parametro"]: x})
            s.update(nivel=peor_nivel(ef), efecto=ef)
            if i.get("adverso") is not None:
                ad = efecto({i["parametro"]: a_parametro(i, i["adverso"])})
                s.update(adverso=i["adverso"], nivel_adverso=peor_nivel(ad), efecto_adverso=ad)
        elif d["valor"] is not None and i.get("umbral"):
            # Sin parámetro en el modelo: se compara con un umbral fijo del registro
            am, ro = i["umbral"]
            pasa = (lambda u: d["valor"] >= u) if i["malo"] == "sube" else (lambda u: d["valor"] <= u)
            s.update(nivel="rojo" if pasa(ro) else "amarillo" if pasa(am) else "verde")
        else:
            s.update(nivel="sin_dato")
        if s["nivel"] in ("amarillo", "rojo"):
            s.update(accion=i["accion"], decide=LIM["decide"][s["nivel"]], plazo=LIM["plazo"][s["nivel"]])
        out.append(s)
    gravedad = {"rojo": 0, "amarillo": 1, "sin_dato": 2, "verde": 3}
    return sorted(out, key=lambda s: gravedad[s["nivel"]])


def conjunto(h, hoy=None):
    """Todos los cambios a la vez. Importa: varios amarillos juntos pueden ser un rojo."""
    cambios = {}
    for i in curar.IND.values():
        d = curar.usar(h, i["id"], hoy)
        if i.get("parametro") and d["valor"] is not None:
            cambios[i["parametro"]] = a_parametro(i, d["valor"])
    return {"cambios": cambios, "efecto": efecto(cambios)}


# --- aprender con los datos de la empresa
def ajustar_peso(peso, error, observaciones, ruido=LIM["ruido_precio_pct"]):
    """Corrige un peso supuesto con compras reales. Promedia creencia y evidencia según cuánto se confía en cada una.

    peso: cuánto del cambio de la variable llega al precio (0,7 = 70 %). error: duda sobre ese peso (desviación estándar).
    observaciones: [(cambio % de la variable, cambio % del precio pagado)].  Regresión bayesiana por el origen, de un parámetro.
    """
    if error <= 0 or ruido <= 0:
        raise ValueError("El error y el ruido deben ser mayores que 0")
    precision = 1 / error ** 2 + sum(x * x for x, _ in observaciones) / ruido ** 2
    nuevo = (peso / error ** 2 + sum(x * y for x, y in observaciones) / ruido ** 2) / precision
    return {"antes": peso, "peso": round(nuevo, 3), "error": round(math.sqrt(1 / precision), 3), "compras": len(observaciones)}


def contraste(proyectado, real):
    """Proyección contra realidad, mes a mes. Sesgo: si siempre se equivoca hacia el mismo lado, el supuesto está malo."""
    if len(proyectado) != len(real) or not real:
        raise ValueError("Deben venir los mismos meses, al menos uno")
    total = sum(abs(r) for r in real)
    if not total:
        raise ValueError("Sin montos reales no hay con qué comparar")
    dif = [r - p for p, r in zip(proyectado, real)]
    racha = 0
    for d in reversed(dif):
        if d * dif[-1] <= 0:
            break
        racha += 1
    return {"error_pct": round(sum(map(abs, dif)) / total * 100, 1), "sesgo_pct": round(sum(dif) / total * 100, 1), "meses_seguidos": racha,
            "revisar": racha >= LIM["meses_de_sesgo"] or sum(map(abs, dif)) / total * 100 > LIM["error_max_pct"]}


def informe(h, hoy=None):
    n = lambda x: "—" if x is None else f"{x:,.2f}".rstrip("0").rstrip(".").replace(",", "@").replace(".", ",").replace("@", ".")
    o = []
    for a, d in AGENTES.items():
        o.append(f"\n{d['nombre'].upper()} · {d['mira']}")
        for s in revisar(a, h, hoy):
            o.append(f"  {s['nivel'].upper():<9}{s['nombre']}: {n(s['valor'])} {s['unidad']} ({s['fecha'] or 'sin fecha'}; {s['calidad']})")
            for actor, e in (s.get("efecto") or {}).items():
                if e["nivel"] != "verde":
                    o.append(f"           {actor}: peor saldo {n(e['holgura'])} -> {n(e['peor'])} millones en {e['mes_peor']}" + (f", sin caja desde {e['sin_caja_desde']}" if e["sin_caja_desde"] else ""))
            if s["accion"]:
                o.append(f"           {s['accion']} Decide: {s['decide']}, {s['plazo']}.")
    o.append("\nTODO JUNTO")
    for actor, e in conjunto(h, hoy)["efecto"].items():
        o.append(f"  {e['nivel'].upper():<9}{actor}: peor saldo {n(e['peor'])} millones en {e['mes_peor']}")
    o.append("\nHASTA DÓNDE AGUANTA (una variable a la vez)")
    for i in curar.IND.values():
        if i.get("parametro"):
            for a in USUARIOS:
                q = punto_de_quiebre(i, a)
                if q is not None:
                    o.append(f"  {a} se queda sin caja si {i["nombre"][0].lower() + i["nombre"][1:]} {"sube" if i["malo"] == "sube" else "baja"} a {n(round(a_unidad(i, q), 2))} {i['unidad']}")
    o.append("\nSI VIENE UN CASO ADVERSO (una variable a la vez)")
    for a in AGENTES:
        for s in revisar(a, h, hoy):
            if s.get("nivel_adverso") in ("amarillo", "rojo"):
                golpe = [f"{k} {n(e['peor'])} millones en {e['mes_peor']}" for k, e in s["efecto_adverso"].items() if e["nivel"] != "verde"]
                o.append(f"  {s['nivel_adverso'].upper():<9}{s['nombre']} en {n(s['adverso'])} {s['unidad']}: " + "; ".join(golpe))
    return "\n".join(o)


def cargar_ejemplo(h):
    for x in curar.REGISTRO["ejemplo"]:
        curar.registrar(h, x["id"], x["valor"], x["fecha"], hoy=date.fromisoformat(x["fecha"]), fuente=x.get("fuente"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        h = curar.Historia(Path(t) / "historia.jsonl")
        cargar_ejemplo(h)
        if "--en-vivo" in sys.argv:
            for f in curar.poner_al_dia(h):
                print(f"{f['estado']:<9}{f['variable']}: {f['valor']} ({f['fecha']}) {'; '.join(f['motivos'])}")
        print("Edificio ficticio. Montos en millones de pesos.")
        print(informe(h))
