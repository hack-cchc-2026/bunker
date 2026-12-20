"""Consola local de ensayo. Solo ejemplos de constructora-piloto, sin servidor ni envíos."""
import argparse
from datetime import datetime, timezone
import fcntl
from importlib import import_module
import json
import os
from pathlib import Path
import re
import sys
import time

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI / "bunker-shared")]
if __name__ == "__main__":
    # La consola no hereda credenciales, servicios o bases compartidas de la demo.
    for clave in list(os.environ):
        if clave.startswith("BUNKER_"):
            del os.environ[clave]

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from bunker_shared.contratos import Salida
from bunker_shared.cliente import FallaVecino
from backend.asistente.app import main as alba, revision, entender
from backend.biblioteca.app import main as biblioteca
from backend.datos.app.repositorio import CasosJson
from backend.notificaciones.app import main as avisos
from backend.orquestador.app.dominio import revisar_obra
from backend.orquestador.app.vecinos import CATALOGO
from backend.supervisor.app.dominio import contrastar

EMPRESA = "constructora-piloto"
DATOS = CasosJson(AQUI / "datos/ejemplos")
OBRAS = {o["obra_id"]: o for o in DATOS.obras(EMPRESA)}
AGENTES = {a["nombre"]: import_module(f"backend.agente-{a['nombre']}.app.dominio") for a in CATALOGO}
CAJA = import_module("backend.agente-caja.app.main")
COMPRAS = import_module("backend.agente-caja.app.alza")
PROGRAMA = import_module("backend.agente-planificacion.app.parada")


class Equipo:
    tenant = EMPRESA

    def __init__(self, obra, bandeja):
        self.obra, self.bandeja = obra, bandeja
        self.tipo_obra = OBRAS[obra]["tipo"]

    def conectados(self):
        return list(AGENTES)

    def sin_conectar(self):
        return []

    def deriva_siempre(self):
        return {a["nombre"] for a in CATALOGO if a["deriva_siempre"]}

    def tema(self, nombre):
        return DATOS.tema(self.tenant, self.obra, nombre)

    def correr(self, nombre, disparador):
        fecha, datos = self.tema(nombre)
        if not datos:
            raise FallaVecino(nombre, "faltan datos")
        try:
            return Salida(agente=nombre, run_id="local", estado="ok", datos_al=fecha,
                          hallazgos=AGENTES[nombre].revisar(datos))
        except (ValueError, KeyError) as exc:
            raise FallaVecino(nombre, "datos incompletos") from exc

    def contrastar(self, h):
        return contrastar(h.id, h.evidencia, lambda ref: DATOS.respaldo(self.tenant, self.obra, ref))

    def proyectar(self, datos=None, **cambios):
        p = CAJA.Proyeccion(tenant_id=self.tenant, obra_id=self.obra, run_id="local", **cambios)
        try:
            return CAJA.proyectar_datos(datos or self.tema("caja")[1], p)
        except HTTPException as exc:
            raise FallaVecino("caja", exc.detail, exc.status_code) from exc

    def avisar(self, a):
        return {"estado": self.bandeja.guardar(a)}

    def cerrar(self, vigentes, revisados, falto, datos_al):
        return self.bandeja.cerrar(self.tenant, self.obra, vigentes, revisados, falto,
                                  min(datos_al.values(), default=None), OBRAS.values(), datos_al)

    def escalar(self, ahora):
        return self.bandeja.escalar(self.tenant, ahora, avisos.HORAS, self.obra)


class Servicios:
    def __init__(self, bandeja):
        self.bandeja = bandeja

    def revisar(self, obra):
        return jsonable_encoder(revisar_obra(Equipo(obra, self.bandeja)))

    def semaforo(self):
        return self.bandeja.semaforo(EMPRESA, datetime.now(timezone.utc))

    def avisos(self):
        return [{**a, "decidir_antes_de": avisos._vence(a), "enviado": False}
                for a in self.bandeja.listar(EMPRESA)]

    def documentos(self, obra, tema):
        try:
            return biblioteca.catalogo.para_el_gerente(EMPRESA, obra, tema, biblioteca.hoy())
        except biblioteca.NoExiste:
            return None

    def correos(self):
        return []

    def plazo(self, obra):
        return DATOS.plazo_vigente(EMPRESA, obra)

    def tpm(self):
        return alba.TPM

    def tpm_ventas(self):
        return alba.TPM_VENTAS

    def decidir(self, p):
        raise FallaVecino("decisiones", "consola de solo consulta")

    def financiamiento(self, obra, cambios):
        fin = AGENTES["financiamiento"]
        datos = DATOS.tema(EMPRESA, obra, "financiamiento")[1]
        if not datos:
            raise FallaVecino("financiamiento", "sin datos", 409)
        try:
            return {"obra_id": obra, **fin.comparar(fin.con_cambios(datos, **cambios)), "agentes":[]}
        except (ValueError, KeyError) as exc:
            raise FallaVecino("financiamiento", "datos incompletos", 422) from exc

    def alza(self, obra, material, pct):
        datos = DATOS.tema(EMPRESA, obra, "caja")[1]
        r = datos and COMPRAS.alza(datos, material, pct)
        if not r:
            raise FallaVecino("caja", "sin compras pendientes", 409)
        return {**r, "obra_id":obra, "agentes":[]}

    admite_insumos = True

    def adverso(self, obra, cambios):
        equipo = Equipo(obra, self.bandeja)
        dias = cambios.get("dias", 0)
        programa = None
        if dias and (plan := equipo.tema("planificacion")[1]):
            try:
                programa = PROGRAMA.si_para(plan, dias)
            except ValueError:
                pass
        args = {k:v for k,v in cambios.items() if k != "dias"}
        datos = equipo.tema("caja")[1]
        sensibilidad = None
        if v := args.pop("insumos", None):
            modulo = import_module("backend.agente-caja.app.sensibilidad")
            datos, sensibilidad = modulo.aplicar(datos, equipo.tipo_obra, v)
        return {"sensibilidad":sensibilidad, "obra_id":obra, "programa":programa, "agentes":[],
                "antes":equipo.proyectar(con_meses=True),
                "despues":equipo.proyectar(datos, con_meses=True, dias_atraso=dias, **args)}


def consultar(memoria, servicios, obra, texto):
    hilo = json.dumps([EMPRESA, obra])
    pregunta = alba.Mensaje(obra_id=obra, texto=texto)
    dichas, otra = entender.obras_de(texto, list(OBRAS.values()))
    if otra or any(o["obra_id"] != obra for o in dichas):
        return {"texto":"Selecciona esa obra con --obra para cambiar de proyecto."}
    if entender.es_orden(texto):
        return {"texto":"La consola no aprueba, rechaza ni envía. Usa la bandeja autorizada."}
    a = alba.Asistente(memoria, hilo, servicios, alba.INFORME)
    a.fija = OBRAS[obra]
    a.e.update(ultimo=[obra, ""], pendiente=None)
    a.revisiones = revision.evaluar(a, pregunta.texto)
    r = a.responder(pregunta.texto)
    return {**r, "obra":obra, "revision":a.revisiones.get(obra, {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obra", choices=sorted(OBRAS), default="edificio")
    parser.add_argument("--sesion", default="ensayo")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--vigilar", type=int, metavar="SEGUNDOS")
    parser.add_argument("pregunta", nargs="*")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}",args.sesion):
        parser.error("Sesión inválida")
    if args.vigilar is not None and (args.vigilar < 60 or args.pregunta):
        parser.error("Para vigilar usa un intervalo de al menos 60 segundos y ninguna pregunta")
    os.umask(0o077)
    carpeta = Path.home()/".local/state/bunker-ensayo"/args.sesion
    carpeta.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (carpeta/"turno").open("a") as turno:
        def ejecutar(texto=None):
            fcntl.flock(turno, fcntl.LOCK_EX)
            try:
                memoria = alba.Memoria(str(carpeta/"alba.sqlite"))
                bandeja = avisos.Bandeja(str(carpeta/"avisos.sqlite"))
                servicios = Servicios(bandeja)
                try:
                    if texto:
                        if len(texto)>1200:
                            parser.error("Máximo 1200 caracteres")
                        r = consultar(memoria, servicios, args.obra, texto)
                        print(json.dumps(r,ensure_ascii=False) if args.json else r["texto"],flush=True)
                    else:
                        for obra in OBRAS:
                            r = servicios.revisar(obra)
                            print(json.dumps({"obra":obra,"agentes":r["agentes"],"faltan":r["sin_revisar"],
                                              "avisos":r["avisos"],"escalados":r["escalados"]},ensure_ascii=False),flush=True)
                finally:
                    memoria._con.close()
                    bandeja._con.close()
            finally:
                fcntl.flock(turno, fcntl.LOCK_UN)
        if args.vigilar:
            while True:
                ejecutar()
                time.sleep(args.vigilar)
        elif args.pregunta:
            ejecutar(" ".join(args.pregunta).strip())
        else:
            for linea in sys.stdin:
                if linea.strip():
                    ejecutar(linea.strip())


if __name__ == "__main__":
    main()
