"""Recorrido de la demo con servicios en proceso, sin red ni preguntas al chat."""
import importlib
import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / 'backend'))
from levantar import revisar_cartera
from bunker_shared.contratos import Salida
from backend.datos.app.repositorio import CasosJson
from backend.notificaciones.app.bandeja import Bandeja
from backend.orquestador.app.dominio import revisar_obra
from backend.supervisor.app.dominio import contrastar
from backend.asistente.app.voz import ConVoz as Asistente
from bunker_shared.cliente import FallaVecino
from backend.datos.app.repositorio import Mejora
from backend.asistente.app.memoria import Memoria


class Servicios:
    tenant, obra, tipo_obra = 'constructora-piloto', 'edificio', 'vivienda'

    def __init__(self):
        self.repo = CasosJson(RAIZ / 'backend/datos/ejemplos')
        self.bandeja = Bandeja()
        self.memoria = Memoria()
        self.agentes = {n: importlib.import_module('backend.agente-' + n + '.app.dominio')
                        for n in ('caja', 'materiales', 'contratos', 'financiamiento', 'planificacion')}

    def conectados(self): return list(self.agentes)
    def sin_conectar(self): return []
    def deriva_siempre(self): return {'caja', 'financiamiento', 'contratos'}
    def datos(self, n): return self.repo.tema(self.tenant, self.obra, n)[1]

    def correr(self, n, disparador):
        return Salida(agente=n, run_id='ensayo', estado='ok', hallazgos=self.agentes[n].revisar(self.datos(n)))

    def contrastar(self, h):
        return contrastar(h.id, h.evidencia, lambda ref: self.repo.respaldo(self.tenant, self.obra, ref))

    def proyectar(self, **kw): return self.agentes['caja'].meta(self.datos('caja'), **kw)
    def avisar(self, a): return {'estado': self.bandeja.guardar(a)}

    def cerrar(self, vigentes, revisados, faltan, fechas):
        return self.bandeja.cerrar(self.tenant, self.obra, vigentes, revisados, faltan, por_tema=fechas)

    def escalar(self, ahora):
        return self.bandeja.escalar(self.tenant, ahora, {'critica':4,'media':24,'baja':168}, self.obra)

    def avisos(self): return self.bandeja.listar(self.tenant)
    def semaforo(self): return [{'obra_id': self.obra, 'nombre':'Edificio T3'}]
    def financiamiento(self, obra, cambios): return self.agentes['financiamiento'].comparar(self.datos('financiamiento'))

    def revisar(self, obra, disparador):
        self.resultado = revisar_obra(self, disparador)
        return self.resultado

    def plazo(self, obra):
        return self.repo.plazo_vigente(self.tenant, obra)

    def correo(self, texto, caido=False):
        # El buzón real analiza el texto. Solo sustituimos el transporte entre servicios.
        from backend.buzon.app import main as buzon

        def datos(metodo, ruta, **opciones):
            if ruta == "/v1/obras":
                return self.repo.obras(self.tenant)
            if (metodo, ruta) != ("POST", "/v1/avisos-de-pago"):
                raise AssertionError(ruta)
            a = opciones["cuerpo"]
            try:
                self.repo.avisar_pago(a["tenant_id"], a["obra_id"], a["dias_avisados"],
                                      date.fromisoformat(a["fecha_aviso"]), a["documento"])
            except Mejora as e:
                raise FallaVecino("datos", str(e), 422) from e

        def llamar(metodo, ruta, servicio, *, cuerpo, **opciones):
            if caido:
                raise FallaVecino(servicio, "sin respuesta")
            if cuerpo != {"obra_id":self.obra, "disparador":"documento_nuevo"}:
                raise AssertionError(cuerpo)
            return self.revisar(self.obra, cuerpo["disparador"])

        correo = buzon.Correo(obra_id=self.obra, de="Inmobiliaria", asunto="Pagos", texto=texto)
        with patch.dict(os.environ, BUNKER_ORQUESTADOR_URL="http://orquestador"), \
                patch.object(buzon, "datos", datos), patch.object(buzon, "llamar", llamar), \
                patch.object(buzon.registro, "anotar"):
            return buzon.recibir(correo, self.tenant, "prueba")

    def conversacion(self):
        Asistente(self.memoria, self.tenant, self, {}).ponerse_al_dia()


class Proactividad(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, BUNKER_LLM_REDACTA="0"))
        from backend.buzon.app import main as buzon
        self.enterContext(patch.dict(buzon.correos, clear=True))
        self.s = s = Servicios()
        self.addCleanup(s.memoria._con.close)
        self.addCleanup(s.bandeja._con.close)

    def test_pago_cambia_sin_pregunta(self):
        s = self.s
        revisar_cartera(s, [s.obra])
        antes = len(s.memoria.mensajes(s.tenant))
        self.assertEqual(antes, 0)
        self.assertEqual(s.correo("Pagaremos a 75 días.")["dias_avisados"], 75)
        revisar_cartera(s, [s.obra])
        mensajes = s.memoria.mensajes(s.tenant)
        self.assertEqual(len(mensajes), antes+1)
        self.assertEqual(s.resultado['agentes'], dict.fromkeys(s.agentes, 'ok'))
        self.assertIn('75', mensajes[-1]['texto'])
        tarjeta = mensajes[-1]['tarjeta']
        self.assertTrue(tarjeta.get('novedades'), 'Falta la alerta con su propuesta')
        self.assertTrue(tarjeta['novedades'][0]['texto'])
        self.assertEqual(tarjeta['datos']['dias_avisados'], 75)
        self.assertEqual(tarjeta['datos']['equilibrio_dias'], 56)
        self.assertLess(tarjeta['datos']['opciones'][0]['caja_minima_clp'], 0)
        self.assertTrue(tarjeta['datos']['recomendada'])
        revisar_cartera(s, [s.obra])
        self.assertEqual(s.memoria.mensajes(s.tenant), mensajes)
        self.assertFalse(any(a['estado'] in ('aprobado','rechazado') for a in s.avisos()))

    def test_cambio_durante_aprobacion_y_recuperacion(self):
        s = self.s
        s.correo("Pagaremos a 75 días.")
        s.conversacion()

        def decir(texto):
            return Asistente(s.memoria, s.tenant, s, {}).responder(texto)

        decir("¿factoring o caja propia?")
        self.assertEqual(decir("aprueba el factoring")["tarjeta"]["datos"]["confirmar"], "aprobado")
        self.assertIn("falta revisar", s.correo("Pagaremos a 120 días.", caido=True)["motivo"])
        self.assertIn("No apruebo con el anterior", decir("sí")["texto"])
        revisar_cartera(s, [s.obra])
        nuevo = s.memoria.mensajes(s.tenant)[-1]
        self.assertEqual(nuevo["de"], "asistente")
        self.assertIsNotNone(nuevo["tarjeta"], "El ciclo no publicó una alerta recalculada")
        self.assertEqual(nuevo["tarjeta"]["datos"]["dias_avisados"], 120)
        self.assertTrue(nuevo["tarjeta"]["novedades"])
        self.assertIn("120", nuevo["texto"])
        self.assertTrue(s.correo("Pagaremos a 30 días.")["por_confirmar"])
        self.assertEqual(s.plazo(s.obra)["dias_avisados"], 120)
        self.assertFalse(any(a["estado"] == "aprobado" for a in s.avisos()))
