"""Sensibilidad mensual del proyecto y caja diaria de una cuenta conciliada."""
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from falta_caja import diagnostico, fecha
from riesgos import ROLES


def sensibilidad(proyecto, pactado, hasta):
    """Plazos totales enteros. El flujo original ya incorpora el plazo pactado."""
    if any(type(x) is not int for x in (pactado, hasta)) or not 0 <= pactado <= hasta:
        raise ValueError("Se requiere 0 <= pactado <= hasta en días enteros")
    rol = proyecto.get("rol")
    if rol not in ("constructora", "contratista"):
        raise ValueError("Solo corresponde a quien cobra estados de pago")
    escenarios = []
    for dias in range(pactado, hasta + 1):
        riesgo = {"pago_atrasado": {"supuesto": pactado, "actual": dias}}
        r = diagnostico(proyecto, riesgo)["hoy"]
        escenarios.append({"dias": dias, "fecha_peor": fecha(proyecto, r["mes_peor"]), **r})
    primero = next((x["dias"] for x in escenarios if x["mes_sin_caja"]), None)
    return {"proyecto": proyecto["id"], "rol": rol, "unidad": "millones CLP",
            "frecuencia": "mensual", "pactado": pactado, "hasta": hasta,
            "cobros_desplazados": list(ROLES[rol]["cobros"]),
            "primer_plazo_con_deficit": primero, "escenarios": escenarios}


def caja_diaria(corte, saldo_clp, fin, pendientes):
    """Una cuenta y moneda. Saldo bancario al cierre, pendientes netos posteriores."""
    inicio, final = date.fromisoformat(corte), date.fromisoformat(fin)
    if final <= inicio or type(saldo_clp) is not int:
        raise ValueError("Se requiere un horizonte futuro y saldo en pesos enteros")
    netos = defaultdict(int)
    vistos = set()
    for mov in pendientes:
        clave, monto = mov["id"], mov["monto_clp"]
        if not isinstance(clave, str) or not clave.strip() or clave in vistos:
            raise ValueError("Movimiento sin identificador único")
        vistos.add(clave)
        if type(monto) is not int or not monto:
            raise ValueError("Se requieren pesos enteros con signo y monto distinto de cero")
        dia = date.fromisoformat(mov["fecha"])
        if dia <= inicio:
            raise ValueError("Conciliar o reprogramar el pendiente anterior al horizonte")
        netos[dia] += monto

    serie = []
    saldo = saldo_clp
    for i in range((final - inicio).days + 1):
        dia = inicio + timedelta(days=i)
        saldo += netos[dia]
        serie.append({"fecha": dia.isoformat(), "neto_clp": netos[dia], "saldo_clp": saldo})
    peor = min(serie, key=lambda x: x["saldo_clp"])
    return {"primer_deficit": next((x["fecha"] for x in serie if x["saldo_clp"] < 0), None),
            "brecha_clp": max(0, -peor["saldo_clp"]), "fecha_minimo": peor["fecha"],
            "saldo_final_clp": saldo, "serie": serie}


def edificio(rol):
    archivo = Path(__file__).resolve().parents[1] / "datos" / "edificio-api.json"
    p = next(x for x in json.loads(archivo.read_text()) if x["rol"] == rol)
    for partida in p["partidas"]:
        partida["flujo"] = {c["mes"]: c for c in partida["flujo"]}
    return p


def desde_fuentes(banco, erp, fin):
    """Instantáneas normalizadas al mismo cierre. El banco ya incluye los abonos."""
    for campo in ("cuenta", "corte", "moneda"):
        if not banco.get(campo) or banco[campo] != erp.get(campo):
            raise ValueError(f"Fuentes incompatibles en {campo}")
    if banco["moneda"] != "CLP":
        raise ValueError("Convertir a CLP con respaldo antes del cálculo")
    pendientes, ids = [], set()
    for doc in erp["documentos"]:
        total, pagado = doc["total_clp"], doc["liquidado_clp"]
        if (type(total) is not int or type(pagado) is not int or
                not 0 <= pagado <= total or doc["sentido"] not in ("ingreso", "egreso")):
            raise ValueError("Revisar montos conciliados y sentido del documento")
        if doc["id"] in ids:
            raise ValueError("Documento repetido")
        ids.add(doc["id"])
        if total > pagado:
            signo = 1 if doc["sentido"] == "ingreso" else -1
            pendientes.append({"id": doc["id"], "fecha": doc["fecha_prevista"],
                               "monto_clp": signo * (total - pagado)})
    return caja_diaria(banco["corte"], banco["saldo_disponible_clp"], fin, pendientes)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Escenario ficticio del Edificio T3")
    parser.add_argument("--rol", choices=["constructora", "contratista"], default="constructora")
    parser.add_argument("--pactado", type=int, default=30)
    parser.add_argument("--hasta", type=int, default=90)
    args = parser.parse_args()
    print(json.dumps(sensibilidad(edificio(args.rol), args.pactado, args.hasta), ensure_ascii=False))
