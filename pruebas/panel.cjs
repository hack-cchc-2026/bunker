// Desde pantalla/ con jsdom 31 en NODE_PATH. No requiere red, navegador ni servidor.
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const errores = [];
const $ = s => document.querySelector(s);
const todos = s => [...document.querySelectorAll(s)];
const cargar = f => import(process.cwd() + '/' + f + '.js');
function pagina(nombre, ruta) {
  const w = new JSDOM(fs.readFileSync(nombre+'.html','utf8'), {url:'http://localhost/'+ruta,pretendToBeVisual:true}).window;
  w.addEventListener('error', e => errores.push(e.error.message));
  for (const k of ['window','document','location','history','localStorage','Event','innerWidth','innerHeight','self','top','parent','scrollY','sessionStorage']) global[k]=w[k];
  for (const k of ['addEventListener','dispatchEvent','requestAnimationFrame','cancelAnimationFrame','getComputedStyle']) global[k]=w[k].bind(w);
  global.matchMedia = () => ({matches:false,addEventListener(){}});
  global.ResizeObserver=class {observe(){} disconnect(){}};
  global.fetch=async()=>{throw new Error("Sin WebGL en prueba DOM")};
  global.scrollTo = w.HTMLElement.prototype.scrollIntoView = () => {};
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
  w.HTMLDialogElement.prototype.close=function(){this.open=false};
  return w;
}
async function panel() {
  const w = pagina('mockup/index','mockup/index.html#/obras');
  const rutas = new Set(['#/obras','#/general','#/macroeconomia','#/integraciones','#/reporte','#/agentes','#/']);
  if (fs.existsSync('mockup/home.js')) rutas.add('#/inicio');
  await cargar('mockup/mockup');
  function ir(hash) {
    history.replaceState(null,'',hash);
    dispatchEvent(new w.HashChangeEvent('hashchange'));
    assert.deepEqual(errores,[],hash+' '+errores);
    return $('#vista').textContent;
  }
  const tabs = new Set();
  for (const ruta of rutas) {
    assert.doesNotMatch(ir(ruta),/No encontramos esta página|undefined|NaN|Infinity/,ruta);
    if (ruta === '#/general') assert.match($('#vista').textContent,/3 de 5 obras/);
    const ids=todos('[id]').map(x=>x.id);
    assert.equal(ids.length,new Set(ids).size,ruta);
    for (const a of todos('#vista a[href^="#/"],#menu a[href^="#/"]')) rutas.add(a.hash);
    for (const a of todos('.pestanas a')) tabs.add(a.hash.replace(/\/T[123]$/,''));
  }
  assert.equal(tabs.size,20);
  for(const id of ['mirador','colegio','edificio','edificio-norte','mall-poniente']){
    for (const fase of ['T1','T2','T3']) {
      for (const tab of ['situacion','caja','planificacion','riesgos']) {
        const ruta='#/obras/'+id+'/'+tab+'/'+fase;
        assert.doesNotMatch(ir(ruta),/No encontramos esta página|undefined|NaN|Infinity/,ruta);
        assert.deepEqual(todos('.pestanas a').map(a=>a.textContent.split(' ')[0]),['Resumen','Finanzas','Planificación','Decisiones']);
        assert.equal(todos('.pestanas a[aria-current]').length,1);
        assert.deepEqual(todos('#fase-obra button').map(b=>b.textContent),['T1','T2','T3']);
        assert.deepEqual(todos('#fase-obra [aria-pressed=true]').map(b=>b.dataset.fase),[fase]);
        assert.equal(todos('.chat-obra form').length,1);
      }
    }
  }
  ir('#/obras/edificio');
  $('#partida-obra').value='instalacion_electrica';
  $('#partida-obra').dispatchEvent(new w.Event('change'));
  assert.match($('#alerta-partida').textContent,/28 % real/);
  // Respuestas distintas al ejemplo estático para detectar si la ficha deja de consultar al servidor.
  const sinRed=global.fetch;
  const respuestas=new Map([['porcelanato','Porcelanato: 551 m²'],['Peor saldo','−$314.900.005'],
    ['Plazo de pago','74 días'],['cemento sube 20%','Aumento de $5.400.006']]);
  global.fetch=async (ruta, op)=>{
    if(ruta!=='/v1/mensajes') return sinRed(ruta,op);
    const {obra_id,texto}=JSON.parse(op.body);
    assert.equal(obra_id,'edificio');
    return {ok:true,json:async()=>({texto:respuestas.get(texto)})};
  };
  await preguntar('porcelanato',/551/);
  $('.chat-obra input').value='Mi borrador';
  $('.chat-obra input').dispatchEvent(new w.Event('input',{bubbles:true}));
  ir('#/obras/edificio/caja');
  assert.equal($('.chat-obra input').value,'Mi borrador');
  assert.match($('.chat-obra [role=log]').textContent,/551/);
  await preguntar('Peor saldo',/314.900.005/);
  await preguntar('Plazo de pago',/74 días/);
  ir('#/obras/colegio/caja');
  assert.doesNotMatch($('.chat-obra [role=log]').textContent,/314.900.000/);
  await preguntar('Peor saldo',/Falta la proyección/);
  ir('#/obras/edificio/desviaciones');
  assert.equal($('.pestanas [aria-current]').textContent,'Planificación');
  ir('#/obras/edificio/etapa');
  assert.equal($('.pestanas [aria-current]').textContent,'Resumen');
  ir('#/inicio');
  assert.equal($('.hm-cierre').hash,'#/obras/edificio-norte/situacion/T3');
  assert.equal($('.hm-btn').textContent,'Ver reporte');
  assert.equal(todos('.hm-obra small').length,5);
  async function preguntar(t,resultado) {
    const f=$('.chat-obra form');
    f.elements[0].value=t;
    f.requestSubmit();
    await new Promise(resolve=>setImmediate(resolve));
    assert.match($('.chat-obra [role=log]').lastChild.textContent,resultado);
  }
  ir('#/obras/edificio/situacion/T1');
  await preguntar('cemento sube 20%',/6.000.000/);
  await preguntar('800 sacos a $5.200',/4.160.000/);
  await preguntar('factura',/50.000/);
  ir('#/obras/edificio/situacion/T2');
  await preguntar('cemento sube 20%',/5.400.006/);
  global.fetch=sinRed;
  assert.doesNotMatch($('.chat-obra').textContent,/4.160.000/);
  ir('#/obras/edificio-norte/situacion/T3');
  await preguntar('cemento sube 20%',/postobra/);
  await preguntar('cuotas',/6.000.000/);
  await preguntar('multas',/30.000/);
  await preguntar('flujo',/5 días/);
  ir('#/obras/edificio/situacion/T3');
  assert.doesNotMatch($('.chat-obra').textContent,/30.000/);
  await preguntar('multas',/60.000/);
  ir('#/obras/mirador/situacion/T3');
  $('.rapidas-obra button:last-child').click();
  assert.match($('.chat-obra [role=log]').lastChild.textContent,/Sin multa/);
  ir('#/obras/edificio/situacion/T1');
  assert.match($('.chat-obra').textContent,/4.160.000/);
  assert.equal($('#fase-obra [aria-pressed=true]').textContent,'T1');
  const cambio = new Promise(resolve=>w.addEventListener('hashchange',resolve,{once:true}));
  $('#fase-obra [data-fase=T3]').click();
  assert.equal(location.hash,'#/obras/edificio/situacion/T3');
  await cambio;
  assert.equal($('#fase-obra [aria-pressed=true]').textContent,'T3');
  assert.equal(document.activeElement.dataset.fase,'T3');
  for (const ruta of ['#/obras/%','#/obras/constructor','#/obras/edificio/mal','#/no-existe']) assert.match(ir(ruta),/No encontramos/);
  ir('#/general');
  const grafico=$('.grafico');
  grafico.dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
  assert.equal(grafico.dataset.i,'0');
  grafico.getBoundingClientRect=()=>({width:500,left:0});
  for(const clientX of [100,300,500]) grafico.dispatchEvent(new w.MouseEvent('pointermove',{clientX,bubbles:true}));
  await new Promise(requestAnimationFrame);
  assert.equal(grafico.dataset.i,'11');
  global.top={};
  global.parent={postMessage(){}};
  ir('#/general');
  assert.match($('.nota-demo').textContent,/Datos de ejemplo/);
  ir('#/agentes');
  assert(!$('.oficina-agentes'));
  global.top=global.parent=w;
  ir('#/agentes');
  assert.equal($('.oficina-agentes').getAttribute('src'),'../agentes.html?modo=muestra');
  ir('#/agentes/caja');
  assert.equal($('.volver').hash,'#/agentes');
  ir('#/integraciones');
  $('[data-app]').click();
  assert($('#dialogo').open);
  $('[data-cerrar]').click();
  assert(!$('#dialogo').open);
  ir('#/');
  $('[data-decidir]').click();
  const {leerDecisiones}=await cargar('mockup/decisiones');
  assert.equal(leerDecisiones().length,1);
  $('[data-deshacer]').click();
  assert.deepEqual(leerDecisiones(),[]);
  $('.saltar').click();
  assert.equal(document.activeElement.id,'vista');
  assert.deepEqual(errores,[]);
  console.log(rutas.size,'rutas y',tabs.size,'pestañas de obra, diálogo, decisión y deshacer');
}
async function barra() {
  const w=pagina('alba-nueva','home#/obras');
  await cargar('barra');
  assert.equal($('#barra [aria-current]').dataset.seccion,'obras');
  const m=$('iframe');
  m.contentWindow.location.hash='#/obras/edificio/caja';
  dispatchEvent(new w.MessageEvent('message',{origin:location.origin,source:m.contentWindow,data:{seccionCartera:m.contentWindow.location.hash}}));
  assert(m.dataset.url.endsWith('#/obras/edificio/caja'));
  assert.equal(location.hash,'#/obras/edificio/caja');
  const registroDemo=[{obra:'edificio',id:'pago/salida',estado:'Aprobado',titulo:'Ejemplo'}];
  dispatchEvent(new w.MessageEvent('message',{origin:location.origin,source:m.contentWindow,data:{registroDemo}}));
  assert.equal($('.registro-demo a').hash,'#/obras/edificio/riesgos/pago%2Fsalida');
  history.replaceState(null,'','#/obras/edificio-norte/situacion/T3');
  dispatchEvent(new w.PopStateEvent('popstate'));
  assert(m.dataset.url.endsWith('#/obras/edificio-norte/situacion/T3'));
  $('#barra [data-seccion=obras]').click();
  assert(m.dataset.url.endsWith('#/obras'));
  for (const ruta of ['#/agentes/caja', '#/agentes']) {
    m.contentWindow.location.hash=ruta;
    dispatchEvent(new w.MessageEvent('message',{origin:location.origin,source:m.contentWindow,data:{seccionCartera:ruta}}));
    assert.equal(location.hash,ruta);
    assert.equal($('#barra [aria-current]').dataset.seccion,'agentes');
    assert.equal(m.hidden,ruta==='#/agentes');
  }
  assert($('iframe:not([hidden])').src.endsWith('/agentes.html?ver=ultima'));
  history.replaceState(null,'','#/agentes/caja');
  dispatchEvent(new w.PopStateEvent('popstate'));
  assert(!m.hidden && m.dataset.url.endsWith('#/agentes/caja'));
  $('#barras').click();
  document.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape'}));
  assert.equal($('#barras').getAttribute('aria-expanded'),'false');
  for(const a of todos('#barra a')) {
    a.click();
    assert.equal($('#barra [aria-current]'),a);
    assert.equal(todos('iframe:not([hidden])').length,a.dataset.seccion ? 1 : 0);
  }
  assert.deepEqual(errores,[]);
  $('#barra [data-seccion=presupuesto]').click();
  const marco=$('iframe:not([hidden])');
  assert(marco.src.endsWith('/presupuesto.html'));
  const consulta={consultaPresupuesto:'Revisa el presupuesto de Acero'};
  dispatchEvent(new w.MessageEvent('message',{origin:location.origin,source:marco.contentWindow,data:consulta}));
  assert.equal($('#texto').value,consulta.consultaPresupuesto);
  assert.equal($('#barra [aria-current]').dataset.seccion,'');
  console.log(todos('#barra a').length,'secciones y menú con Escape');
}
async function ajustes() {
  pagina('ajustes','ajustes.html');
  let leer, n=0, fallo=false;
  global.setInterval = f => {leer=f};
  global.fetch=async (_,op)=>{n++;return {ok:!fallo,json:async()=>op.body?JSON.parse(op.body):{activo:true,hora:'08:00'}}};
  const esperar=()=>new Promise(r=>setImmediate(r));
  await cargar('ajustes');
  await esperar();
  assert.equal($('#hora').value,'08:00');
  Object.defineProperty(window,'frameElement',{value:{hidden:true}});
  await leer();
  assert.equal(n,1);
  window.frameElement.hidden=false;
  await Promise.all([leer(),leer()]);
  assert.equal(n,2);
  $('#activo').click();
  await esperar();
  assert($('#hora').disabled);
  fallo=true;
  $('#activo').click();
  await esperar();
  assert(!$('#activo').checked);
  assert.match($('#estado').textContent,/No pudimos/);
  assert.deepEqual(errores,[]);
  console.log('Ajustes, pausa, concurrencia y recuperación de error');
}
async function alba(ejemplo) {
  const w=pagina('alba-nueva','home?ejemplo='+ejemplo);
  document.fonts={addEventListener(){}};
  global.ResizeObserver=class {observe(){}};
  w.HTMLElement.prototype.scrollTo=()=>{};
  w.HTMLElement.prototype.animate=()=>{};
  global.fetch=async f=>({ok:true,json:()=>{
    const datos=JSON.parse(fs.readFileSync(f,'utf8'));
    if(ejemplo==='proactivo') {
      const m=datos.todos.mensajes[0];
      m.tarjeta.novedades=[{texto:'Acordar un calendario de pago'},
        {obra:'Otra obra',titulo:'Plazo vencido',motivo:'Entrega pendiente',texto:'Revisar <contrato>',para:'Jefe de obra'}];
      datos.proactivo={...datos.todos,mensajes:[m]};
    }
    return datos;
  }});
  await cargar('gerente');
  await new Promise(r=>setImmediate(r));
  assert.deepEqual(errores,[]);
  if(ejemplo==='proactivo'){
    const hilo=$('#hilo');
    assert.match(hilo.textContent,/Acordar un calendario de pago/);
    assert.match(hilo.textContent,/Otras alertas nuevas \(1\)/);
    assert.match(hilo.textContent,/Revisar <contrato>/);
    assert.equal(hilo.querySelector('contrato'),null);
    assert.equal(hilo.querySelector('[data-decir="Sí"]'),null);
  }
  const titulo=$('#titular').textContent;
  if (ejemplo==='error') {
    assert.match(titulo,/No pudimos/);
    assert.equal($('#campana b').textContent,'!');
  }
  else if (ejemplo==='vacio') assert.match(titulo,/Todavía/);
  else assert($('#obras li'));
  assert.doesNotMatch(document.body.textContent,/undefined|NaN/);
  console.log(ejemplo,titulo);
}
// El modo oficina requiere @napi-rs/canvas 1.2.1 para probar los dos lienzos.
async function oficina() {
  const w=pagina('agentes','agentes.html?modo=muestra');
  const {createCanvas,Image}=require('@napi-rs/canvas');
  Object.assign(global,{Image,MutationObserver:w.MutationObserver,location:w.location});
  const factory=document.createElement.bind(document);
  document.createElement=(k,...rest)=>k==='canvas'?createCanvas(1,1):factory(k,...rest);
  document.fonts={ready:Promise.resolve()};
  const lienzos=[];
  for(const el of todos('canvas')){
   const c=createCanvas(920,680);
   const div=el.parentElement;
   Object.defineProperties(div,{clientWidth:{value:920},clientHeight:{value:680}});
   el.getContext=()=>c.getContext('2d');
   lienzos.push(c);
  }
  global.fetch=async f=>{assert.equal(f,'agentes-economia.json');return {json:async()=>JSON.parse(fs.readFileSync(f))}};
  const cuadros=[];global.requestAnimationFrame=f=>cuadros.push(f);
  await cargar('agentes');
   assert(!$('#carga'));
   assert(!$('#red-agentes') && !$('#alternar-red'));
   assert.equal(todos('.etq').length,17);
   console.log(document.body.dataset.lista, todos('.etq').length, 'puestos');
   for (const f of cuadros.splice(0)) f(performance.now()+20);
   $("#sala-obra .puerta").click();
   await new Promise(r=>setTimeout(r,230));
   for (const f of cuadros.splice(0)) f(performance.now()+40);
   assert.equal($("#oficina").dataset.sala,"economia");
   for(const c of lienzos) assert(c.toBuffer('image/png').length>20000);
}
const prueba = process.argv[2]==='oficina' ? oficina() : process.argv[2] ? alba(process.argv[2]) : panel().then(barra).then(ajustes);
prueba.then(()=>process.exit(0),e=>{console.error(e);process.exit(1)});
