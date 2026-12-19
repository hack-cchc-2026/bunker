// Bosquejo de T6: aviso y pantalla de decisión. Toda cifra de caja sale de la API; aquí no se calcula la proyección.
const API = 'http://100.65.253.46:19005/proyectos/edificio-constructora';
// Cierre inventado para la demo: reemplaza a los datos que cargaría la empresa.
const REALES = {estados_pago: 385.6, gastos_generales: 40, mano_obra: 112.64, materiales: 192, subcontratos: 50};

// regla: lo que propone el agente. prudente: con qué se calcula mientras nadie decide.
// Al rechazar se usa la regla normal de la planilla (la que la API aplica por defecto).
const PROPUESTAS = {
  estados_pago: {
    titulo: m => `Cobrar los ${m} que faltan del estado de pago`,
    porque: 'Se cobró menos de lo presentado. Es trabajo ya hecho: si entra en enero, la caja no queda en rojo.',
    regla: 'siguiente', prudente: 'redistribuir',
    opciones: {siguiente: 'Cobrarlo completo en enero', redistribuir: 'Cobrarlo de a poco en los meses que quedan', quitar: 'No se va a cobrar'},
    borrador: m => `Para: administración de la inmobiliaria\n\nHola. Del estado de pago de diciembre quedan ${m} pendientes. ¿Nos pueden confirmar qué falta para aprobarlos y la fecha de pago? Si necesitan un respaldo, lo enviamos hoy.`,
  },
  subcontratos: {
    titulo: m => `Reservar ${m} para facturas de subcontratistas`,
    porque: 'Se pagó mucho menos de lo previsto y la obra no se detuvo. Lo más probable es que falten facturas. No lo cuentes como ahorro.',
    regla: 'siguiente', prudente: 'siguiente',
    opciones: {siguiente: 'Faltan facturas: se pagan en enero', redistribuir: 'La obra se atrasó: se paga en los meses que quedan', quitar: 'Es un ahorro: no se va a gastar'},
  },
  materiales: {
    titulo: m => `Revisar por qué los materiales costaron ${m} más`,
    porque: 'El gasto superó lo previsto. Sumo la diferencia al total, sin suponer que se recupera después.',
    regla: 'sumar', prudente: 'sumar',
    opciones: {sumar: 'Es un mayor costo: sube el total', descontar: 'Es una compra adelantada: baja lo que viene'},
    borrador: m => `Para: oficina técnica (interno)\n\nLos materiales de diciembre costaron ${m} más de lo previsto. ¿Subió el precio o compramos más? Revisen también si el contrato permite pedir un reajuste.`,
  },
};

const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const plata = n => `${Math.round(n) < 0 ? '−' : ''}$${Math.abs(Math.round(n)).toLocaleString('es-CL')} M`;
const pct = n => n == null ? 's/d' : `${n.toLocaleString('es-CL')} %`;

let obra, sinActuar, actual, ultimo = 0;
const estado = {};   // partida -> {fase: pendiente|editando|aprobada|rechazada, regla, borrador}
const registro = [];

async function pedir(ruta, cuerpo) {
  const r = await fetch(API + ruta, cuerpo && {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(cuerpo)});
  if (!r.ok) throw new Error(`la API respondió ${r.status}`);
  return r.json();
}
const simular = decisiones => pedir('/cierre/simular', {reales: REALES, decisiones});
const nombreMes = (m, largo) => {
  const [a, mm] = obra.mes_inicio.split('-').map(Number);
  return new Date(a, mm - 2 + m, 1).toLocaleDateString('es-CL', {month: largo ? 'long' : 'short'}).replace('.', '');
};

function decisiones() {
  const d = {};
  for (const [id, p] of Object.entries(PROPUESTAS)) {
    const e = estado[id];
    if (e.fase === 'aprobada') d[id] = e.regla;
    else if (e.fase !== 'rechazada') d[id] = p.prudente;
  }
  return d;
}
async function recalcular() {
  const turno = ++ultimo, r = await simular(decisiones());
  if (turno === ultimo) { actual = r; pintarResumen(); pintarGrafico(); }
}
const saldo = (r, m) => r.despues.meses.find(x => x.mes === m).saldo;
const cambio = id => actual.cambios.find(c => c.partida === id);
const peorFuturo = r => r.despues.meses.filter(x => !x.cerrado).reduce((a, b) => b.saldo < a.saldo ? b : a);

function pintarAviso(conCobro) {
  const p = peorFuturo(sinActuar), mes = nombreMes(p.mes, true), falta = cambio('estados_pago');
  $('#aviso').innerHTML = `<div class="aviso"><small>Bunker · ${esc(obra.nombre)} · cierre de ${nombreMes(sinActuar.mes, true)}</small>
    <h1>En ${mes} faltarán ${plata(-p.saldo)} en la caja</h1>
    <p>Diciembre cerró con ${plata(saldo(sinActuar, sinActuar.mes))}, pero parece que faltan facturas de subcontratistas por pagar.</p>
    <p><b>Propongo cobrar los ${plata(Math.abs(falta.diferencia))} pendientes del estado de pago.</b> Si entran en ${mes}, el mes cierra con ${plata(saldo(conCobro, p.mes))}.</p>
    <a class="boton pri" href="#decision">Revisar y decidir</a><small>El mensaje de cobro está redactado. No sale sin tu aprobación.</small></div>`;
}

function pintarResumen() {
  const p = peorFuturo(sinActuar), hoy = saldo(actual, p.mes), mes = nombreMes(p.mes, true);
  const quedan = Object.values(estado).filter(e => ['pendiente', 'editando'].includes(e.fase)).length;
  $('#titular').textContent = hoy < 0 ? `En ${mes} faltan ${plata(-hoy)}` : `${mes[0].toUpperCase() + mes.slice(1)} cierra con ${plata(hoy)}`;
  $('#bajada').textContent = quedan ? `Te ${quedan === 1 ? 'queda 1 decisión' : `quedan ${quedan} decisiones`}. Mientras tanto, calculo con lo más prudente.`
    : estado.subcontratos.fase === 'rechazada' ? 'Todo decidido. Ojo: si faltan facturas de subcontratistas, este saldo está inflado.' : 'Todo decidido.';
  $('#cifras').innerHTML = [[plata(sinActuar.despues.meses.find(x => x.mes === p.mes).saldo), `${mes} si nadie actúa`],
    [plata(hoy), `${mes} con tus decisiones`], [`${pct(actual.antes.roi_pct)} → ${pct(actual.despues.roi_pct)}`, 'ROI antes y después del cierre']]
    .map(([a, b]) => `<div><b>${a}</b><span>${b}</span></div>`).join('');
}

function pintarGrafico() {
  const desde = actual.mes - 1, filas = actual.despues.meses.filter(x => x.mes >= desde && x.mes <= desde + 6)
    .map(x => ({mes: x.mes, con: x.saldo, sin: saldo(sinActuar, x.mes)}));
  const A = 520, H = 300, iz = 56, de = 14, ar = 16, ab = 30;
  const max = 160, min = -60;   // eje fijo: al decidir se mueve la línea, no la escala
  const tope = Math.max(max, ...filas.flatMap(f => [f.con, f.sin])), piso = Math.min(min, ...filas.flatMap(f => [f.con, f.sin]));
  const x = i => iz + i * (A - iz - de) / (filas.length - 1), y = v => ar + (tope - v) * (H - ar - ab) / (tope - piso);
  const linea = k => filas.map((f, i) => `${i ? 'L' : 'M'}${x(i)} ${y(f[k])}`).join('');
  const puntos = (k, c) => filas.map((f, i) => `<circle cx="${x(i)}" cy="${y(f[k])}" r="4" fill="${c}" stroke="#f6f7f3" stroke-width="2"/>`).join('');
  $('#svg').innerHTML = `<svg viewBox="0 0 ${A} ${H + 30}" role="img" aria-label="Caja por mes: si nadie actúa y con tus decisiones">
    ${[-50, 0, 50, 100, 150].map(v => `<line x1="${iz}" x2="${A - de}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? '#dfe5de' : '#14211f'}" stroke-width="${v ? 1 : 1.5}"/><text class="eje" x="${iz - 8}" y="${y(v) + 5}" text-anchor="end">${v < 0 ? '−' : ''}$${Math.abs(v)}</text>`).join('')}
    ${filas.map((f, i) => `<text class="eje" x="${x(i)}" y="${H - 6}" text-anchor="middle">${nombreMes(f.mes)}</text>`).join('')}
    <line id="guia" y1="${ar}" y2="${H - ab}" stroke="#4a5955" hidden/>
    <path d="${linea('sin')}" fill="none" stroke="#c2410c" stroke-width="2" stroke-dasharray="6 4"/>${puntos('sin', '#c2410c')}
    <path d="${linea('con')}" fill="none" stroke="#008066" stroke-width="3"/>${puntos('con', '#008066')}
    <g transform="translate(${iz} ${H + 18})"><path d="M0-5h26" stroke="#008066" stroke-width="3"/><text x="34">Con tus decisiones</text><path d="M200-5h26" stroke="#c2410c" stroke-width="2" stroke-dasharray="6 4"/><text x="234">Si nadie actúa</text></g></svg><div id="tip" hidden></div>`;
  const svg = $('#svg svg'), tip = $('#tip'), guia = $('#guia');
  svg.onpointermove = ev => {
    const c = svg.getBoundingClientRect(), px = (ev.clientX - c.left) * A / c.width;
    const i = Math.max(0, Math.min(filas.length - 1, Math.round((px - iz) / (A - iz - de) * (filas.length - 1)))), f = filas[i];
    guia.removeAttribute('hidden'); guia.setAttribute('x1', x(i)); guia.setAttribute('x2', x(i));
    tip.hidden = false; tip.innerHTML = `${nombreMes(f.mes, true)}<br>Con tus decisiones: ${plata(f.con)}<br>Si nadie actúa: ${plata(f.sin)}`;
    tip.style.left = `${Math.min(x(i) * c.width / A + 10, c.width - tip.offsetWidth)}px`;
  };
  svg.onpointerleave = () => { tip.hidden = true; guia.setAttribute('hidden', ''); };
  $('#tabla').innerHTML = `<table><tr><th>Mes</th><th>Con tus decisiones</th><th>Si nadie actúa</th></tr>${filas.map(f => `<tr><td>${nombreMes(f.mes, true)}</td><td>${plata(f.con)}</td><td>${plata(f.sin)}</td></tr>`).join('')}</table>`;
}

function pintarTarjetas() {
  $('#tarjetas').innerHTML = Object.entries(PROPUESTAS).map(([id, p]) => {
    const e = estado[id], c = cambio(id), m = plata(Math.abs(c.diferencia));
    const cerrada = ['aprobada', 'rechazada'].includes(e.fase), usaBorrador = p.borrador && e.regla === p.regla;
    const cuerpo = e.fase === 'editando'
      ? `<fieldset><legend>¿Qué pasó de verdad?</legend>${Object.entries(p.opciones).map(([r, t]) => `<label><input type="radio" name="${id}" value="${r}" ${r === e.regla ? 'checked' : ''}>${t}</label>`).join('')}</fieldset>
         ${p.borrador ? `<label for="b-${id}">Mensaje</label><textarea id="b-${id}">${esc(e.borrador)}</textarea>` : ''}`
      : e.fase === 'rechazada' ? '<p><b>Rechazada.</b> La planilla aplica su regla normal y no se prepara ningún mensaje.</p>'
      : `<p>${cerrada ? '<b>Aprobada.</b> ' : `<b>Por qué:</b> ${p.porque}</p><p><b>En la proyección:</b> `}${p.opciones[e.regla]}.</p>
         ${usaBorrador ? `<details><summary>Ver mensaje redactado</summary><p class="borrador">${esc(e.borrador)}</p></details>` : ''}`;
    const botones = cerrada ? [['deshacer', 'Deshacer']] : e.fase === 'editando' ? [['guardar', 'Aprobar con cambios', 1], ['deshacer', 'Cancelar']]
      : [['aprobar', 'Aprobar', 1], ['editar', 'Editar'], ['rechazar', 'Rechazar']];
    return `<article class="${cerrada ? 'lista' : ''}" data-id="${id}"><h2>${p.titulo(m)}</h2>
      <p class="monto">${esc(c.nombre)}: previsto ${plata(c.proyectado)}, real ${plata(c.real)}</p>${cuerpo}
      <div class="botones">${botones.map(([a, t, pri]) => `<button data-a="${a}" ${pri ? 'class="pri"' : ''}>${t}</button>`).join('')}</div></article>`;
  }).join('');
}

const inicial = id => ({fase: 'pendiente', regla: PROPUESTAS[id].regla, borrador: PROPUESTAS[id].borrador?.(plata(Math.abs(cambio(id).diferencia))) ?? ''});
$('#tarjetas').onclick = async ev => {
  const b = ev.target.closest('button'); if (!b) return;
  const id = b.closest('article').dataset.id, p = PROPUESTAS[id], e = estado[id], a = b.dataset.a;
  const anotar = t => registro.unshift(`${new Date().toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit', hour12: false})} · ${cambio(id).nombre}: ${t}`);
  if (a === 'aprobar') { e.fase = 'aprobada'; anotar(`aprobada. ${p.opciones[e.regla]}.`); }
  if (a === 'editar') e.fase = 'editando';
  if (a === 'guardar') {
    e.regla = $(`input[name="${id}"]:checked`).value; if (p.borrador) e.borrador = $(`#b-${id}`).value;
    e.fase = 'aprobada'; anotar(`aprobada con cambios. ${p.opciones[e.regla]}.`);
  }
  if (a === 'rechazar') { e.fase = 'rechazada'; anotar('rechazada.'); }
  if (a === 'deshacer') { if (e.fase !== 'editando') anotar('se deshizo la decisión.'); estado[id] = inicial(id); }
  pintarTarjetas(); pintarRegistro();
  $(`[data-id="${id}"] button`).focus();
  if (a !== 'editar') await recalcular().catch(falla);
};
const pintarRegistro = () => { $('#registro ol').innerHTML = registro.map(t => `<li>${esc(t)}</li>`).join('') || '<li>Aún no hay decisiones.</li>'; };
function falla(e) { $('#error').hidden = false; $('#error').textContent = `No pude calcular la caja: ${e.message}. Revisa que la API esté arriba en el puerto 19005 y recarga.`; }
function ver() {
  const v = location.hash === '#decision' ? 'decision' : 'aviso';
  for (const id of ['aviso', 'decision']) $('#' + id).hidden = id !== v;
  document.querySelectorAll('nav a').forEach(a => a.hash === '#' + v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  scrollTo(0, 0);
}

addEventListener('hashchange', ver);
try {
  obra = await pedir('');
  for (const id in PROPUESTAS) estado[id] = {fase: 'pendiente'};
  const base = decisiones();
  let conCobro;
  [sinActuar, conCobro] = await Promise.all([simular(base), simular({...base, estados_pago: 'siguiente'})]);
  actual = sinActuar;
  for (const id in PROPUESTAS) estado[id] = inicial(id);
  pintarAviso(conCobro); pintarResumen(); pintarGrafico(); pintarTarjetas(); pintarRegistro(); ver();
} catch (e) { falla(e); }
