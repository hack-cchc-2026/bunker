// Lo que ve el gerente general: cómo está cada obra, qué quedó sin decidir y si conviene factoring o caja propia.
import {leer} from './gerente-datos.js';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const pesos = n => `<span class="monto-aviso">${n < 0 ? '−' : ''}$${Math.abs(n).toLocaleString('es-CL', {useGrouping: 'always'})}</span>`;
const punto = s => /[.!?]$/.test(s) ? s : `${s}.`;
const dias = n => n === 1 ? '1 día' : `${n} días`;
const fecha = t => new Date(t).toLocaleDateString('es-CL', {day: 'numeric', month: 'long', timeZone: 'America/Santiago'});
const LUZ = {rojo: 'En rojo', amarillo: 'Con atención', sin_revisar: 'Sin revisar', verde: 'En orden'}, ORDEN = Object.keys(LUZ);
const TIPO = {vivienda: 'Vivienda', mall: 'Centro comercial'};
// Cuánto lleva esperando: en horas hasta dos días, después en días.
const espera = (desde, ahora) => { const h = Math.max(0, Math.floor((new Date(ahora) - new Date(desde)) / 36e5)); return h === 1 ? '1 hora' : h < 48 ? `${h} horas` : dias(Math.floor(h / 24)); };
const URGENCIA = {critica: 'Urgencia crítica', media: 'Urgencia media', baja: 'Urgencia baja'};

function titular(obras) {
  const n = l => obras.filter(o => o.luz === l).length, rojas = n('rojo'), atentas = n('amarillo'), ciegas = n('sin_revisar');
  if (rojas) return rojas === 1 ? 'Una obra está en rojo' : `${rojas} obras están en rojo`;
  if (atentas) return atentas === 1 ? 'Una obra pide atención' : `${atentas} obras piden atención`;
  if (ciegas) return ciegas === 1 ? 'Falta revisar una obra' : `Falta revisar ${ciegas} obras`;
  return obras.length === 1 ? 'Tu obra está en orden' : 'Tus obras están en orden';
}
const semaforo = obras => `<section class="obras" aria-labelledby="titular"><h1 id="titular">${titular(obras)}</h1><ul>${[...obras].sort((a, b) => ORDEN.indexOf(a.luz) - ORDEN.indexOf(b.luz)).map(o =>
  `<li data-luz="${esc(o.luz)}"><i aria-hidden="true"></i><div><b>${esc(o.nombre)}</b><p>${esc(punto(o.razon))}</p><small>${[o.tipo && (TIPO[o.tipo] ?? o.tipo), o.luz === 'sin_revisar' && o.datos_al && `Últimos datos: ${fecha(o.datos_al)}`].filter(Boolean).map(esc).join('. ')}</small></div><em>${LUZ[o.luz] ?? esc(o.luz)}</em></li>`).join('')}</ul></section>`;

const escalado = (lista, nombre, ahora) => lista.length ? `<section class="subio" aria-labelledby="t-subio"><h2 id="t-subio">${lista.length === 1 ? 'Un aviso subió a ti: nadie lo decidió' : `${lista.length} avisos subieron a ti: nadie los decidió`}</h2><ul>${lista.map(a =>
  `<li data-nivel="${esc(a.severidad)}"><p class="espera"><b>${espera(a.pendiente_desde, ahora)}</b> sin decidir</p><div><h3>${esc(a.titulo)}</h3><p>${esc(punto(a.texto))}</p><small>${esc(nombre(a.obra_id))}. Le tocaba a: ${esc(a.para)}. ${URGENCIA[a.severidad] ?? ''}</small></div></li>`).join('')}</ul></section>` : '';

// Una línea de días: cuánto esperas y desde cuándo cambia lo que conviene. Solo dice «antes» y «después» si hay dos salidas.
function equilibrio(f) {
  const e = f.equilibrio_dias, d = f.dias_espera;
  if (e == null) return '<p class="cruce-nota">No hay un día en que cambie la salida más barata.</p>';
  const fin = Math.max(e, d) * 1.18, en = n => `${(n / fin * 100).toFixed(2)}%`, [x, y] = f.opciones;
  const barata = x && y && (x.costo_clp <= y.costo_clp ? x : y), otra = barata === x ? y : x, dos = f.opciones.length === 2 && d !== e;
  const antes = dos && (d > e ? otra : barata), luego = dos && (d > e ? barata : otra);
  return `<figure class="cruce"><figcaption>${dos ? `Desde el día <b>${e}</b> cuesta menos: <b>${esc(luego.nombre.toLowerCase())}</b>.` : `Las dos salidas cuestan lo mismo el día <b>${e}</b>.`} Se espera el pago en <b>${dias(d)}</b>.</figcaption>
    <div class="linea" aria-hidden="true"><span class="antes" style="width:${en(e)}">${antes ? esc(antes.nombre) : ''}</span><span class="luego" style="left:${en(e)}">${luego ? esc(luego.nombre) : ''}</span>
      <i class="corte" style="left:${en(e)}"><b>Día ${e}</b></i><i class="pago" style="left:${en(d)}"><b>Pago, día ${d}</b></i></div></figure>`;
}
function factoring(f, nombre) {
  if (!f) return '';
  const r = f.opciones.find(o => o.id === f.recomendada);
  const fila = (t, v) => `<tr><th scope="row">${t}</th>${f.opciones.map(o => `<td${o === r ? ' class="elegida"' : ''}>${v(o)}</td>`).join('')}</tr>`;
  return `<section class="plata" aria-labelledby="t-plata"><p class="caso">${esc(nombre(f.obra_id))}. ${esc(f.documento ?? 'Un pago')} por ${pesos(f.monto_clp)}</p>
    <h2 id="t-plata">La inmobiliaria no me paga: ¿factoring o caja propia?</h2>
    <p class="respuesta">${r ? `Conviene: <b>${esc(r.nombre.toLowerCase())}</b>.` : '<b class="mal">Ninguna alcanza por sí sola.</b>'} <span>${esc(punto(f.por_que))}</span></p>
    <table><thead><tr><td></td>${f.opciones.map(o => `<th scope="col"${o === r ? ' class="elegida"' : ''}>${esc(o.nombre)}${o === r ? '<small>Recomendada</small>' : ''}</th>`).join('')}</tr></thead><tbody>
      ${fila('Cuánto cuesta', o => pesos(o.costo_clp))}${fila('Cuánto recibes hoy', o => o.recibe_hoy_clp ? pesos(o.recibe_hoy_clp) : 'Nada')}
      ${fila('Tu caja en el peor mes', o => `<span class="${o.alcanza ? '' : 'mal'}">${pesos(o.caja_minima_clp)}<small>${o.alcanza ? 'Alcanza' : 'No alcanza'}</small></span>`)}</tbody></table>
    ${equilibrio(f)}
    <p class="letra">${f.supuestos?.length ? `<b>Supuestos:</b> ${f.supuestos.map(esc).join('. ')}. ` : ''}Bunker no contrata el factoring: la decisión es tuya.</p></section>`;
}

async function partir() {
  let d;
  try { d = await leer(); }
  catch {
    $('#gerente').innerHTML = '<div class="vacio"><h1>No pudimos revisar tus obras</h1><p>No significa que estén bien: todavía no sabemos.</p><button type="button" class="pri">Volver a intentar</button></div>';
    $('#gerente button').onclick = partir; return;
  }
  if (!d.obras.length) { $('#gerente').innerHTML = '<div class="vacio"><h1>Todavía no hay obras</h1><p>Cuando cargues la primera, aquí verás cómo está y qué necesita de ti.</p></div>'; return; }
  const nombre = id => d.obras.find(o => o.obra_id === id)?.nombre ?? id, pide = escalado(d.escalados, nombre, d.ahora) + factoring(d.financiamiento, nombre);
  $('#gerente').innerHTML = `${semaforo(d.obras)}<div class="pide">${pide || '<div class="vacio"><h2>Nada espera por ti</h2><p>Si alguien deja un aviso sin decidir, subirá hasta aquí.</p></div>'}</div>`;
}
partir();
