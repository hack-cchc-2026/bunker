"""Lee las cifras públicas que el equipo ya cargó en `datos/`. No busca en internet y no sabe qué empresa pregunta."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3] / "datos"
UF_PCT = 4.0  # cuánto subió la UF en el mismo período que los materiales. Es del mismo informe y página; en macro-cchc.json va escrito en el texto
SIN_RELACION = {
    "sueldos_reales": "El presupuesto de la obra no separa la mano de obra",
    "tpm": "No es la tasa que cobra el banco: eso lo dice una cotización",
}


def indicadores(raiz=RAIZ):
    """Cada cifra con su fuente y su fecha. `por_que_no` va en las que se informan y no cambian ningún cálculo."""
    leer = lambda n: json.loads((raiz / n).read_text(encoding="utf-8"))
    cchc, tpm = leer("macro-cchc.json"), leer("tpm.json")
    cifras, salida = {c["id"]: c for c in cchc["cifras"]}, []
    for id in ("materiales_vs_uf", "sueldos_reales"):
        c, informe = cifras[id], cchc["informes"][cifras[id]["hoy"]["informe"]]
        salida.append({"id": id, "nombre": c["nombre"], "valor": c["hoy"]["valor"], "unidad": c["unidad"], "fecha": c["hoy"]["periodo"],
                       "fuente": f"CChC, {informe['titulo']}, página {c['hoy']['pagina']}", "url": f"{informe['url']}#page={c['hoy']['pagina']}"})
    salida[0]["uf_pct"] = UF_PCT
    salida.append({"id": "tpm", "nombre": tpm["nombre"], "valor": tpm["ahora_pct"], "unidad": tpm["unidad"], "fecha": tpm["desde"], "fuente": tpm["fuentes"][0]["nombre"], "url": tpm["fuentes"][0]["url"]})
    return [c | ({"por_que_no": SIN_RELACION[c["id"]]} if c["id"] in SIN_RELACION else {}) for c in salida]
