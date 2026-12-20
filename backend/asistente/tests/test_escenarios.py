"""Alba y Caja con la obra de prueba. Sustituimos el transporte, sin red ni modelo externo."""
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from app import escenarios, main
from app.memoria import Memoria
from .test_asistente import Vecinos, aviso

RAIZ = Path(__file__).resolve().parents[3]


class Proyecciones(unittest.TestCase):
    def setUp(self):
        import sys
        self.enterContext(patch.object(sys, 'path', [str(RAIZ), *sys.path]))
        self.caja = importlib.import_module('backend.agente-caja.app.main')
        self.datos = json.loads((RAIZ / 'backend/datos/ejemplos/constructora-piloto/edificio/caja.json').read_text())['datos']
        self.datos['proyecto'] = next(o for o in json.loads((RAIZ / 'datos/edificio-api.json').read_text()) if o['rol']=='constructora')
        self.enterContext(patch.object(self.caja, 'pedir_tema', return_value={'datos':self.datos}))
        self.enterContext(patch.object(self.caja, 'comprobar_corrida'))
        self.v = Vecinos(aviso())
        self.v.consultas = []
        self.revisadas = []
        def revisar(obra):
            self.revisadas.append(obra)
            return dict(sin_revisar={},sin_conectar=[],agentes={n:'ok' for n in ('caja','materiales','contratos','financiamiento','planificacion')},
                        meta={'cumple':True},avisos=[],hallazgos=[],efecto_con_dudas={},escalados=[],cerrados=[])
        self.v.revisar = revisar
        self.v.adverso = self.proyectar
        self.pedidos = []
        self.enterContext(patch.object(main, 'Consulta', return_value=self.v))
        memoria = Memoria()
        self.addCleanup(memoria._con.close)
        self.enterContext(patch.object(main, 'memoria', memoria))
        self.enterContext(patch.dict(escenarios.os.environ, {'BUNKER_LLM_URL':''}))

    def proyectar(self, obra, cambios):
        self.pedidos.append((obra,cambios))
        def calcular(**args):
            p = self.caja.Proyeccion(tenant_id='prueba', obra_id=obra, run_id='prueba', con_meses=True, **args)
            return self.caja.proyectar(p, None, 'prueba')
        return dict(antes=calcular(), despues=calcular(dias_atraso=cambios.get('dias',0),
                    costo_clp=cambios.get('costo_clp',0), pago_dias=cambios.get('pago_dias'),
                    material=cambios.get('material'), pct=cambios.get('pct')), agentes=[], programa=None)

    def preguntar(self, texto, obra='edificio'):
        return main.mensaje(main.Mensaje(texto=texto, obra_id=obra), 'prueba', None, 'prueba')['texto']

    def test_tres_cambios_y_alternativa(self):
        texto = self.preguntar('Si me pagan a 75 días, paramos 10 días y gasto 8 millones extra, ¿qué hago?')
        self.assertIn('−$345.100.000', texto)
        self.assertIn('−$88.300.000', texto)
        self.assertIn('−$360.500.000', self.preguntar('¿Y si paramos 3 semanas?'))
        self.assertIn('−$611.400.000', self.preguntar('¿Y si me pagan a 90 días?'))
        self.assertEqual(self.datos['pago']['dias_avisados'],30)
        self.assertFalse(self.v.decisiones)
        self.assertEqual(self.revisadas, ['edificio']*3)
        filas = main.memoria._con.execute('select factores, escenario from revisiones_alba order by mensaje_id').fetchall()
        self.assertEqual(len(filas),3)
        self.assertEqual(len(json.loads(filas[0][0])['edificio']['agentes']),5)
        self.assertEqual(json.loads(filas[-1][1])[1]['pago_dias'],90)

    def test_ambiguo_o_ajeno(self):
        for t in ('paramos 10 días y gasto 5 millones por día', 'paramos 10 días y 20 días', 'pagos a 500 días y gasto 8 millones'):
            self.assertIn('Necesito separar', self.preguntar(t))
        self.assertIn('vincular', self.preguntar('paramos 10 días y gasto 8 millones','otra'))
        self.assertEqual(self.pedidos, [])

    def test_modelo_no_puede_inventar_montos(self):
        with patch.dict(escenarios.os.environ, {'BUNKER_LLM_URL':'http://127.0.0.1:11434/v1'}), patch.object(escenarios.modelo,'pedir_json') as llm:
            llm.return_value = {'roles':['dias','costo_clp'], 'monto':999}
            self.preguntar('Nos quedamos de brazos cruzados 2 semanas y se nos van 2,5 millones')
            self.assertEqual(self.pedidos[0][1],dict(dias=14,costo_clp=2500000))
            llm.return_value = {'roles':['costo_clp','dias']}
            self.assertIn('Necesito separar',self.preguntar('Ociosos 2 semanas y perdemos 4 millones'))
            self.assertEqual(len(self.pedidos),1)

    def test_un_agente_caido_se_informa(self):
        original = self.v.revisar
        self.v.revisar = lambda oid: {**original(oid), 'sin_conectar':['materiales']}
        r = self.preguntar('Si paramos 2 semanas y gasto 8 millones extra')
        self.assertIn('Revisión incompleta',r)
        self.assertIn('materiales', r)

    def test_reabrir_conserva_contexto_y_separa_empresas(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ruta = str(Path(d)/'alba.sqlite')
            primera = Memoria(ruta)
            with patch.object(main, 'memoria', primera):
                self.preguntar('Si me pagan a 75 días, paramos 10 días y gasto 8 millones extra')
            primera._con.close()
            segunda = Memoria(ruta)
            try:
                with patch.object(main,'memoria',segunda):
                    self.assertFalse(segunda.mensajes(json.dumps(['otra','edificio'])))
                    self.assertIn('−$360.500.000',self.preguntar('¿Y si paramos 3 semanas?'))
            finally:
                segunda._con.close()

    def test_pregunta_cartera_revisa_cada_obra(self):
        self.preguntar('¿Cómo van mis obras?', 'cartera')
        self.assertEqual(self.revisadas, ['edificio','mall'])

    def test_cinco_agentes_supervisor_y_bandeja_con_datos_del_edificio(self):
        from datetime import date
        from fastapi.encoders import jsonable_encoder
        from bunker_shared.contratos import Salida
        from backend.datos.app.repositorio import CasosJson
        from backend.notificaciones.app.bandeja import Bandeja
        from backend.orquestador.app.dominio import revisar_obra
        from backend.supervisor.app.dominio import contrastar
        repo = CasosJson(RAIZ/'backend/datos/ejemplos')
        bandeja = Bandeja()
        self.addCleanup(bandeja._con.close)
        nombres = ('caja','materiales','contratos','financiamiento','planificacion')
        dominios = {n:importlib.import_module('backend.agente-'+n+'.app.dominio') for n in nombres}
        class EnProceso:
            tenant,obra,tipo_obra='constructora-piloto','edificio','vivienda'
            def conectados(self): return nombres
            def sin_conectar(self): return []
            def deriva_siempre(self): return {'caja','financiamiento','contratos'}
            def datos(self,n): return repo.tema(self.tenant,self.obra,n)[1]
            def correr(self,n,disparador):
                return Salida(agente=n, run_id='ensayo', estado='ok', hallazgos=dominios[n].revisar(self.datos(n)))
            def contrastar(self,h):
                return contrastar(h.id,h.evidencia,lambda ref:repo.respaldo(self.tenant,self.obra,ref))
            def proyectar(self,**kw): return dominios['caja'].meta(self.datos('caja'),**kw)
            def avisar(self,a): return {'estado':bandeja.guardar(a)}
            def cerrar(self,vigentes,revisados,faltan,fechas): return bandeja.cerrar(self.tenant,self.obra,vigentes,revisados,faltan,por_tema=fechas)
            def escalar(self,ahora): return bandeja.escalar(self.tenant,ahora,{'critica':4,'media':24,'baja':168},self.obra)
        servicios = EnProceso()
        self.v.revisar = lambda oid:jsonable_encoder(revisar_obra(servicios))
        repo.avisar_pago(servicios.tenant,servicios.obra,75,date(2026,12,19),'Aviso de prueba')
        texto = self.preguntar('¿Cómo impacta el anticipo en mi liquidez?')
        self.assertIn('anticipo',texto)
        self.assertIn('saldo proyectado',texto)
        for n in nombres:
            self.assertIn(n,texto)
        self.assertIn('550',self.preguntar('Porcelanato'))
        self.assertIn('75 días',self.preguntar('Plazo de pago'))
        self.assertIn('saldo proyectado',self.preguntar('Peor saldo'))
        cantidad = len(bandeja.listar(servicios.tenant))
        self.assertGreater(cantidad,0)
        self.preguntar('¿Qué riesgo tengo con las retenciones?')
        self.assertEqual(len(bandeja.listar(servicios.tenant)),cantidad)
        self.assertFalse(bandeja.listar('otra'))

    def test_indice_sin_documentos_de_empresas(self):
        from app import conocimiento
        m = main.memoria
        self.assertEqual(m._con.execute('select count(*) from conocimiento_financiero').fetchone()[0],46)
        for frase, clave in [('retención','retenciones_garantias'),('cupo bancario','credito_disponible'),('dólar','dolar')]:
            self.assertEqual(conocimiento.recuperar(m,frase)[0]['id'],clave)
        self.assertEqual(conocimiento.recuperar(m,'¿quién ganó el partido?'),[])

    def test_modelo_solo_elige_fuentes_autorizadas(self):
        from app import conocimiento
        with patch.dict(escenarios.os.environ, {'BUNKER_LLM_URL':'http://127.0.0.1:11434/v1'}), patch.object(escenarios.modelo,'pedir_json') as modelo:
            modelo.return_value = {'variables':['anticipo','inventada'],'hallazgos':{'otra':'otra'},'monto':7777777}
            texto, fuentes = conocimiento.analizar(main.memoria,'¿Qué cambia si me pasan plata al comienzo?',{},None)
            self.assertEqual([d['id'] for d in fuentes],['anticipo'])
            self.assertNotIn('7777777',texto)
            self.assertIn('estado de pago',texto)
            modelo.return_value = None
            texto, fuentes = conocimiento.analizar(main.memoria,'retenciones',{},None)
            self.assertEqual(fuentes[0]['id'],'retenciones_garantias')

    def test_puerta_alba_orquestador_caja_y_seguimiento_material(self):
        from backend.puerta.app import main as puerta
        from backend.orquestador.app import main as orquestador
        from types import SimpleNamespace
        original = json.dumps(self.datos)
        def proyectar(costo_clp=0, dias_atraso=0, **otros):
            pedido = self.caja.Proyeccion(tenant_id='prueba', obra_id='edificio', run_id='prueba',
                                          costo_clp=costo_clp, dias_atraso=dias_atraso, **otros)
            return self.caja.proyectar(pedido, None, 'prueba')
        vecino = SimpleNamespace(proyectar=proyectar, llamados=[], parada=lambda dias:None)
        self.enterContext(patch.object(orquestador, '_obra', return_value=vecino))
        def adverso(oid, cambios):
            args = {'dias':0, 'costo_clp':0, 'pago_dias':None, 'pct':None, **cambios}
            return orquestador.adverso(oid, 'prueba', **args)
        self.v.adverso = adverso
        def pasar(metodo, servicio, ruta, nombre, cuerpo, espera, cuenta):
            self.assertEqual((metodo,servicio,ruta),('POST','ASISTENTE','/v1/mensajes'))
            return main.mensaje(main.Mensaje(**cuerpo), 'prueba', cuenta, 'prueba')
        self.enterContext(patch.object(puerta,'pasar',side_effect=pasar))
        def consultar(texto):
            return puerta.mensaje(puerta.Mensaje(texto=texto,obra_id='edificio'), None)['texto']
        self.assertIn('−$339.200.000',consultar('Si me pagan a 75 días y sube el acero 20%, ¿cómo queda la caja?'))
        self.assertIn('−$360.700.000',consultar('¿Y si paramos 10 días?'))
        self.assertIn('−$372.500.000',consultar('¿Y si el acero sube 30%?'))
        self.assertIn('No apliqué cambios parciales',consultar('Si me pagan a 75 días, el dólar sube 10% y el acero 12%'))
        self.assertEqual(json.dumps(self.datos),original)
        self.assertEqual(self.revisadas,['edificio']*4)
