"""Las cifras que Alba debería decir, calculadas aparte: desde los JSON inventados y sin usar el motor, los agentes ni sus respuestas.

Reglas, en millones de pesos y por mes: cada cobro por venir se corre los días de atraso y, si cae entre dos meses, se reparte entre ambos.
"""
import json
from datetime import date, timedelta
from itertools import combinations
from math import ceil, floor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
EJEMPLOS = RAIZ / "backend" / "datos" / "ejemplos" / "constructora-demo"


def leer(obra, tema):
    return json.loads((EJEMPLOS / obra / f"{tema}.json").read_text(encoding="utf-8"))["datos"]


def informe():
    return json.loads((RAIZ / "datos" / "macro-cchc.json").read_text(encoding="utf-8"))


class Caja:
    def __init__(self, obra, dias=None, tasa_linea=None):
        self.f = leer(obra, "financiamiento")
        self.pactados, self.dias = self.f["pago"]["dias_pactados"], dias or self.f["pago"]["dias_avisados"]
        self.tasa = (self.f["linea"]["tasa_mensual_pct"] if tasa_linea is None else tasa_linea) / 100
        self.cupo, self.roja = self.f["linea"]["cupo_clp"] / 1e6, self.f["linea_roja_clp"] / 1e6
        p = next(x for x in json.loads((RAIZ / "datos" / "edificio-api.json").read_text(encoding="utf-8")) if x["rol"] == self.f["proyecto"]["proyecto_del_edificio"])
        self.hoy, self.hasta = p["mes_actual"], p["mes_actual"] + self.f["horizonte_meses"]
        self.cobros, self.fijo, self.saldo_hoy = {}, {}, p["caja_inicial"]
        for x in p["partidas"]:
            signo = 1 if x["sentido"] == "ingreso" else -1
            for c in x["flujo"]:
                if c["mes"] <= self.hoy:
                    self.saldo_hoy += signo * (c["proyectado"] if c["real"] is None else c["real"])
                elif x["tipo"] == "estado_pago" and signo == 1:
                    self.cobros[c["mes"]] = self.cobros.get(c["mes"], 0) + c["proyectado"]
                else:
                    self.fijo[c["mes"]] = self.fijo.get(c["mes"], 0) + signo * c["proyectado"]

    def saldos(self, dias=None, ceder=()):
        """(saldo de cada mes, costo del factoring) si se ceden las facturas que se cobrarían en los meses `ceder`."""
        atraso = max(0, (self.dias if dias is None else dias) - self.pactados) / 30
        fac, neto, costo = self.f["factoring"], dict(self.fijo), 0

        def sumar(cuando, monto):
            antes = floor(cuando)
            for mes, parte in ((antes, 1 - (cuando - antes)), (antes + 1, cuando - antes)):
                neto[mes] = neto.get(mes, 0) + monto * parte

        for mes, factura in self.cobros.items():
            adelanto = factura * fac["anticipo_pct"] / 100 if mes in ceder else 0
            sumar(mes + atraso, factura - adelanto)
            if adelanto:
                entra = max(self.hoy + 1, mes - self.pactados / 30)  # al presentar la factura, o el mes que viene si ya se presentó
                cobra = adelanto * fac["descuento_mensual_pct"] / 100 * (mes + atraso - entra) + factura * fac["comision_pct"] / 100
                sumar(entra, adelanto - cobra)
                costo += cobra
        saldo, salida = self.saldo_hoy, []
        for mes in range(self.hoy + 1, self.hasta + 1):
            saldo += neto.get(mes, 0)
            salida.append(saldo)
        return salida, costo

    def linea(self, saldos):
        """(deuda más alta, intereses, deuda al final) si el banco cubre justo lo que falta cada mes."""
        deuda = mayor = intereses = 0
        for saldo in saldos:
            intereses += deuda * self.tasa
            deuda = max(0, self.roja - (saldo - intereses))  # el saldo no trae deuda: lo que falte es exactamente lo que se debe
            mayor = max(mayor, deuda)
        return mayor, intereses, deuda

    def falta(self):
        return max(0, self.roja - min(self.saldos()[0]))

    def aguanta(self):
        """El último día de pago en que ningún mes queda bajo el mínimo."""
        d = self.pactados
        while min(self.saldos(d + 1)[0]) >= self.roja:
            d += 1
        return d

    def salidas(self):
        """{salida: costo} de las que alcanzan, más lo que se pide al banco y lo que se le queda debiendo."""
        if not self.falta():
            return {"caja_propia": 0}
        pide, intereses, debe = self.linea(self.saldos()[0])
        r = {"pide_al_banco": pide}
        if pide <= self.cupo:
            r |= {"linea": intereses, "debe_al_final": debe}
        meses = [m for m in self.cobros if m <= self.hasta]
        for n in range(1, len(meses) + 1):
            for ceder in combinations(meses, n):
                saldos, costo = self.saldos(ceder=ceder)
                if min(saldos) >= self.roja:
                    r["factoring"] = min(r.get("factoring", 9e9), costo)
                deuda, intereses, debe = self.linea(saldos)
                if pide > self.cupo and 0 < deuda <= self.cupo and costo + intereses < r.get("mixta", 9e9):
                    r |= {"mixta": costo + intereses, "facturas": n, "debe_al_final": debe}
        return r


def retenido_de_mas(obra="edificio"):
    d = leer(obra, "contratos")
    return sum(max(0, e["retenido_clp"] - e["base_retencion_clp"] * d["condiciones"]["retencion"]["valor"] / 100) for e in d["estados_de_pago"]) / 1e6


def atraso(partida, obra="edificio"):
    """(días ya perdidos, días si sigue igual de lento)"""
    x = next(x for x in leer(obra, "planificacion")["partidas"] if x["id"] == partida)
    plazo = (date.fromisoformat(x["termino"]) - date.fromisoformat(x["inicio"])).days + 1
    toca, va = x["avance_programado_pct"], x["avance_pct"]
    return floor((toca - va) * plazo / 100), ceil((toca - va) * plazo / va)


def material_sin_explicar(id, obra="edificio"):
    """(cantidad, millones): lo que salió de bodega menos lo que corresponde al avance."""
    x = next(x for x in leer(obra, "materiales")["materiales"] if x["id"] == id)
    de_mas = x["despachado"] - x["en_bodega"] - x["presupuesto_total"] * x["avance"]
    return de_mas, de_mas * x["precio_clp"] / 1e6


def alcanza_hasta(id, obra="edificio"):
    d = leer(obra, "materiales")
    x = next(x for x in d["materiales"] if x["id"] == id)
    return date.fromisoformat(d["fecha"]) + timedelta(days=x["en_bodega"] // x["consumo_diario"])


if __name__ == "__main__":
    for nombre, c in (("T3 a 75 días", Caja("edificio")), ("T3 con el banco al 2 %", Caja("edificio", tasa_linea=2)), ("T3 a 60 días", Caja("edificio", dias=60)), ("Norte", Caja("edificio-norte"))):
        print(nombre, "| falta", round(c.falta(), 2), "| aguanta", c.aguanta(), "|", {k: round(v, 2) for k, v in c.salidas().items()})
    print("retenido de más", retenido_de_mas(), "| atraso", atraso("obra_gruesa"), atraso("instalacion_electrica"), "| porcelanato", material_sin_explicar("porcelanato"), "| silicona", alcanza_hasta("silicona"))
