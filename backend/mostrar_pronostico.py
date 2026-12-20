"""El ciclo del pronóstico, de punta a punta y por la API. Empresa, obras, personas y documentos inventados.

  python backend/mostrar_pronostico.py

Levanta los servicios en 127.0.0.1 con un registro temporal, muestra cada paso y apaga todo. No envía nada.
"""
import json
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from levantar import Backend  # noqa: E402  (deja también bunker_shared a mano)
from bunker_shared.cliente import llamar  # noqa: E402

EMPRESA, OBRA, OTRA = "constructora-versiones", "edificio-mirador", "bodega-mirador"
SIN = ("asistente", "puerta", "buzon", "biblioteca", "financiamiento", "materiales")  # no participan en este ciclo


def llegadas(obra):
    return json.loads((AQUI / "datos" / "ejemplos" / EMPRESA / obra / "llegadas.json").read_text(encoding="utf-8"))["llegadas"]


def num(x):
    return "sin cifra" if x is None else f"{x:,.1f}".removesuffix(".0").replace(",", "x").replace(".", ",").replace("x", ".")


def indice(x):
    return "sin cifra" if x is None else f"{x:.2f}".replace(".", ",")


def rango(r):
    return num(r["min"]) if r["min"] == r["max"] else f"{num(r['min'])} a {num(r['max'])}"


def dia(f):
    return "-".join(reversed(f[:10].split("-")))


def contar(p):
    c, v, t = p["costo_uf"], p["valor_ganado"], p["termino_estimado"]
    print(f"   v{p['version']} {p['estado']} · avance medido el {dia(p['medido_el'])} · otro documento: {p['comprobacion']}")
    print(f"     Término: {dia(t['min'])} a {dia(t['max'])} (programa {dia(p['termino_programado'])}) · atraso real: {rango(p['desvio_dias'])} días")
    print(f"     Comprometido: {dia(p['fecha_comprometida'])} · atraso con multa: {rango(p['dias_con_multa'])} días")
    print(f"     Costo: {rango(c['total'])} UF = multa {rango(c['multa'])} + mes extra {rango(c['mes_extra'])} + materiales {rango(c['materiales'])}")
    print(f"     SPI {indice(v['spi'])} · CPI {indice(v['cpi'])}")


def llega(b, titulo, documentos, obra=OBRA):
    print(f"\n{titulo}")
    r = b.pronostico("POST", "/documentos", cuerpo={"obra_id": obra, "documentos": documentos})
    for d in r["documentos"]:
        print(f"   {d['nombre']}" + (f" v{d['version']}" if "version" in d else "") + f" → {d['resultado']}")
    c = r["ciclo"]
    print(f"   Ciclo automático → {c['resultado']}" + (f". {c['motivo']}" if c["motivo"] else ""))
    contar(c["por_revisar"] if c["resultado"] == "a_revisar" else c["vigente"])
    if c["resultado"] == "a_revisar" and c["vigente"]:
        print(f"     Mientras tanto sigue vigente la v{c['vigente']['version']}")
    return c


def main():
    print("EMPRESA, OBRAS, MONTOS Y DOCUMENTOS INVENTADOS. Las multas, el mes extra y los umbrales son supuestos de la obra.")
    docs = llegadas(OBRA)
    with tempfile.TemporaryDirectory() as t, Backend(sin=SIN, empresas=(EMPRESA,), pronostico=Path(t) / "versiones.sqlite") as b:
        c = llega(b, "1. Entran el contrato, la Gantt, el presupuesto, la caja y los respaldos", docs["inicio"])
        print("\n   Una persona la aprueba, con su propia llave. Fija el programa, el contrato y los umbrales")
        c = b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", "Gerente general", "Programa, contrato y umbrales revisados")["ciclo"]
        contar(c["vigente"])
        llega(b, "2. Llega la medición del 4 de diciembre. Se calcula sola, pero no reemplaza a la vigente: espera a una persona", docs["medicion_diciembre"])
        c = llega(b, "3. Nadie miró la anterior y llega la del 18 de diciembre. Contra lo último aprobado, pasa el umbral", docs["medicion_mala"])

        print("\n4. Una persona la contrasta en terreno y la aprueba")
        c = b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", "Administrador de obra", "Coincide con lo que vi en terreno")["ciclo"]
        contar(c["vigente"])
        print(f"   Acción propuesta: {c['vigente']['accion']['texto']}")

        print("\n5. Otra persona aprueba la carta de aumento de plazo")
        a = next(x for x in b.avisos() if x["clave"] == "pronostico/carta")
        r = llamar("POST", b.urls["notificaciones"] + "/v1/avisos/decision", "notificaciones", llave=b.llave(),
                   cuerpo={"obra_id": OBRA, "clave": a["clave"], "decision": "aprobado", "huella": a["huella"], "cargo": a["para"]})
        c = b.pronostico("POST", "/ciclo", params={"obra_id": OBRA})
        print(f"   Carta: {r['estado']}, enviada: {'sí' if r['enviado'] else 'no'}. Pronóstico: {c['resultado']}. Aprobar la carta no adelanta la obra ni baja la multa")

        c = llega(b, "6. El mandante acepta: llega el anexo firmado, con 12 días más", docs["anexo_firmado"])
        if c["por_revisar"]:
            c = b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", "Administrador de obra", "Anexo firmado a la vista")["ciclo"]
            print(f"   Una persona la aprueba → v{c['vigente']['version']} {c['vigente']['estado']}. Baja la multa; el atraso real es el mismo")

        h = b.pronostico("GET", "/historial", params={"obra_id": OBRA})
        print("\n7. Historial del pronóstico. Ninguna versión se borró")
        for e in h["eventos"]:
            if "pronostico" in (e["a_version"] or e["de_version"] or ""):
                print(f"   {e['cuando'][11:19]} UTC · {e['que']:<12} · {e['quien']:<22} · {e['de_version'] or '—'} → {e['a_version'] or '—'}")
        print(f"   Documentos guardados: {len(h['documentos'])}, de ellos reemplazados: {sum(d['estado'] == 'reemplazado' for d in h['documentos'])}. Alertas: {len(h['alertas'])}")

        traza = b.pronostico("GET", "/traza", params={"obra_id": OBRA, "version_id": c["vigente"]["id"]})
        print(f"\n8. De dónde sale cada número de la v{traza['version']}")
        for n in traza["numeros"]:
            valor = n["valor"] if not isinstance(n["valor"], list) else rango(dict(zip(("min", "max"), n["valor"])))
            print(f"   {n['numero']} = {dia(valor) if n['numero'].startswith('fecha') else indice(valor) if n['numero'] in ('spi', 'cpi') else valor}  ({n['como']})")
            for o, refs in agrupar(n["usa"]).items():
                print(f"      {o}: {', '.join(refs)}")

        c = llega(b, "9. Otra obra de la misma empresa. También la aprueba una persona", llegadas(OTRA)["inicio"], OTRA)
        b.decidir_version(OTRA, c["por_revisar"]["id"], "aprobar", "Gerente general")
        x = b.pronostico("GET", "/exposicion", params={"obra_id": OBRA})
        print(f"\n10. Plata en riesgo del RUT {x['rut_empresa']} (de mentira): {num(x['total_uf'])} UF = " + " + ".join(f"{o['obra_id']} {num(o['uf'])}" for o in x["obras"]))
    print("\nNada se envió.")


def agrupar(usa):
    grupos = {}
    for u in usa:
        o = u["origen"]
        quien = f"{o['documento']} v{o['version']} [{o['hash_contenido'][:8]}]" if "documento" in o else f"{o['fuente']}, {o['fecha']}"
        grupos.setdefault(quien, []).append(f"{u['ref'].split('/', 1)[1]} = {u['valor']}")
    return grupos


if __name__ == "__main__":
    main()
