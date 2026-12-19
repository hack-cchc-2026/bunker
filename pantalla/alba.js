// Alba: escucha, habla y mueve la pantalla del Consejero. Usa los mismos controles que una persona.
// Nunca aprieta Aprobar, Rechazar, Aceptaron ni No aceptaron: eso lo decide una persona.
import {Voz} from './alba-voz.js';
import * as G from './alba-guion.js';

const BASE = `http://${location.hostname}`, OBRA = new URLSearchParams(location.search).get('obra') || 'edificio-t3-constructora';
const $ = s => document.querySelector(s), leer = u => fetch(u).then(r => { if (!r.ok) throw new Error(`error ${r.status}`); return r.json(); });
let activa = false, visto = null, escuchando = null, turno = 0;

async function caso() {
  const id = encodeURIComponent(OBRA);
  const [o, caja, avisos] = await Promise.all([leer(`${BASE}:19005/proyectos/${id}`), leer(`${BASE}:19005/proyectos/${id}/caja`), leer(`${BASE}:19007/avisos?proyecto=${id}`)]);
  const a = avisos.find(x => x.propuesta?.agente === 'consejero');
  const vivo = a && !['cerrado', 'reemplazado'].includes(a.propuesta.seguimiento);
  return {obra: {...o, caja}, p: vivo ? a.propuesta : null, quien: a?.decidido_por, clave: a ? `${a.id} ${a.propuesta.seguimiento}` : 'nada'};
}

// --- Lo que Alba puede hacer en la pantalla ---
const DONDE = {
  constructora: () => $('#curvas section:nth-of-type(1)'), contratista: () => $('#curvas section:nth-of-type(2)'),
  grafico: () => $('.dos section'), opciones: () => $('.opciones'), evento: () => ($('#evento')?.closest('details:not([open])') ? $('#correo') : $('#evento'))?.closest('.panel'),   // el plazo puede estar plegado bajo el correo
  decision: () => $('#accion .panel') ?? $('#responder')?.closest('.panel'),
};
function enfocar(el) {
  document.querySelectorAll('.alba-foco').forEach(x => x.classList.remove('alba-foco'));
  if (!el) return;
  el.classList.add('alba-foco');
  const r = el.getBoundingClientRect(), libre = innerHeight - $('#alba').offsetHeight;
  if (r.top < 0 || r.bottom > libre) scrollBy({top: r.height > libre ? r.top - 16 : r.top - (libre - r.height) / 2, behavior: 'smooth'});
}
function senalar(marca) {
  const [que, id] = marca.split('_');
  if (que === 'elegir') { const i = $(`input[name=opcion][value="${id}"]`); if (i && !i.disabled && !i.checked) i.click(); return; }
  enfocar(que === 'opcion' ? $(`input[name=opcion][value="${id}"]`)?.closest('label') : DONDE[que]?.());
}

const voz = new Voz((texto, pos) => { $('#alba-dicho').textContent = texto.slice(0, pos); $('#alba-resto').textContent = texto.slice(pos);
    const l = $('#alba-linea'), d = $('#alba-dicho').getClientRects(), u = d[d.length - 1]; if (u) l.scrollTop += u.bottom - l.getBoundingClientRect().top - l.clientHeight * .67; },
  f => { $('#alba-fuente').textContent = f === 'ElevenLabs' ? '' : f === 'solo subtítulos' ? 'Sin voz: solo subtítulos' : `Con ${f}`; });
async function decir(t) {
  const n = ++turno; $('#alba').dataset.estado = 'habla';
  await voz.decir(t, senalar);
  if (n === turno) { $('#alba').dataset.estado = 'lista'; enfocar(null); }
}

async function calcular(dias, c) {
  if (c.p?.seguimiento === 'espera_respuesta' && !$('#evento')) return decir(G.FRASES.esperaRespuesta);
  if (c.p?.seguimiento === 'espera_decision' && c.p.evento.dias_pago === dias) return decir(G.estado(c.obra, c.p, c.quien));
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
  activar(); voz.callar(); $('#alba-oido').textContent = `«${texto}»`; $('#alba').dataset.estado = 'piensa';
  try {
    const orden = G.entender(texto) ?? await preguntarModelo(texto);
    if (orden?.accion === 'callar') { $('#alba').dataset.estado = 'lista'; return enfocar(null); }
    if (!orden) return decir(G.FRASES.noEntendi);
    const c = await caso(), {accion, dias} = orden; visto = c.clave;
    if (accion === 'ayuda') return decir(G.FRASES.ayuda);
    if (accion === 'estado') return decir(G.estado(c.obra, c.p, c.quien));
    if (accion === 'atraso') return calcular(dias, c);
    if (!c.p) return decir(G.FRASES.sinCaso);
    if (accion === 'decidir') return decir(G.FRASES.decidir);
    if (accion === 'comparar') return decir(G.comparar(c.p));
    if (accion === 'contratista') return decir(G.contratista(c.p));
    if (accion === 'mensaje') return decir(G.mensaje(c.p));
    const id = accion === 'recomendada' ? c.p.recomendada : accion;
    return decir(id ? G.opcion(c.p, id) : G.estado(c.obra, c.p, c.quien));
  } catch (e) { console.warn(e); decir('No pude leer los datos de la obra. Revisa la conexión.'); }
}
// Solo si las reglas no bastan. El modelo elige una acción de la lista; no escribe lo que Alba dice.
async function preguntarModelo(texto) {
  const r = await fetch('/api/entender', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({texto})}).catch(() => null);
  if (!r?.ok) return null;
  const {accion} = await r.json(), dias = G.diasEn(texto);
  return !G.ACCIONES.includes(accion) || (accion === 'atraso' && !dias) ? null : {accion, dias};
}

// --- Cuando el caso cambia, Alba lo cuenta sin que le pregunten ---
let espera;
new MutationObserver(() => { clearTimeout(espera); espera = setTimeout(async () => {
  if (!activa) return;
  const c = await caso().catch(() => null);
  if (!c || c.clave === visto) return;
  visto = c.clave; decir(G.estado(c.obra, c.p, c.quien));
}, 250); }).observe($('#consejo'), {childList: true});
$('#consejo').addEventListener('change', async ev => {
  if (!activa || !ev.isTrusted || ev.target.name !== 'opcion') return;
  const c = await caso().catch(() => null); if (c?.p) decir(G.opcion(c.p, ev.target.value));
});
new MutationObserver(() => { const e = $('#error'); if (activa && !e.hidden) decir(e.textContent); }).observe($('#error'), {attributes: true, attributeFilter: ['hidden']});

// --- Barra ---
function activar() {
  voz.activar(); if (activa) return false;
  activa = true; $('#alba').classList.add('activa'); return true;
}
$('#alba-partir').onclick = () => { if (activar()) atenderEstado(); };
const atenderEstado = async () => { try { const c = await caso(); visto = c.clave; decir('Hola, soy Alba. ' + G.estado(c.obra, c.p, c.quien)); } catch { decir('No pude leer los datos de la obra.'); } };
$('#alba-callar').onclick = () => { turno++; voz.callar(); escuchando?.abort(); $('#alba').dataset.estado = 'lista'; enfocar(null); };
$('#alba-form').onsubmit = ev => { ev.preventDefault(); const c = $('#alba-texto'); atender(c.value); c.value = ''; };

const Oido = window.SpeechRecognition || window.webkitSpeechRecognition, mic = $('#alba-mic');
function aviso(t) { $('#alba-oido').textContent = t; }
if (!Oido) { mic.disabled = true; mic.title = 'Este navegador no reconoce voz: usa Chrome o escribe'; }
else mic.onclick = () => {
  if (escuchando) return escuchando.stop();
  activar(); turno++; voz.callar(); enfocar(null);
  const o = escuchando = new Oido(); o.lang = 'es-CL'; o.interimResults = true; let final = '', fallo = '';
  o.onresult = ev => { const t = [...ev.results].map(r => r[0].transcript).join(''); aviso(`«${t}»`); if (ev.results[ev.results.length - 1].isFinal) final = t; };
  o.onerror = ev => { fallo = {'not-allowed': isSecureContext ? 'El micrófono está bloqueado en el navegador.' : 'El micrófono necesita abrir la página como localhost. Mientras, escríbeme.',
    'no-speech': 'No escuché nada.', network: 'El reconocimiento de voz no tiene conexión. Escríbeme.', aborted: ''}[ev.error] ?? 'No pude escuchar. Escríbeme.'; };
  o.onend = () => { escuchando = null; mic.setAttribute('aria-pressed', 'false'); $('#alba').dataset.estado = 'lista'; if (final) atender(final); else aviso(fallo); };
  mic.setAttribute('aria-pressed', 'true'); $('#alba').dataset.estado = 'escucha'; aviso('Te escucho…'); o.start();
};

// --- Cara: un núcleo que late con la voz ---
const lienzo = $('#alba-cara'), g = lienzo.getContext('2d'), quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
let nivel = 0;
(function dibujar(ms = 0) {
  const t = ms / 1000, e = $('#alba').dataset.estado, C = 96, meta = e === 'habla' ? voz.nivel : e === 'escucha' ? .35 + .2 * Math.sin(t * 5) : e === 'piensa' ? .25 : .06;
  nivel += (meta - nivel) * .25; g.clearRect(0, 0, 192, 192);
  const luz = g.createRadialGradient(C, C, 4, C, C, 34 + nivel * 20);
  luz.addColorStop(0, '#fff3ea'); luz.addColorStop(.35, e === 'escucha' ? '#7fe0c4' : '#ff8f4d'); luz.addColorStop(1, '#10302b00');
  g.fillStyle = luz; g.beginPath(); g.arc(C, C, 34 + nivel * 20, 0, 7); g.fill();
  g.lineCap = 'round';
  for (let i = 0; i < 3; i++) {
    const giro = (quieto ? 0 : t * (e === 'piensa' ? 2.4 : .35) * (i % 2 ? -1 : 1)) + i * 2; g.strokeStyle = ['#ff6f1f', '#9fc4b6', '#ffffff'][i]; g.globalAlpha = [1, .8, .45][i]; g.lineWidth = [5, 3, 2][i];
    g.beginPath(); g.arc(C, C, 48 + i * 13 + nivel * 12, giro, giro + 4.4 - i * .7); g.stroke();
  }
  g.globalAlpha = 1; requestAnimationFrame(dibujar);
})();
fetch('/api/entender', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({texto: 'hola'})}).catch(() => {});   // deja cargado el modelo local
