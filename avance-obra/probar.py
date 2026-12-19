"""Mide aciertos del comparador contra fotos cuya respuesta se conoce. Primero: python generar.py --prueba 12"""
import collections, json, sys, time
from pathlib import Path
import cv2
import comparar as C, obra as O
d = Path(__file__).parent / "prueba"; ok = n = sv = ia = ac = acok = 0; mal = []; t0 = time.time(); tipo = collections.defaultdict(lambda: [0, 0])
casos = json.loads((d / "verdad.json").read_text())
for t in casos:
    r = C.analizar(cv2.imread(t["salida"]), C.camara(t["camara"]), estricto=False)
    for e in O.ELEMENTOS:
        if e["tipo"] == "oculto":
            continue
        real, dijo = t["estado"][e["id"]], r[e["id"]]["etapa"]
        if dijo is None:
            sv += 1; continue
        x = r[e["id"]]; ia += real == x["ia"]; ac += x["ia"] == dijo; acok += x["ia"] == dijo == real
        n += 1; ok += real == dijo; tipo[e["tipo"]][0] += real == dijo; tipo[e["tipo"]][1] += 1
        if real != dijo:
            mal.append(f'{Path(t["salida"]).stem} {e["id"]}: era {real}, medida {dijo}, IA {r[e["id"]]["ia"]} ({r[e["id"]]["visible"]}) · {r[e["id"]]["veo"][:90]}')
print(f"{ok} de {n} correctos ({ok / n:.0%}); {sv} sin ver; IA sola {ia / n:.0%}; de acuerdo en {ac} y ahí aciertan {acok / max(1, ac):.0%}; {(time.time() - t0) / len(casos):.0f} s por foto"); print(dict(tipo)); print("\n".join(mal))
