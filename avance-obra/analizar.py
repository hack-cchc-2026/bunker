"""Compara las fotos de ejemplo una vez y guarda el resultado, para no llamar al modelo en cada visita."""
import json
from pathlib import Path
import cv2
import comparar as C, obra as O
d = Path(__file__).parent; (d / "resultados").mkdir(exist_ok=True)
for dia in O.REAL:
    r = C.resumen(C.analizar(cv2.imread(str(d / "fotos" / f"dia{dia}.jpg")), C.camara()), dia); r.update(ancho=O.CAMARA["ancho"], alto=O.CAMARA["alto"])
    (d / "resultados" / f"dia{dia}.json").write_text(json.dumps(r, ensure_ascii=False)); print(dia, r["plan"], r["foto"], r["brecha"], {f["id"]: f["etapa"] for f in r["filas"]})
