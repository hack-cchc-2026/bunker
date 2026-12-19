// Alba: escucha, habla y mueve la pantalla del Consejero. Usa los mismos controles que una persona.
// Nunca aprieta Aprobar, Rechazar, Aceptaron ni No aceptaron: eso lo decide una persona.
import {Voz} from './alba-voz.js';
import * as G from './alba-guion.js';
import {API, AGENTES, OBRA, sesion, pedir as leer} from './sesion.js';

const $ = s => document.querySelector(s);
let activa = false, visto = null, escuchando = null, turno = 0, enVivo = false, ultima = null, calculando = false, pregunteDias = false, pregunta = 0;

export async function caso() {
  const id = encodeURIComponent(OBRA);
  const [o, caja, avisos] = await Promise.all([leer(`${API}/proyectos/${id}`), leer(`${API}/proyectos/${id}/caja`), leer(`${AGENTES}/avisos?proyecto=${id}`)]);
  const a = avisos.find(x => x.propuesta?.agente === 'consejero');
  const vivo = a && !['cerrado', 'reemplazado'].includes(a.propuesta.seguimiento);
  const sigue = a?.propuesta.seguimiento === 'cerrado' && a.vigente !== false && a.propuesta.sin_actuar?.sin_caja ? a.propuesta : null;   // rechazar no quita el atraso
  const cambio = a?.propuesta.seguimiento === 'cerrado' && a.vigente === false && a.propuesta.sin_actuar?.sin_caja ? a.propuesta.evento.dias_pago : null;
  return {obra: {...o, caja, sigue, cambio}, p: vivo ? a.propuesta : null, quien: a?.decidido_por, clave: a ? `${a.id} ${a.propuesta.seguimiento} ${a.vigente}` : 'nada'};
}

// --- Lo que Alba puede hacer en la pantalla ---
const DONDE = {
  aviso: () => $('.portada') ?? DONDE.constructora() ?? DONDE.grafico(),   // la cifra y la frase que se leyó en el correo
  constructora: () => $('#curvas section:nth-of-type(1)'), contratista: () => $('#curvas section:nth-of-type(2)'),
  grafico: () => $('.dos section'), curvas: () => $('#curvas'), correo: () => $('#correo')?.closest('.panel'), opciones: () => $('.opciones'), evento: () => ($('#evento')?.closest('details:not([open])') ? $('#correo') : $('#evento'))?.closest('.panel'),   // el plazo puede estar plegado bajo el correo
  decision: () => $('#accion .panel') ?? $('#responder')?.closest('.panel'),
};
function enfocar(el) {
  document.querySelectorAll('.alba-foco').forEach(x => x.classList.remove('alba-foco'));
  if (!el) return;
  el.classList.add('alba-foco');
  const r = el.getBoundingClientRect(), barra = $('#alba'), libre = innerHeight - (getComputedStyle(barra).position === 'fixed' ? barra.offsetHeight : 0);
  if (r.top < 0 || r.bottom > libre) scrollBy({top: r.height > libre ? r.top - 16 : r.top - (libre - r.height) / 2, behavior: 'smooth'});
}
// Si la persona ya escribió su nombre, un motivo o corrigió el mensaje, está por decidir: hablar no le cambia la opción ni la propuesta.
let corrigio = false;
$('#consejo').addEventListener('input', ev => { if (ev.target.id === 'mensaje') corrigio = true; });
const firmando = () => corrigio || ['#persona', '#motivo'].some(q => $(q)?.value.trim());
export function senalar(marca) {
  const [que, id] = marca.split('_');
  if (que === 'elegir') { const i = $(`input[name=opcion][value="${id}"]`); if (i && !i.disabled && !i.checked && !firmando()) i.click(); return; }
  enfocar(que === 'opcion' ? $(`input[name=opcion][value="${id}"]`)?.closest('label') : DONDE[que]?.());
}

export const cara = {texto: '', pos: 0, nivel: () => voz.nivel};   // lo que necesita avatar.js para mover los labios
const voz = new Voz((texto, pos) => { cara.texto = texto; cara.pos = pos; $('#alba-dicho').textContent = texto.slice(0, pos); $('#alba-resto').textContent = texto.slice(pos);
    const l = $('#alba-linea'), d = $('#alba-dicho').getClientRects(), u = d[d.length - 1]; if (u) l.scrollTop += u.bottom - l.getBoundingClientRect().top - l.clientHeight * .67; },
  f => { $('#alba-fuente').textContent = ['ElevenLabs', 'voz local'].includes(f) ? '' : f === 'solo subtítulos' ? 'Sin voz: solo subtítulos' : `Con ${f}`; });
let callada = 0;
async function decir(t) {
  if (document.body.classList.contains('en-llamada')) return;   // en la conversación por voz habla la otra Alba
  const n = ++turno; $('#alba').dataset.estado = 'habla';
  await voz.decir(t, senalar);
  if (n === turno) callada = Date.now();
  if (n === turno) { $('#alba').dataset.estado = 'lista'; enfocar(null); }
}

async function calcular(dias, c, n) {
  if ($('#consejo').inert) {   // hay un cálculo en curso y la pantalla ignoraría este: se espera, y vale lo último que preguntó
    decir(G.FRASES.calculando);
    while ($('#consejo').inert) { await new Promise(r => setTimeout(r, 100)); if (n !== pregunta) return; }
    c = await caso(); if (n !== pregunta) return;
    visto = c.clave;
  }
  if (c.p?.seguimiento === 'espera_respuesta' && !$('#evento')) return decir(G.FRASES.esperaRespuesta);
  if (c.p?.seguimiento === 'espera_decision' && c.p.evento.dias_pago === dias) return decir(G.estado(c.obra, c.p, c.quien));
  if (firmando()) return decir(G.FRASES.firmando);
  const form = $('#evento'), campo = $('#dias');
  if (!form) return decir(G.FRASES.noEntendi);
  const caja = form.closest('details'); if (caja) caja.open = true;
  campo.value = dias;
  if (!form.reportValidity()) return;
  decir(G.FRASES.calculando); enfocar(DONDE.evento());
  form.requestSubmit();   // el cambio en la pantalla hace que Alba cuente el resultado
}

async function atender(texto) {
  texto = texto.trim(); if (!texto) return;
  const n = ++pregunta;   // si pregunta otra cosa antes de la respuesta, la anterior ya no se dice
  activar(); voz.callar(); $('#alba-oido').textContent = `«${texto}»`; $('#alba').dataset.estado = 'piensa';
  try {
    // Si Alba acaba de preguntar a cuántos días, «a 75» basta como respuesta.
    const dicho = G.entender(texto), respuesta = pregunteDias && !dicho && G.diasEn(texto); pregunteDias = dicho?.accion === 'dudar';
    const orden = dicho ?? (respuesta ? {accion: 'atraso', dias: respuesta} : await preguntarModelo(texto));
    if (n !== pregunta) return;
    if (orden?.accion === 'callar') { $('#alba').dataset.estado = 'lista'; return enfocar(null); }
    if (!orden) return decir(G.FRASES.noEntendi);
    const c = await caso(), {accion, dias} = orden; if (n !== pregunta) return;
    visto = c.clave;
    if (accion === 'ayuda') return decir(G.FRASES.ayuda);
    if (accion === 'estado') return decir(G.estado(c.obra, c.p, c.quien));
    if (accion === 'dudar') return decir(G.FRASES.dudar(orden.plazos));   // dos plazos en la frase: pregunta, no adivina
    if (accion === 'atraso') return await calcular(dias, c, n);
    if (!c.p) return decir(G.FRASES.sinCaso);
    if (accion === 'decidir') return decir(sesion ? G.FRASES.decidir.replace('Escribe tu nombre y usa el botón', 'Usa el botón: queda a tu nombre') : G.FRASES.decidir);
    if (accion === 'comparar') return decir(G.comparar(c.p));
    if (accion === 'contratista') return decir(G.contratista(c.p));
    if (accion === 'mensaje') return decir(G.mensaje(c.p));
    const id = accion === 'recomendada' ? c.p.recomendada : accion;
    if (id && firmando() && $('input[name=opcion]:checked')?.value !== id) return decir(G.FRASES.firmando);
    return decir(id ? G.opcion(c.p, id) : G.estado(c.obra, c.p, c.quien));
  } catch (e) { console.warn(e); if (n === pregunta) decir('No pude leer los datos de la obra. Revisa la conexión.'); }
}
// Solo si las reglas no bastan. El modelo elige una acción de la lista; no escribe lo que Alba dice.
async function preguntarModelo(texto) {
  const r = await fetch('/api/entender', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({texto})}).catch(() => null);
  if (r?.status === 401) return dispatchEvent(new Event('bunker:vencida')), null;
  if (!r?.ok) return null;
  const {accion} = await r.json(), dias = G.diasEn(texto);
  return !G.ACCIONES.includes(accion) || (accion === 'atraso' && !dias) ? null : {accion, dias};
}

// --- Cuando el caso cambia, Alba lo cuenta sin que le pregunten ---
let espera;
new MutationObserver(() => { clearTimeout(espera); espera = setTimeout(async () => {
  if (!activa) return;
  if (calculando) { calculando = false; $('#consejo').inert = false; }
  const c = await caso().catch(() => null);
  if (!c || c.clave === visto) return;
  visto = c.clave; corrigio = false;
  if (enVivo) return enfocar((c.p?.seguimiento === 'espera_respuesta' && DONDE.decision()) || DONDE.aviso());   // está hablando la persona: solo muestra
  decir(G.estado(c.obra, c.p, c.quien));
}, 250); }).observe($('#consejo'), {childList: true});
$('#consejo').addEventListener('change', async ev => {
  if (!activa || enVivo || !ev.isTrusted || ev.target.name !== 'opcion') return;
  const c = await caso().catch(() => null); if (c?.p) decir(G.opcion(c.p, ev.target.value));
});
new MutationObserver(() => { const e = $('#error'); if (activa && !e.hidden) decir(e.textContent); }).observe($('#error'), {attributes: true, attributeFilter: ['hidden']});

// --- Barra ---
function activar() {
  voz.activar(); if (activa) return false;
  activa = true; $('#alba').classList.add('activa'); return true;
}
$('#alba-partir').onclick = () => { if (activar()) atenderEstado(); };
const atenderEstado = async () => { try { const c = await caso(); visto = c.clave; decir('Hola, soy Alba, tu analista financiera. ' + G.estado(c.obra, c.p, c.quien)); } catch { decir('No pude leer los datos de la obra.'); } };
$('#alba-callar').onclick = () => { if (enVivo) pararVivo(); turno++; pregunta++; voz.callar(); escuchando?.abort(); $('#alba').dataset.estado = 'lista'; enfocar(null); };
addEventListener('pagehide', () => $('#alba-callar').onclick()); // la voz del navegador sigue hablando si no se corta
$('#alba-form').onsubmit = ev => { ev.preventDefault(); const c = $('#alba-texto'); atender(c.value); c.value = ''; };

const Oido = window.SpeechRecognition || window.webkitSpeechRecognition, mic = $('#alba-mic'), vivo = $('#alba-vivo');
const aviso = t => { $('#alba-oido').textContent = t; };
const FALLAS = {'not-allowed': isSecureContext ? 'El micrófono está bloqueado en el navegador.' : 'El micrófono necesita abrir la página como localhost. Mientras, escríbeme.',
  'no-speech': 'No escuché nada.', 'audio-capture': 'No encuentro un micrófono.', network: 'El reconocimiento de voz no tiene conexión. Escríbeme.', aborted: ''};
const oir = () => { const o = new Oido(); o.lang = 'es-CL'; o.interimResults = true; return o; };
if (!Oido) for (const b of [mic, vivo, $('#alba-sigueme')]) { b.disabled = true; b.title = 'Este navegador no reconoce voz: usa Chrome o escribe'; }
else {
  // Una pregunta: aprietas, hablas y Alba responde.
  mic.onclick = () => {
    if (enVivo) pararVivo();
    if (escuchando) return escuchando.stop();
    activar(); turno++; voz.callar(); enfocar(null);
    const o = escuchando = oir(); let final = '', fallo = '';
    o.onresult = ev => { const t = [...ev.results].map(r => r[0].transcript).join(''); aviso(`«${t}»`); if (ev.results[ev.results.length - 1].isFinal) final = t; };
    o.onerror = ev => { fallo = FALLAS[ev.error] ?? 'No pude escuchar. Escríbeme.'; };
    o.onend = () => { escuchando = null; mic.setAttribute('aria-pressed', 'false'); $('#alba').dataset.estado = 'lista'; if (final) atender(final); else aviso(fallo); };
    mic.setAttribute('aria-pressed', 'true'); $('#alba').dataset.estado = 'escucha'; aviso('Te escucho…'); o.start();
  };
  vivo.onclick = () => enVivo ? pararVivo() : partirVivo();
  $('#alba-sigueme').onclick = partirVivo;
}

// --- En vivo: escucha de corrido y mueve la pantalla mientras la persona habla. Alba solo contesta si la nombran. ---
function pararVivo() { enVivo = false; vivo.setAttribute('aria-pressed', 'false'); vivo.textContent = 'En vivo'; escuchando?.abort(); $('#alba').dataset.estado = 'lista'; enfocar(null); }
function partirVivo() {
  activar(); turno++; voz.callar(); escuchando?.abort(); enVivo = true; ultima = null;
  vivo.setAttribute('aria-pressed', 'true'); vivo.textContent = 'Parar'; aviso('Te sigo mientras hablas. Si quieres que conteste, di «Alba» y pregunta.');
  $('#alba-dicho').textContent = $('#alba-resto').textContent = ''; seguirOyendo();
}
function seguirOyendo() {
  const o = escuchando = oir(); o.continuous = true; $('#alba').dataset.estado = 'escucha';
  o.onresult = ev => { for (let i = ev.resultIndex; i < ev.results.length; i++) oido(ev.results[i][0].transcript, ev.results[i].isFinal); };
  o.onerror = ev => { if (['not-allowed', 'audio-capture', 'network'].includes(ev.error)) { const t = FALLAS[ev.error]; pararVivo(); aviso(t); } };
  o.onend = () => { if (escuchando === o) escuchando = null; if (enVivo) setTimeout(() => { if (enVivo && !escuchando) seguirOyendo(); }, 250); };   // Chrome corta tras un silencio
  o.start();
}
function oido(texto, final) {
  const habla = $('#alba').dataset.estado === 'habla' || Date.now() - callada < 700;
  if (habla && !/(alba|alma|alva|al va).*(para|calla|silencio|basta)/i.test(texto)) return;   // no se escucha a sí misma
  $('#alba-dicho').textContent = texto.trim().slice(-150); $('#alba-resto').textContent = ''; aviso('Te sigo. Di «Alba» para preguntarle.');
  const pregunta = G.paraAlba(texto);
  if (pregunta) { if (final) { ultima = null; atender(pregunta).then(() => { if (enVivo) $('#alba').dataset.estado = 'escucha'; }); } return; }
  const s = G.senalDe(texto), clave = s && s.marca + (s.dias ?? '');
  if (s && clave !== ultima) { ultima = clave; seguir(s); }
  if (final) ultima = null;
}
async function seguir({marca, dias}) {
  if (marca === 'atraso') {   // solo en calma: con un caso abierto, la frase es parte del relato
    const f = $('#evento'); if ($('#curvas') || !f || calculando) return enfocar(DONDE.constructora());
    f.closest('details')?.setAttribute('open', ''); $('#dias').value = dias; enfocar(DONDE.evento()); calculando = true; return f.requestSubmit();
  }
  if (marca === 'leer') { if (!$('#correo') || calculando) return; if (!$('#texto').value.trim()) $('#ejemplo').click(); calculando = true; return $('#correo').requestSubmit(); }
  if (marca === 'correo') { if ($('#correo') && !$('#texto').value.trim()) $('#ejemplo').click(); return enfocar(DONDE.correo()); }
  if (marca === 'recomendada') marca = `elegir_${$('.opcion .sello')?.closest('label').querySelector('input').value}`;
  senalar(marca);
  if (marca.startsWith('elegir')) enfocar(firmando() ? DONDE.decision() : DONDE.curvas());   // que se vea cómo cambian las dos cajas
}
new MutationObserver(() => { if (!$('#error').hidden) calculando = false; }).observe($('#error'), {attributes: true});

// --- Cara: la boca sigue el volumen de la voz y los ojos miran lo que muestra ---
const boca = $('#alba-boca'), dientes = $('#alba-dientes'), ojos = $('#alba-ojos'), pupilas = $('#alba-pupilas'), cabeza = $('#alba-cabeza'), cejas = $('#alba-cejas'), onda = $('#alba-onda');
const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
let abre = 0, px = 0, py = 0, pestaneo = 2000;
(function dibujar(ms = 0) {
  const t = ms / 1000, e = $('#alba').dataset.estado, foco = $('.alba-foco');
  abre += ((e === 'habla' ? Math.min(1, voz.nivel * 1.3) : 0) - abre) * .4;
  const h = abre * 13, w = 15 - abre * 3;
  boca.setAttribute('d', `M${100 - w} 139Q100 ${143 - h * .25} ${100 + w} 139Q100 ${147 + h * 1.5} ${100 - w} 139Z`); dientes.setAttribute('opacity', abre > .25 ? 1 : 0);
  let mx = 0, my = 0;
  if (e === 'piensa') { mx = 2.5; my = -4; }
  else if (foco) { const r = foco.getBoundingClientRect(), c = cabeza.getBoundingClientRect(), dx = r.x + r.width / 2 - c.x, dy = r.y + r.height / 2 - c.y, d = Math.hypot(dx, dy) || 1; mx = 4.5 * dx / d; my = 3.5 * dy / d; }
  px += (mx - px) * .12; py += (my - py) * .12; pupilas.setAttribute('transform', `translate(${px} ${py})`);
  if (ms > pestaneo + 140) pestaneo = ms + 2200 + Math.random() * 2800;
  ojos.setAttribute('transform', ms > pestaneo ? 'translate(0 104) scale(1 .08) translate(0 -104)' : '');
  const giro = quieto ? 0 : e === 'escucha' ? 4 : Math.sin(t * 1.1) * 1.2 + abre * Math.sin(t * 7) * 1.5;
  cabeza.setAttribute('transform', `rotate(${giro} 100 160) translate(0 ${quieto ? 0 : Math.sin(t * 1.6) * 1.2})`);
  cejas.setAttribute('transform', `translate(0 ${e === 'escucha' ? -4 : -abre * 3})`);
  onda.setAttribute('r', 92 + (e === 'habla' ? abre * 7 : e === 'escucha' ? 3 + 3 * Math.sin(t * 5) : 0)); onda.setAttribute('stroke', e === 'escucha' ? '#7fe0c4' : '#ff6f1f');
  requestAnimationFrame(dibujar);
})();
fetch('/api/entender', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({texto: 'hola'})}).catch(() => {});   // deja cargado el modelo local

// --- Para la conversación por voz (alba-llamada.js), además de caso() y senalar() ---
// Vuelve a leer el caso en la pantalla, por si la conversación lo cambió.
export async function actualizar() {
  let lectura; dispatchEvent(new CustomEvent('bunker:actualizar', {detail: {hecho: p => { lectura = p; }}})); await lectura;
}
