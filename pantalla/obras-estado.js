// Obras que el Estado adjudicó en Mercado Público. Son datos reales: no se mezclan con las obras inventadas del gerente.
const $ = id => document.getElementById(id), TANDA = 60;
const llano = t => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const numero = n => n.toLocaleString('es-CL'), millones = n => `$${numero(Math.round(n / 1e6))} millones`;
const fecha = f => new Date(`${f}T12:00`).toLocaleDateString('es-CL', {day: 'numeric', month: 'long', year: 'numeric'});
const nodo = (tipo, texto, clase) => Object.assign(document.createElement(tipo), {textContent: texto, className: clase ?? ''});
let obras = [], vista = [], hasta = TANDA;

function tarjeta(o) {
  const li = document.createElement('li');
  const enlace = Object.assign(nodo('a', 'Ver en Mercado Público'), {href: `https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=${encodeURIComponent(o.codigo)}`, target: '_blank', rel: 'noopener'});
  enlace.setAttribute('aria-label', `Ver en Mercado Público: ${o.titulo}`);
  li.append(nodo('h2', o.titulo), nodo('p', millones(o.monto), 'monto'), nodo('p', `${o.mandante} · ${o.region}`), nodo('p', `Adjudicada a ${o.empresa === 'Persona natural' ? 'una persona natural' : o.empresa} el ${fecha(o.fecha)}`), ...(o.plazo ? [nodo('p', `Plazo publicado: ${o.plazo}`)] : []), enlace);
  return li;
}
function dibujar() {
  $('lista').replaceChildren(...vista.slice(0, hasta).map(tarjeta));
  $('mas').hidden = vista.length <= hasta;
  $('resumen').textContent = vista.length ? `${numero(vista.length)} ${vista.length === 1 ? 'obra adjudicada' : 'obras adjudicadas'} en 2026, por ${millones(vista.reduce((s, o) => s + o.monto, 0))}` : 'No hay obras con esa búsqueda.';
}
function filtrar() {
  const palabras = llano($('buscar').value).split(/\s+/).filter(Boolean), region = $('region').value;
  vista = obras.filter(o => (!region || o.region === region) && palabras.every(p => o.texto.includes(p)));
  vista.sort($('orden').value === 'fecha' ? (a, b) => b.fecha.localeCompare(a.fecha) : (a, b) => b.monto - a.monto);
  hasta = TANDA; dibujar();
}
try {
  const r = await fetch('obras-estado.json'); if (!r.ok) throw new Error(r.status);
  obras = (await r.json()).obras.map(([codigo, titulo, mandante, region, monto, fecha, plazo, empresa]) => ({codigo, titulo, mandante, region, monto, fecha, plazo, empresa, texto: llano(`${titulo} ${mandante} ${empresa} ${region}`)}));
  const cuenta = Object.groupBy(obras, o => o.region);
  for (const n of Object.keys(cuenta).sort((a, b) => a.localeCompare(b, 'es'))) $('region').append(Object.assign(nodo('option', `${n} (${numero(cuenta[n].length)})`), {value: n}));
  $('buscar').oninput = $('region').onchange = $('orden').onchange = filtrar;
  $('mas').onclick = () => { hasta += TANDA; dibujar(); };
  filtrar();
} catch { $('resumen').textContent = 'No se pudieron cargar las obras. Recarga la página.'; }

// --- Las cinco obras de la empresa estatal: lo que entró y lo que generó Bunker. A otra empresa no se le muestran. ---
const AGENTE = {caja: 'Agente de caja', meta: 'Jefe de agentes', planificacion: 'Agente de planificación', materiales: 'Agente de materiales', financiamiento: 'Agente de financiamiento', contratos: 'Agente de contratos'};
const LUZ = {rojo: 'Requiere decidir', amarillo: 'Para revisar', verde: 'Al día'};
const mes = f => new Date(`${f}T12:00`).toLocaleDateString('es-CL', {month: 'short'}).slice(0, 3);
/** La caja al cierre de cada mes: con el pago a 30 días y con el del ejercicio. */
function curva(o) {
  const A = 640, L = 190, B = 26, X = 70, dias = String(o.dias), lineas = [...new Set(['30', dias])].map(d => [d, o.curvas[d].slice(0, o.curvas['30'].length)]);
  const todos = lineas.flatMap(([, c]) => c.map(p => p.saldo_clp)), alto = Math.max(...todos, 0), bajo = Math.min(...todos, 0), n = lineas[0][1].length;
  const x = i => X + i * (A - X - 12) / (n - 1), y = v => 12 + (alto - v) / (alto - bajo || 1) * (L - B - 12);
  const color = d => d === '30' ? '#3F7A55' : '#A32A12', cifra = v => `${v < 0 ? '−' : ''}$${numero(Math.abs(Math.round(v / 1e6)))} M`;
  const caja = document.createElement('div');
  caja.innerHTML = `<svg class="curva" viewBox="0 0 ${A} ${L}" role="img" aria-label="Caja al cierre de cada mes. ${lineas.map(([d, c]) => `Si pagan a ${d} días, el mes más bajo queda en ${cifra(Math.min(...c.map(p => p.saldo_clp)))}`).join('. ')}">
    <line x1="${X}" x2="${A - 12}" y1="${y(0)}" y2="${y(0)}" stroke="#141821" stroke-width="1"/><text x="${X - 8}" y="${y(0) + 5}" text-anchor="end" font-size="14" fill="#141821">$0</text>
    ${[alto, bajo].filter(v => Math.abs(y(v) - y(0)) > 18).map(v => `<text x="${X - 8}" y="${y(v) + 5}" text-anchor="end" font-size="14" fill="#5F6573">${cifra(v)}</text>`).join('')}
    ${lineas.map(([d, c]) => `<polyline fill="none" stroke="${color(d)}" stroke-width="3" stroke-linejoin="round" points="${c.map((p, i) => `${x(i)},${y(p.saldo_clp)}`).join(' ')}"/>`).join('')}
    ${lineas[0][1].map((p, i) => `<text x="${x(i)}" y="${L - 5}" text-anchor="middle" font-size="14" fill="#5F6573">${mes(p.mes)}</text>`).join('')}</svg>
    <p class="clave">${lineas.map(([d]) => `<span><i style="background:${color(d)}"></i>Caja si pagan a ${d} días</span>`).join('')}</p>`;
  return caja;
}
const hallazgo = a => { const li = document.createElement('li'); li.dataset.grave = a.severidad; li.append(nodo('b', a.titulo), nodo('p', a.texto), nodo('p', `${AGENTE[a.agente] ?? 'Bunker'} · para ${a.para}`)); return li; };
const lista = avisos => { const ul = nodo('ul', '', 'hallazgos'); ul.append(...avisos.map(hallazgo)); return ul; };
function caso(o) {
  const art = nodo('article', '', 'caso'), entro = nodo('div', '', 'entro'), salio = nodo('div', '', 'salio'), dl = document.createElement('dl');
  for (const [k, v] of [['Mandante', `${o.mandante}, ${o.region}`], ['Monto adjudicado', millones(o.monto_clp)], ['Plazo', `${numero(o.plazo_dias)} días`], ['Adjudicada', fecha(o.adjudicada)], ['Licitación', o.codigo], ['Pago en el ejercicio', `a ${o.dias} días (supuesto)`]]) { const d = document.createElement('div'); d.append(nodo('dt', k), nodo('dd', v)); dl.append(d); }
  entro.append(nodo('h3', 'Lo que se cargó'), nodo('h2', o.nombre), dl, Object.assign(nodo('a', 'Ver en Mercado Público'), {href: `https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=${encodeURIComponent(o.codigo)}`, target: '_blank', rel: 'noopener'}));
  const luz = nodo('p', LUZ[o.color] ?? 'Sin revisar', 'luz'); luz.dataset.luz = o.color;
  salio.append(nodo('h3', 'Lo que generó Bunker'), luz, curva(o), o.avisos.length ? lista(o.avisos.slice(0, 2)) : nodo('p', 'Los agentes revisaron la obra completa y no hay nada abierto.'));
  if (o.avisos.length > 2) { const d = document.createElement('details'); d.append(nodo('summary', `Ver ${o.avisos.length - 2} ${o.avisos.length === 3 ? 'aviso' : 'avisos'} más`), lista(o.avisos.slice(2))); salio.append(d); }
  art.append(entro, salio); return art;
}
try {
  const r = await fetch('/v1/cargadas', {headers: {'X-Bunker-Pantalla': '1'}});
  if (r.ok) {
    const orden = ['rojo', 'amarillo', 'verde'], cinco = (await r.json()).sort((a, b) => orden.indexOf(a.color) - orden.indexOf(b.color) || b.avisos.length - a.avisos.length);
    $('cinco').replaceChildren(...cinco.map(caso)); $('cargadas').hidden = false;
    $('t-todas').textContent = 'Todas las obras adjudicadas';
    $('nota').textContent = 'Datos públicos reales de Mercado Público. Es el monto adjudicado que publicó cada organismo. Mercado Público no trae avance ni pagos en estos datos: Bunker calcula la caja solo de las cinco obras cargadas, con los supuestos del ejercicio.';
  }
} catch { /* la lista pública sigue a la vista */ }
