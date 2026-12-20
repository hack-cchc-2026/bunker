// Los tres casos para mover en vivo: ¿firmamos?, ¿llegamos?, ¿cómo pagamos? Vienen del ensayo del equipo (T252).
// Mirador se calcula aquí. Colegio y Edificio T3 traen 36 combinaciones ya calculadas cada uno, con el lector de Excel y el motor de caja.
import {CASOS} from './casos.js';
const $ = s => document.querySelector(s);
const pesos = n => '$' + Math.round(n).toLocaleString('es-CL'), mm = n => (n < 0 ? '−' : '') + '$' + (Math.abs(n) / 1e6).toLocaleString('es-CL', {maximumFractionDigits: 1}) + ' millones';
const fecha = s => s.split('-').reverse().join('-');
const TITULO = {mirador: '¿Firmamos la oferta de Mirador?', colegio: '¿Qué fecha podemos prometer en Colegio?', edificio: '¿Cómo cubrimos el atraso en Edificio T3?'};
const BAJADA = {mirador: 'Nos ofrecen $2.400 millones por la obra completa. Hay 24 horas para responder.', colegio: 'Alba leyó la carta Gantt al 19 de diciembre. Cambia el avance o el plan y mira la fecha.', edificio: 'El contrato dice 30 días y la inmobiliaria avisó 75. Cambia el plazo, la tasa o el cupo del banco.'};
const cifras = xs => `<div class="dm-cifras">${xs.map(([t, v, k = '']) => `<div class="${k}"><span>${t}</span><b>${v}</b></div>`).join('')}</div>`;
const elegir = (id, t, ops, va) => `<label>${t}<select id="${id}">${ops.map(([v, x]) => `<option value="${v}"${v === va ? ' selected' : ''}>${x}</option>`).join('')}</select></label>`;
const control = (i, t, min, max, paso) => `<label class="dm-mover"><span>${t}<output id="dm-v${i}"></output></span><input type="range" id="dm-x${i}" min="${min}" max="${max}" step="${paso}"></label>`;
const TRES = [['75', '75 días'], ['30', '30 días'], ['56', '56 días'], ['57', '57 días'], ['60', '60 días'], ['90', '90 días']].sort((a, b) => a[0] - b[0]);

const CUERPO = {
  mirador: () => `<div id="dm-arriba" aria-live="polite"></div><div class="dm-dos">
    <section class="hoja"><h2>Qué cambió</h2><div class="dm-pasos"><button type="button" id="dm-suelo">1. Llega el estudio de suelo</button><button type="button" id="dm-precios">2. Suben los precios</button></div>
      ${control(0, 'Profundidad de excavación', 2, 9, 1)}${control(1, 'Excavación, por m³', 25000, 75000, 5000)}${control(2, 'Acero, por kilo', 1600, 3000, 100)}<p class="dm-nota" id="dm-cuentas"></p></section>
    <section class="hoja"><h2>Qué podemos hacer</h2><div id="dm-opciones"></div><p id="dm-accion" aria-live="polite"></p><div class="dm-pasos"><button type="button" class="pri" id="dm-decidir" disabled>Registrar decisión</button><button type="button" id="dm-acta" hidden>Descargar acta</button></div></section></div>`,
  colegio: () => `<div id="dm-arriba" aria-live="polite"></div><section class="hoja"><h2>Mueve el plan</h2><div class="dm-elegir">
    ${elegir('dm-avance', 'Avance de la estructura', [['35', '35 %'], ['65', '65 %'], ['90', '90 %']], '35')}${elegir('dm-dias', 'Adelantar las carpetas de entrega', [['0', 'No adelantar'], ['10', 'Hasta 10 días'], ['20', 'Hasta 20 días']], '20')}
    ${elegir('dm-variante', 'Cambio en el programa', [['base', 'Ninguno'], ['duracion', 'Terminaciones duran 10 días más'], ['inicio', 'Carpetas parten 5 días después'], ['dependencia', 'Carpetas esperan la cubierta, no las terminaciones']], 'base')}</div>
    <p id="dm-dice"></p><div class="dm-pasos"><a class="boton" id="dm-original" download="Colegio-original.xlsx">Descargar Excel original</a><a class="boton pri" id="dm-propuesta" download="Colegio-propuesta.xlsx">Descargar Excel con la propuesta</a></div>
    <p class="dm-nota">El jefe de obra valida recursos y seguridad antes de prometer la fecha.</p></section>`,
  edificio: () => `<div id="dm-arriba" aria-live="polite"></div><section class="hoja"><h2>Mueve el escenario</h2><div class="dm-elegir">
    ${elegir('dm-plazo', 'Nos pagan a', TRES, '75')}${elegir('dm-tasa', 'Tasa mensual del banco', [['0.8', '0,8 %'], ['1.2', '1,2 %'], ['1.6', '1,6 %']], '0.8')}${elegir('dm-cupo', 'Cupo del banco', [['200', '$200 millones'], ['400', '$400 millones']], '200')}</div>
    <div class="desliza" id="dm-tabla"></div><p class="dm-nota">Calculado a diez meses. El factoring supone devolver el anticipo si el cliente no paga.</p></section>`,
};

export const esDemo = id => Object.hasOwn(CUERPO, id);
export const demo = id => `<div class="dm"><div class="dm-top"><a href="#/inicio">← Inicio</a><button type="button" id="dm-reiniciar">Reiniciar</button></div>
  <nav class="dm-casos" aria-label="Casos">${CASOS.map(c => `<a href="#/obras/${c.id}/demo" ${c.id === id ? 'aria-current="page"' : ''}><b>${c.nombre}</b><span>${c.pregunta}</span></a>`).join('')}</nav>
  <h1>${TITULO[id]}</h1><p class="dm-baja">${BAJADA[id]}</p>${CUERPO[id]()}</div>`;

const TECHO = 2400e6;
export function oferta(metros, m3, kilo) {
  const costo = 2000 * metros * m3 + 4000 * 450000 + 100e6 + 100000 * kilo;
  return {costo, resultado: TECHO - costo, precio: Math.ceil(costo / .9)};   // 10 % de margen sobre la venta
}
function mirador() {
  let elegida = null, acta = '';
  const x = i => +$('#dm-x' + i).value;
  const ver = () => {
    const [m, e, s] = [0, 1, 2].map(x), a = oferta(m, e, s), b = oferta(m, Math.min(e, 40000), Math.min(s, 1850)), falta = b.precio - TECHO, mal = a.precio > TECHO;
    $('#dm-v0').textContent = m + ' metros'; $('#dm-v1').textContent = pesos(e); $('#dm-v2').textContent = pesos(s);
    $('#dm-arriba').innerHTML = cifras([['Nos ofrecen', mm(TECHO)], ['Construir cuesta', mm(a.costo)], [a.resultado < 0 ? 'Si firmamos, perdemos' : 'Si firmamos, ganamos', mm(Math.abs(a.resultado)), mal ? 'mal' : 'bien']])
      + `<p class="dm-dice ${mal ? 'mal' : 'bien'}">${a.resultado < 0 ? 'No firmes así: la obra parte perdiendo plata.' : mal ? 'Queda muy poco margen: menos del 10 % que se busca.' : 'La oferta deja al menos el 10 % de margen que se busca.'}</p>`;
    const ops = [
      ['Cotizar de nuevo y negociar el precio', `Desde ${mm(b.precio)} para ganar 10 %`, falta > 0 ? `Hay que conseguir ${mm(falta)} más. Si no aceptan, conviene retirarse.` : 'Ese precio cabe en lo que ofrecen. Falta confirmar las cotizaciones.'],
      ['Cotizar de nuevo y mantener el precio', `${b.resultado < 0 ? 'Todavía pierdes' : 'Ganas'} ${mm(Math.abs(b.resultado))}`, `Compras confirma hoy si consigue hasta ${pesos(Math.min(e, 40000))} por m³ y ${pesos(Math.min(s, 1850))} por kilo.`],
      ['Retirar la oferta', 'Sin pérdida y sin obra', 'El gerente general confirma el retiro antes del cierre.']];
    $('#dm-opciones').innerHTML = ops.map(([t, d], i) => `<button type="button" class="dm-op" data-op="${i}" aria-pressed="${elegida === i}"><b>${t}</b><span>${d}</span></button>`).join('');
    $('#dm-accion').textContent = elegida === null ? 'Elige una salida para ver el siguiente paso.' : ops[elegida][2];
    $('#dm-cuentas').textContent = `Se excavan ${(2000 * m).toLocaleString('es-CL')} m³ y se usan 100.000 kilos de acero. Edificación y adicionales: ${mm(1900e6)}.`;
    $('#dm-decidir').disabled = elegida === null; $('#dm-decidir').hidden = false; $('#dm-acta').hidden = true;
    acta = elegida === null ? '' : ['Bunker · Mirador · Caso de ejemplo · Pesos chilenos sin IVA', `Profundidad ${m} m · Excavación ${pesos(e)} por m³ · Acero ${pesos(s)} por kilo`, `Ofrecen ${pesos(TECHO)} · Cuesta ${pesos(a.costo)} · Resultado ${pesos(a.resultado)}`, `Decisión: ${ops[elegida][0]}. ${ops[elegida][1]}. ${ops[elegida][2]}`, 'No se envió ni se firmó nada.'].join('\n\n');
  };
  const poner = v => { v.forEach((n, i) => { $('#dm-x' + i).value = n; }); elegida = null; ver(); };
  for (const i of [0, 1, 2]) $('#dm-x' + i).oninput = () => { elegida = null; ver(); };
  $('#dm-suelo').onclick = () => poner([6, x(1), x(2)]); $('#dm-precios').onclick = () => poner([x(0), 50000, 2200]);
  $('#dm-opciones').onclick = e => { const b = e.target.closest('[data-op]'); if (b) { elegida = +b.dataset.op; ver(); $(`[data-op="${elegida}"]`).focus(); } };
  $('#dm-decidir').onclick = () => { $('#dm-accion').textContent = 'Decisión registrada como ejemplo. No se envió ni se firmó nada.'; $('#dm-decidir').hidden = true; $('#dm-acta').hidden = false; $('#dm-acta').focus(); };
  $('#dm-acta').onclick = () => { const url = URL.createObjectURL(new Blob([acta], {type: 'text/plain;charset=utf-8'})); Object.assign(document.createElement('a'), {href: url, download: 'Mirador-decision.txt'}).click(); setTimeout(() => URL.revokeObjectURL(url), 5000); };
  const inicio = () => poner([2, 25000, 1600]); inicio(); return inicio;
}
const guardados = {};
const datos = async f => guardados[f] ??= await fetch(new URL(f, import.meta.url)).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
const alCambiar = (ids, ver) => { const antes = ids.map(i => $(i).value); for (const i of ids) $(i).onchange = ver; ver(); return () => { ids.forEach((i, n) => { $(i).value = antes[n]; }); ver(); }; };
async function colegio(sigue) {
  const obra = await datos('demo-obra.json'); if (!sigue()) return;
  const ids = ['#dm-avance', '#dm-dias', '#dm-variante'];
  return alCambiar(ids, () => {
    const [plan, va, mejor, gana, original, propuesta] = obra[ids.map(i => $(i).value).join('-')], tarde = Math.round((Date.parse(mejor) - Date.parse(plan)) / 864e5);
    $('#dm-arriba').innerHTML = cifras([['Prometimos', fecha(plan)], ['Al ritmo de hoy', fecha(va), va > plan ? 'mal' : 'bien'], ['Con la propuesta', fecha(mejor), tarde > 0 ? 'ojo' : 'bien']]);
    $('#dm-dice').innerHTML = `${gana ? `La propuesta recupera <b>${gana} días</b>.` : 'Este plan no recupera días.'} ${tarde > 0 ? `Quedan <b>${tarde} días de atraso</b>.` : tarde < 0 ? `Terminas <b>${-tarde} días antes</b>.` : 'Llegas a la fecha.'}`;
    for (const [id, b] of [['#dm-original', original], ['#dm-propuesta', propuesta]]) $(id).href = 'data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,' + b;
  });
}
const SALIDA = {caja_propia: 'Caja propia', linea: 'Línea del banco', factoring: 'Factoring', mixta: 'Banco y factoring'};
async function edificio(sigue) {
  const caja = await datos('demo-caja.json'); if (!sigue()) return;
  const ids = ['#dm-plazo', '#dm-tasa', '#dm-cupo'];
  return alCambiar(ids, () => {
    const [mejor, ops] = caja[ids.map(i => $(i).value).join('-')], peor = ops[0][1], va = ops.find(o => o[0] === mejor && o[3]);
    $('#dm-arriba').innerHTML = cifras([[peor < 0 ? 'Falta en el peor mes' : 'Caja en el peor mes', mm(Math.abs(peor)), peor < 0 ? 'mal' : 'bien'], ['Lo más barato que alcanza', va ? SALIDA[mejor] : 'Revisar con Finanzas'], ['Cuesta', va ? (va[2] ? mm(va[2]) : 'Nada') : '—']]);
    $('#dm-tabla').innerHTML = `<table><tr><th>Salida</th><th class="num">Caja en el peor mes</th><th class="num">Costo</th><th class="num">¿Alcanza?</th></tr>${ops.map(([id, min, costo, si]) => `<tr${id === mejor ? ' class="dm-mejor"' : ''}><td>${SALIDA[id]}</td><td class="num">${si || id === 'caja_propia' ? mm(min) : '—'}</td><td class="num">${si ? (costo ? mm(costo) : 'Nada') : '—'}</td><td class="num">${si ? 'Sí' : 'No'}</td></tr>`).join('')}</table>`;
  });
}
export async function conectarDemo(id) {
  const raiz = $('.dm'), sigue = () => raiz.isConnected;
  try { const reiniciar = await {mirador, colegio, edificio}[id](sigue); if (sigue()) $('#dm-reiniciar').onclick = reiniciar; }
  catch { if (sigue()) $('#dm-arriba').innerHTML = '<p role="alert">No pudimos cargar el caso. Recarga la página.</p>'; }
}
