"""Junta en un archivo los datos del mockup de pantalla: cifras del motor, avisos de los cinco agentes y economía ya citada.

  python scripts/datos_mockup.py     escribe pantalla/mockup/datos.js
"""
import importlib.util
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend/bunker-shared"))
from bunker_shared import motor  # noqa: E402

sys.path.insert(0, str(RAIZ / "modelo"))
import edificio  # noqa: E402

EJEMPLOS = RAIZ / "backend/datos/ejemplos/constructora-piloto"
PROYECTOS = {p["id"]: p for p in json.loads((RAIZ / "datos/edificio-api.json").read_text())}


def agente(nombre):
    s = importlib.util.spec_from_file_location(f"dominio_{nombre}", RAIZ / f"backend/agente-{nombre}/app/dominio.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[s.name] = m
    s.loader.exec_module(m)
    return m


AGENTES = {n: agente(n) for n in ("caja", "financiamiento", "contratos", "materiales", "planificacion")}


def leer(obra, tema):
    d = json.loads((EJEMPLOS / obra / f"{tema}.json").read_text())["datos"]
    if "proyecto" in d:
        d["proyecto"] = PROYECTOS["edificio-t3-constructora"]
    if "contratista" in d:
        d["contratista"] = PROYECTOS["edificio-t3-contratista"]
    if obra == "edificio" and "pago" in d:  # el correo de la demo: pagarán a 75 días
        d["pago"] |= {"dias_avisados": 75, "fecha_aviso": "2026-12-19"}
    return d


def serie(dias):
    p = motor.preparar(PROYECTOS["edificio-t3-constructora"])
    return [{"mes": motor.fecha_de(p, m["mes"]).isoformat(), "saldo": m["saldo_clp"]} for m in motor.saldos(motor.atrasar(p, dias))]


obras = {}
for ruta in ("edificio", "mall-poniente", "edificio-norte"):
    avisos = []
    for nombre, modulo in AGENTES.items():
        respaldos = json.loads((EJEMPLOS / ruta / f"{nombre}.json").read_text())["respaldos"]
        if ruta == "edificio" and nombre in ("caja", "financiamiento"):
            respaldos[f"{nombre}/pago/dias_avisados"] = {"documento": "Correo de la inmobiliaria del 19-12-2026 (inventado)"}
        for h in modulo.revisar(leer(ruta, nombre)):
            a = {"agente": nombre, **h.model_dump(mode="json")}
            for e in a["evidencia"]:  # el documento de la segunda fuente
                e["documento"] = respaldos.get(e["ref"], {}).get("documento")
            avisos.append(a)
    obras[ruta] = {**json.loads((EJEMPLOS / ruta / "obra.json").read_text()), "avisos": avisos,
                   "partidas": leer(ruta, "planificacion")["partidas"], "materiales": leer(ruta, "materiales")["materiales"],
                   "contrato": leer(ruta, "contratos"), "pago": leer(ruta, "caja")["pago"],
                   "meta": AGENTES["caja"].meta(leer(ruta, "caja"))}
obras["edificio"]["salidas"] = AGENTES["financiamiento"].comparar(leer("edificio", "financiamiento"))

efecto = {"hoy": edificio.resumen(edificio.simular(), "constructora")}
for k in edificio.ESCENARIOS:
    efecto[k] = edificio.resumen(edificio.simular(edificio.ESCENARIOS[k][1]), "constructora")
escenarios = {k: {"nombre": edificio.ESCENARIOS[k][0] if k in edificio.ESCENARIOS else "Hoy", "peor": round(r["peor"]),
                  "mes": edificio.fecha(r["peor_mes"])} for k, r in efecto.items()}

salida = {"obras": obras, "caja": {str(30 + d): serie(d) for d in (0, 15, 45)}, "escenarios": escenarios,
          "variables": {v["id"]: {k: v[k] for k in ("nombre", "valor_hoy", "fuente", "inmobiliaria", "constructora", "contratista")}
                        for v in json.loads((RAIZ / "datos/variables.json").read_text())["variables"] if v["grupo"] != "interno"},
          "macro": json.loads((RAIZ / "datos/macro-cchc.json").read_text())}
(RAIZ / "pantalla/mockup/datos.js").write_text("// Lo genera scripts/datos_mockup.py\nexport default " + json.dumps(salida, ensure_ascii=False, indent=1, default=str) + ";\n")
