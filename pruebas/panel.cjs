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
    for (const a of todos('.pestanas a')) tabs.add(a.hash);
  }
  assert.equal(tabs.size,30);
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
  global.top=global.parent=w;
  ir('#/integraciones');
  $('[data-app]').click();
  assert($('#dialogo').open);
  $('[data-cerrar]').click();
  assert(!$('#dialogo').open);
  ir('#/');
  $('[data-decidir]').click();
  $('[data-deshacer]').click();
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
  dispatchEvent(new w.MessageEvent('message',{origin:location.origin,source:m.contentWindow,data:{rutaPanel:true}}));
  assert(m.dataset.url.endsWith('#/obras/edificio/caja'));
  $('#barra [data-seccion=obras]').click();
  assert(m.dataset.url.endsWith('#/obras'));
  $('#barras').click();
  document.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape'}));
  assert.equal($('#barras').getAttribute('aria-expanded'),'false');
  for(const a of todos('#barra a')) {
    a.click();
    assert.equal($('#barra [aria-current]'),a);
    assert.equal(todos('iframe:not([hidden])').length,a.dataset.seccion ? 1 : 0);
  }
  assert.deepEqual(errores,[]);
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
  global.fetch=async f=>({ok:true,json:()=>JSON.parse(fs.readFileSync(f,'utf8'))});
  await cargar('gerente');
  await new Promise(r=>setImmediate(r));
  assert.deepEqual(errores,[]);
  const titulo=$('#titular').textContent;
  if (ejemplo==='error') assert.match(titulo,/No pudimos/);
  else if (ejemplo==='vacio') assert.match(titulo,/Todavía/);
  else assert($('#obras li'));
  assert.doesNotMatch(document.body.textContent,/undefined|NaN/);
  console.log(ejemplo,titulo);
}
const prueba = process.argv[2] ? alba(process.argv[2]) : panel().then(barra).then(ajustes);
prueba.then(()=>process.exit(0),e=>{console.error(e);process.exit(1)});
