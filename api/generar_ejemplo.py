"""Crea ejemplo.json: un edificio INVENTADO visto por la inmobiliaria y por la constructora."""
import json
from pathlib import Path

# Contrato de construcción: 6.400 en 16 meses (meses 5 a 20), con inicio y final más lentos.
PESOS = [2, 3, 5, 6, 7, 8, 8, 8, 8, 8, 8, 8, 7, 6, 5, 3]
OBRA = {5 + i: 64.0 * w for i, w in enumerate(PESOS)}
assert sum(OBRA.values()) == 6400


def corre(flujo, meses, pct=1.0):
    return {m + meses: round(v * pct, 2) for m, v in flujo.items()}


def igual(desde, hasta, v):
    return {m: v for m in range(desde, hasta + 1)}


def partida(id, nombre, sentido, tipo, flujo, reales=None, cerrados=0):
    reales = reales or {}
    return {"id": id, "nombre": nombre, "sentido": sentido, "tipo": tipo,
            "flujo": [{"mes": m, "proyectado": v, "real": reales.get(m, v) if m <= cerrados else None}
                      for m, v in sorted(flujo.items())]}


def supuestos(dolar, tpm, uf):
    hoy = {"fecha_hoy": "2026-12-18", "fuente_hoy": "mindicador.cl"}
    base = {"fecha": "2026-03-01", "fuente": "Inventado para el ejemplo"}
    return [{"id": "dolar", "nombre": "Dólar", "unidad": "CLP", "valor": dolar, "valor_hoy": 1012.70, **base, **hoy},
            {"id": "tpm", "nombre": "Tasa del Banco Central", "unidad": "%", "valor": tpm, "valor_hoy": 4.75, **base, **hoy},
            {"id": "uf", "nombre": "UF", "unidad": "CLP", "valor": uf, "valor_hoy": 41574.08, **base, **hoy}]


C = 9  # meses ya cerrados
NOTA = "Datos inventados para probar el sistema. La obra oficial es la de T3."
pago = corre(OBRA, 1)  # la inmobiliaria paga cada estado de pago al mes siguiente
ep, ret = corre(pago, 0, 0.95), {22: 320.0}  # 5 % de retención, se devuelve al final
inmobiliaria = {
    "id": "edificio-inmobiliaria", "nombre": "Edificio Los Aromos", "rol": "inmobiliaria",
    "mes_inicio": "2026-03-01", "mes_actual": C, "caja_inicial": 620, "nota": NOTA,
    "supuestos": supuestos(940, 4.5, 40100),
    "partidas": [
        partida("terreno", "Terreno", "egreso", "terreno", {1: 2400}, cerrados=C),
        partida("proyectistas", "Proyectistas y permisos", "egreso", "proyectistas", igual(1, 6, 45), cerrados=C),
        partida("construccion", "Construcción", "egreso", "construccion", ep, cerrados=C),
        partida("retencion", "Devolución de retenciones", "egreso", "construccion", ret, cerrados=C),
        partida("publicidad", "Publicidad y ventas", "egreso", "publicidad", igual(6, 23, 18), cerrados=C),
        partida("administracion", "Administración", "egreso", "gastos_generales", igual(1, 24, 15), cerrados=C),
        partida("intereses", "Gastos financieros", "egreso", "gastos_financieros", igual(7, 23, 26), cerrados=C),
        partida("pies", "Pies de compradores", "ingreso", "ventas", igual(7, 21, 80), cerrados=C),
        partida("escrituras", "Escrituración", "ingreso", "ventas", {22: 3600, 23: 4200, 24: 3000}, cerrados=C),
        partida("aporte", "Aporte de los socios", "ingreso", "aporte", {1: 2700}, cerrados=C),
        partida("credito", "Crédito de construcción", "ingreso", "credito", corre(pago, 0, 0.82), cerrados=C),
        partida("pago_credito", "Pago del crédito", "egreso", "credito", {22: 2000, 23: 3248}, cerrados=C),
    ]}
constructora = {
    "id": "edificio-constructora", "nombre": "Edificio Los Aromos", "rol": "constructora",
    "mes_inicio": "2026-03-01", "mes_actual": C, "caja_inicial": 330, "nota": NOTA,
    "supuestos": supuestos(940, 4.5, 40100),
    "partidas": [
        partida("estados_pago", "Estados de pago", "ingreso", "estado_pago", ep, cerrados=C),
        partida("retencion", "Retenciones por cobrar", "ingreso", "retencion", ret, cerrados=C),
        partida("materiales", "Materiales", "egreso", "materiales", corre(OBRA, 0, 0.34), cerrados=C),
        partida("subcontratos", "Subcontratos", "egreso", "subcontratos", corre(OBRA, 1, 0.26), cerrados=C),
        partida("mano_obra", "Mano de obra", "egreso", "mano_obra", corre(OBRA, 0, 0.22), cerrados=C),
        partida("gastos_generales", "Gastos generales", "egreso", "gastos_generales", igual(5, 20, 40), cerrados=C),
    ]}
if __name__ == "__main__":
    destino = Path(__file__).with_name("ejemplo.json")
    destino.write_text(json.dumps([inmobiliaria, constructora], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
