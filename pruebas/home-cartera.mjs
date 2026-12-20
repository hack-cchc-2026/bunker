// Ejecutar con node --test pruebas/home-cartera.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {home} from '../pantalla/mockup/home.js';
import {CASOS} from '../pantalla/mockup/casos.js';
import D from '../pantalla/mockup/datos.js';
import {maqueta} from '../pantalla/mockup/maqueta.js';

const obras = Object.fromEntries(Object.entries(D.obras).map(([id, o]) => [
  id, {...o, id, etapa:1, color: id==='edificio'?'rojo':o.avisos.length?'amarillo':'verde'}
]));
for (const c of CASOS) obras[c.id] ??= {...c,color:'rojo',partidas:[],avisos:[]};
const inicio = decisiones => home(obras,CASOS,decisiones,c=>maqueta(c.etapa?'T2':'T1',0,c.altura));

test('Las cinco obras se ordenan por riesgo y las decisiones llevan al caso',()=>{
  const html=inicio({});
  assert.deepEqual([...html.matchAll(/hm-obra hm-(\w+)/g)].map(m=>m[1]),['rojo','rojo','rojo','amarillo','verde']);
  assert.equal(html.match(/viewBox="0 0 400 300"/g).length,5);
  assert.ok(!/Dólar|Brent|4\.820|312\/480/.test(html));   // sin cifras que no salgan de los casos
  for(const c of CASOS) assert.ok(html.includes('#/obras/'+c.id+'/riesgos/'+encodeURIComponent(c.aviso)));
  assert.ok(html.includes('href="#/reporte"'));
});
test('Las decisiones resueltas siguen en el resumen y salen de pendientes',()=>{
  const decisiones={};
  for(const [i,c] of CASOS.entries()){
    decisiones[c.id+c.aviso]='Aprobado';
    const html=inicio(decisiones);
    assert.ok(html.includes('Decisiones pendientes ('+(2-i)+')'));
    assert.ok(!html.includes('aria-label="Revisar '+c.nombre+'"'));
  }
  assert.ok(inicio(decisiones).includes('Ya revisaste'));
});
