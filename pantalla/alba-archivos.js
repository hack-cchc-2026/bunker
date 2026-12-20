// Subirle un archivo a Alba, con el clip o arrastrándolo. El servidor lo lee; aquí se muestra qué entendió y nada cambia sin el «Sí» de la persona.
// El archivo es de un tercero: su nombre y su texto entran siempre con textContent, nunca como HTML.
import {enVivo} from './gerente-datos.js';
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

const elige = Object.assign(nodo('input'), {type: 'file', id: 'archivo', accept: '.pdf,.txt,.md', hidden: true});
const clip = Object.assign(nodo('button', '', '', dibujo(CLIP)), {type: 'button', id: 'clip', title: 'Subir un archivo', disabled: !enVivo});
clip.setAttribute('aria-label', 'Subirle un archivo a Alba');
($('#mic') ?? $('.caja-texto .pri')).before(clip, elige);
const suelta = nodo('div', 'suelta', '', nodo('p', '', 'Suéltalo aquí y Alba lo lee', nodo('small', '', 'PDF con texto, .txt o .md')));
suelta.hidden = true; $('.charla').append(suelta);

let leyendo = false;
const aviso = t => { $('#aviso').textContent = t; };
const alFinal = art => {
  const h = $('#hilo'), comportamiento = quieto.matches ? 'auto' : 'smooth';
  if (getComputedStyle(h).overflowY === 'auto') h.scrollTo({top: h.scrollHeight, behavior: comportamiento});
  else scrollTo({top: scrollY + art.getBoundingClientRect().bottom - $('#escribir').getBoundingClientRect().top + 16, behavior: comportamiento});
};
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
  else pago(t, caja, art);
  return caja;
}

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
      if (r.usado) dispatchEvent(new Event('bunker:al-dia'));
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
