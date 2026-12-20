import {activarVotos, valoracion} from './valoracion.js';
import {escenario, fases, preguntas} from './fases.js';
import {maqueta} from './maqueta.js';

const grados = {critica:'Crítico',media:'Medio',baja:'Bajo',normal:'En control'};
const chip = (s='normal') => `<span class="grado ${s}">${grados[s]}</span>`;
export const zona = o => `Obra · ${fases[o.etapa]} · ${o.comuna || 'Comuna sin informar'}`;
const hilos = new Map();
const macro = o => ({
  mirador:'El alza del acero encarece la oferta. Falta aislar su efecto en pesos.',
  edificio:'La tasa de financiamiento afecta el costo de cubrir el déficit de caja.'
}[o.id] || 'Sin efecto cuantificado en la proyección.');
export function indicador(o) {
  const p = o.partidas[0];
  if(o.id==='colegio') return ['Estructura',35,100];
  return p ? [p.nombre.split(',')[0],p.avance_pct,p.avance_programado_pct] : ['En oferta',null,null];
}
function progreso(o) {
  const [nombre,real,plan]=indicador(o);
  if(real==null) return 'En oferta · Sin avance físico';
  return `<div>${nombre} <b>${real} %</b> · Plan ${plan} %</div>
    <div class="medidor"><i style="width:${real}%"></i><u style="left:${plan}%"></u></div>`;
}
function imagen(o,c,g=0){
  const [,real,plan]=indicador(o);
  const altura=c?.altura??4;
  const meta=!o.simulada && real ? Math.min(8, Math.ceil(altura*plan/real)) : altura;
  const fase='T'+(o.etapa+1);
  const sombra=meta>altura ? `<g opacity=".32">${maqueta(fase,g,meta)}</g>` : '';
  return `<svg viewBox="0 0 400 300" aria-hidden="true">${sombra}${maqueta(fase,g,altura)}</svg>`;
}
export function cartera(lista,avisos,caso) {
  const orden=['critica','media','baja',undefined];
  const rango=o=>orden.indexOf(avisos(o)[0]?.severidad);
  return `<div class="cabeza"><h1>Obras</h1><small>${lista.length} obras · Mayor riesgo primero</small></div>
  <section class="cartera ${lista.length>4?'varias':''}">${lista.sort((a,b)=>rango(a)-rango(b)).map(o=>{
    const riesgos=avisos(o), c=caso(o.id);
    return `<a class="tarjeta-obra" href="#/obras/${o.id}"><div>${imagen(o,c)}</div>
    <section><small>${zona(o)}</small><h2>${o.nombre} ${chip(riesgos[0]?.severidad)}</h2>${progreso(o)}
    <ul>${riesgos.slice(0,3).map(a=>`<li class="${a.severidad}">${a.titulo}</li>`).join('')}</ul>
    ${riesgos.length>3?'Ver '+(riesgos.length-3)+' riesgos más':riesgos.length?'':'Sin alertas abiertas'}
    <div class="macro-obra"><b>Impacto macro</b> ${macro(o)}</div></section></a>`;
  }).join('')}</section>`;
}
function motivo(o,a,c) {
  if(c?.aviso===a.id) return c.detalle;
  const p=o.partidas.find(p=>a.id.includes('/'+p.id+'/'));
  if(p) return `${p.avance_pct} % ejecutado frente a ${p.avance_programado_pct} % previsto. ${p.critica?'Afecta la ruta crítica.':'Revisar holgura antes de mover la entrega.'}`;
  return ({
    contratos:a.id.includes('multa')?'La cláusula sigue sin validar. Un atraso podría activar la multa.':'El cobro vencido deja menos caja para pagar compromisos.',
    financiamiento:'El pago llega después de agotarse la caja disponible.',
    materiales:'El consumo excede lo presupuestado y puede obligar a comprar más.'
  })[a.agente] || a.evidencia[0]?.documento || '';
}
export function detalle(o,riesgos,c,porque,mm) {
  const [parte,real,plan]=indicador(o);
  const demo=escenario(o);
  const atraso=o.id==='colegio'?'57 días':riesgos.find(a=>a.efecto_caja?.dias_atraso_max)?.efecto_caja;
  const dias=typeof atraso==='string'?atraso:atraso?`${atraso.dias_atraso_min}–${atraso.dias_atraso_max} días · partida crítica`:'Sin estimación';
  const eventos=riesgos.flatMap(a=>[
    [a.fecha,a.titulo,a.severidad],[a.fecha_impacto,'Impacto previsto · '+a.titulo,a.severidad]
  ]).filter(x=>x[0]).sort((a,b)=>a[0].localeCompare(b[0]));
  if(!eventos.length && c) for(const [k,v] of c.evidencia || []) eventos.push(['19 dic 2026 · '+c.momento,k+' · '+v,'media']);
  return `<div class="panel-obra"><section class="visor-obra">
    <div class="volumen"><div class="respaldo">${imagen(o,c)}</div><canvas hidden></canvas>
    <div class="mandos">${['Girar','Acercar','Alejar','Ampliar o reducir'].map((t,i)=>`<button title="${t}" aria-label="${t}">${['⟲','+','−','⛶'][i]}</button>`).join('')}</div></div>
    ${o.simulada?`<section><small>Modelo referencial · ${fases[o.etapa]}</small></section></section>
    <section class="informe-obra"><h2>${fases[o.etapa]}</h2>
    <small>Escenario ficticio al 19 dic 2026 · Sin cambios en la cartera</small>
    <p>${demo.resumen}</p><p>${o.etapa===2?demo.flujo:'Revisa la cantidad y el precio por saco con Alba.'}</p></section>
    <section class="hist-obra"><h2>${o.etapa===2?'Calendario de pagos':'Modelo de cemento'}</h2>
    <ul>${demo.filas.map(([k,t])=>`<li><b>${k}</b><br>${t}</li>`).join('')}</ul></section>`:`
    <section><small>Modelo referencial · ${parte}</small>
    <div class="leyenda">🟢 Ejecutado　🟠 En curso　🔴 Con riesgo　🔵 Proyectado</div>
    <div class="datos-obra"><span>Avance<b>${real==null?'—':real+' %'}</b></span><span>Plan<b>${plan==null?'—':plan+' %'}</b></span><span>Atraso<b>${dias}</b></span></div></section>
    </section><section class="informe-obra"><h2>Reporte detallado y soluciones</h2><small>Generado por Alba · Corte del 19 dic 2026</small>
    ${riesgos.map(a=>`<article><div>${chip(a.severidad)} <b>${a.titulo}</b><p>${motivo(o,a,c)}</p>
    ${a.impacto_clp?`<b>${mm(a.impacto_clp)}</b>`:''}${porque(a)}</div>
    <div class="propuesta"><small>Solución propuesta</small>${a.accion_recomendada}
    <a href="#/obras/${o.id}/riesgos/${encodeURIComponent(a.id)}">Revisar decisión →</a></div></article>`).join('')||'<p>Sin riesgos detectados en este corte.</p>'}</section>
    <section class="hist-obra"><h2>Histórico</h2><ul>${eventos.map(([f,t,s])=>`<li class="${s}"><b>${f}</b><br>${t}</li>`).join('')||'<li>Sin eventos registrados</li>'}</ul></section>
`}
    <section class="chat-obra"><h2>Alba · ${o.nombre}</h2><div role="log"></div>
    <div class="rapidas-obra">${preguntas[o.etapa].map(t=>`<button type="button">${t}</button>`).join('')}</div>
    <form><input required maxlength="500" aria-label="Pregunta sobre la obra" placeholder="Pregunta en T${o.etapa+1}"><button>Enviar</button></form></section></div>`;
}

export function respuesta(o,riesgos,c,texto) {
  const q=texto.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
  const local=escenario(o).responder(q);
  if(local) return local;
  if(/macro|tasa|acero/.test(q)) return macro(o);
  if(/avance|plan|porcentaje/.test(q)){
    const partida=o.partidas.find(p=>p.id.split('_').some(w=>w.length>4 && q.includes(w)));
    if(partida) return `${partida.nombre} al ${partida.avance_pct} %. El plan marca ${partida.avance_programado_pct} %.`;
    const [p,r,m]=indicador(o);
    return r==null?'En oferta, sin avance físico.':`${p} al ${r} %. El plan marca ${m} %.`;
  }
  const palabras=q.split(/\W+/).filter(w=>w.length>3 && !['obra','riesgo','como','para','esta','tiene'].includes(w));
  const a=riesgos.find(a=>palabras.some(w=>(a.titulo+' '+a.agente+' '+a.partida).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').includes(w)));
  if(!a && !/riesgo|solucion|propon|hacer|paso|por que|recom|atras|impacto/.test(q)) return 'Puedo explicar riesgos, avance, impacto macro y soluciones de '+o.nombre+'.';
  const r=a || riesgos[0];
  return r?[r.titulo,motivo(o,r,c),r.accion_recomendada].join(' '):'Sin alertas en este corte.';
}
export function conectar(o,riesgos,c) {
  const panel=document.querySelector('.panel-obra');
  const log=panel.querySelector('[role=log]'), form=panel.querySelector('form');
  const clave=o.id+'/'+o.etapa;
  const hilo=hilos.get(clave)||[[false,fases[o.etapa]+' · '+(o.etapa===1 && !o.simulada?'Consulta el avance o los riesgos.':escenario(o).resumen)]];
  hilos.set(clave,hilo);
  for(const b of panel.querySelectorAll('.rapidas-obra button')) b.onclick=()=>{
    form.elements[0].value=b.textContent;
    form.requestSubmit();
  };
  activarVotos(log);
  function burbuja([yo,t],i){
    const p=document.createElement('p');
    p.textContent=t;
    if(yo)p.className='yo';
    log.append(p);
    if(!yo && i!==undefined) p.insertAdjacentHTML('beforeend',valoracion('obra/'+clave,i));
    log.scrollTop=log.scrollHeight;
  }
  hilo.forEach(burbuja);
  form.onsubmit=e=>{
    e.preventDefault();
    const t=form.elements[0].value.trim();
    if(!t)return;
    hilo.push([true,t],[false,respuesta(o,riesgos,c,t)]);
    hilo.slice(-2).forEach(burbuja);
    form.reset();
  };
  document.querySelector('#exportar-obra')?.addEventListener('click',()=>window.print());
  return visor(panel,o,c);
}

export function proyeccion(o,d) {
  const v={nivel:{},real:{},plan:{},frente:1,general:0};
  const corte=d.dias.find(x=>x.fecha===d.fechas.hoy);
  for(const {id,partida} of d.tareas){
    const p=o.partidas.find(x=>x.id===id);
    if(o.id==='mirador'){
      v.real[id]=0;
      v.plan[id]=1;
    }else if(o.id==='colegio'){
      v.real[id]=partida==='fundaciones'?1:partida==='estructura'?.35:0;
      v.plan[id]=['fundaciones','estructura'].includes(partida)?1:0;
    }else{
      v.real[id]=p?p.avance_pct/100:corte.sin_actuar.avance[id];
      v.plan[id]=p?p.avance_programado_pct/100:corte.plan[id];
    }
    v.nivel[id]=v.real[id]<v.plan[id]?2:v.real[id]>0 && v.real[id]<1?1:0;
  }
  return v;
}
function visor(panel,o,c) {
  const caja=panel.querySelector('.volumen'), canvas=caja.querySelector('canvas'), svg=caja.querySelector('.respaldo');
  let escena,v,giro=0,zoom=1;
  function pintar(){
    const capa=escena?canvas:svg;
    capa.style.transform=`scale(${zoom})`;
    if(!escena){svg.innerHTML=imagen(o,c,giro);return;}
    escena.medir(canvas);
    escena.pintar({...v,angulo:.46+giro},0,true);
  }
  function ampliar(){
    caja.classList.toggle('ampliado');
    pintar();
  }
  function salir(e){if(e.key==='Escape' && caja.classList.contains('ampliado')) ampliar();}
  document.addEventListener('keydown',salir);
  caja.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
    if(i===3)return ampliar();
    if(!i)giro+=Math.PI/6;
    else zoom=Math.min(2,Math.max(.6,zoom+(i===1?.2:-.2)));
    pintar();
  });
  const observador=new ResizeObserver(pintar);
  observador.observe(caja);
  if(!o.simulada){
    const colegio=o.id==='colegio';
    const archivo=colegio?'obra3d-datos-grilla-colegio.json':'obra3d-datos.json';
    Promise.all([import('../obra3d-escena.js'),fetch('../'+archivo).then(r=>r.json())]).then(([{crear},datos])=>{
      if(!panel.isConnected)return;
      const d=colegio?datos[75]:datos;
      v=proyeccion(o,d);
      escena=crear(canvas,d);
      canvas.hidden=false;
      pintar();
      svg.hidden=true;
    }).catch(()=>{
      escena?.liberar();
      escena=null;
      canvas.hidden=true;
      svg.hidden=false;
      panel.querySelector('.visor-obra small').textContent='Vista simplificada · Sin WebGL o sin modelo';
    });
  }
  return ()=>{
    document.removeEventListener('keydown',salir);
    observador.disconnect();
    escena?.liberar();
  };
}
