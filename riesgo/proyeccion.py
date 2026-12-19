"""Proyecta inflación, tasa y dólar a 11 meses con fuentes pesadas por cuánto acertaron antes.

Dos candidatos: lo que esperan los expertos (encuesta del Banco Central) y «sigue igual que hoy».
El peso de cada uno es el que menos se equivocó desde 2010. El rango sale de esos mismos errores.
Es un escenario para comparar: no guarda nada ni cambia la caja de nadie.

    python proyeccion.py          proyección de hoy y su efecto en la obra de ejemplo
    python proyeccion.py medir    baja la historia, mide de nuevo y reescribe pesos.json
"""
import json
import sys
from datetime import date
from pathlib import Path
from statistics import mean

import curar

PESOS = Path(__file__).with_name("pesos.json")
MESES = 11
EXP = "CAP_EXP_ECO/MN_EXP_EC11/EXE_BCCH_0"
# variable: (encuesta, lo que pasó, error en % del valor)
SERIES = {
    "ipc": ((EXP + "1", "F089.IPC.V12.14.M"), ("CAP_PRECIOS/MN_CAP_PRECIOS/IPC_VAREMP_2023", "F074.IPC.V12.Z.EP23.C.M"), False),
    "tpm": ((EXP + "2", "F089.TPM.TAS.14.M"), ("CAP_BDP/MN_EST_MACRO_IV/PEM_TPMyTASAS/PEM_TPMyTASAS", "F022.TPM.TIN.D001.NO.Z.D"), False),
    "g_dolar": ((EXP + "4", "F089.TCN.PRE.14.M"), ("CAP_TIPO_CAMBIO/MN_TIPO_CAMBIO4/DOLAR_OBS_ADO", "F073.TCO.PRE.Z.D"), True),
}
HOY = {"ipc": ("inflacion", "inflacion_11m"), "tpm": ("tpm", "tpm_11m"), "g_dolar": ("dolar", "dolar_11m")}


def mas(mes, n):
    """'2026-12' más n meses."""
    a, m = map(int, mes.split("-"))
    return f"{a + (m + n - 1) // 12}-{(m + n - 1) % 12 + 1:02d}"


def _error(real, dicho, relativo):
    return (real / dicho - 1) * 100 if relativo else real - dicho


def casos(encuesta, real):
    """[(mes, lo que pasó 11 meses después, lo que decían los expertos, el dato del mes anterior)]."""
    return [(m, real[mas(m, MESES)], encuesta[m], real[mas(m, -1)]) for m in sorted(encuesta)
            if mas(m, MESES) in real and mas(m, -1) in real]


def medir(filas, relativo):
    """Peso de los expertos (0 a 1, de a 10 %) con menor error medio, y cuánto se falla con ese peso."""
    falla = lambda w: mean(abs(_error(r, w * x + (1 - w) * h, relativo)) for _, r, x, h in filas)
    w = min((i / 10 for i in range(11)), key=falla)
    e = sorted(_error(r, w * x + (1 - w) * h, relativo) for _, r, x, h in filas)
    q = lambda p: round(e[min(len(e) - 1, int(len(e) * p))], 2)
    return {"peso_expertos": w, "casos": len(filas), "desde": filas[0][0], "hasta": filas[-1][0],
            "error_expertos": round(falla(1), 2), "error_sigue_igual": round(falla(0), 2), "error_elegido": round(falla(w), 2),
            "bajo": q(.1), "alto": q(.9), "error_en": "%" if relativo else "puntos"}


def bajar():
    def serie(codigo):
        ruta, s = codigo
        p = "?cbFechaInicio=2010&cbFechaTermino=%d&cbFrecuencia=MONTHLY&cbCalculo=NONE&cbFechaBase=" % date.today().year
        pagina = curar._bajar("https://si3.bcentral.cl/Siete/ES/Siete/Cuadro/" + ruta + p, 60).decode("utf-8")
        return {f.isoformat()[:7]: v for f, v in curar.tabla_bcch(pagina, s)}
    return {k: medir(casos(serie(enc), serie(real)), rel) for k, (enc, real, rel) in SERIES.items()}


def proyectar(hoy, expertos, pesos=None):
    """hoy y expertos: {'ipc': %, 'tpm': %, 'g_dolar': pesos por dólar}. Entrega bajo, esperado y alto."""
    pesos, out = pesos or json.loads(PESOS.read_text(encoding="utf-8")), {}
    for k, w in pesos.items():
        centro = w["peso_expertos"] * expertos[k] + (1 - w["peso_expertos"]) * hoy[k]
        v = {n: centro * (1 + e / 100) if w["error_en"] == "%" else centro + e for n, e in (("bajo", w["bajo"]), ("esperado", 0), ("alto", w["alto"]))}
        if k == "tpm":
            v = {n: max(0, x) for n, x in v.items()}
        out[k] = {"hoy": hoy[k], "expertos": expertos[k], **{n: round(x, 2) for n, x in v.items()}}
    return out


def parametros(p, caso):
    """Lo que entiende el modelo de la obra: el dólar va como cambio en % y el resto tal cual."""
    return {k: round((x[caso] / x["hoy"] - 1) * 100, 2) if k == "g_dolar" else x[caso] for k, x in p.items()}


def leer():
    """Datos de hoy. Si falta o es dudoso alguno, se detiene: no proyecta con un número inventado."""
    exp = {x["id"]: x for x in curar.expectativas()}
    hoy, dicen = {}, {}
    for k, (a, b) in HOY.items():
        valor, fecha = curar.leer(curar.IND[a]) or curar.leer(curar.IND[a], "respaldo") or (None, None)
        estado, motivos = curar.revisar(curar.IND[a], valor, fecha)
        if estado != "valido" or exp[b]["estado"] != "valido":
            raise LookupError(f"No se puede proyectar {k}: {'; '.join(motivos + exp[b]['motivos'])}")
        hoy[k], dicen[k] = valor, exp[b]["valor"]
    return hoy, dicen


if __name__ == "__main__":
    if sys.argv[1:] == ["medir"]:
        PESOS.write_text(json.dumps(bajar(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(PESOS.read_text(encoding="utf-8"))
        sys.exit()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modelo"))
    import edificio
    p = proyectar(*leer())
    for k, x in p.items():
        print(f"{k:<8}", "  ".join(f"{n} {v:g}" for n, v in x.items()))
    print("\nPeor caja del edificio de ejemplo, $ millones (los tres datos juntos):")
    for nombre, cambio in [("como hoy", {})] + [(c, parametros(p, c)) for c in ("bajo", "esperado", "alto")]:
        print(f"{nombre:<10}", "  ".join(f"{a} a {d} días {edificio.resumen(edificio.simular({**cambio, 'dias_pago': d}), a)['peor']:.0f}"
                                         for a in ("constructora", "contratista", "inmobiliaria") for d in (30, 75)), cambio)
