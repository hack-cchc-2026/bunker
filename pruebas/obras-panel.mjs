// node --test pruebas/obras-panel.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {cartera,detalle,proyeccion,respuesta} from '../pantalla/mockup/obras.js';
import {CASOS} from '../pantalla/mockup/casos.js';
import D from '../pantalla/mockup/datos.js';

const modelo=archivo=>JSON.parse(readFileSync(new URL('../pantalla/'+archivo,import.meta.url)));
const torre=modelo('obra3d-datos.json');
const colegio=modelo('obra3d-datos-grilla-colegio.json')[75];
const obras=Object.entries(D.obras).map(([id,o])=>({...o,id,etapa:1}));
const caso=id=>CASOS.find(c=>c.id===id);
const edificio=obras.find(o=>o.id==='edificio');
const escuela={id:'colegio',partidas:[]};

test('El listado conserva el orden de severidad y abre el resumen de la obra',()=>{
  const html=cartera([...obras].reverse(),o=>o.avisos,caso);
  assert.deepEqual([...html.matchAll(/href="#\/obras\/([^"]+)"/g)].map(x=>x[1]),['edificio','mall-poniente','edificio-norte']);
  assert.equal(html.match(/Impacto macro/g).length,3);
  const panel=detalle(edificio,edificio.avisos,caso('edificio'),()=>'',String);
  assert.match(panel,/75 días/);
  assert.match(panel,/56/);
  assert.equal(panel.match(/Solución propuesta/g).length,edificio.avisos.length);
  assert.doesNotMatch(panel,/undefined|NaN/);
});
test('El visor recibe el avance de cada obra y conserva las partes ya ejecutadas',()=>{
  for(const o of obras){
    const v=proyeccion(o,torre);
    assert.equal(v.real.obra_gruesa_1_8,1);
    for(const p of o.partidas){
      assert.equal(v.real[p.id],p.avance_pct/100);
      assert.equal(v.plan[p.id],p.avance_programado_pct/100);
    }
    for(const t of torre.tareas) assert.ok(Number.isFinite(v.real[t.id]+v.plan[t.id]));
  }
  const v=proyeccion(escuela,colegio);
  assert.deepEqual([v.real.estructura_1,v.plan.estructura_1,v.nivel.estructura_1],[.35,1,2]);
  const oferta=proyeccion({id:'mirador',partidas:[]},torre);
  assert.ok(Object.values(oferta.real).every(x=>x===0));
});
test('Alba distingue las obras y consulta partidas y riesgos específicos',()=>{
  const preguntar=q=>respuesta(edificio,edificio.avisos,caso('edificio'),q);
  assert.match(preguntar('¿Por qué falta caja?'),/75 días/);
  assert.match(preguntar('avance de instalación eléctrica'),/28 %/);
  assert.match(preguntar('porcelanato'),/550/);
  assert.match(respuesta(escuela,[],caso('colegio'),'avance'),/35 %/);
  assert.doesNotMatch(respuesta(obras[2],[],null,'riesgos'),/314/);
});

test('La consulta envía el identificador de la obra y presenta la serie calculada',async t=>{
  const {consultarObra}=await import('../pantalla/mockup/obras.js');
  t.mock.method(globalThis,'fetch',async (ruta,op)=>{
    assert.equal(ruta,'/v1/mensajes');
    assert.equal(op.headers['X-Bunker-Pantalla'],'1');
    assert.deepEqual(JSON.parse(op.body),{texto:'¿Y si paramos?',obra_id:'edificio'});
    return {ok:true,json:async()=>({texto:'Resultado',tarjeta:{datos:{meses:[{mes:'2027-03-01',despues_clp:-500}]}}})};
  });
  assert.match(await consultarObra(edificio,'¿Y si paramos?'),/Resultado.*2027-03.*500/);
});

test('El gráfico compara los tres flujos y rechaza fechas no válidas',async()=>{
  const {flujoAlba}=await import('../pantalla/mockup/flujo-alba.js');
  const meses=['2026-12-01','2027-01-01'].map(mes=>({mes,antes_clp:420000000,despues_clp:-345100000,solucion_clp:160000000}));
  const html=flujoAlba({meses,propuesta:{pago_dias:45}});
  assert.equal(html.match(/<polyline/g).length,3);
  assert.match(html,/-345,1/);
  assert.match(html,/45 días/);
  meses[0].mes='<img src=x>';
  assert.equal(flujoAlba({meses}),'');
});
