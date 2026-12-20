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
