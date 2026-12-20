"""Carga cinco obras del Estado como obras de una empresa de ejemplo: backend/datos/ejemplos/constructora-estatal.

  python scripts/obras_cargadas.py

REAL, de Mercado Público (pantalla/obras-estado.json): nombre, mandante, región, monto y fecha de adjudicación, plazo y enlace.
SUPUESTO del ejercicio: quién la construye (empresa inventada), la caja, los costos, el avance, los materiales, las condiciones de pago y
los días en que llega el pago. Ningún mandante avisó un atraso: el escenario lo pone el ejercicio, y cada respaldo lo dice.
"""
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend" / "bunker-shared"))
from bunker_shared import motor  # noqa: E402

HOY, ACTUALIZADO, CERRADO = date(2026, 12, 19), "2026-12-19T09:00:00-03:00", (2026, 11)
SUPUESTO = "Supuesto del ejercicio, no es un dato del mandante"
RETENCION, MULTA = 5, 0.05  # %, supuestos
COSTOS = (("materiales", "Materiales", "materiales", .36, 1, True), ("subcontratos", "Subcontratos", "subcontratos", .27, 1, True),
          ("sueldos", "Sueldos", "mano_obra", .20, 0, False), ("gastos_generales", "Gastos generales", "gastos_generales", .08, 0, False))  # parte del contrato, meses hasta pagarlo, con IVA
# código -> id, tipo, días en que llega el pago, caja al cierre (% del contrato), partidas (nombre, parte del plazo en que parte y termina, adelanto del avance en puntos), material
OBRAS = {
    "3693-16-LR26": ("alcantarillado-punta-de-tralca", "Alcantarillado Punta de Tralca", "infraestructura", 75, 6.0,
                     [("excavaciones", "Excavaciones y entibaciones", 0, .6, -9), ("colectores", "Colectores y uniones domiciliarias", .15, .85, -2), ("pavimentos", "Reposición de pavimentos", .6, 1, 0)],
                     ("tuberia_hdpe", "Tubería HDPE 200 mm", "m", "colectores", 9200, 3100, 260, 24500, 38, 12)),
    "2997-15-LR26": ("liceo-eduardo-frei", "Liceo Eduardo Frei, Monte Patria", "edificacion_publica", 60, 5.0,
                     [("fundaciones", "Fundaciones y radieres", 0, .4, 0), ("modulos", "Montaje de módulos", .2, .75, 1), ("instalaciones", "Instalaciones y terminaciones", .45, 1, 0)],
                     ("panel_modular", "Panel modular", "m²", "modulos", 6400, 4300, 1150, 38500, 28, 20)),
    "2889-1-LR26": ("edificio-vive-ubb", "Edificio Vive UBB", "edificacion_publica", 30, 9.0,
                    [("obra_gruesa", "Obra gruesa", 0, .6, 1), ("instalaciones", "Instalaciones", .3, .85, -5), ("terminaciones", "Terminaciones", .5, 1, 0)],
                    ("hormigon_h30", "Hormigón H30", "m³", "obra_gruesa", 2100, 1300, 30, 98000, 9, 2)),
    "5039-8-LR26": ("terminal-puerto-rio-tranquilo", "Terminal de buses Puerto Río Tranquilo", "infraestructura", 30, 9.0,
                    [("movimiento_de_tierra", "Movimiento de tierra", 0, .3, 1), ("estructura", "Estructura de madera y acero", .15, .65, 0), ("terminaciones", "Terminaciones y andenes", .55, 1, 0)],
                    ("acero_refuerzo", "Acero de refuerzo", "kg", "estructura", 86000, 14000, 5200, 1250, 190, 25)),
    "507428-106-LR26": ("posta-detif", "Posta de salud rural de Detif", "edificacion_publica", 30, 12.0,
                        [("faenas", "Instalación de faenas y fundaciones", 0, .3, 0), ("estructura", "Estructura y envolvente", .2, .7, 0), ("terminaciones", "Terminaciones e instalaciones", .55, 1, 0)],
                        ("cemento", "Cemento", "sacos", "faenas", 5200, 900, 700, 5400, 12, 7)),
}


def mes_de(d):
    return d.year * 12 + d.month - 1


def proyecto(id, nombre, neto, plazo, adjudicada, caja_pct):
    """La caja de la constructora, mes a mes y en millones con IVA. El monto y el plazo son los de la adjudicación; el resto, supuesto."""
    inicio, meses = mes_de(adjudicada) + 1, math.ceil(plazo / 30)
    actual = CERRADO[0] * 12 + CERRADO[1] - 1 - inicio + 1
    forma = [math.sin(math.pi * (m + .7) / (meses + .9)) ** 1.2 + .12 for m in range(meses)]
    avance, c = [x / sum(forma) for x in forma], neto / 1e6
    celdas = lambda montos: [{"mes": m, "proyectado": round(v, 2), "real": round(v, 2) if m <= actual else None} for m, v in sorted(montos.items())]
    cobros, iva = {}, {}
    partidas = []
    for i, x in enumerate(avance, 1):
        cobros[i + 1] = c * x * (1.19 - RETENCION / 100)  # el pago pactado llega el mes siguiente
        iva[i + 1] = c * x * .19 * (1 - sum(p for *_, p, _, con in COSTOS if con))
    partidas.append({"id": "estados_de_pago_in", "nombre": "Estados de pago", "sentido": "ingreso", "tipo": "estado_pago", "flujo": celdas(cobros)})
    for k, n, tipo, parte, despues, con_iva in COSTOS:
        montos = {i + despues: c * (parte / meses if k == "gastos_generales" else parte * x) * (1.19 if con_iva else 1) for i, x in enumerate(avance, 1)}
        partidas.append({"id": f"{k}_out", "nombre": n, "sentido": "egreso", "tipo": tipo, "flujo": celdas(montos)})
    partidas += [{"id": "iva_out", "nombre": "IVA", "sentido": "egreso", "tipo": "iva", "flujo": celdas(iva)},
                 {"id": "devolucion_de_retencion_in", "nombre": "Devolución de retención", "sentido": "ingreso", "tipo": "retencion", "flujo": celdas({meses + 3: c * RETENCION / 100})}]
    hasta_hoy = sum((1 if p["sentido"] == "ingreso" else -1) * x["proyectado"] for p in partidas for x in p["flujo"] if x["mes"] <= actual)
    uf = next(s for s in json.loads((RAIZ / "datos/edificio-api.json").read_text(encoding="utf-8"))[1]["supuestos"] if s["id"] == "uf")
    return {"id": f"{id}-constructora", "nombre": nombre, "rol": "constructora", "mes_inicio": f"{inicio // 12}-{inicio % 12 + 1:02d}-01", "mes_actual": actual,
            "caja_inicial": round(c * caja_pct / 100 - hasta_hoy, 2), "nota": "Monto, plazo y fecha de adjudicación de Mercado Público. Caja, costos y avance: supuestos del ejercicio. Millones de pesos, con IVA.",
            "supuestos": [uf], "partidas": partidas}, avance[:actual], inicio


def curva(p, dias):
    return [{"mes": motor.fecha_de(p, m["mes"]).isoformat(), "saldo_clp": m["saldo_clp"]} for m in motor.saldos(motor.atrasar(p, dias - 30))[:10]]


def guardar(ruta, dato):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(dato, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    publicas = {o[0]: o for o in json.loads((RAIZ / "pantalla/obras-estado.json").read_text(encoding="utf-8"))["obras"]}
    destino, cargadas = RAIZ / "backend/datos/ejemplos/constructora-estatal", []
    for codigo, (id, nombre, tipo, dias, caja_pct, partidas, mat) in OBRAS.items():
        _, titulo, mandante, region, neto, cuando, plazo, _ = publicas[codigo]
        adjudicada, plazo = date.fromisoformat(cuando), int(plazo.split()[0])
        p, hecho, inicio = proyecto(id, nombre, neto, plazo, adjudicada, caja_pct)
        pago = {"fecha_aviso": "2026-12-18", "dias_pactados": 30, "dias_avisados": dias}
        doc = {"valor": dias, "documento": SUPUESTO}
        tema = lambda datos, respaldos: {"actualizado": ACTUALIZADO, "datos": {"fecha": HOY.isoformat(), **datos}, "respaldos": respaldos}
        guardar(destino / id / "obra.json", {"nombre": nombre, "tipo": tipo})
        guardar(destino / id / "caja.json", tema({"proyecto": p, "pago": pago, "linea_roja_clp": 0, "horizonte_meses": 6}, {"caja/pago/dias_avisados": doc}))
        guardar(destino / id / "financiamiento.json", tema({"proyecto": p, "pago": pago, "linea_roja_clp": 0, "horizonte_meses": 8,
                "factoring": {"anticipo_pct": 90, "descuento_mensual_pct": 1.5, "comision_pct": .3, "con_responsabilidad": True, "fecha_cotizacion": "2026-12-18"},
                "linea": {"tasa_mensual_pct": .8, "cupo_clp": 200_000_000}}, {"financiamiento/pago/dias_avisados": doc, "financiamiento/factoring/descuento_mensual_pct": {"valor": 1.5, "documento": SUPUESTO}}))
        condicion = lambda valor, frase: {"valor": valor, "pagina": 1, "frase": f"{SUPUESTO}: {frase}", "fecha": cuando, "confirmada_por": "Administrador de contrato"}
        n, base = len(hecho), round(neto * hecho[-1])
        ep, retenido = f"ep-{n}", round(base * RETENCION / 100)
        guardar(destino / id / "contratos.json", tema({"condiciones": {
                "dias_pago": condicion(30, "cada estado de pago se paga a 30 días corridos."), "retencion": condicion(RETENCION, "de cada estado de pago se retiene un 5 %."),
                "multa": condicion(MULTA, "la multa es de 0,05 % del contrato por día de atraso.")},
                "estados_de_pago": [{"id": ep, "nombre": f"Estado de pago {n}", "presentado": "2026-12-01", "base_retencion_clp": base, "total_clp": round(base * 1.19), "retenido_clp": retenido, "retenido_al": "2026-12-15", "pagado_clp": 0, "pagado_al": "2026-12-18"}]},
                {"contratos/condiciones/dias_pago": {"valor": 30, "documento": SUPUESTO}, "contratos/condiciones/retencion": {"valor": RETENCION, "documento": SUPUESTO},
                 f"contratos/{ep}/retenido_clp": {"valor": retenido, "documento": SUPUESTO}, f"contratos/{ep}/base_retencion_clp": {"valor": base, "documento": SUPUESTO}}))
        partio, filas = date(inicio // 12, inicio % 12 + 1, 1), []
        for k, nom, a, b, mas in partidas:
            desde, hasta = partio + timedelta(round(plazo * a)), partio + timedelta(round(plazo * b))
            programado = min(100, max(0, round((date(2026, 12, 18) - desde).days / (hasta - desde).days * 100)))
            filas.append({"id": k, "nombre": nom, "inicio": desde.isoformat(), "termino": hasta.isoformat(), "avance_programado_pct": programado, "avance_pct": max(0, min(100, programado + (mas if programado else 0))), "critica": k != "instalaciones"})
        guardar(destino / id / "planificacion.json", tema({"fecha_avance": "2026-12-18", "gasto_general_dia_clp": round(neto * .08 / plazo, -4), "partidas": filas},
                {f"planificacion/{x['id']}/avance_pct": {"valor": x["avance_pct"], "documento": SUPUESTO} for x in filas}))
        mid, mnom, unidad, partida, total, despachado, bodega, precio, consumo, entrega = mat
        guardar(destino / id / "materiales.json", tema({"materiales": [{"id": mid, "nombre": mnom, "unidad": unidad, "partida": partida, "avance": round(min(1, (despachado - bodega) / total), 4),
                "presupuesto_total": total, "despachado": despachado, "en_bodega": bodega, "precio_clp": precio, "consumo_diario": consumo, "plazo_entrega_dias": entrega, "pedido_llega": None}]}, {}))
        listo = motor.preparar(p)
        cargadas.append({"obra_id": id, "nombre": nombre, "codigo": codigo, "titulo": titulo, "mandante": mandante, "region": region, "monto_clp": neto, "adjudicada": cuando, "plazo_dias": plazo,
                         "inicio": p["mes_inicio"], "ultimo_estado_clp": base, "dias": dias, "curvas": {"30": curva(listo, 30), str(dias): curva(listo, dias)}})
        print(f"{nombre:42} a 30: mínimo {min(x['saldo_clp'] for x in curva(listo, 30)[:6]) / 1e6:8.0f} M   a {dias}: {min(x['saldo_clp'] for x in curva(listo, dias)[:6]) / 1e6:8.0f} M")
    guardar(RAIZ / "backend/puerta/obras-cargadas.json", cargadas)


if __name__ == "__main__":
    main()
