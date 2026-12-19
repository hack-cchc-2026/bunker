// La vista del gerente general: cómo está cada obra y una conversación con Alba, que habla primero cuando hay algo grave.
import {obras, mensajes, decir, enVivo} from './gerente-datos.js';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const junto = t => esc(t).replace(/\$[\d.,]*\d(?: millones)?/g, m => `<span class="monto-aviso">${m.replace(' ', '&nbsp;')}</span>`);   // un monto no se corta entre dos líneas
const millones = n => `<span class="monto-aviso">${n < 0 ? '−' : ''}$${(Math.abs(n) / 1e6).toLocaleString('es-CL', {minimumFractionDigits: 1, maximumFractionDigits: 1})}&nbsp;millones</span>`;
// Dentro de la vista, los montos grandes se leen todos en millones.
const enMillones = t => junto(String(t ?? '').replace(/\$(\d{1,3}(?:\.\d{3}){2,})/g, (_, n) => `$${(Number(n.replaceAll('.', '')) / 1e6).toLocaleString('es-CL', {maximumFractionDigits: 1})} millones`));
const caja = n => n === 0 ? 'Justo en cero' : millones(n);
const punto = s => !s || /[.!?]$/.test(s) ? s : `${s}.`;
const hora = t => new Date(t).toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Santiago'});
const LUZ = {rojo: 'En rojo', amarillo: 'Con atención', sin_revisar: 'Sin revisar', verde: 'En orden'};
const PREGUNTAS = ['¿Hago factoring o pongo caja propia?', '¿Y si me pagan a 60 días?', '¿Cómo van mis obras?', '¿Qué dice la Cámara?'];

function titular(xs) {
  const n = c => xs.filter(o => o.color === c).length;
  if (n('rojo')) return n('rojo') === 1 ? 'Una obra está en rojo' : `${n('rojo')} obras están en rojo`;
  if (n('amarillo')) return n('amarillo') === 1 ? 'Una obra pide atención' : `${n('amarillo')} obras piden atención`;
  if (n('sin_revisar')) return n('sin_revisar') === 1 ? 'Falta revisar una obra' : `Falta revisar ${n('sin_revisar')} obras`;
  return xs.length === 1 ? 'Tu obra está en orden' : 'Tus obras están en orden';
}
const fila = o => `<li data-luz="${esc(o.color)}"><i aria-hidden="true"></i><b>${esc(o.nombre)}</b><em>${LUZ[o.color] ?? esc(o.color)}</em>
  <p>${enMillones(punto(o.razon))}</p>${o.escalados ? `<small>${o.escalados === 1 ? 'Un aviso subió' : `${o.escalados} avisos subieron`} a ti porque nadie decidió a tiempo.</small>` : ''}</li>`;
async function verObras() {
  let html;
  try {
    const xs = await obras();
    html = xs.length ? `<h1 id="titular">${titular(xs)}</h1><ul>${xs.map(fila).join('')}</ul>`
      : '<h1 id="titular">Todavía no hay obras</h1><p class="nota">Cuando se revise la primera, aquí verás cómo está.</p>';
  } catch { html = '<h1 id="titular">No pudimos revisar tus obras</h1><p class="nota">No significa que estén bien: todavía no sabemos.</p>'; }
  if ($('#obras').dataset.html !== html) { $('#obras').innerHTML = html; $('#obras').dataset.html = html; }
}

// Hasta cuándo aguanta la caja y cuándo viene el pago, en una sola línea de días.
function aguante(f) {
  const e = f.equilibrio_dias, d = f.dias_avisados;
  if (e == null || d <= e) return '';
  const en = n => `${(n / (d * 1.12) * 100).toFixed(2)}%`;
  return `<figure class="aguante" role="img" aria-label="Tu caja aguanta hasta el día ${e}. El pago viene el día ${d}."><div><span class="bien" style="width:${en(e)}">Tu caja aguanta</span><span class="falta" style="left:${en(e)};width:${en(d - e)}"></span>
    <i style="left:${en(e)}">Día ${e}</i><i class="pago" style="left:${en(d)}">Pago, día ${d}</i></div></figure>`;
}
function financiamiento(f) {
  const orden = [...f.opciones].sort((a, b) => (b.id === f.recomendada) - (a.id === f.recomendada) || b.alcanza - a.alcanza || a.costo_clp - b.costo_clp);
  return `${aguante(f)}<table><thead><tr><th scope="col">Salida</th><th scope="col">Cuesta en ${f.horizonte_meses} meses</th><th scope="col">Tu caja en el peor mes</th></tr></thead><tbody>${orden.map(o =>
    `<tr class="${o.id === f.recomendada ? 'elegida' : o.alcanza ? '' : 'no'}"><th scope="row">${esc(o.nombre)}${o.id === f.recomendada ? '<small>Recomendada</small>' : ''}</th><td>${o.costo_clp ? millones(o.costo_clp) : 'Nada'}</td>
      <td>${o.alcanza ? `${caja(o.caja_minima_clp)}<small>${o.deuda_final_clp ? `Alcanza. Al mes ${f.horizonte_meses} aún debes ${millones(o.deuda_final_clp)}` : 'Alcanza'}</small>` : `${o.caja_minima_clp < 0 ? millones(o.caja_minima_clp) : ''}<small>${o.por_que_no ? enMillones(punto(o.por_que_no)) : 'No alcanza'}</small>`}</td></tr>`).join('')}</tbody></table>
    ${f.supuestos?.length ? `<details class="letra"><summary>Supuestos usados</summary><ul>${f.supuestos.map(s => `<li>${junto(punto(s))}</li>`).join('')}</ul></details>` : ''}`;
}
const aviso = (a, ultima) => `<div class="decision" data-nivel="${esc(a.severidad)}"><h3>${junto(a.titulo)}</h3>${a.confirmar ? '' : `<p>${junto(punto(a.texto))}</p>`}<small>${esc(a.obra)}. ${junto(punto(a.respaldo))}</small>
  ${a.confirmar && ultima ? '<div class="botones"><button type="button" class="pri" data-decir="Sí">Sí, registrar</button><button type="button" data-decir="No">No</button></div>' : ''}</div>`;
const enlace = u => /^https:\/\//.test(u ?? '') ? u : '';
function macro({cifras, informes, nota}) {
  return `<ul class="cifras">${cifras.map(c => {
    const i = informes[c.hoy.informe], u = enlace(i?.url);
    const pct = /^%\s*/.test(c.unidad), valor = v => `${esc(String(v).replace('.', ','))}${pct ? '&nbsp;%' : ''}`;
    return `<li><b>${valor(c.hoy.valor)}<small>${esc(c.unidad.replace(/^%\s*/, ''))}</small></b><h3>${esc(c.nombre)}</h3><p>${esc(punto(c.efecto_en_caja))}</p>
      <small>${esc(c.hoy.periodo[0].toUpperCase() + c.hoy.periodo.slice(1))}${c.promedio ? `. Promedio ${esc(c.promedio.periodo)}: ${valor(c.promedio.valor)}` : ''}. ${u ? `<a href="${esc(u)}#page=${Number(c.hoy.pagina)}" target="_blank" rel="noopener">` : ''}${esc(i?.titulo)}, página ${Number(c.hoy.pagina)}${u ? '</a>' : ''}</small></li>`;
  }).join('')}</ul>${nota ? `<p class="letra">${esc(nota)}</p>` : ''}`;
}
const DIBUJO = {financiamiento, aviso, macro};   // el semáforo no se repite: está siempre a la vista
function tarjeta(t, ultima) {
  if (!t || !DIBUJO[t.tipo]) return '';
  const cuerpo = DIBUJO[t.tipo](t.datos, ultima);
  return ultima ? `<div class="tarjeta t-${t.tipo}">${cuerpo}</div>` : `<details class="tarjeta t-${t.tipo}"><summary>Ver el detalle</summary>${cuerpo}</details>`;
}
// La primera frase es la respuesta; el resto la explica.
function frases(texto) {
  const [, uno, resto] = texto.match(/^(.+?[.!?])(?:\s+(.*))?$/s) ?? [null, texto, ''];
  return `<p class="dice">${junto(uno)}</p>${resto ? `<p>${junto(resto)}</p>` : ''}`;
}
const burbuja = (m, ultima) => m.de === 'gerente' ? `<article class="yo"><p>${esc(m.texto)}</p></article>`
  : `<article class="alba"><header><b>Alba</b><time datetime="${esc(m.cuando)}">${hora(m.cuando)}</time></header>${frases(m.texto)}${tarjeta(m.tarjeta, ultima)}</article>`;

let vistos = [], ocupada = false, turno = 0;
const suave = () => matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
function pintar(xs, pendiente) {
  const firma = xs.map(m => m.id).join() + (pendiente ?? '');
  if ($('#hilo').dataset.firma === firma) return;
  const hilo = $('#hilo'), abajo = hilo.scrollHeight - hilo.scrollTop - hilo.clientHeight < 80, primera = !hilo.dataset.firma;
  const ultima = xs.findLastIndex(m => m.de === 'asistente');
  hilo.innerHTML = (xs.length ? '' : '<div class="vacio"><h2>Nada urgente por ahora</h2><p>Pregúntame por la caja de una obra o por cómo financiarte.</p></div>') + xs.map((m, i) => burbuja(m, i === ultima && !pendiente)).join('')
    + (pendiente ? `<article class="yo"><p>${esc(pendiente)}</p></article><article class="alba pensando"><header><b>Alba</b></header><p role="status">Revisando<i></i><i></i><i></i></p></article>` : '');
  hilo.dataset.firma = firma;
  if (primera || abajo || pendiente) {   // deja a la vista el comienzo de lo último que dijo Alba
    const m = hilo.lastElementChild;
    const desde = m.previousElementSibling?.classList.contains('yo') ? m.previousElementSibling : m, sube = desde.getBoundingClientRect().top;
    if (getComputedStyle(hilo).overflowY === 'auto') hilo.scrollTo({top: hilo.scrollTop + sube - hilo.getBoundingClientRect().top - 18, behavior: primera ? 'auto' : suave()});
    else if (!primera) scrollTo({top: scrollY + sube - 18, behavior: suave()});   // en el celular se mueve la página entera
  }
}
async function ponerseAlDia() {
  const t = turno;
  try { const xs = await mensajes(); if (t !== turno || ocupada) return; vistos = xs; pintar(vistos); $('#aviso').textContent = ''; }
  catch {
    if (t !== turno || ocupada) return;
    if (vistos.length) $('#aviso').textContent = 'Se perdió la conexión. Lo que ves puede estar atrasado.';
    else { $('#hilo').innerHTML = '<div class="vacio"><h2>No pudimos hablar con Alba</h2><p>No significa que tus obras estén bien: todavía no sabemos.</p><button type="button" class="pri" data-reintentar>Volver a intentar</button></div>'; delete $('#hilo').dataset.firma; }
  }
}
async function enviar(texto) {
  texto = texto.trim();
  if (!texto || ocupada || !enVivo) return;
  ocupada = true; turno++;
  $('#aviso').textContent = ''; $('#escribir .pri').disabled = true;
  pintar(vistos, texto);
  let fallo = false;
  try { await decir(texto, vistos.findLast(m => m.de === 'asistente')?.id ?? null); } catch { fallo = true; }
  ocupada = false;
  await Promise.all([ponerseAlDia(), verObras()]);
  $('#escribir .pri').disabled = false;
  if (fallo) {
    // Si la respuesta se perdió en el camino, puede que el mensaje sí haya llegado: se mira antes de ofrecer repetirlo.
    const llego = vistos.slice(-2).some(m => m.de === 'gerente' && m.texto === texto);
    pintar(vistos);
    if (!llego) { $('#texto').value ||= texto; crecer(); $('#aviso').textContent = 'Tu mensaje no llegó. Lo dejamos escrito para que lo mandes de nuevo.'; }
  }
}
const crecer = () => { const t = $('#texto'); t.style.height = 'auto'; t.style.height = `${Math.min(t.scrollHeight + 2, 160)}px`; };
const mandar = () => { const t = $('#texto').value; if (ocupada || !t.trim()) return; $('#texto').value = ''; crecer(); enviar(t); };

$('#sugerencias').innerHTML = PREGUNTAS.map(p => `<button type="button" data-decir="${p}">${p}</button>`).join('');
$('#escribir').onsubmit = e => { e.preventDefault(); mandar(); };
$('#texto').oninput = crecer;
$('#texto').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); mandar(); } };
document.onclick = e => {
  const b = e.target.closest('[data-decir],[data-reintentar]');
  if (!b) return;
  if (b.dataset.decir) { enviar(b.dataset.decir); $('#texto').focus({preventScroll: true}); } else { verObras(); ponerseAlDia(); }
};
if (!enVivo) { $('.ejemplo').textContent = 'Conversación grabada'; for (const x of document.querySelectorAll('#escribir button,#escribir textarea')) x.disabled = true; }
verObras(); ponerseAlDia();
if (enVivo) setInterval(() => { if (!document.hidden && !ocupada) { verObras(); ponerseAlDia(); } }, 15_000);   // por si Alba tiene algo nuevo que decir
