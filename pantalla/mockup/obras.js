import {flujoAlba} from './flujo-alba.js';
import {activarVotos, valoracion} from './valoracion.js';
import {escenario, fases, preguntas} from './fases.js';
import {maqueta} from './maqueta.js';

const grados = {critica:'Crítico',media:'Medio',baja:'Bajo',normal:'En control'};
const chip = (s='normal') => `<span class="grado ${s}">${grados[s]}</span>`;
export const zona = o => `Obra · ${fases[o.etapa]} · ${o.comuna || 'Comuna sin informar'}`;
const hilos = new Map(), borradores = new Map();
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
export function detalle(o,riesgos,c,porque,mm,total=riesgos.length,historial=riesgos) {
  const [parte,real,plan]=indicador(o);
  const demo=escenario(o);
  const atraso=o.id==='colegio'?'57 días':historial.find(a=>a.efecto_caja?.dias_atraso_max && o.partidas.some(p=>p.critica && a.id.includes('/'+p.id+'/')))?.efecto_caja;
  const dias=typeof atraso==='string'?atraso:atraso?`${atraso.dias_atraso_min}–${atraso.dias_atraso_max} días · partida crítica`:'Sin estimación';
  const eventos=historial.flatMap(a=>[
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
    ${o.partidas.length?`<label class="seleccion-partida">Partida del modelo
      <select id="partida-obra"><option value="">Vista general</option>${o.partidas.map(p=>`<option value="${p.id}">${p.nombre}</option>`).join('')}</select>
      </label><p id="alerta-partida" role="status"></p>`:''}
    <div class="leyenda">🟢 Ejecutado　🟠 En curso　🔴 Con riesgo　🔵 Proyectado</div>
    <div class="datos-obra"><span>Avance<b>${real==null?'—':real+' %'}</b></span><span>Plan<b>${plan==null?'—':plan+' %'}</b></span><span>Atraso<b>${dias}</b></span></div></section>
    </section><section class="informe-obra"><h2>Prioridades de hoy</h2>
    <a class="ver-pendientes" href="#/obras/${o.id}/riesgos">Ver decisiones (${total}) →</a>
    ${riesgos.map(a=>`<article><div>${chip(a.severidad)} <b>${a.titulo}</b><details><summary>Ver respaldo</summary><p>${motivo(o,a,c)}</p>${porque(a)}</details>
    ${a.impacto_clp?`<b>${mm(a.impacto_clp)}</b>`:''}</div>
    <div class="propuesta"><small>Solución propuesta</small>${a.accion_recomendada}
    <a href="#/obras/${o.id}/riesgos/${encodeURIComponent(a.id)}">Revisar decisión →</a></div></article>`).join('')||'<p>Sin decisiones pendientes en este corte.</p>'}</section>
    <section class="hist-obra"><h2>Histórico</h2><ul>${eventos.map(([f,t,s])=>`<li class="${s}"><b>${f}</b><br>${t}</li>`).join('')||'<li>Sin eventos registrados</li>'}</ul></section>
`}
    ${chat(o,'situacion')}</div>`;
}

export function chat(o,tab) {
  const opciones = o.simulada ? preguntas[o.etapa] : {
    caja: o.id==='mirador'?['Margen de la oferta','Contrastar factura']:['Peor saldo','Plazo de pago','Retenciones'],
    planificacion:['Avance real','Atrasos','Ruta crítica'],
    riesgos:['Decisiones pendientes','Impacto','Solución'],
  }[tab] || preguntas[o.etapa];
  return `<section class="chat-obra"><h2>Alba · ${o.nombre}</h2>
    <aside data-exposicion role="status"></aside>
    <div role="log" aria-label="Conversación de la obra"></div>
    <div class="rapidas-obra">${opciones.map(t=>`<button type="button">${t}</button>`).join('')}</div>
    <form><input required maxlength="500" aria-label="Pregunta sobre la obra" placeholder="Pregunta en T${o.etapa+1}"><button>Enviar</button></form></section>`;
}

const pesos=n=>'$'+Math.abs(n).toLocaleString('es-CL');
const normalizar=t=>t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
function consultar(o,q,c,riesgos) {
  if (o.simulada || /cemento|sacos|factura/.test(q)) return;
  if (/presupuesto total|gasto total|presupuesto de (la )?obra/.test(q) && o.id!=='mirador') return 'No hay un presupuesto total validado para '+o.nombre+'. El ejemplo de cemento sólo cubre esa partida.';
  if (/pendientes|decisiones/.test(q)) return riesgos.length ? 'Pendientes en '+o.nombre+': '+riesgos.map(a=>a.titulo).join(' · ') : 'No quedan decisiones pendientes en '+o.nombre+'.';
  if (o.id==='mirador' && /oferta|margen|presup|costo|precio|excavacion|acero/.test(q)) return c.detalle;
  if (/retencion|retenido|estado de pago/.test(q)) {
    const pagos=o.contrato?.estados_de_pago;
    if(!pagos?.length) return 'No hay estados de pago cargados para '+o.nombre+'.';
    return 'Estados de pago · '+pagos.map(p=>p.nombre+' con '+pesos(p.retenido_clp)+' retenidos y '+pesos(p.pagado_clp)+' pagados').join('. ')+'.';
  }
  if (/plazo de pago|dias.*pag|pagan/.test(q)) return o.pago ?
    'Aviso de pago · '+o.pago.dias_avisados+' días frente a '+o.pago.dias_pactados+' pactados.' : 'Falta el plazo de pago de '+o.nombre+'.';
  if (/peor saldo|saldo minimo|peor mes|flujo de caja/.test(q)) {
    if(!o.meta) return 'Falta la proyección de caja de '+o.nombre+'.';
    const m=o.meta;
    return 'Proyección de caja · '+(m.peor_saldo_clp<0?'Faltan ':'Saldo de ')+pesos(m.peor_saldo_clp)+' en '+m.peor_mes.slice(0,7)+'. Plazo de pago de '+o.pago.dias_avisados+' días.';
  }
  if(/atras|ruta critica|demora/.test(q) && !/avance/.test(q)) {
    if(o.id==='colegio') return c.detalle;
    const lista=riesgos.filter(a=>a.agente==='planificacion' && (!q.includes('critica') || o.partidas.some(p=>p.critica && a.id.includes('/'+p.id+'/'))));
    return lista.length ? lista.map(a=>a.titulo).join('. ') : 'No hay atrasos de ese tipo registrados en '+o.nombre+'.';
  }
  const material=o.materiales?.find(m=>q.includes(normalizar(m.nombre)));
  if(material){
    const usado=material.despachado-material.en_bodega, previsto=Math.round(material.avance*material.presupuesto_total);
    return material.nombre+' · '+usado+' '+material.unidad+' utilizados frente a '+previsto+' previstos. Diferencia de '+(usado-previsto)+' '+material.unidad+'. En bodega quedan '+material.en_bodega+' '+material.unidad+'.';
  }
}

export function respuesta(o,riesgos,c,texto) {
  const q=texto.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
  const dato=consultar(o,q,c,riesgos);
  if(dato) return dato;
  const local=escenario(o).responder(q);
  if(local) return o.etapa===2 ? local : 'Ejemplo de cemento · '+local;
  if(/macro|tasa|acero/.test(q)) return macro(o);
  if(/avance|plan|porcentaje/.test(q)){
    const partida=o.partidas.find(p=>q.includes(normalizar(p.nombre.split(',')[0])) || q.includes(p.id.replaceAll('_',' ')));
    if(partida) return `${partida.nombre} al ${partida.avance_pct} %. El plan marca ${partida.avance_programado_pct} %.`;
    const [p,r,m]=indicador(o);
    return r==null?'En oferta, sin avance físico.':`${p} al ${r} %. El plan marca ${m} %.`;
  }
  const palabras=q.split(/\W+/).filter(w=>w.length>3 && !['obra','riesgo','como','para','esta','tiene'].includes(w));
  const a=riesgos.find(a=>palabras.some(w=>(a.titulo+' '+a.agente+' '+a.partida).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').includes(w)));
  if(!a && !/riesgo|decision|solucion|propon|hacer|paso|por que|recom|atras|impacto/.test(q)) return 'Puedo explicar riesgos, avance, impacto macro y soluciones de '+o.nombre+'.';
  const r=a || riesgos[0];
  return r?[r.titulo,motivo(o,r,c),r.accion_recomendada].join(' '):'Sin alertas en este corte.';
}
export async function consultarObra(o,texto,mostrar) {
  const r=await fetch('/v1/mensajes',{
    method:'POST', headers:{'Content-Type':'application/json','X-Bunker-Pantalla':'1'},
    body:JSON.stringify({texto,obra_id:o.id}), signal:AbortSignal.timeout(61000)
  });
  if(!r.ok) throw new Error('Consulta fallida');
  const mensaje=await r.json();
  if(typeof mensaje.texto!=='string' || !mensaje.texto.trim()) throw new Error('Respuesta incompleta');
  const grafico=mostrar && flujoAlba(mensaje.tarjeta?.datos);
  if(grafico){
    mostrar(grafico);
    return mensaje.texto;
  }
  const serie=mensaje.tarjeta?.datos?.meses;
  const pesos=n=>(n<0?'−':'')+Math.abs(n).toLocaleString('es-CL',{style:'currency',currency:'CLP'});
  return mensaje.texto + (Array.isArray(serie) && serie.length && serie.every(m=>Number.isFinite(m.despues_clp))
    ? ' Saldos proyectados por mes · '+serie.map(m=>m.mes.slice(0,7)+' '+pesos(m.despues_clp)).join(' · ') : '');
}

// La consulta pertenece al hilo, aunque el usuario cambie de pestaña.
const pendientes=new Map();
export function conectar(o,riesgos,c,decisiones={}) {
  const panel=document.querySelector('.panel-obra');
  const log=panel.querySelector('[role=log]'), form=panel.querySelector('form');
  const clave=o.id+'/'+o.etapa;
  form.elements[0].value=borradores.get(clave)||'';
  form.oninput=()=>borradores.set(clave,form.elements[0].value);
  const hilo=hilos.get(clave)||[[false,fases[o.etapa]+' · '+(o.etapa===1 && !o.simulada?'Consulta el avance o los riesgos.':escenario(o).resumen)]];
  hilos.set(clave,hilo);
  for(const b of panel.querySelectorAll('.rapidas-obra button')) b.onclick=()=>{
    form.elements[0].value=b.textContent;
    form.requestSubmit();
  };
  activarVotos(log);
  function burbuja([yo,t,grafico],i){
    const p=document.createElement('p');
    p.textContent=t;
    p.style.whiteSpace='pre-line';
    if(yo)p.className='yo';
    log.append(p);
    if(grafico) log.insertAdjacentHTML("beforeend",grafico);
    if(!yo && i!==undefined) p.insertAdjacentHTML('beforeend',valoracion('obra/'+clave,i));
    log.scrollTop=log.scrollHeight;
  }
  function pintarHilo(){
    log.replaceChildren();
    hilo.forEach(burbuja);
    const espera=pendientes.has(clave);
    form.setAttribute('aria-busy',String(espera));
    form.elements[1].disabled=espera;
    for(const b of panel.querySelectorAll('.rapidas-obra button')) b.disabled=espera;
    if(espera) burbuja([false,'Consultando a Alba…']);
  }
  pintarHilo();
  if(pendientes.has(clave)) pendientes.set(clave,pintarHilo);
  form.onsubmit=async e=>{
    e.preventDefault();
    const t=form.elements[0].value.trim();
    if(!t || pendientes.has(clave))return;
    hilo.push([true,t]);
    form.reset();
    borradores.delete(clave);
    const decisionesLocales=/pendientes|decisiones/i.test(t);
    const lista=decisionesLocales?riesgos.filter(a=>!decisiones[o.id+a.id]):riesgos;
    const ejemplo=o.simulada || !['edificio','edificio-norte','mall-poniente'].includes(o.id);
    if(ejemplo){
      hilo.push([false,'Datos de ejemplo · '+respuesta(o,lista,c,t)]);
      pintarHilo();
      return;
    }
    pendientes.set(clave,pintarHilo);
    pintarHilo();
    try {
      let grafico;
      const texto=await consultarObra(o,t,g=>grafico=g);
      hilo.push([false,texto,grafico]);
    } catch {
      hilo.push([false,'No pude consultar a Alba. No hay proyección verificada. Vuelve a intentarlo.']);
    } finally {
      const pintar=pendientes.get(clave);
      pendientes.delete(clave);
      pintar?.();
    }
  };
  const actualizar=()=>alertaMercado(panel,o.id).catch(()=>{
    const aviso=panel.querySelector('[data-exposicion]');
    if(aviso) aviso.textContent='Mercado no disponible. Puedes simular precios manualmente.';
  });
  let reloj;
  if(!o.simulada && ['edificio','edificio-norte','mall-poniente'].includes(o.id)){
    actualizar();
    reloj=setInterval(actualizar,3600000);
    reloj.unref?.();
  }
  document.querySelector('#exportar-obra')?.addEventListener('click',()=>window.print());
  const liberar=panel.querySelector('.volumen') ? visor(panel,o,c) : null;
  return ()=>{
    if(pendientes.get(clave)===pintarHilo) pendientes.set(clave,null);
    clearInterval(reloj);
    liberar?.();
  };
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
  const partida=panel.querySelector('#partida-obra');
  if(partida) partida.onchange=()=>{
    const p=o.partidas.find(x=>x.id===partida.value);
    const alerta=panel.querySelector('#alerta-partida');
    const avisos=p?o.avisos.filter(a=>a.id.includes('/'+p.id+'/')):[];
    alerta.textContent=p ? p.avance_pct+' % real · '+p.avance_programado_pct+' % programado. '+(avisos.map(a=>a.titulo).join('. ') || 'Sin alertas asociadas.') : '';
    pintar();
  };
  let escena,v,giro=0,zoom=1;
  function pintar(){
    const capa=escena?canvas:svg;
    capa.style.transform=`scale(${zoom})`;
    if(!escena){svg.innerHTML=imagen(o,c,giro);return;}
    escena.medir(canvas);
    escena.pintar({...v,foco:partida?.value || null,angulo:.46+giro},0,true);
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

// La señal se consulta fuera del hilo. Ningún titular se interpreta como precio.
export async function alertaMercado(panel,obra) {
  const aviso=panel.querySelector('[data-exposicion]');
  if(!aviso || !aviso.isConnected) return;
  const r=await fetch('/v1/exposicion?obra_id='+encodeURIComponent(obra),{
    headers:{'X-Bunker-Pantalla':'1'},signal:AbortSignal.timeout(20000)
  });
  if(!r.ok) throw Error('No se pudo verificar la exposición');
  const {brent,sucesos=[],sensibilidad:s}=await r.json();
  if(!aviso.isConnected) return;
  aviso.replaceChildren();
  if(!sucesos.length && !s?.impacto_clp) return;
  const texto=document.createElement('p');
  texto.textContent='Alba · Revisar compras pendientes. ';
  if(s && Number.isFinite(s.impacto_clp)){
    if(s.simulado) texto.textContent+='Piloto sintético de 48 partidas. ';
    texto.textContent+='Brent promedio mensual del Banco Central al '+brent.fecha+' de '+brent.valor+
      '. Frente a US$ '+s.brent_base+(s.ejemplo?' de ejemplo':' de referencia')+
      ', '+(s.impacto_clp<0?'ahorro':'sobrecosto')+' estimado de '+pesos(s.impacto_clp)+
      '. Confirma coberturas y cotizaciones. '+s.control;
  } else texto.textContent+='Sin impacto verificable en pesos.';
  aviso.append(texto);
  for(const suceso of sucesos){
    if(!suceso.url.startsWith('https://news.un.org/')) continue;
    const enlace=document.createElement('a');
    enlace.href=suceso.url;
    enlace.target='_blank';
    enlace.rel='noopener noreferrer';
    enlace.textContent='ONU · '+suceso.fecha.slice(0,10)+' · '+suceso.titulo;
    aviso.append(enlace,document.createElement('br'));
  }
  if(sucesos.length) aviso.append('La noticia es contexto. No atribuí el cambio de precio al titular.');
  if(s && Number.isFinite(brent.numero)){
    const boton=document.createElement('button');
    boton.textContent='Simular en Alba';
    boton.type='button';
    boton.onclick=()=>{
      const form=panel.querySelector('.chat-obra form');
      if(form.elements[0].value.trim() || form.getAttribute('aria-busy')==='true') return;
      form.elements[0].value='Brent a '+brent.numero;
      form.requestSubmit();
    };
    aviso.append(boton);
  }
}
