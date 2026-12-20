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
