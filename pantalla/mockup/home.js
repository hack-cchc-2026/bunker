// Resumen de la cartera de ejemplo. Los riesgos y las decisiones usan los casos de Obras.
const mercado = [
  ['Dólar observado','$948,30','▲ 1,2 % sem.',[921,925,930,928,936,941,948]],
  ['Tasa política monetaria','4,50 %','▼ 25 pb',[5.5,5.25,5,5,4.75,4.75,4.5]],
  ['Petróleo Brent','US$71,4','▼ 2,1 % sem.',[76,75,74.5,73,73.6,72.2,71.4]]
];
const indicadores = [
  ['Caja disponible','$4.820 MM','+3,4 % mensual'],
  ['Unidades vendidas','312/480','65 % de la cartera'],
  ['Desvío de costo','+4,1 %','vs. presupuesto']
];
const temas = {
  edificio:['Faltarán $314,9 MM en el peor mes','La inmobiliaria pagará a 75 días y la caja aguanta 56'],
  mirador:['La oferta deja una pérdida de $320 MM','El suelo exige excavar 6 metros en vez de 2'],
  colegio:['La entrega se proyecta 57 días tarde','La estructura lleva un 35 % y ya debía estar lista'],
  'mall-poniente':['Multa diaria de 0,05 % por confirmar','Instalación eléctrica con 6 a 22 días de atraso'],
  'edificio-norte':['Sin alertas abiertas','Obra gruesa un punto sobre el plan']
};
const estados = {rojo:['Crítico',0],amarillo:['Alto',1],verde:['En control',2]};
const destino = c => '#/obras/'+c.id+'/riesgos/'+encodeURIComponent(c.aviso);
function serie([nombre,valor,cambio,datos],i){
  const minimo=Math.min(...datos), rango=Math.max(...datos)-minimo || 1;
  const puntos=datos.map((v,j)=>[j*11+2,26-(v-minimo)*22/rango]);
  const [x,y]=puntos.at(-1);
  return `<div class="hm-card"><small>${nombre}</small><strong>${valor}</strong>
    <div class="hm-delta ${i?'baja':'sube'}">${cambio}
    <svg viewBox="0 0 72 30" aria-hidden="true"><polyline points="${puntos.join(' ')}" stroke="currentColor" stroke-width="1.8" fill="none"/><circle cx="${x}" cy="${y}" r="2.5" fill="currentColor"/></svg></div></div>`;
}
function avance(o){
  const p=o.id==='colegio'?{nombre:'Estructura',avance_pct:35,avance_programado_pct:100}:o.partidas[0];
  if(!p)return '<div class="hm-meta">En oferta · Sin avance físico</div>';
  return `<div class="hm-meta"><span>${p.nombre.split(',')[0]} <b>${p.avance_pct} %</b></span>Plan ${p.avance_programado_pct} %</div>
    <div class="hm-bar"><b style="width:${p.avance_pct}%"></b><i style="left:${p.avance_programado_pct}%"></i></div>`;
}
export function home(obras,casos,decisiones,dibujo) {
  const pendientes=casos.filter(c=>!decisiones[c.id+c.aviso]);
  const lista=Object.values(obras).sort((a,b)=>estados[a.color][1]-estados[b.color][1]);
  const tarjetas=lista.map(o=>{
    const c=casos.find(c=>c.id===o.id);
    const ruta=c?destino(c):'#/obras/'+o.id+(o.avisos.length?'/riesgos':'/etapa');
    return `<a class="hm-card hm-obra hm-${o.color}" href="${ruta}" ${c?'data-maqueta="'+o.id+'"':''}>
      <svg viewBox="0 0 400 300" aria-hidden="true">${dibujo(c||{...o,altura:4},0)}</svg>
      <div><div class="hm-fila"><h3>${o.nombre}</h3><span>${estados[o.color][0]}</span></div>
      <ul>${temas[o.id].map(t=>'<li>'+t+'</li>').join('')}</ul>${avance(o)}</div></a>`;
  }).join('');
  return `<div class="hm">
    <div class="hm-top"><div><small>Cartera activa · ${lista.length} obras · Datos simulados</small>
      <h1>Empresa Inmobiliaria Constructora X</h1></div>
      <form id="hm-pregunta"><input type="search" required maxlength="1200" aria-label="Pregúntale a Alba o busca una obra" placeholder="Pregúntale a Alba…"><button aria-label="Buscar o preparar pregunta">→</button></form>
      <a class="hm-btn" href="#/reporte">+ Nuevo reporte</a>
    </div>
    <div class="hm-strip">${mercado.map(serie).join('')}<div class="hm-alba"><i></i><div><b>Alba</b> · El alza del dólar encarece los equipos importados. Revisa las cotizaciones de Mirador antes de firmar.</div></div></div>
    <div class="hm-cols">
      <section><div class="hm-fila"><h2>Obras por nivel de riesgo</h2><span>Mayor riesgo primero</span></div>
        <div id="hm-lista">${tarjetas}</div><p id="hm-sin" hidden>Sin coincidencias. Pulsa Enter para preparar la pregunta en Alba.</p>
      </section>
      <section><div class="hm-mini">${indicadores.map(([n,v,t])=>`<div class="hm-card"><small>${n}</small><strong>${v}</strong>${t}</div>`).join('')}</div>
        <div class="hm-card hm-resumen"><h2>Resumen ejecutivo de Alba</h2>
        <ol>${casos.map(c=>`<li><b>${c.nombre} · ${c.cifra}.</b> ${decisiones[c.id+c.aviso]||c.salidas[0][0]}.</li>`).join('')}</ol>
        <h2>Decisiones pendientes (${pendientes.length})</h2>
        ${pendientes.map(c=>`<div class="hm-accion"><span>${c.nombre} · ${c.salidas[0][0]}</span><a href="${destino(c)}" aria-label="Revisar ${c.nombre}">Revisar</a></div>`).join('')||'<p>Ya revisaste las tres decisiones.</p>'}
        </div><p class="hm-nota">Indicadores y tendencias de ejemplo. Los montos en MM son millones de pesos. El reporte abre una vista previa.</p>
      </section>
    </div></div>`;
}
const normalizar=t=>t.trim().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
export function conectarHome(preguntar) {
  const form=document.querySelector('#hm-pregunta'), campo=form.querySelector('input');
  const tarjetas=[...document.querySelectorAll('#hm-lista a')];
  campo.oninput=()=>{
    for(const a of tarjetas)a.hidden=!normalizar(a.textContent).includes(normalizar(campo.value));
    document.querySelector('#hm-sin').hidden=tarjetas.some(a=>!a.hidden);
  };
  form.onsubmit=e=>{
    e.preventDefault();
    const texto=campo.value.trim();
    if(!texto)return;
    const obra=tarjetas.find(a=>normalizar(a.querySelector('h3').textContent)===normalizar(texto));
    if(obra)location.hash=obra.hash;
    else if(self===top)preguntar(texto);
    else parent.postMessage({preguntaHome:texto},location.origin);
  };
}
