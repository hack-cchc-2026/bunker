"""La puerta: lo único de la obra que Alba puede usar durante la llamada.

ElevenLabs la llama desde internet. Son tres funciones, con clave y tope de uso. Ninguna aprueba, paga ni cambia la obra.
"""
import hmac
import html
import json
import os
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

import comun

TOPE_POR_HORA = 200
app = FastAPI(title="Bunker: puerta de Alba", docs_url=None, redoc_url=None, openapi_url=None)
usos = []


class Consulta(BaseModel):
    motivo: str = Field("", max_length=300)


class Simulacion(BaseModel):
    dias_pago: float = Field(ge=1, le=365)
    alza_costos_pct: float = Field(0, ge=0, le=100)


class Nota(BaseModel):
    tipo: str = Field("pedido", max_length=20)
    texto: str = Field(min_length=3, max_length=400)


def entrar(clave):
    buena = comun.llaves("alba-puerta.env").get("ALBA_PUERTA_CLAVE", "")
    if not buena or not hmac.compare_digest((clave or "").encode(), buena.encode()):
        raise HTTPException(401)
    ahora = time.time()
    usos[:] = [u for u in usos if ahora - u < 3600]
    if len(usos) >= TOPE_POR_HORA:
        raise HTTPException(429)
    usos.append(ahora)


@app.post("/obra")
def consultar(_: Consulta, x_bunker_clave: str = Header(None)):
    entrar(x_bunker_clave)
    p, caja = comun.obra(), comun.obra("/caja")
    hoy = p["mes_actual"]
    return {
        "obra": p["nombre"], "unidad": "millones de pesos", "plazo_pactado_dias": comun.DIAS_PACTADOS,
        "quien_paga": "La inmobiliaria dueña del edificio le paga los estados de pago a la constructora. "
                      "El nombre de la inmobiliaria no está cargado.",
        "caja_si_pagan_a_tiempo": [{"mes": comun.mes(p, m["mes"]), "entra_menos_sale": m["neto"], "saldo": m["saldo"]}
                                   for m in caja["meses"] if hoy <= m["mes"] <= hoy + 6],
        "detalle_por_mes": [
            {"mes": comun.mes(p, i), "partidas": [
                {"nombre": x["nombre"], "tipo": x["sentido"], "monto": x["flujo"][str(i)]["proyectado"]}
                for x in p["partidas"] if str(i) in x["flujo"]]}
            for i in range(hoy + 1, hoy + 5)],
        "supuestos": [{"nombre": s["nombre"], "al_evaluar": s["valor"], "hoy": s.get("valor_hoy")} for s in p["supuestos"]]}


@app.post("/simular")
def simular(s: Simulacion, x_bunker_clave: str = Header(None)):
    entrar(x_bunker_clave)
    p, r = comun.obra(), comun.con_plazo(s.dias_pago, s.alza_costos_pct)
    aviso = comun.con_plazo(comun.DIAS_AVISADOS)["saldo_peor"]
    diferencia = round(r["saldo_peor"] - aviso, 1)
    comparado = "igual que" if not diferencia else "MEJOR que" if diferencia > 0 else "PEOR que"
    return {"pago_a_dias": s.dias_pago, "alza_costos_pct": s.alza_costos_pct, "unidad": "millones de pesos",
            "falta_caja": r["mes_sin_caja"] is not None, "primer_mes_sin_caja": r["fecha_sin_caja"],
            "peor_mes": comun.mes(p, r["mes_peor"]), "saldo_en_el_peor_mes": r["saldo_peor"],
            "comparacion": f"{comparado} el pago a {comun.DIAS_AVISADOS} días que avisó la inmobiliaria"
                           + (f", por {comun.plata(diferencia)}" if diferencia else ""),
            "aviso": "Es una simulación: no cambia la obra."}


@app.post("/anotar")
def anotar(n: Nota, x_bunker_clave: str = Header(None)):
    entrar(x_bunker_clave)
    archivo = comun.CONF / "alba-notas.jsonl"
    with archivo.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"hora": time.strftime("%d-%m %H:%M"), **n.model_dump()}, ensure_ascii=False) + "\n")
    if pagina := os.environ.get("BUNKER_TELEFONO_PAGINA"):
        notas = [json.loads(x) for x in archivo.read_text(encoding="utf-8").splitlines()][-100:]
        Path(pagina).write_text(hoja(reversed(notas)), encoding="utf-8")
    return {"anotado": True, "aviso": "Queda a la vista del equipo. Nadie lo ejecuta solo."}


def hoja(notas):
    filas = "".join(f"<li><b>{html.escape(x['tipo'])}</b>: {html.escape(x['texto'])}<br><small>{x['hora']}</small></li>"
                    for x in notas)
    return ("<!doctype html><html lang=es><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<meta http-equiv=refresh content=10><title>Lo que anotó Alba</title><style>body{font:18px system-ui;"
            "max-width:760px;margin:40px auto;padding:0 20px;color:#1c2430}li{margin:14px 0}small{color:#667}</style>"
            f"<h1>Lo que anotó Alba por teléfono</h1><ul>{filas}</ul></html>")
