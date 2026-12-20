"""Adaptador: cómo habla el orquestador con los demás servicios. Cada llamada a un agente abre y cierra su propio permiso."""
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

from bunker_shared.cliente import FallaVecino, llamar
from bunker_shared.contratos import Salida, Veredicto
from pydantic import ValidationError

CATALOGO = json.loads((Path(__file__).resolve().parent.parent / "agentes.json").read_text(encoding="utf-8"))


def variable(agente, que):
    """Nombre de la variable de entorno de cada agente: BUNKER_CAJA_URL, BUNKER_CAJA_LLAVE."""
    return f"BUNKER_{agente.upper()}_{que}"


class Vecinos:
    def __init__(self, tenant, obra):
        self.tenant, self.obra, self.tipo_obra = tenant, obra, None
        self.tiempos = {}  # quién -> [(inicio, fin)], para el registro
        self.llamados = []  # a qué agente llamó, en orden y cuánto tardó: es lo que se ve en el chat

    @contextmanager
    def _medir(self, quien):
        inicio = time.time()
        try:
            yield
        finally:
            self.tiempos.setdefault(quien, []).append((inicio, time.time()))

    @staticmethod
    def conectados():
        return [a["nombre"] for a in CATALOGO if os.environ.get(variable(a["nombre"], "URL"))]

    @staticmethod
    def deriva_siempre():
        """Temas que siempre decide una persona. Está aquí para no depender de que el agente lo declare."""
        return {a["nombre"] for a in CATALOGO if a["deriva_siempre"]}

    @staticmethod
    def sin_conectar():
        return [a["nombre"] for a in CATALOGO if not os.environ.get(variable(a["nombre"], "URL"))]

    def _datos(self, metodo, ruta, cuerpo=None):
        return llamar(metodo, os.environ["BUNKER_DATOS_URL"] + ruta, "datos", cuerpo=cuerpo, llave=os.environ["BUNKER_DATOS_LLAVE"])

    def existe(self):
        """Falla si la obra no es de esta empresa. De paso deja el tipo de obra."""
        with self._permiso("supervisor"):
            pass

    @contextmanager
    def _permiso(self, agente):
        c = self._datos("POST", "/v1/corridas", {"tenant_id": self.tenant, "obra_id": self.obra, "agente": agente})
        self.tipo_obra = c.get("tipo_obra")
        try:
            yield c["run_id"], c["permiso"]
        finally:
            try:
                self._datos("DELETE", f"/v1/corridas/{c['run_id']}")
            except FallaVecino:
                pass  # vence solo en pocos minutos

    def _cuerpo(self, run_id, **mas):
        return {"tenant_id": self.tenant, "obra_id": self.obra, "run_id": run_id, **mas}

    def _agente(self, nombre, ruta, **mas):
        if variable(nombre, "URL") not in os.environ:
            raise FallaVecino(f"agente {nombre}", "no está conectado")
        inicio = time.time()
        with self._permiso(nombre) as (run_id, permiso):
            r = llamar("POST", os.environ[variable(nombre, "URL")] + ruta, f"agente {nombre}", cuerpo=self._cuerpo(run_id, **mas),
                       llave=os.environ[variable(nombre, "LLAVE")], permiso=permiso)
        ya = next((x for x in self.llamados if x["agente"] == nombre), None)
        if not ya:
            self.llamados.append(ya := {"agente": nombre, "veces": 0, "ms": 0})
        ya["veces"], ya["ms"] = ya["veces"] + 1, ya["ms"] + round((time.time() - inicio) * 1000)
        return run_id, r

    def correr(self, nombre, disparador):
        """Una salida que no cumple el contrato se rechaza entera: no se corrige sola."""
        with self._medir(nombre):
            run_id, r = self._agente(nombre, "/run", disparador=disparador)
        try:
            s = Salida.model_validate(r)
        except ValidationError:
            raise FallaVecino(f"agente {nombre}", "su respuesta no cumple el contrato") from None
        if s.agente != nombre or s.run_id != run_id:
            raise FallaVecino(f"agente {nombre}", "respondió por otra corrida")
        return s

    def proyectar(self, costo_clp=0, dias_atraso=0, **mas):
        with self._medir("meta"):
            return self._agente("caja", "/v1/proyectar", costo_clp=costo_clp, dias_atraso=dias_atraso, **mas)[1]

    def alza(self, material, pct):
        return self._agente("caja", "/v1/alza", material=material, pct=pct)[1]

    def parada(self, dias):
        return self._agente("planificacion", "/v1/parada", dias=dias)[1]

    def financiamiento(self, **cambios):
        return self._agente("financiamiento", "/v1/comparar", **cambios)[1]

    def contrastar(self, hallazgo):
        with self._medir("supervisor"), self._permiso("supervisor") as (run_id, permiso):
            r = llamar("POST", os.environ["BUNKER_SUPERVISOR_URL"] + "/v1/contrastar", "supervisor", permiso=permiso,
                       llave=os.environ["BUNKER_SUPERVISOR_LLAVE"],
                       cuerpo={"run_id": run_id, "hallazgo_id": hallazgo.id, "evidencia": [e.model_dump(mode="json", exclude={"documento"}) for e in hallazgo.evidencia]})
        try:
            v = Veredicto.model_validate(r)
        except ValidationError:
            raise FallaVecino("supervisor", "su respuesta no cumple el contrato") from None
        if v.hallazgo_id != hallazgo.id:
            raise FallaVecino("supervisor", "respondió por otro hallazgo")
        return v

    def obras(self):
        return [{"obra_id": o["obra_id"], "nombre": o["nombre"]}
                for o in llamar("GET", os.environ["BUNKER_DATOS_URL"] + "/v1/obras", "datos", llave=os.environ["BUNKER_DATOS_LLAVE"], params={"tenant_id": self.tenant})]

    def cerrar(self, vigentes, revisados, falto, datos_al):
        """`datos_al`: de cuándo son los datos de cada agente que respondió."""
        try:
            obras = self.obras()
        except FallaVecino:
            obras = []  # la revisión se anota igual
        return llamar("POST", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos/cerrar", "notificaciones",
                      llave=os.environ["BUNKER_NOTIFICACIONES_LLAVE"],
                      cuerpo={"tenant_id": self.tenant, "obra_id": self.obra, "vigentes": vigentes, "revisados": revisados, "falto": falto,
                              "datos_al": min(datos_al.values()).isoformat() if datos_al else None, "datos_por_tema": {n: d.isoformat() for n, d in datos_al.items()}, "obras": obras})["cerrados"]

    def escalar(self, ahora):
        return llamar("POST", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos/escalar", "notificaciones",
                      llave=os.environ["BUNKER_NOTIFICACIONES_LLAVE"],
                      cuerpo={"tenant_id": self.tenant, "obra_id": self.obra, "ahora": ahora.isoformat()})["escalados"]

    def avisar(self, aviso):
        with self._medir("notificaciones"):
            return llamar("POST", os.environ["BUNKER_NOTIFICACIONES_URL"] + "/v1/avisos", "notificaciones",
                          reintentos=2, cuerpo=aviso.model_dump(mode="json"), llave=os.environ["BUNKER_NOTIFICACIONES_LLAVE"])
