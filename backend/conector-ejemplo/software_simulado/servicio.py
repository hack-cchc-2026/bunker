"""Hace de software externo. Es SIMULADO, no imita a ninguna marca y sus datos son inventados. No usa nada de Bunker. Solo se puede leer."""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException

ENTREGAS = [json.loads(a.read_text(encoding="utf-8")) for a in sorted((Path(__file__).parent / "entregas").glob("*.json"))]
app = FastAPI(title="Software de obras SIMULADO, con datos inventados")


@app.get("/")
def portada():
    return {"sistema": app.title}


@app.get("/exportar")
def exportar(obra: str, fecha: str):
    """Los documentos de una obra como estaban ese día (dd/mm/aaaa)."""
    for e in ENTREGAS:
        if e["cod_obra"] == obra and e["generado"].split()[0] == fecha:
            return e
    raise HTTPException(404, "No hay una exportación de esa obra en esa fecha")
