// NODE_PATH=.../node_modules node pruebas/chat-navegacion.cjs
const {JSDOM}=require('jsdom');
const assert=require('node:assert/strict');
const {window:w}=new JSDOM('<main></main>');
global.document=w.document;
const envios=[];
global.fetch=(ruta,op)=>new Promise(resolve=>{
  if(ruta.startsWith('/v1/exposicion?')) return resolve({ok:true,json:async()=>({
    sucesos:[{titulo:'<img onerror=fallar()>',fecha:'2026-12-20',url:'https://news.un.org/es/test'}],
    brent:{numero:120,valor:'US$ 120',fecha:'2026-11-30'},
    sensibilidad:{impacto_clp:29720413,ejemplo:true,simulado:true,brent_base:95.66,control:'Verificar compras'}
  })});
  assert.equal(ruta,'/v1/mensajes');
  envios.push({datos:JSON.parse(op.body),resolve});
});
const $=s=>document.querySelector(s);
const pausa=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
  const {conectar,chat}=await import('../pantalla/mockup/obras.js');
  const {default:D}=await import('../pantalla/mockup/datos.js');
  const {CASOS}=await import('../pantalla/mockup/casos.js');
  let salir;
  function abrir(id,tab='caja',etapa=1){
    salir?.();
    const o={...D.obras[id],id,etapa,simulada:etapa!==1};
    $('main').innerHTML='<div class="panel-obra">'+chat(o,tab)+'</div>';
    salir=conectar(o,o.avisos,CASOS.find(c=>c.id===id));
  }
  function enviar(t){
    $('input').value=t;
    $('input').dispatchEvent(new w.Event('input',{bubbles:true}));
    $('form').requestSubmit();
  }
  abrir('edificio');
  enviar('¿Qué pasa con 15 días de atraso y 10 millones extra?');
  assert.equal(envios[0].datos.obra_id,'edificio');
  abrir('edificio-norte');
  assert.doesNotMatch($('[role=log]').textContent,/15 días/);
  enviar('¿Qué ocurre con 3 días de paro?');
  assert.equal(envios[1].datos.obra_id,'edificio-norte');
  abrir('edificio','planificacion');
  assert.ok($('form button').disabled);
  enviar('Segundo mensaje');
  assert.equal(envios.length,2);
  envios[1].resolve({ok:false});
  envios[0].resolve({ok:true,json:async()=>({texto:'Respuesta T3',tarjeta:{datos:{meses:[{mes:'2027-01-01',despues_clp:-21000000}]}}})});
  await pausa();
  assert.match($('[role=log]').textContent,/Respuesta T3.*−\$21\.000\.000/);
  assert.doesNotMatch($('[role=log]').textContent,/Consultando|No pude/);
  assert.ok(!$('form button').disabled);
  abrir('edificio-norte');
  assert.match($('[role=log]').textContent,/No pude/);
  assert.doesNotMatch($('[role=log]').textContent,/Respuesta T3/);
  abrir('edificio','caja',0);
  enviar('Cemento sube 20%');
  assert.doesNotMatch($('[role=log]').textContent,/Respuesta T3/);
  abrir('edificio');
  assert.equal($('input').value,'Segundo mensaje');
  enviar('Plazo de pago');
  assert.equal(envios.length,3);
  assert.equal(envios[2].datos.texto,'Plazo de pago');
  envios[2].resolve({ok:true,json:async()=>({texto:'Plazo actualizado a 52 días'})});
  await pausa();
  assert.match($('[role=log]').textContent,/52 días/);
  assert.match($('[data-exposicion]').textContent,/29.720.413/);
  assert.equal($('[data-exposicion] img'),null);
  $('[data-exposicion] button').click();
  assert.equal(envios[3].datos.texto,'Brent a 120');
  salir();
  console.log('OK: consultas simultáneas, navegación, fase, borrador, error y proyección.');
})().catch(e=>{console.error(e);process.exitCode=1});
