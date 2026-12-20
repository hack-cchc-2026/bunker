"""Alba, la asistente del gerente: una sola conversación, que habla primero si hay algo nuevo. No calcula y no paga. El correo de un aviso aprobado lo manda `notificaciones`."""
import json
import os
import time
from pathlib import Path

from bunker_shared import registro
from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base, Direccion
from bunker_shared.registro import evento
from bunker_shared.seguridad import empresa
from fastapi import Depends, Header, Path as Ruta
from pydantic import Field

from . import relato, tpm
from .conversar import Asistente
from .dominio import GERENTE
from .memoria import Memoria
from .papeles import Papeles

app = crear("asistente")
registro.activar(app)
memoria = Memoria(os.environ.get("BUNKER_CONVERSACION", ":memory:"))
INFORME = json.loads((Path(__file__).resolve().parents[3] / "datos" / "macro-cchc.json").read_text(encoding="utf-8"))
TPM = json.loads((Path(__file__).resolve().parents[3] / "datos" / "tpm.json").read_text(encoding="utf-8"))
TPM_VENTAS = json.loads((Path(__file__).resolve().parents[3] / "datos" / "tpm-ventas.json").read_text(encoding="utf-8"))


class Vecinos(Papeles):
    """Pregunta con la misma llave de la empresa que le escribió. Para los documentos usa una llave aparte por empresa, que solo lee y solo sirve en la biblioteca."""

    def __init__(self, llave, tenant, enviar_a=None, solo_lee=False):
        self.solo_lee = solo_lee
        self.llave, self.tenant, self.enviar_a = llave, tenant, enviar_a  # `enviar_a`: la dirección que escribió el gerente junto a este mensaje
        self.consultas = []  # a quién le preguntó y cómo le fue, para el registro

    def _llamar(self, quien, que, *pedido, llave=None, **mas):
        c = {"quien": quien, "que": que, "estado": "falla", "inicio": time.time()}
        try:
            r = llamar(*pedido, llave=llave or self.llave, **mas)
            c["estado"] = "ok"
            return r
        except FallaVecino as e:
            if e.codigo and e.codigo < 500:
                c["estado"] = "duda"  # respondió, pero no con lo que se le pidió
            raise
        finally:
            self.consultas.append({**c, "fin": time.time()})

    def avisos(self):
        return self._llamar("notificaciones", "consulto", "GET", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos", "la bandeja de avisos", reintentos=1)

    def semaforo(self):
        return self._llamar("notificaciones", "consulto", "GET", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/semaforo", "el semáforo de obras", reintentos=1)

    def financiamiento(self, obra, cambios):
        return self._llamar("orquestador", "consulto", "GET", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/financiamiento", "el cálculo de la caja", reintentos=1,
                      espera=30, params={"obra_id": obra, **cambios})

    def adverso(self, obra, golpe):
        return self._llamar("orquestador", "consulto", "GET", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/adverso", "el cálculo de la obra", reintentos=1,
                            espera=30, params={"obra_id": obra, **golpe})

    def alza(self, obra, material, pct):
        return self._llamar("orquestador", "consulto", "GET", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/alza", "el cálculo del alza", reintentos=1,
                            espera=30, params={"obra_id": obra, "material": material, "pct": pct})

    def tpm(self):
        """El último cambio cargado de la TPM. Se anota al leerlo, para que quede antes del cálculo. Es un archivo, no un servicio."""
        registro.anotar(self.tenant, lambda: [evento("economia", "consulto", tpm.resumen(TPM), inicio=time.time(), indicador="TPM", antes_pct=TPM["antes_pct"], ahora_pct=TPM["ahora_pct"],
                                                     fecha=TPM["desde"], ejemplo=False)])
        return TPM

    def tpm_ventas(self):
        return TPM_VENTAS

    def plazo(self, obra):
        """El plazo de pago que vale ahora. None si no hay buzón: entonces no puede llegar otro."""
        url = os.environ.get("BUNKER_BUZON_URL")
        return url and self._llamar("buzon", "consulto", "GET", url + "/v1/plazo", "el plazo de pago", reintentos=1, params={"obra_id": obra})

    def decidir(self, p):
        if self.solo_lee:  # segundo cierre: Alba ya no lo ofrece en estos hilos
            raise FallaVecino("la bandeja de avisos", "desde este hilo no se decide", 403)
        correo = {"enviar_a": self.enviar_a} if self.enviar_a and p["decision"] == "aprobado" else {}
        return self._llamar("notificaciones", "decidio", "POST", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos/decision", "la bandeja de avisos", cuerpo={**p, **correo, "cargo": GERENTE},
                            espera=30)  # si hay correo, espera a saber si salió


class Mensaje(Base):
    texto: str = Field(min_length=1, max_length=1200, pattern=r"\S")
    visto: int | None = Field(default=None, ge=1)
    enviar_a: Direccion | None = None


@app.get("/v1/conversacion")
def conversacion(tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    with memoria.turno(tenant):
        inicio, alba = time.time(), Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant), INFORME)
        alba.ponerse_al_dia()
        if alba.dijo:  # la pantalla pregunta cada pocos segundos: solo se anota si habló
            registro.anotar(tenant, lambda: relato.de_saludo(alba.dijo, alba.v.consultas, inicio))
        return {"mensajes": memoria.mensajes(tenant)}


@app.post("/v1/mensajes")
def mensaje(m: Mensaje, tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    with memoria.turno(tenant):
        inicio, alba = time.time(), Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant, m.enviar_a), INFORME)
        registro.anotar(tenant, lambda: [evento("alba", "recibio")])
        r = alba.responder(m.texto, m.visto)
        registro.anotar(tenant, lambda: relato.de_respuesta(alba.paso, r, alba.v.consultas, inicio))
        return r


# Cada persona que escribe desde afuera (WhatsApp) tiene su propio hilo sobre las mismas obras. No ve el de los demás ni el del gerente, y no decide.
# No se anota en el registro: la pantalla de los agentes muestra solo lo que pasa en la conversación del gerente.
HILO = Ruta(pattern=r"^[0-9a-f]{32}$")


class Pregunta(Base):
    texto: str = Field(min_length=1, max_length=1200, pattern=r"\S")


def _de_afuera(tenant, hilo, llave):
    return Asistente(memoria, f"{tenant}/{hilo}", Vecinos(llave, tenant, solo_lee=True), INFORME, solo_lee=True)


@app.get("/v1/hilos/{hilo}")
def abrir_hilo(hilo: str = HILO, tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    """Lo conversado en ese hilo. Al pedirlo, Alba cuenta si hay algo grave que no le haya dicho."""
    with memoria.turno(f"{tenant}/{hilo}"):
        _de_afuera(tenant, hilo, x_bunker_llave).ponerse_al_dia()
        return {"mensajes": memoria.mensajes(f"{tenant}/{hilo}")}


@app.post("/v1/hilos/{hilo}/mensajes")
def preguntar_en_hilo(p: Pregunta, hilo: str = HILO, tenant: str = Depends(empresa), x_bunker_llave: str = Header()):
    with memoria.turno(f"{tenant}/{hilo}"):
        return _de_afuera(tenant, hilo, x_bunker_llave).responder(p.texto)
