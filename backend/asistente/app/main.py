"""Alba, la asistente del gerente: una sola conversación, que habla primero si hay algo nuevo. No calcula y no paga. El correo de un aviso aprobado lo manda `notificaciones`."""
import json
import os
import time
import uuid
from pathlib import Path
from typing import Literal

from bunker_shared import conexiones, mercado, registro
from bunker_shared.agente import crear
from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Base, Direccion, Valoracion
from bunker_shared.registro import evento
from bunker_shared.seguridad import empresa
from fastapi import Depends, Header, HTTPException
from pydantic import Field

from . import cerebro, entender, relato, revision, tpm
from .dominio import GERENTE
from .memoria import Memoria
from .papeles import Papeles
from .voz import ConVoz as Asistente, sugerir

app = crear("asistente")
registro.activar(app)
mercado.partir()
memoria = Memoria(os.environ.get("BUNKER_CONVERSACION", ":memory:"))
INFORME = json.loads((Path(__file__).resolve().parents[3] / "datos" / "macro-cchc.json").read_text(encoding="utf-8"))
TPM = json.loads((Path(__file__).resolve().parents[3] / "datos" / "tpm.json").read_text(encoding="utf-8"))
TPM_VENTAS = json.loads((Path(__file__).resolve().parents[3] / "datos" / "tpm-ventas.json").read_text(encoding="utf-8"))


class Vecinos(Papeles):
    """Pregunta con la misma llave de la empresa que le escribió. Para los documentos usa una llave aparte por empresa, que solo lee y solo sirve en la biblioteca."""

    def __init__(self, llave, tenant, enviar_a=None):
        self.llave, self.tenant, self.enviar_a = llave, tenant, enviar_a  # `enviar_a`: la dirección que escribió el gerente junto a este mensaje
        self.consultas = []  # a quién le preguntó y cómo le fue, para el registro
        self.en_vivo = False  # solo mientras contesta una pregunta: la pantalla muestra cada paso

    def _llamar(self, quien, que, *pedido, llave=None, **mas):
        c = {"quien": quien, "que": que, "estado": "falla", "inicio": time.time()}
        agentes, termino = [], self.paso(quien, pedido[1].rsplit("/", 1)[-1])
        try:
            r = llamar(*pedido, llave=llave or self.llave, **mas)
            c["estado"] = "ok"
            if isinstance(r, dict) and isinstance(r.get("agentes"), list):
                agentes = [a for a in r["agentes"] if isinstance(a, dict) and a.get("agente")]
            return r
        except FallaVecino as e:
            if e.codigo and e.codigo < 500:
                c["estado"] = "duda"  # respondió, pero no con lo que se le pidió
            raise
        finally:
            self.consultas.append({**c, "fin": time.time()})
            for a in agentes:  # a quiénes llamó el orquestador, con el tiempo que midió él
                self.paso(a["agente"], "agente")(ms=a.get("ms"))
            termino(c["estado"])

    def encender(self):
        self.en_vivo = True

    def paso(self, quien, herramienta):
        """Anota que partió un paso y devuelve cómo anotar que terminó. Cada paso es una llamada que de verdad se hizo."""
        if not self.en_vivo:
            return lambda estado="ok", ms=None: None
        clave, inicio = uuid.uuid4().hex[:8], time.time()
        registro.anotar(self.tenant, lambda: [evento(quien, "paso", clave=clave, herramienta=herramienta, listo=False)])
        return lambda estado="ok", ms=None: registro.anotar(self.tenant, lambda: [evento(quien, "paso", estado=estado, clave=clave, herramienta=herramienta, listo=True, tardo=ms if ms is not None else round((time.time() - inicio) * 1000))])

    def revisar(self, obra):
        return self._llamar("orquestador", "consulto", "POST", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/revisar",
                            "la revisión de la obra", cuerpo={"obra_id": obra}, espera=20)

    def avisos(self):
        return self._llamar("notificaciones", "consulto", "GET", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos", "la bandeja de avisos", reintentos=1)

    def semaforo(self):
        return self._llamar("notificaciones", "consulto", "GET", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/semaforo", "el semáforo de obras", reintentos=1)

    def financiamiento(self, obra, cambios):
        if obra == "edificio" and "dias_avisados" not in cambios and ((self.plazo(obra) or {}).get("dias_avisados") or 0) <= 30:
            cambios = {**cambios, "dias_avisados": 75}  # la carta aún no llega al buzón, pero es el caso que muestran el inicio, la animación y Alba
        return self._llamar("orquestador", "consulto", "GET", os.environ["BUNKER_ORQUESTADOR_URL"] + "/v1/financiamiento", "el cálculo de la caja", reintentos=1,
                      espera=30, params={"obra_id": obra, **cambios})

    admite_insumos = True

    def adverso(self, obra, golpe):
        golpe = dict(golpe)
        golpe.update(golpe.pop("insumos", {}))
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
        correo = {"enviar_a": self.enviar_a} if self.enviar_a and p["decision"] == "aprobado" else {}
        return self._llamar("notificaciones", "decidio", "POST", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos/decision", "la bandeja de avisos", cuerpo={**p, **correo, "cargo": GERENTE},
                            espera=30)  # si hay correo, espera a saber si salió


class Consulta(Vecinos):
    """Las fichas solo consultan, aunque se escriba una orden en el chat."""
    def decidir(self, p):
        raise FallaVecino("decisiones deshabilitadas en esta ficha", "solo lectura")


class Mensaje(Base):
    obra_id: str | None = Field(default=None, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    texto: str = Field(min_length=1, max_length=1200, pattern=r"\S")
    visto: int | None = Field(default=None, ge=1)
    aviso: str | None = Field(default=None, max_length=200)
    pedido: str | None = Field(default=None, pattern=r"^[0-9a-f]{16}$")  # para que la pantalla encuentre los pasos de su pregunta
    enviar_a: Direccion | None = None


class Curioso(Asistente):
    """Para una empresa registrada en el sitio: mira la obra de ejemplo, que es de todos, en una conversación solo suya. No decide nada."""

    def _pedir_decision(self, tema, texto):
        return "Esta es una obra de ejemplo: aquí puedes preguntarme, pero no aprobar ni rechazar.", None


class Mirones(Vecinos):
    def decidir(self, p):
        raise FallaVecino("notificaciones", "una empresa registrada no decide en la obra de ejemplo")


def cuenta(tenant: str = Depends(empresa), x_bunker_cuenta: str | None = Header(default=None, pattern=r"^[0-9a-f]{32}$")):
    """La empresa registrada en el sitio que escribe, o None si es la propia empresa. La anuncia la puerta, que ya la comprobó."""
    return x_bunker_cuenta and f"{tenant}/{x_bunker_cuenta}"


@app.get("/v1/conversacion")
def conversacion(tenant: str = Depends(empresa), suya: str | None = Depends(cuenta), x_bunker_llave: str = Header()):
    with memoria.turno(suya or tenant):
        if suya:
            Curioso(memoria, suya, Mirones(x_bunker_llave, tenant), INFORME).ponerse_al_dia()
            return {"mensajes": memoria.mensajes(suya)}
        inicio, alba = time.time(), Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant), INFORME)
        alba.ponerse_al_dia()
        if alba.dijo:  # la pantalla pregunta cada pocos segundos: solo se anota si habló
            registro.anotar(tenant, lambda: relato.de_saludo(alba.dijo, alba.v.consultas, inicio))
        return {"mensajes": memoria.mensajes(tenant)}


@app.get("/v1/sugerencias")
def sugerencias(tenant: str = Depends(empresa), suya: str | None = Depends(cuenta), x_bunker_llave: str = Header()):
    """Qué conviene preguntar ahora. Va aparte de la respuesta, para no demorarla, y sin tomar el turno de la conversación."""
    conexiones.atender(suya or tenant, con_tope=bool(suya) or os.environ.get("BUNKER_CON_CUENTAS") != "1")
    alba = Curioso(memoria, suya, Mirones(x_bunker_llave, tenant), INFORME) if suya else Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant), INFORME)
    return {"sugerencias": sugerir(alba)}


@app.post("/v1/valoraciones")
def valorar(v: Valoracion, tenant: str = Depends(empresa), suya: str | None = Depends(cuenta)):
    if v.obra_id:  # por ahora solo se guarda la conversación principal
        raise HTTPException(404, "Respuesta no encontrada")
    hilo = suya or tenant
    with memoria.turno(hilo):
        if not memoria.valorar(hilo, v.mensaje_id, v.voto, v.comentario):
            raise HTTPException(404, "Respuesta no encontrada")
    return {"voto": v.voto}


@app.post("/v1/mensajes")
def mensaje(m: Mensaje, tenant: str = Depends(empresa), suya: str | None = Depends(cuenta), x_bunker_llave: str = Header()):
    # Alba entiende con el modelo de esta empresa, si conectó uno. La demo compartida no gasta mensajes de prueba.
    conexiones.atender(suya or tenant, con_tope=bool(suya) or os.environ.get("BUNKER_CON_CUENTAS") != "1")
    with memoria.turno(suya or tenant):
        inicio = time.time()
        if m.obra_id:
            vecinos = Consulta(x_bunker_llave, tenant)
            try:
                obras = vecinos.semaforo()
            except FallaVecino:
                return {"texto": "No pude verificar la obra. Vuelve a intentarlo."}
            elegida = next((o for o in obras if o["obra_id"] == m.obra_id), None)
            dichas, otra = entender.obras_de(m.texto, obras)
            if m.obra_id != "cartera" and (not elegida or otra or any(o != elegida for o in dichas)):
                return {"texto": "No pude vincular esta consulta a la obra seleccionada. Revisa la ficha."}
            if m.enviar_a or m.visto or entender.es_orden(m.texto):
                return {"texto": "Esta ficha solo simula. Revisa las decisiones en Alba."}
            hilo = json.dumps([suya or tenant, m.obra_id])
            alba = (Curioso if suya else Asistente)(memoria, hilo, vecinos, INFORME)
            alba.en_ficha = True
            alba.fija = elegida
            alba.e["pendiente"] = None
            if elegida:
                alba.e["ultimo"] = [m.obra_id, ""]
        elif suya:
            alba = Curioso(memoria, suya, Mirones(x_bunker_llave, tenant), INFORME)
        else:
            alba = Asistente(memoria, tenant, Vecinos(x_bunker_llave, tenant, m.enviar_a), INFORME)
        if m.aviso and not m.obra_id:
            alba.abrir(m.aviso)
        if suya:  # Las consultas privadas quedan fuera del registro compartido.
            return alba.responder(m.texto, m.visto)
        registro.anotar(tenant, lambda: [evento("alba", "recibio", pedido=m.pedido)])
        getattr(alba.v, "encender", lambda: None)()
        if m.obra_id:  # el análisis completo va en la ficha de la obra; el chat general contesta corto
            alba.revisiones = revision.evaluar(alba, m.texto)
        r = alba.responder(m.texto, m.visto)
        registro.anotar(tenant, lambda: relato.de_respuesta(alba.paso, r, alba.v.consultas, inicio))
        return r


class LlaveOpenAI(Base):
    llave: str = Field(min_length=20, max_length=400)


class OpenAI(LlaveOpenAI):
    modelo: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._:\-]+$")


class Resend(Base):
    llave: str = Field(min_length=10, max_length=200)
    remitente: Direccion
    recibe_en: Direccion | None = None  # sin ella, Alba solo envía
    autorizados: list[Direccion] = Field(default=[], max_length=50)  # quiénes le pueden escribir


def con_conexiones():
    if not conexiones.encendido():
        raise HTTPException(404, "No existe")


def _conectar(accion, *datos):
    try:
        return accion(*datos)
    except conexiones.NoSirve as e:
        raise HTTPException(409, str(e)) from None


def de_quien(tenant: str = Depends(empresa), suya: str | None = Depends(cuenta)):
    return suya or tenant


@app.get("/v1/cerebro")
def ver_cerebro(tenant: str = Depends(de_quien)):
    """Con qué modelo y con qué prompts trabaja Alba. Solo se mira."""
    return cerebro.ver(tenant)


@app.get("/v1/conexiones", dependencies=[Depends(con_conexiones)])
def ver_conexiones(tenant: str = Depends(de_quien)):
    return conexiones.resumen(tenant)


@app.post("/v1/conexiones/openai/modelos", dependencies=[Depends(con_conexiones)])
def ver_modelos(c: LlaveOpenAI, _: str = Depends(empresa)):
    """No guarda la llave: solo dice qué modelos ofrece esa cuenta."""
    return {"modelos": _conectar(conexiones.modelos_openai, c.llave)}


@app.put("/v1/conexiones/openai", dependencies=[Depends(con_conexiones)])
def conectar_openai(c: OpenAI, tenant: str = Depends(de_quien)):
    _conectar(conexiones.conectar_openai, tenant, c.llave, c.modelo)
    return conexiones.resumen(tenant)


@app.put("/v1/conexiones/resend", dependencies=[Depends(con_conexiones)])
def conectar_resend(c: Resend, tenant: str = Depends(de_quien)):
    if "/" in tenant:
        raise HTTPException(409, "Por ahora cada empresa conecta solo su OpenAI")
    _conectar(conexiones.conectar_resend, tenant, c.llave, c.remitente, c.recibe_en, c.autorizados)
    return conexiones.resumen(tenant)


@app.delete("/v1/conexiones/{servicio}", dependencies=[Depends(con_conexiones)])
def desconectar(servicio: Literal["openai", "resend"], tenant: str = Depends(de_quien)):
    conexiones.borrar(tenant, servicio)
    return conexiones.resumen(tenant)
