import os

from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Contraste, Veredicto
from bunker_shared.seguridad import permiso, solo
from fastapi import Depends, HTTPException

from .dominio import contrastar

app = crear("supervisor")


@app.post("/v1/contrastar")
def revisar(pedido: Contraste, _=Depends(solo("orquestador")), p: str = Depends(permiso)) -> Veredicto:
    def buscar(ref):
        r = llamar("GET", os.environ["BUNKER_DATOS_URL"] + "/v1/respaldo", "datos", permiso=p, llave=os.environ["BUNKER_DATOS_LLAVE"], params={"ref": ref})
        if r["run_id"] != pedido.run_id:
            raise HTTPException(403, "El permiso es de otra corrida")
        return r["respaldo"]
    try:
        return contrastar(pedido.hallazgo_id, pedido.evidencia, buscar)
    except FallaVecino as e:
        raise HTTPException(502, str(e)) from None
