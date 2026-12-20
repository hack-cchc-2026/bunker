// Variante B: conversación con Alba. Respuestas preparadas para el mockup; no usa un modelo ni guarda nada.
import {activarVotos, valoracion} from './valoracion.js';
import {CASOS, barra} from './casos.js';

const esc = (t) => t.replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const hilo = [];
let ctx, pensando = false;
const caso = (id) => CASOS.find((c) => c.id === id);

const alerta = (c) => `<div class="al" style="--tono:${c.tono}"><p class="dice">${c.dice}</p><p>${c.detalle}</p>${barra(c.barra)}<div class="acc"><button class="pri" data-pide="salidas" data-caso="${c.id}">Ver las salidas</button></div></div>`;
const fila = (c) => `<button class="linea" data-pide="caso" data-caso="${c.id}"><span class="luz ${ctx.decidido(c) ? 'amarillo' : 'rojo'}">${ctx.decidido(c) ? 'Decidido' : 'Mal'}</span><span><b>${c.nombre}</b><small>${c.corto}</small></span><em class="num">${c.cifra}</em></button>`;
const salidas = (c) => `<p class="dice">${c.nombre}: yo partiría por la primera.</p><ul class="opciones">${c.salidas.map(([t, d, si]) => `<li class="${si ? 'si' : ''}"><b>${t}</b><small>${d}</small></li>`).join('')}</ul><p><small>Decide: ${c.decide}. Me baso en: ${c.fuente}.</small></p><div class="acc"><button class="pri" data-pide="aprobar" data-caso="${c.id}">Aprobar la primera</button><button data-pide="no" data-caso="${c.id}">Ahora no</button></div>`;
const reporte = () => `<p class="dice">Tu reporte está listo.</p><p>Es un PDF con los tres casos: qué pasa, cuánto cuesta y qué se puede hacer.</p><div class="acc"><a class="boton pri" href="reporte-bunker.pdf" target="_blank">Abrir el PDF</a><a class="boton" href="#/reporte">Ver el correo</a></div>`;

function responder(t) {
  const q = t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  if (/reporte|pdf|correo|informe/.test(q)) return reporte();
  const c = /mirador|firm|oferta|margen/.test(q) ? 'mirador' : /colegio|llega|plazo|gantt|fecha|atras/.test(q) ? 'colegio' : /t3|caja|factoring|banco|pag|plata/.test(q) ? 'edificio' : null;
  if (c) return /salida|que hago|hago|opcion|factoring|banco|puedo|conviene/.test(q) ? salidas(caso(c)) : alerta(caso(c));
  if (/obra|como va|hoy|alerta|resumen/.test(q)) return CASOS.map((x) => `<p><b>${x.nombre}:</b> ${x.corto.toLowerCase()}, ${x.cifra}.</p>`).join('');
  return '<p>En este mockup puedo hablar de Mirador, Colegio y Edificio T3, o prepararte el reporte.</p>';
}
function decir(de, html) { hilo.push({de, html}); dibujar(); }
function contestar(html) { pensando = true; dibujar(); setTimeout(() => { pensando = false; decir('alba', html); }, matchMedia('(prefers-reduced-motion:reduce)').matches ? 0 : 650); }
function preguntar(t) { if (!t.trim() || pensando) return; hilo.push({de: 'yo', html: `<p>${esc(t)}</p>`}); contestar(responder(t)); }

const CHISPA = '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M11 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM19 16v5M16.5 18.5h5"/></svg>';
function dibujar() {
  const h = document.querySelector('#hilo');
  if (!h) return;
  activarVotos(h);
  h.innerHTML = hilo.map((m, i) => `<div class="m ${m.de}">${m.de === 'alba' ? `<p class="firma">${CHISPA}Alba</p>` : ''}${m.html}${m.de === 'alba' ? valoracion('general', i) : ''}</div>`).join('') + (pensando ? `<div class="m alba"><p class="firma">${CHISPA}Alba</p><p class="puntos" aria-label="Alba está pensando"><i></i><i></i><i></i></p></div>` : '');
  const ult = h.lastElementChild;
  if (hilo.length > 1) ult.scrollIntoView({block: 'nearest'}); else h.scrollTop = 0;
  if (hilo.length > 1 && ult.offsetHeight > h.clientHeight) h.scrollTop = ult.offsetTop - 12;
}
export function vistaChat(c) {
  ctx = c;
  if (!hilo.length) hilo.push({de: 'alba', html: `<p>Revisé tus cinco obras. Tres están mal. La más urgente es Edificio T3:</p>${alerta(caso('edificio'))}`});
  return `<div class="chat"><section class="lado"><h1>Tus obras</h1><div class="lista-b">${[...CASOS].reverse().map(fila).join('')}${ctx.otras.map(([n, c, l, d]) => `<a class="linea" href="#/obras/${n[0]}"><span class="luz ${c}">${l}</span><span><b>${n[1]}</b><small>${d}</small></span></a>`).join('')}</div></section>
  <section class="charla" aria-label="Conversación con Alba"><div id="hilo" role="log" aria-live="polite" tabindex="0"></div><form id="escribe"><div class="sug-b">${['¿Qué hago en Edificio T3?', '¿Cómo van mis obras?', 'Prepara el reporte'].map((t) => `<button type="button" data-dice="${t}">${t}</button>`).join('')}</div><div class="caja-t"><label class="saltar" for="texto">Escríbele a Alba</label><input id="texto" placeholder="Pregúntale a Alba" autocomplete="off" maxlength="300"><button class="pri">Enviar</button></div><small>Alba compara y propone. No firma, no paga y no envía nada.</small></form></section></div>`;
}
export const alMostrar = dibujar;
export const preguntarDesdeInicio = (t) => { location.hash = '#/chat'; setTimeout(() => preguntar(t), 80); };
document.addEventListener('submit', (e) => { if (e.target.id !== 'escribe') return; e.preventDefault(); const t = document.querySelector('#texto'); preguntar(t.value); t.value = ''; });
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-dice],[data-pide]');
  if (!b || pensando) return;
  if (b.dataset.dice) return preguntar(b.dataset.dice);
  const c = caso(b.dataset.caso), yo = (t) => hilo.push({de: 'yo', html: `<p>${t}</p>`});
  const hace = {
    caso: () => { yo(`¿Qué pasa en ${c.nombre}?`); contestar(alerta(c)); },
    salidas: () => { yo(`Muéstrame las salidas de ${c.nombre}`); contestar(salidas(c)); },
    no: () => { yo('Ahora no'); contestar(`<p>${c.nombre} sigue abierto. Te lo vuelvo a mostrar en el próximo reporte.</p>`); },
    aprobar: () => { yo('Apruébalo'); contestar(`<p class="dice">¿Confirmas para ${c.nombre}?</p><p>${c.salidas[0][0]}. Se registra como ejemplo en esta pestaña. No envío ni firmo nada.</p><div class="acc"><button class="pri" data-pide="confirmar" data-caso="${c.id}">Sí, confirmo</button><button data-pide="no" data-caso="${c.id}">No</button></div>`); },
    confirmar: () => { ctx.decidir(c); yo('Sí, confirmo'); contestar(`<p class="dice">Listo, quedó aprobado.</p><p>El siguiente paso lo da una persona: ${c.decide.toLowerCase()}. La decisión queda en esta pestaña. No se envió nada.</p>`); },
  };
  hace[b.dataset.pide]?.();
});
