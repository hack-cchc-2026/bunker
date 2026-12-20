"""Cortes mensuales del control de obra. Los materiales de ejemplo son de solo lectura."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated

from bunker_shared.contratos import Base
from fastapi import HTTPException
from pydantic import Field, model_validator

RUTA = Path.home() / ".local/state/bunker/presupuestos.sqlite"
EJEMPLOS = Path(__file__).resolve().parents[2] / "datos/ejemplos/constructora-piloto"
Numero = Annotated[float, Field(strict=True, ge=0, le=1e15)]
Nombre = Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]


class Fila(Base):
    mes: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    partida: Nombre
    decision: str = Field(default="", max_length=500)
    base: Numero
    ajuste: float = Field(strict=True, ge=-1e15, le=1e15)
    avance: Numero = Field(le=100)
    precioBase: Numero
    precioReal: Numero
    cantidad: Numero
    gasto: Numero
    comprometido: Numero
    pagado: Numero
    proyeccion: Numero

    @model_validator(mode="after")
    def vigente(self):
        if self.base + self.ajuste < 0 or self.avance > 100:
            raise ValueError("Revisa el reajuste y el avance")
        if self.pagado > self.gasto or self.gasto + self.comprometido > self.proyeccion:
            raise ValueError("Revisa lo pagado, los compromisos y la proyección")
        if self.cantidad and not self.precioBase:
            raise ValueError("Falta el precio previsto")
        return self


class Obra(Base):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    nombre: Nombre
    filas: list[Fila] = Field(max_length=3000)
    materiales: list[dict] = Field(default_factory=list, exclude=True, max_length=500)

    @model_validator(mode="after")
    def partidas(self):
        if len({(f.mes, f.partida.strip().casefold()) for f in self.filas}) != len(self.filas):
            raise ValueError("Ya existe esa partida en el mes")
        return self


class Cartera(Base):
    version: int = Field(strict=True, ge=0)
    obras: list[Obra] = Field(max_length=100)

    @model_validator(mode="after")
    def unicas(self):
        if len({o.id for o in self.obras}) != len(self.obras):
            raise ValueError("Obra duplicada")
        return self


def ejemplos():
    return {p.parent.name: json.loads(p.read_text())["nombre"] for p in sorted(EJEMPLOS.glob("*/obra.json"))}


def operar(empresa: str, cambio: Cartera | None = None):
    RUTA.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    demo = ejemplos() if empresa == "demo" else {}
    with closing(sqlite3.connect(RUTA)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS cortes (empresa TEXT PRIMARY KEY, version INTEGER, obras TEXT)")
        if cambio is not None:
            db.execute("BEGIN IMMEDIATE")
        anterior = db.execute("SELECT version, obras FROM cortes WHERE empresa=?", (empresa,)).fetchone()
        version, obras = (anterior[0], json.loads(anterior[1])) if anterior else (
            0, [{"id": k, "nombre": v, "filas": []} for k, v in demo.items()])
        if cambio is not None:
            if cambio.version != version:
                raise HTTPException(409, "Otra sesión guardó cambios. Actualiza antes de continuar.")
            version += 1
            obras = cambio.model_dump()["obras"]
            db.execute("INSERT OR REPLACE INTO cortes VALUES (?, ?, ?)", (empresa, version, json.dumps(obras)))
    for obra in obras:
        obra["materiales"] = []
        if demo.get(obra["id"]) == obra["nombre"]:
            fuente = EJEMPLOS / obra["id"] / "materiales.json"
            obra["materiales"] = json.loads(fuente.read_text())["datos"]["materiales"]
    return {"version": version, "obras": obras}
