// Subirle un archivo a Alba, con el clip o arrastrándolo. El servidor lo lee; aquí se muestra qué entendió y nada cambia sin el «Sí» de la persona.
// El archivo es de un tercero: su nombre y su texto entran siempre con textContent, nunca como HTML.
import {enVivo} from './gerente-datos.js';
import {gantt} from './alba-gantt.js';
import {cartaUsada, EN_3D, ganttLeida} from './simulacion.js';
const $ = s => document.querySelector(s);
const quieto = matchMedia('(prefers-reduced-motion: reduce)'), TOPE = 10 * 1024 * 1024;
const nodo = (tipo, clase, texto, ...hijos) => { const n = document.createElement(tipo); if (clase) n.className = clase; if (texto) n.textContent = texto; n.append(...hijos.filter(Boolean)); return n; };
const dibujo = d => { const t = document.createElement('template'); t.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`; return t.content.firstChild; };
const CLIP = 'M20 11.5l-8.2 8.2a5.3 5.3 0 0 1-7.5-7.5L12.8 3.7a3.5 3.5 0 0 1 5 5l-8.5 8.5a1.8 1.8 0 0 1-2.5-2.5l7.7-7.7', HOJA = 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6';
const dias = n => n === 1 ? '1 día' : `${n} días`;

async function pedir(ruta, body, mas = {}) {
  const r = await fetch(`/v1/archivos${ruta}`, {method: 'POST', body, signal: AbortSignal.timeout(95_000), headers: {'X-Bunker-Pantalla': '1', ...mas}});
  const x = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof x.detail === 'string' ? x.detail : 'No pude leer el archivo. Intenta de nuevo');
  return x;
}

const elige = Object.assign(nodo('input'), {type: 'file', id: 'archivo', accept: '.xlsx,.pdf,.txt,.md', hidden: true});
const clip = Object.assign(nodo('button', '', '', dibujo(CLIP)), {type: 'button', id: 'clip', title: 'Subir un archivo', disabled: !enVivo});
clip.setAttribute('aria-label', 'Subirle un archivo a Alba');
($('#mic') ?? $('.caja-texto .pri')).before(clip, elige);
const suelta = nodo('div', 'suelta', '', nodo('p', '', 'Suéltalo aquí y Alba lo lee', nodo('small', '', 'Carta Gantt en Excel, PDF con texto, .txt o .md')));
suelta.hidden = true; $('.charla').append(suelta);

let leyendo = false;
const aviso = t => { $('#aviso').textContent = t; };
// Deja a la vista el final, con sus botones. Si la tarjeta no cabe entera, su comienzo.
const alFinal = art => {
  const h = $('#hilo'), propio = getComputedStyle(h).overflowY === 'auto', techo = (propio ? h.getBoundingClientRect().top : $('body>header').offsetHeight) + 16;
  const inicio = (art.querySelector('.entendio') ?? art).getBoundingClientRect().top - techo, fin = art.getBoundingClientRect().bottom - $('#escribir').getBoundingClientRect().top + (propio ? 24 : 16), top = art.querySelector('.botones') && !art.querySelector('.g-caja') ? fin : Math.min(inicio, fin);
  (propio ? h : window).scrollBy({top, behavior: quieto.matches ? 'auto' : 'smooth'});
};
// La persona dijo «Sí» y espera la respuesta: cuando Alba habla, se muestra. Si entretanto se puso a mirar otra cosa, solo se le avisa.
function esperarAAlba() {
  const nuevo = $('#nuevo'), fin = new AbortController(), o = new MutationObserver(() => { if (!nuevo.hidden) { fin.abort(); nuevo.click(); } });
  fin.signal.onabort = () => o.disconnect();
  o.observe(nuevo, {attributeFilter: ['hidden']}); setTimeout(() => fin.abort(), 30_000);
  for (const x of ['wheel', 'touchstart', 'keydown', 'pointerdown']) addEventListener(x, () => fin.abort(), {signal: fin.signal, passive: true});
}
function espera(texto) { const p = nodo('p', 'espera', texto); p.append(nodo('i'), nodo('i'), nodo('i')); return p; }

async function subir(f) {
  if (!f || !enVivo) return;
  if (leyendo) return aviso('Espera a que termine de leer el otro archivo.');
  if (f.size > TOPE) return aviso('El archivo pasa de 10 MB. Sube uno más liviano.');
  leyendo = true; aviso(''); clip.setAttribute('aria-disabled', true);
  const cuerpo = nodo('div', 'respuesta', '', espera('Leyendo')), art = nodo('article', 'archivo', '', nodo('p', 'subido', '', dibujo(HOJA), nodo('span', '', f.name)), cuerpo);
  art.dataset.aparte = 1; art.tabIndex = -1; art.setAttribute('aria-busy', true); $('#hilo').append(art); alFinal(art);
  let t;
  try { t = await pedir('', f, {'Content-Type': 'application/octet-stream', 'X-Bunker-Nombre': encodeURIComponent([...f.name].slice(-80).join(''))}); }
  catch (e) { t = {estado: 'no_se_lee', motivo: e.name === 'TimeoutError' ? 'El archivo tardó mucho. Intenta de nuevo' : e instanceof TypeError ? 'No pude leerlo. Revisa la conexión o elígelo de nuevo' : e.message}; }
  leyendo = false; clip.removeAttribute('aria-disabled'); art.removeAttribute('aria-busy');
  cuerpo.replaceChildren(tarjeta(t, art)); alFinal(art);
}

const cita = c => nodo('figure', '', '', nodo('blockquote', '', `«${c.frase}»`), nodo('figcaption', '', `Página ${c.pagina}`));
const punto = s => /[.!?]$/.test(s) ? s : `${s}.`;
function tarjeta(t, art) {
  const caja = nodo('section', 'entendio', '', nodo('header', '', '', nodo('b', '', 'Alba'), t.tema && nodo('span', 'tema', `Carpeta: ${t.tema_nombre}`)));
  caja.dataset.estado = t.estado;
  if (t.estado === 'no_se_lee') caja.append(nodo('h3', '', 'No pude leerlo'), nodo('p', '', `${punto(t.motivo)} No cambié nada.`));
  else if (t.estado === 'revisar') caja.append(nodo('h3', '', t.dias ? `Dice que pagarán a ${dias(t.dias)}` : 'Lo revisa una persona'), ...t.citas.map(cita), nodo('p', '', `${punto(t.motivo)} No cambié nada.`));
  else if (t.estado === 'contrato') contrato(t, caja);
  else if (t.estado === 'gantt') { gantt(t.gantt, caja, nodo); const ruta = ganttLeida(art.querySelector('.subido span').textContent, t.gantt); if (ruta) caja.querySelector('.g-cabeza .botones').prepend(al3d(ruta)); }
  else pago(t, caja, art);
  return caja;
}

// Lo que dice el contrato, al lado de lo que Bunker usa hoy. No hay nada que aprobar aquí: no cambia ninguna cifra.
const cifra = (n, unidad) => unidad === 'días' ? dias(n) : `${n.toLocaleString('es-CL', {maximumFractionDigits: 3})}\u00a0${unidad}`;
function contrato(t, caja) {
  const distintas = t.condiciones.filter(c => c.valor != null && c.vigente && c.vigente.valor !== c.valor).length;
  caja.append(nodo('h3', '', distintas ? `El contrato dice otra cosa en ${distintas === 1 ? 'una condición' : `${distintas} condiciones`}` : 'Es un contrato'), nodo('p', '', [t.obra && `${t.obra.nombre}.`, t.motivo && punto(t.motivo), 'No cambié ninguna cifra.'].filter(Boolean).join(' ')));
  const lista = nodo('ul', 'condiciones');
  for (const c of t.condiciones) {
    const igual = c.valor != null && c.vigente?.valor === c.valor, v = c.vigente;
    const dice = !v ? '' : igual ? 'Igual a lo que usa Bunker' : `Hoy Bunker usa ${cifra(v.valor, c.unidad)}${v.confirmada ? '' : ', sin confirmar'}`;
    const li = nodo('li', '', '', nodo('h4', '', c.nombre + (/del contrato/.test(c.unidad) ? ', sobre el contrato' : '')), nodo('b', '', c.valor != null ? cifra(c.valor, c.unidad).replace(/ del contrato$/, '') : c.citas.length ? 'No queda claro' : 'No la encontré'), dice && nodo('span', 'hoy', dice), ...c.citas.map(cita), c.dudas.length && nodo('p', 'duda', `Para revisar: ${c.dudas.map(punto).join(' ')}`));
    if (v && c.valor != null && !igual) li.dataset.distinta = 1;
    lista.append(li);
  }
  caja.append(lista, nodo('p', 'despues', 'Las condiciones las confirma el administrador de contrato.'));
}

// Cada archivo abre su propia simulación: este enlace no cambia aunque después se suba otro.
const al3d = ruta => Object.assign(nodo('a', 'pri al3d', 'Ver esta obra en 3D'), {href: ruta});

function pago(t, caja, art) {
  const h = nodo('h3', 'plazo', 'Pagarán a ', nodo('strong', '', dias(t.dias))), antes = t.vigente && (t.vigente === t.dias ? 'Es el mismo plazo que ya estaba avisado.' : `Hasta ahora el aviso era a ${dias(t.vigente)}.`);
  caja.append(h, nodo('p', '', [t.obra && `${t.obra.nombre}.`, antes].filter(Boolean).join(' ')), ...t.citas.map(cita));
  const si = Object.assign(nodo('button', 'pri', 'Sí, úsalo'), {type: 'button'}), no = Object.assign(nodo('button', '', 'No'), {type: 'button'}), dice = nodo('p', 'despues', 'Con tu «Sí», los agentes revisan la obra con este plazo.');
  let obra = t.obra?.obra_id;
  if (!obra) {   // el archivo no dice de qué obra es: se pregunta, no se supone
    const grupo = nodo('fieldset', 'cual', '', nodo('legend', '', 'No dice de qué obra es. ¿Cuál es?'));
    for (const o of t.obras) {
      const r = Object.assign(nodo('input'), {type: 'radio', name: `obra-${t.id}`, value: o.obra_id, onchange: () => { obra = o.obra_id; si.disabled = false; }});
      grupo.append(nodo('label', '', '', r, nodo('span', '', o.nombre)));
    }
    si.disabled = true; caja.append(grupo);
  }
  const botones = nodo('div', 'botones', '', si, no);
  let va = false;   // el segundo clic no hace nada; si igual llegara, el servidor responde lo mismo
  const decidir = async usar => {
    if (va) return;
    va = true; const ya = espera(usar ? 'Los agentes revisan la obra' : 'Un momento'); botones.replaceWith(ya); dice.remove(); caja.querySelectorAll('input').forEach(i => { i.disabled = true; });
    art.setAttribute('aria-busy', true); art.focus({preventScroll: true}); alFinal(art);
    try {
      const r = await pedir(`/${t.id}/decision`, JSON.stringify({usar, obra_id: obra ?? null}), {'Content-Type': 'application/json'});
      const resto = r.motivo.replace(/^Pagarán a \d+ días?\.?\s*/, '');
      ya.replaceWith(nodo('p', r.usado ? 'listo' : 'despues', r.usado ? resto ? punto(resto) : 'Listo. Los agentes ya revisaron la obra con este plazo.' : punto(r.motivo)));
      if (r.usado && (obra ?? t.obra?.obra_id) === EN_3D.obra_id) caja.append(nodo('div', 'botones', '', al3d(cartaUsada(art.querySelector('.subido span').textContent, t.dias))));
      if (r.usado) { esperarAAlba(); dispatchEvent(new Event('bunker:al-dia')); }
    } catch (e) {   // si la respuesta se perdió, se puede repetir: se manda una sola vez
      va = false; ya.replaceWith(botones); dice.textContent = e.name === 'TimeoutError' || e instanceof TypeError ? 'No alcancé a saber si se usó. Toca de nuevo.' : punto(e.message); dice.setAttribute('role', 'alert'); caja.append(dice);
      caja.querySelectorAll('input').forEach(i => { i.disabled = false; });
    }
    art.removeAttribute('aria-busy');
  };
  si.onclick = () => decidir(true); no.onclick = () => decidir(false);
  caja.append(botones, dice);
}

clip.onclick = () => leyendo ? subir({}) : elige.click();
elige.onchange = () => { const f = elige.files[0]; elige.value = ''; subir(f); };

// Con una carta esperando respuesta, un «sí» escrito no dice a cuál pregunta contesta: podría aprobar otra decisión. Se pide el botón.
addEventListener('submit', e => {
  if (e.target.id !== 'escribir' || !$('#hilo .entendio .botones button.pri:not(.g-cabeza *)') || !/^[\s¡!«"]*(s[ií]|ok|okey|dale|ya|bueno|claro|confirmo|de acuerdo|registra|apru[eé]balo)(?![a-záéíóúñ]).{0,25}$/i.test($('#texto').value)) return;
  e.preventDefault(); e.stopImmediatePropagation();
  aviso($('#hilo .decision .botones') ? 'Hay dos preguntas abiertas. Toca el botón de la que quieras responder.' : 'Toca «Sí, úsalo» o «No» en la carta que subiste.');
}, true);

// Arrastrar: la página entera lo recibe, para que soltarlo afuera no cierre la conversación. `adentro` cuenta entradas y salidas.
let adentro = 0;
const trae = e => e.dataTransfer?.types.includes('Files');
const ver = si => { suelta.hidden = !si; if (!si) adentro = 0; };
addEventListener('dragenter', e => { if (!trae(e)) return; e.preventDefault(); adentro++; if (enVivo) ver(true); });
addEventListener('dragover', e => { if (trae(e)) { e.preventDefault(); e.dataTransfer.dropEffect = enVivo ? 'copy' : 'none'; } });
addEventListener('dragleave', e => { if (trae(e) && --adentro <= 0) ver(false); });
addEventListener('drop', e => {
  if (!trae(e)) return;
  e.preventDefault(); ver(false);
  const fs = e.dataTransfer.files;
  if (fs.length > 1) return aviso('De a un archivo, por favor.');
  subir(fs[0]);
});
