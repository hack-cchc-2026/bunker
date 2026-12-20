"""Ruta web en memoria. Solo sustituye transporte y fuentes externas."""
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT),str(ROOT/"backend"),str(ROOT/"backend/bunker-shared")]
import alba_local as local
from backend.asistente.app import main as alba, insumos
from backend.asistente.app.memoria import Memoria
from backend.orquestador.app import main as orq
from backend.puerta.app import main as puerta
from bunker_shared.sucesos import detectar


class Ruta(unittest.TestCase):
    def test_obra(self):
        tenant = local.EMPRESA
        obra = "edificio"
        def calcular(*args, **params):
            costo,dias = args or (0,0)
            p = local.CAJA.Proyeccion(tenant_id=tenant,obra_id=obra,run_id="prueba",
                costo_clp=costo,dias_atraso=dias,**params)
            return local.CAJA.proyectar_datos(local.DATOS.tema(tenant,obra,"caja")[1],p)
        def orquestar(*args,params,**kw):
            return orq.adverso(tenant=tenant,dias=0,costo_clp=0,pago_dias=None,pct=None,**params)
        def pasar(*args,cuerpo,**kw):
            return alba.mensaje(alba.Mensaje(**cuerpo),tenant,None,"prueba")
        v = alba.Consulta("prueba",tenant)
        v.semaforo = lambda:list(local.OBRAS.values())
        v.revisar = lambda oid: dict(sin_revisar={},sin_conectar=[],agentes={},meta={},avisos=[],
                                    hallazgos=[],efecto_con_dudas={},escalados=[],cerrados=[])
        v._llamar = orquestar
        memoria = Memoria()
        self.addCleanup(memoria._con.close)
        self.enterContext(patch.object(alba,"memoria",memoria))
        self.enterContext(patch.dict(os.environ,{"BUNKER_LLM_URL":"","BUNKER_ORQUESTADOR_URL":"http://localhost"}))
        self.enterContext(patch.object(alba,"Consulta",return_value=v))
        equipo = self.enterContext(patch.object(orq,"_obra")).return_value
        equipo.tipo_obra, equipo.proyectar, equipo.llamados = "vivienda",calcular,[]
        with patch.object(puerta,"pasar",pasar):
            def enviar(t):
                return puerta.mensaje(puerta.Mensaje(obra_id=obra,texto=t),None)["tarjeta"]["datos"]
            a = enviar("Si el petróleo se dispara a 120, ¿qué pasa con mi presupuesto?")
            b = enviar("¿Y si me baja el acero un 17%?")
            self.assertEqual(b["sensibilidad"]["impacto_clp"],9075613)
            self.assertEqual(len(b["meses"]),6)
            self.assertEqual(b["control_compras"]["origen"],"mayor_impacto")
        with patch.object(puerta,"pasar",orquestar), patch.object(puerta.mercado,"ver",return_value={
                "cifras":{"petroleo":{"numero":120}}}):
            self.assertEqual(puerta.exposicion(obra)["sensibilidad"], a["sensibilidad"])

    def test_sucesos(self):
        item = '<item><title>Alza del petróleo</title><link>https://news.un.org/es/1</link><pubDate>Sun, 20 Dec 2026 07:00:00 GMT</pubDate></item>'
        xml = ('<rss>'+item*2+item.replace("20 Dec","10 Dec")+item.replace("news.un.org","invalido")+'</rss>').encode()
        eventos = detectar(xml,datetime(2026,12,20,9,tzinfo=timezone.utc))
        self.assertEqual(len(eventos),1)
        self.assertEqual(eventos[0]["tema"],"Energía y transporte")

    def test_priorizar(self):
        s = {"partidas":[{"rubro":"acero","impacto_clp":20},{"rubro":"hormigon","impacto_clp":30}]}
        with patch("backend.asistente.app.modelo.pedir_json",return_value={"rubro":"acero"}) as modelo:
            self.assertEqual(insumos.priorizar(s,"acero","http://localhost")["origen"],"modelo_local")
            modelo.return_value={"rubro":"sin evidencia"}
            self.assertEqual(insumos.priorizar(s,"acero","http://localhost")["rubro"],"hormigon")
