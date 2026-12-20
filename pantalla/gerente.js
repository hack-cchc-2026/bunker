import {activarVotos, valoracion} from './mockup/valoracion.js';
// La vista del gerente general: cómo está cada obra y una conversación con Alba, que habla primero cuando hay algo grave.
import {cadena, pasosHtml, ROBOT} from './agentes-chat.js';
import {alIr3d, calculoEn, DECIDIDO, EN_3D, enlacesAl3d, plazoLeido, ruta3d, rutaDecidida} from './simulacion.js';
import {obras, importantes, mensajes, decir, correos, ofreceCorreo, hacerLlegar, empezarDeNuevo, enVivo, pasosDe} from './gerente-datos.js';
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
// Obras de ejemplo para probar con un clic: Alba contesta con el botón del 3D.
const SIMULAR = ['Simula un edificio de 20 pisos a 90 días', 'Simula 40 casas', 'Simula un puente', 'Simula un hospital', 'Simula un colegio', 'Simula un galpón'];

function titular(xs) {
  const n = c => xs.filter(o => o.color === c).length;
  if (n('rojo')) return n('rojo') === 1 ? 'Una obra está en rojo' : `${n('rojo')} obras están en rojo`;
  if (n('amarillo')) return n('amarillo') === 1 ? 'Una obra pide atención' : `${n('amarillo')} obras piden atención`;
  if (n('sin_revisar')) return n('sin_revisar') === 1 ? 'Falta revisar una obra' : `Falta revisar ${n('sin_revisar')} obras`;
  return xs.length === 1 ? 'Tu obra está en orden' : 'Tus obras están en orden';
}
const cambios = {};   // obra → de qué color venía y a qué hora cambió, mientras la pantalla está abierta
const luz = c => LUZ[c] ?? c;
const deNoche = document.body.classList.contains('noche');   // en la vista de Alba, cada obra es una alerta que se abre en la conversación
const fila = o => `<li data-luz="${esc(o.color)}" data-obra="${esc(o.obra_id)}"><i aria-hidden="true"></i><b>${esc(o.nombre)}</b><em>${esc(luz(o.color))}</em>
  <p>${enMillones(punto(o.razon))}</p>${o.escalados ? `<small>${o.escalados === 1 ? 'Un aviso subió' : `${o.escalados} avisos subieron`} a ti porque nadie decidió a tiempo.</small>` : ''}
  ${cambios[o.obra_id] ? `<small class="antes">${cambios[o.obra_id]}</small>` : ''}${deNoche && enVivo ? `<button type="button" class="ver-alerta" data-decir="¿Cómo va ${esc(o.nombre)}?">Ver con Alba</button>` : ''}</li>`;
const AGENTE = {caja: 'Caja', financiamiento: 'Financiamiento', contratos: 'Contratos', materiales: 'Materiales', planificacion: 'Planificación'};
// Cada aviso lo dice el agente que lo encontró, con la hora en que avisó. El monto va aparte para que la frase quede corta.
const importa = (a, xs) => {
  const o = xs.find(x => x.obra_id === a.obra_id)?.nombre ?? '', [, dice, monto] = a.titulo.match(/^(.*?), (?:faltan )?(\$[\d.]+)$/) ?? [, a.titulo, ''];
  return `<button type="button" data-grave="${esc(a.severidad)}" data-caso="${xs.casos.push({...a, obra: o, dice, monto}) - 1}"><i class="cara" aria-hidden="true"></i><span class="quien"><strong>${AGENTE[a.agente] ? `Agente de ${AGENTE[a.agente]}` : 'Bunker'}</strong>${a.cuando ? `<time datetime="${esc(a.cuando)}">${hora(a.cuando)}</time>` : ''}</span><b>${enMillones(dice)}</b><span class="donde">${esc(o)}${monto ? ` · ${enMillones(monto)}` : ''}</span></button>`;
};
// Al tocar un aviso se abre su caso: qué encontró el agente, qué revisó y qué propone. Todo viene del aviso; aquí no se calcula nada más que el largo de la barra.
let casos = [], porContar = null;   // porContar: el aviso que abrió y que Alba todavía no sabe que vio
const num = t => Number(t.replaceAll('.', ''));
function barra(c) {   // lo acordado y lo que se pasó. Si el aviso no trae las dos cifras, no hay barra
  const de = (t, r) => t.match(r)?.[1];
  const [base, mas, uno, dos] = c.agente === 'contratos' ? [de(c.texto, /plazo de (\d+) días/), de(c.titulo, /vencido hace (\d+) días/), n => `Plazo: ${n} días`, n => `Atraso: ${n} días`]
    : c.agente === 'materiales' ? [de(c.texto, /corresponden (\d[\d.]*\d)/), de(c.titulo, /explicar (\d[\d.]*) m²/), n => `Corresponden ${n} m²`, n => `De más: ${n} m²`] : [];
  return base && mas ? `<div class="tira"><span style="flex:${num(base)}">${uno(esc(base))}</span><span class="mas" style="flex:${num(mas)}">${dos(esc(mas))}</span></div>` : '';
}
function verCaso(i) {
  const c = casos[i], caja = $('#caso') ?? Object.assign(document.createElement('article'), {id: 'caso', tabIndex: -1});
  if (!c) return;
  porContar = c.clave; caja.dataset.aparte = 1;   // va en la conversación: lo que se escriba queda debajo
  const [, que, fuentes] = c.respaldo.match(/^([^:]+): (.*)$/) ?? [, '', c.respaldo];
  caja.setAttribute('aria-label', `Caso: ${c.dice}`);
  caja.innerHTML = `<header><i class="cara" aria-hidden="true"></i><strong>Alba</strong>${AGENTE[c.agente] ? `<span>Lo encontró el agente de ${AGENTE[c.agente]}</span>` : ''}${c.cuando ? `<time datetime="${esc(c.cuando)}">${hora(c.cuando)}</time>` : ''}<button type="button" data-cerrar-caso aria-label="Cerrar el caso">✕</button></header>
    <h2>${enMillones(c.dice)}</h2>${c.monto ? `<p class="monto">${enMillones(c.monto)}</p>` : ''}${barra(c)}
    <h3>${/^calza/i.test(que) ? 'Lo comprobé en' : esc(que)}</h3><ul${/^calza/i.test(que) ? '' : ' class="falta-fuente"'}>${fuentes.split(', ').map(f => `<li>${esc(f)}</li>`).join('')}</ul>
    <h3>Propongo</h3><p>${enMillones(punto(c.texto))}</p>`;
  const obra = {edificio: 't3', colegio: 'colegio'}[c.obra_id];
  if (obra && !$('#demo iframe')?.src.includes(rutaDemo({caso: obra}))) abrirDemo(rutaDemo({caso: obra}));   // el aviso también abre su obra en 3D; si ya se ve, sigue donde va
  $('#hilo').append(caja); caja.focus({preventScroll: true}); caja.scrollIntoView({block: 'nearest', behavior: quieto() ? 'auto' : 'smooth'});
  for (const b of document.querySelectorAll('[data-caso]')) b.setAttribute('aria-pressed', String(Number(b.dataset.caso) === i));
}
function cerrarCaso() { $('#caso')?.remove(); porContar = null; for (const b of document.querySelectorAll('[data-caso]')) b.removeAttribute('aria-pressed'); }
document.addEventListener('click', e => {
  const b = e.target.closest('[data-caso],[data-cerrar-caso],[data-decir],[data-llegar]');
  if (b && 'caso' in b.dataset) verCaso(Number(b.dataset.caso)); else if (b && 'cerrarCaso' in b.dataset) cerrarCaso();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') cerrarCaso(); });
// La campana: cuántos avisos dejó Alba. Al tocarla se abre la lista, y al elegir uno Alba lo muestra en la conversación.
const campana = Object.assign(document.createElement('button'), {type: 'button', id: 'campana', hidden: true, innerHTML: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/></svg><b></b>'});
campana.dataset.bandeja = ''; campana.setAttribute('aria-expanded', 'false');
if (deNoche) document.querySelector('body>header').append(campana);
let saludo = false;
function contarAvisos(fallo = false) {
  campana.hidden = !fallo && !casos.length; campana.querySelector('b').textContent = casos.length; campana.setAttribute('aria-label', `Avisos de Alba: ${casos.length}`);
  if (fallo) {
    campana.querySelector('b').textContent = '!';
    campana.setAttribute('aria-label','No pudimos verificar los avisos de Alba');
  }
  document.body.classList.toggle('hay-avisos', fallo || casos.length > 0); if (!casos.length && !fallo) bandeja(false);
  else if (!fallo && !saludo) { saludo = true; bandeja(true, false); }   // al cargar, los avisos aparecen solos, sin quitarle el foco a la caja de texto
}
function bandeja(abre, foco = true) { document.body.classList.toggle('avisos-abiertos', abre); campana.setAttribute('aria-expanded', String(abre)); if (abre && foco) $('.lado [data-caso]')?.focus({preventScroll: true}); }
if (deNoche) {
  document.addEventListener('click', e => {
    if (e.target.closest('[data-bandeja]')) bandeja(!document.body.classList.contains('avisos-abiertos'));
    else if (e.target.closest('[data-caso]') || !e.target.closest('.lado')) bandeja(false);
  });
  document.addEventListener('submit', () => bandeja(false), true);   // al preguntar, los avisos no tapan la respuesta
  addEventListener('blur', () => { if (document.activeElement?.matches('iframe')) bandeja(false); });   // tocar el inicio, que va en un marco, cierra los avisos
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('avisos-abiertos')) { bandeja(false); campana.focus(); } });
}
const contadas = {};   // obra → la decisión que ya se mostró: un cambio posterior se cuenta como cambio
const deAlba = m => m.de === 'asistente';
// obra → cuándo quedó registrada la aprobación: es la hora del mensaje con los borradores que sigue a la confirmación.
function decisiones() {
  const r = {};
  let obra = null;
  for (const m of vistos) {
    if (!deAlba(m)) continue;
    if (m.tarjeta?.tipo === 'borradores' && obra) r[obra] = m.cuando;
    obra = m.tarjeta?.tipo === 'aviso' && m.tarjeta.datos.confirmar === 'aprobado' ? m.tarjeta.datos.obra_id : null;
  }
  return r;
}
let vistas = {};   // obra → cómo estaba en la vuelta anterior
const quieto = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
async function verObras(pedido, t) {
  let html, nuevas = [], siguientes = [], falloAvisos = false;
  try {
    const [xs, avisos] = await Promise.all([pedido, deNoche ? importantes() : []]);
    falloAvisos = avisos === null;
    const tres = avisos ?? [];
    if (t !== turno) return;   // ya se pidió algo más nuevo
    xs.casos = [];
    for (const [obra, cuando] of Object.entries(decisiones())) if (!vistas[obra]) contadas[obra] = cuando;   // al recargar, ya estaba contada
    nuevas = xs.filter(o => { const v = vistas[o.obra_id]; return v && (v.color !== o.color || v.razon !== o.razon); });
    for (const o of nuevas) {   // puede seguir en rojo y estar peor: si cambia la razón, también se avisa
      const antes = vistas[o.obra_id].color;
      const decidio = decisiones()[o.obra_id];
      if (decidio && decidio !== contadas[o.obra_id]) { contadas[o.obra_id] = decidio; cambios[o.obra_id] = `Lo decidiste a las ${hora(decidio)}.`; }
      else cambios[o.obra_id] = `${antes === o.color ? '' : `Antes: ${esc(luz(antes).toLowerCase())}. `}Cambió a las ${hora(Date.now())}.`;
    }
    if (nuevas.length) anunciar(nuevas.map(o => `${o.nombre} cambió. ${luz(o.color)}: ${punto(o.razon)}`).join(' '));
    for (const o of xs) vistas[o.obra_id] = o;
    html = xs.length ? `<h1 id="titular">${tres.length ? `Alba te dejó ${tres.length === 1 ? 'un aviso' : `${tres.length} avisos`}` : titular(xs)}</h1>${tres.length ? `<div class="tres">${tres.map(a => importa(a, xs)).join('')}</div>` : ''}<ul>${xs.map(fila).join('')}</ul>`
      : '<h1 id="titular">Todavía no hay obras</h1><p class="nota">Cuando se revise la primera, aquí verás cómo está.</p>';
    siguientes = xs.casos;
  } catch { falloAvisos = true; html = '<h1 id="titular">No pudimos revisar tus obras</h1><p class="nota">No significa que estén bien: todavía no sabemos.</p>'; }
  if (t !== turno) return;
  if (deNoche) {
    if (falloAvisos) html = '<p class="nota" role="status">No pudimos verificar los avisos. Volveremos a intentar.</p>' + html;
    casos = siguientes;
    contarAvisos(falloAvisos);
  }
  if ($('#obras').dataset.html === html) return;
  const filas = () => [...document.querySelectorAll('#obras li')], antes = Object.fromEntries(filas().map(li => [li.dataset.obra, li.offsetTop]));
  $('#obras').innerHTML = html; $('#obras').dataset.html = html;
  for (const li of filas()) {   // la obra que cambió se enciende; si subió de lugar, se desliza en vez de saltar
    const sube = antes[li.dataset.obra] - li.offsetTop;
    if (sube && !quieto()) li.animate([{transform: `translateY(${sube}px)`}, {transform: 'none'}], {duration: 600, easing: 'cubic-bezier(.16,1,.3,1)'});
    if (nuevas.some(o => o.obra_id === li.dataset.obra)) li.classList.add('cambio');
  }
}
const anunciar = t => { $('#anuncio').textContent = t; };

// El correo que llegó y lo que Bunker entendió. Se ve entero al llegar y se pliega cuando empieza la conversación.
let llegados = null, ofrece = false, llegando = false, falloCorreo = '', abierto = true;
const aDias = n => n === 1 ? 'a 1 día' : `a ${Number(n)} días`;
const falta = c => (c.motivo ?? '').replace(/^Pagarán a \d+ días?\.?\s*/, '');   // si se leyó pero algo quedó pendiente, se dice
const lectura = c => c.leido && c.dias_avisados != null ? `<small>Bunker leyó:</small> <b>pagarán ${aDias(c.dias_avisados)}</b>`
  : c.por_confirmar ? `<small>Bunker:</small> <b>falta que alguien lo confirme</b><p>${esc(punto(c.motivo))}</p>`
  : `<small>Bunker:</small> <b>no lo entendió</b><p>${esc(punto(c.motivo || 'No encontró cuándo van a pagar'))} No cambió nada en tu obra.</p>`;
function verCorreo() {
  plazoLeido(llegados);
  const s = $('#correo'), c = llegados?.[0], b = c && vistos.findLast(m => m.tarjeta?.tipo === 'borradores' && new Date(m.cuando) >= new Date(c.recibido));
  const listos = b ? b.tarjeta.datos.length : 0;
  const boton = ofrece && !c ? `<button type="button" data-llegar ${llegando ? 'aria-disabled="true"' : ''}>${llegando ? 'Bunker lo está leyendo…' : 'Hacer llegar el correo de ejemplo'}</button>` : '';
  const estado = !llegados ? 'No pudimos revisar el correo. No significa que no haya llegado nada.' : falloCorreo || (deNoche ? '' : 'Todavía no llega ningún correo de la inmobiliaria.');
  const html = c ? `<div class="sobre"><p>${c.medio === 'archivo' ? 'Subiste una carta' : 'Llegó un correo'}<time datetime="${esc(c.recibido)}">${hora(c.recibido)}</time></p><b>${esc(c.de)}</b></div>
    <div class="carta"><h2>${esc(c.asunto)}</h2><p id="carta">${esc(String(c.texto).trim().replace(/\n\s*\n/g, '\n'))}</p>${llegados.length > 1 ? `<small>${llegados.length === 2 ? 'Antes llegó otro correo' : `Antes llegaron otros ${llegados.length - 1} correos`}.</small>` : ''}</div>
    <div class="leyo" data-leido="${Boolean(c.leido)}">${lectura(c)}
      <p>${listos ? `<strong>${listos === 1 ? 'Un borrador listo' : `${listos} borradores listos`} para revisar</strong>` : c.leido ? esc([vistas[c.obra_id]?.nombre, falta(c)].filter(Boolean).join('. ')) : ''}</p>
      <button type="button" data-plegar aria-controls="carta" aria-expanded="true">Ocultar el correo</button></div>`
    : boton || !llegados ? `<p>${esc(estado)}</p>${boton}` : '';
  if (s.dataset.html !== html) {
    const foco = s.contains(document.activeElement), nuevo = c && s.dataset.correo !== String(c.id);
    s.innerHTML = html; s.dataset.html = html; s.hidden = !html; s.classList.toggle('hay', Boolean(c));
    if (nuevo) {
      abierto = c.medio !== 'archivo' && !vistos.some(m => (m.de === 'gerente' || !propio()) && new Date(m.cuando) > new Date(c.recibido));   // en el celular basta con que Alba ya haya hablado
      if (s.dataset.partio) anunciar(`${c.medio === 'archivo' ? `Subiste ${c.de}` : `Llegó un correo de ${c.de}`}. ${c.leido ? `Bunker leyó: pagarán ${aDias(c.dias_avisados)}.` : c.por_confirmar ? 'Falta que alguien lo confirme.' : 'Bunker no lo entendió.'}`);
      s.dataset.correo = c.id;
    }
    if (foco) (s.querySelector('button') ?? s).focus({preventScroll: true});
  }
  s.dataset.partio = 1; plegar(abierto);
}
function plegar(si) {
  abierto = si; $('#correo').classList.toggle('plegado', !si);
  const b = $('#correo [data-plegar]');
  if (b) { b.setAttribute('aria-expanded', si); b.textContent = `${si ? 'Ocultar' : 'Ver'} ${llegados?.[0]?.medio === 'archivo' ? 'la carta' : 'el correo'}`; }
}
async function revisarCorreo(tras) {
  const antes = llegados?.[0]?.id;
  try { llegados = await correos(); } catch { /* si ya había uno, se queda a la vista; si no, verCorreo dice que no se sabe */ }
  await tras;   // al abrir, la conversación va primero: dice si el correo ya se conversó y parte plegado
  const nuevo = llegados?.[0] && $('#correo').dataset.partio && llegados[0].id !== antes;
  verCorreo();
  if (nuevo) await new Promise(r => setTimeout(r, 1200));   // primero se lee el correo; después cambia la obra y habla Alba
}
async function llegar() {
  if (llegando) return;
  llegando = true; falloCorreo = ''; verCorreo();
  try { await hacerLlegar(); }
  catch (e) { if (e.estado === 404) ofrece = false; falloCorreo = 'El correo no llegó. Intenta de nuevo.'; }
  await alDia();
  llegando = false; verCorreo();
}

// Hasta cuándo aguanta la caja y cuándo viene el pago, en una sola línea de días.
function aguante(f) {
  const e = f.equilibrio_dias, d = f.dias_avisados;
  if (e == null || d <= e) return '';
  const en = n => `${(n / (d * 1.12) * 100).toFixed(2)}%`;
  return `<figure class="aguante" role="img" aria-label="Tu caja aguanta hasta el día ${e}. El pago viene el día ${d}."><div><span class="bien" style="width:${en(e)}">Tu caja aguanta</span><span class="falta" style="left:${en(e)};width:${en(d - e)}"></span>
    <i style="left:${en(e)}">Día ${e}</i><i class="pago" style="left:${en(d)}">Pago, día ${d}</i></div></figure>`;
}
const faltan = f => Math.max(0, -(f.opciones.find(o => o.id === 'caja_propia')?.caja_minima_clp ?? 0));
// Cuando Alba habla primero: solo cuánto falta y hasta qué día aguanta. Las salidas quedan a un toque, y enteras cuando el gerente pregunta.
const primerAviso = (f, en3d) => `${aguante(f)}${en3d}<details class="salidas"><summary>Ver las salidas</summary>${salidas(f)}</details>`;
const financiamiento = f => aguante(f) + salidas(f);
function salidas(f) {
  const orden = [...f.opciones].sort((a, b) => (b.id === f.recomendada) - (a.id === f.recomendada) || b.alcanza - a.alcanza || a.costo_clp - b.costo_clp);
  return `<table><thead><tr><th scope="col">Salida</th><th scope="col">Cuesta en ${f.horizonte_meses} meses</th><th scope="col">Tu caja en el peor mes</th></tr></thead><tbody>${orden.map(o =>
    `<tr class="${o.id === f.recomendada ? 'elegida' : o.alcanza ? '' : 'no'}"><th scope="row">${esc(o.nombre)}${o.id === f.recomendada ? '<small>Recomendada</small>' : ''}</th><td>${o.costo_clp ? millones(o.costo_clp) : 'Nada'}</td>
      <td>${o.alcanza ? `${caja(o.caja_minima_clp)}<small>${o.deuda_final_clp ? `Alcanza. Al mes ${f.horizonte_meses} aún debes ${millones(o.deuda_final_clp)}` : o.deuda_final_clp === 0 ? `Alcanza. En ${f.horizonte_meses} meses queda pagado el banco` : 'Alcanza'}</small>` : `${o.caja_minima_clp < 0 ? millones(o.caja_minima_clp) : ''}<small>${o.por_que_no ? enMillones(punto(o.por_que_no)) : 'No alcanza'}</small>`}</td></tr>`).join('')}</tbody></table>
    ${f.supuestos?.length ? `<details class="letra" open><summary>Supuestos usados</summary><ul>${f.supuestos.map(s => `<li>${junto(punto(s))}</li>`).join('')}</ul></details>` : ''}`;
}
const calculoDe = a => calculoEn(vistos, a);
function seAprueba(a) {
  const o = calculoDe(a)?.o;
  return o ? `${esc(o.nombre)}${o.costo_clp ? ` por ${millones(o.costo_clp)}` : ''}` : '';
}
const ver3d = (texto, momento, dias) => { const a = (momento === DECIDIDO ? rutaDecidida(dias) : ruta3d(momento, dias)); return a && `<a class="boton ver3d" href="${esc(a)}">${texto}</a>`; };
function cabecera3d() { enlacesAl3d(vistos); }
const tasas = f => (f.supuestos ?? []).filter(s => s.includes('%')).join('|');
// Un enlace por mensaje, y solo en el último. Obra y plazo salen de las tarjetas, nunca del texto.
function al3d(xs, i, sola) {
  const t = xs[i].tarjeta, f = t?.datos;
  if (t?.tipo === 'financiamiento' && f.obra_id === EN_3D.obra_id && faltan(f)) {
    // El 3D usa las tasas con que avisó Alba: si el gerente probó otras, o no hay aviso con qué comparar, no se ofrece.
    const aviso = sola ? f : xs.slice(0, i).findLast((m, n) => m.tarjeta?.tipo === 'financiamiento' && m.tarjeta.datos.obra_id === f.obra_id && xs[n - 1]?.de !== 'gerente')?.tarjeta.datos;
    return aviso && tasas(f) === tasas(aviso) ? ver3d('Ver qué pasa si no decido', 'sin-actuar', f.dias_avisados) : '';
  }
  if (t?.tipo === 'borradores') {
    const a = xs.slice(0, i).findLast(deAlba)?.tarjeta;
    return a?.tipo === 'aviso' && a.datos.obra_id === EN_3D.obra_id ? ver3d('Ver cómo sigue la obra', DECIDIDO, calculoDe(a.datos)?.f.dias_avisados) : '';
  }
  return '';
}
// La dirección la escribe la persona y se ve antes de confirmar. Queda solo en esta pestaña, para no repetirla en el aviso siguiente.
const recordada = () => { try { return sessionStorage.getItem('bunker-enviar-a') ?? ''; } catch { return ''; } };
function direccion(texto) {   // '' si no hay que enviar; null si está mal escrita, y entonces no se registra nada
  const c = $('#enviar-a');
  if (!c || /^no\b/i.test(texto)) return '';
  if (!c.checkValidity()) { $('#aviso').textContent = 'Revisa la dirección de correo. Si la borras, se aprueba sin enviar nada.'; c.focus(); return null; }
  try { sessionStorage.setItem('bunker-enviar-a', c.value.trim()); } catch { /* sin memoria, se escribe de nuevo */ }
  return c.value.trim();
}
const ESTADO_CORREO = {enviado: 'Correo enviado', fallido: 'El correo no se envió', enviando: 'Enviando el correo'};
const envio = c => c ? `<p class="envio" data-estado="${esc(c.estado)}"><b>${/no sabemos si|antes de saber/.test(c.motivo ?? '') ? 'No sabemos si el correo salió' : ESTADO_CORREO[c.estado] ?? ''}</b> <span>Para ${esc(c.para)}. ${c.estado === 'enviado' ? `Resend lo aceptó con el id ${esc(c.id)}.` : esc(punto((c.motivo ?? '')[0]?.toUpperCase() + (c.motivo ?? '').slice(1)))}</span></p>` : '';
const aviso = (a, ultima) => `<div class="decision" data-nivel="${esc(a.severidad)}"><h3>${seAprueba(a) || junto(a.titulo)}</h3>${a.confirmar ? '' : `<p>${junto(punto(a.texto))}</p>`}<small>${esc(a.obra)}. ${junto(punto(a.respaldo))}</small>
  ${a.correo && ultima ? `<label class="enviar-a">Enviar por correo a (opcional)<input type="email" id="enviar-a" maxlength="254" autocomplete="off" spellcheck="false" placeholder="nombre@empresa.cl" pattern="[A-Za-z0-9._%+\\-]+@[A-Za-z0-9\\-]+([.][A-Za-z0-9\\-]+)+" value="${esc(recordada())}"></label>` : ''}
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
// Lo que Bunker no sabe viene entre corchetes. Se marca sobre el texto ya escapado; lo que se copia sale igual al original.
const HUECO = /\[[^[\]\n]{1,80}\]/g;
const porCompletar = t => esc(t).replace(HUECO, '<mark>$&</mark>');
const huecos = t => { const n = String(t ?? '').match(HUECO)?.length ?? 0; return n ? `<p class="huecos">${n === 1 ? 'Falta 1 dato por completar' : `Faltan ${n} datos por completar`}</p>` : ''; };
function borradores(xs, ultima, en3d) {
  return `<div class="titulo"><h3>${xs.length === 1 ? 'Un borrador listo' : `${xs.length} borradores listos`} para revisar</h3>${en3d}</div><ul>${xs.map(b => `<li><p class="sin-enviar">Borrador: no se ha enviado</p>
    <dl><div><dt>Para</dt><dd>${esc(b.para)}</dd></div><div><dt>Asunto</dt><dd>${esc(b.asunto)}</dd></div></dl><details><summary aria-label="Leer el correo para ${esc(b.para)}">Leer el correo</summary><p class="escrito">${porCompletar(b.texto)}</p></details>${huecos(b.texto)}
    <div class="botones"><button type="button" data-copiar aria-label="Copiar el texto para ${esc(b.para)}">Copiar el texto</button><span role="status"></span></div></li>`).join('')}</ul>`;
}
async function copiar(boton) {
  const cuerpo = boton.closest('li').querySelector('.escrito'), dice = boton.nextElementSibling;
  let listo = false;
  try { await navigator.clipboard.writeText(cuerpo.textContent); listo = true; }
  catch {   // sin https el navegador no da el portapapeles: se copia a la antigua
    const t = Object.assign(document.createElement('textarea'), {value: cuerpo.textContent, className: 'oculto', readOnly: true});
    document.body.append(t); t.select();
    try { listo = document.execCommand('copy'); } catch { /* se avisa abajo */ }
    t.remove(); boton.focus({preventScroll: true});
  }
  if (!listo) { cuerpo.closest('details').open = true; getSelection().selectAllChildren(cuerpo); }
  dice.textContent = listo ? `Copiado. ${cuerpo.querySelector('mark') ? 'Completa lo marcado antes de mandarlo.' : 'Pégalo en tu correo.'}` : 'No se pudo copiar. El texto quedó seleccionado: cópialo tú.';
  clearTimeout(boton.espera); boton.espera = setTimeout(() => { dice.textContent = ''; }, 6000);
}
// Una simulación, que no es una de sus obras. La frase solo viaja en la dirección: la lee la página del 3D.
const simulacion = ({frase}, ultima) => `<a class="boton${ultima ? ' ver3d' : ''}" href="obra3d.html?describe=${esc(encodeURIComponent(frase ?? ''))}">Ver la simulación en 3D</a>`;
// La obra en 3D es el fondo del chat: la conversación sigue encima. Si preguntan por otra obra, cambia el fondo.
const ANIMADAS = {t3: ({dias}) => `obra3d.html?${[60, 90].includes(dias) ? `dias=${dias}&` : ''}momento=sin-actuar`, colegio: () => 'obra3d.html?caso=colegio&momento=sin-actuar'};
const rutaDemo = d => d && Object.hasOwn(ANIMADAS, d.caso) ? ANIMADAS[d.caso](d) : '';
function animacion(d, ultima) {
  const ruta = rutaDemo(d);
  return ruta ? `<button type="button" class="boton${ultima ? ' ver3d' : ''}" data-demo="${esc(ruta)}">Ver la obra en 3D</button>` : '<a class="boton" href="obra3d.html?proyecto=t3">Ver la obra en 3D</a>';
}
// La demo, si no hay otra tarjeta que leer antes. El semáforo no se dibuja: no cuenta.
const demoSola = t => t?.tipo === 'animacion' ? rutaDemo(t.datos) : t?.animacion && !DIBUJO[t.tipo] ? rutaDemo(t.animacion) : '';
const conAgentes = () => document.body.classList.contains('con-agentes');
const enDemo = () => document.body.classList.contains('en-demo');
function abrirDemo(ruta) {
  let demo = $('#demo');
  if (!demo) {
    demo = document.createElement('section'); demo.id = 'demo'; demo.setAttribute('aria-label', 'La obra en 3D');
    demo.innerHTML = '<iframe title="La obra en 3D: qué pasa si nadie decide y cómo rescatarla"></iframe><div class="demo-modos"><button type="button" data-demo-modo="full">Pantalla completa</button><button type="button" data-demo-modo="cerrar" aria-label="Cerrar la obra">✕</button></div><button type="button" id="burbuja-alba" data-demo-modo="lado" aria-label="Abrir el chat con Alba"><i class="cara" aria-hidden="true"></i><span>Alba</span></button>';
    $('#hilo').before(demo);
    if (conAgentes() !== matchMedia('(min-width:981px)').matches) $('#ver-agentes')?.click();   // la obra arriba y los agentes trabajando abajo; en el celular solo cabe la obra
  }
  demo.querySelector('iframe').src = `${ruta}&incrustada=1&fondo=1`;
  document.body.classList.add('en-demo');
}
function cerrarDemo() {
  if (!enDemo()) return;
  document.body.classList.remove('en-demo', 'demo-full'); $('#demo').remove(); if (conAgentes()) $('#ver-agentes').click(); mostrarUltimo(true);
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-demo]'); if (!b) return;
  abrirDemo(b.dataset.demo); mostrarUltimo(true); $('#texto').focus({preventScroll: true});
});
// «Rescatar la obra» también se lo pide a Alba: ella dice qué se hace, cuánto cuesta y qué sigue, sin volver a partir la animación.
addEventListener('message', async e => {
  if (e.origin !== location.origin || e.data?.bunker !== 'rescate' || e.source !== $('#demo iframe')?.contentWindow) return;
  document.body.classList.remove('demo-full');   // a pantalla completa no se vería lo que contesta
  for (let i = 0; ocupada && i < 60; i++) await new Promise(r => setTimeout(r, 500));   // si todavía contesta lo anterior, espera su turno
  if (enDemo()) enviar(`Rescata ${e.data.obra}${e.data.dias ? ` con pago a ${Number(e.data.dias)} días` : ''}`);
});
// Como «Ver agentes»: la obra va al lado del chat. A pantalla completa, el chat queda en una burbuja.
document.addEventListener('click', e => {
  const modo = e.target.closest('[data-demo-modo]')?.dataset.demoModo; if (!modo) return;
  if (modo === 'cerrar') return cerrarDemo();
  document.body.classList.toggle('demo-full', modo === 'full');
  if (modo === 'lado') { mostrarUltimo(true); $('#texto').focus({preventScroll: true}); } else $('#burbuja-alba').focus({preventScroll: true});
});
document.addEventListener('keydown', e => { if (e.key !== 'Escape') return; if (document.body.classList.contains('demo-full')) document.body.classList.remove('demo-full'); else cerrarDemo(); });
const crear_obra = (_, ultima) => `<a class="boton${ultima ? ' ver3d' : ''}" href="crear-obra.html">Crear una obra</a>`;
const enteras = junto;
// Un caso malo, simulado: cómo cambia la caja, qué ya no sirve del plan anterior y qué hacer primero.
const MES = iso => 'ene feb mar abr may jun jul ago sep oct nov dic'.split(' ')[Number(iso.slice(5, 7)) - 1];
const seco = n => `${n < 0 ? '−' : ''}$${(Math.abs(n) / 1e6).toLocaleString('es-CL', {maximumFractionDigits: 0})} millones`;   // para un dibujo, donde no cabe HTML
function mesAMes({meses, linea_roja_clp: roja}) {
  if (!meses?.length) return '';
  const L = 800, A = 250, todas = meses.flatMap(m => [m.antes_clp, m.despues_clp]).concat(roja), lo = Math.min(...todas), hi = Math.max(...todas), x = i => 12 + i * (L - 190) / Math.max(1, meses.length - 1), y = v => 24 + (hi - v) / (hi - lo || 1) * (A - 62);
  const linea = k => meses.map((m, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(m[k]).toFixed(1)}`).join(''), fin = meses.at(-1), n = meses.length - 1;
  let [a, d] = [y(fin.antes_clp), y(fin.despues_clp)];
  if (Math.abs(a - d) < 28) { const m = (a + d) / 2, s = a <= d ? 14 : -14; a = m - s; d = m + s; }
  return `<figure class="a-meses"><p class="a-clave"><span class="k-antes">Plan anterior</span><span>Con este caso</span></p><svg viewBox="0 0 ${L} ${A}" role="img" aria-label="Tu caja mes a mes. ${esc(meses.map(m => `${MES(m.mes)}: ${seco(m.antes_clp)} antes, ${seco(m.despues_clp)} ahora`).join('. '))}">
    <path class="cero" d="M0 ${y(roja)}H${L - 170}"/><text x="${L - 164}" y="${y(roja) + 5}">${roja ? 'Mínimo' : 'Caja en cero'}</text><path class="antes" d="${linea('antes_clp')}"/><path class="despues" pathLength="1" d="${linea('despues_clp')}"/>
    ${meses.map((m, i) => `<circle cx="${x(i)}" cy="${y(m.despues_clp)}" r="5"><title>${MES(m.mes)}: ${seco(m.despues_clp)}. Antes: ${seco(m.antes_clp)}</title></circle><text x="${x(i)}" y="${A - 4}" text-anchor="${i ? 'middle' : 'start'}">${MES(m.mes)}</text>`).join('')}
    <text x="${x(n) + 12}" y="${a + 5}">${seco(fin.antes_clp)}</text><text class="fin" x="${x(n) + 12}" y="${d + 5}">${seco(fin.despues_clp)}</text></svg></figure>`;
}
function adverso(d) {
  const junto = t => enteras(t).replace(/\d\d-\d\d-\d{4}/g, '<span class="entera">$&</span>');
  const pct = n => `${String(n).replace('.', ',')}&nbsp;%`;
  return `<ul class="a-cambia">${d.filas.map(f => `<li><span>${esc(f.que)}</span><s>${junto(f.antes)}</s><i aria-hidden="true">→</i><b>${junto(f.despues)}</b></li>`).join('')}</ul>${mesAMes(d)}
    <div class="a-dos"><section><h3>Ya no cuentes con</h3><ul class="ya-no">${d.ya_no.map(x => `<li><b>${junto(x.que)}</b><small>${junto(x.por_que[0].toUpperCase() + punto(x.por_que.slice(1)))}</small></li>`).join('')}</ul></section><section><h3>Qué hacer primero</h3><ol>${d.primero.map(x => `<li><span>${junto(punto(x))}</span></li>`).join('')}</ol></section></div>
    ${d.escenarios ? `<h3>Si sigue subiendo</h3><table class="a-alzas"><thead><tr><th scope="col">Alza</th><th scope="col">Pagas de más</th><th scope="col">Tu caja en el peor mes</th></tr></thead><tbody>${d.escenarios.map(e => `<tr class="${e.pct === d.pct ? 'esta' : ''}"><th scope="row">${pct(e.pct)}</th><td>${millones(e.extra_clp)}</td><td class="${e.alcanza ? '' : 'falta'}">${caja(e.peor_saldo_clp)}</td></tr>`).join('')}</tbody></table>` : ''}
    <p class="letra">${d.contexto ? `${junto(d.contexto)} ` : ''}${junto(d.limite)}</p>`;
}
const DIBUJO = {financiamiento, aviso, macro, borradores, simulacion, animacion, crear_obra, adverso};   // el semáforo no se repite: está siempre a la vista
function tarjeta(t, ultima, sola, en3d) {
  if (t?.tipo === 'animacion' && t.datos?.caso === 'mirador') return '';   // Mirador no tiene obra en 3D: basta con lo que dice Alba
  if (t?.tipo === 'borrador_correo') return `<button type="button" class="abrir-correo" data-correo="${esc(JSON.stringify(t.datos))}">Abrir el borrador</button>`;   // lo abre correo-chat.js
  if (t?.novedades?.length) {
    const [principal, ...otras] = t.novedades;
    const ficha = a => `<p><b>${esc(a.obra)} · ${esc(a.titulo)}</b></p><p>${junto(a.motivo)}</p><p><b>Propuesta</b> · ${junto(a.texto)}</p><small>Responsable · ${esc(a.escalado_a || a.para)}</small>`;
    const adicionales = otras.length ? `<details><summary>Otras alertas nuevas (${otras.length})</summary>${otras.map(ficha).join('')}</details>` : '';
    const propuesta = t.tipo === 'financiamiento' ? `<p><b>Propuesta</b> · ${junto(principal.texto)}</p>` : '';
    return tarjeta({...t, novedades:null}, ultima, sola, en3d) + propuesta + adicionales;
  }
  if (t?.correo) return envio(t.correo) + tarjeta({...t, correo: null}, ultima, sola, en3d);   // siempre a la vista, también cuando la tarjeta se pliega
  if (t?.animacion) return tarjeta({...t, animacion: null}, ultima, sola, en3d) + tarjeta({tipo: 'animacion', datos: t.animacion}, ultima, sola, en3d);   // debajo de la tarjeta de siempre
  if (!t || !DIBUJO[t.tipo]) return '';
  if (sola && ultima && t.tipo === 'financiamiento') return `<div class="tarjeta t-financiamiento">${primerAviso(t.datos, en3d)}</div>`;
  const cuerpo = DIBUJO[t.tipo](t.datos, ultima, en3d);
  return ultima ? `<div class="tarjeta t-${t.tipo}">${cuerpo}</div>` : `<details class="tarjeta t-${t.tipo}"><summary>${t.tipo === 'borradores' ? 'Ver los borradores. No se han enviado' : t.tipo === 'simulacion' ? 'Ver la simulación' : t.tipo === 'animacion' ? 'Ver la obra en 3D' : 'Ver el detalle'}</summary>${cuerpo}</details>`;
}
// La primera frase es la respuesta; el resto la explica.
function frases(texto) {
  const [, uno, resto] = texto.match(/^(.+?[.!?])(?:\s+(.*))?$/s) ?? [null, texto, ''];
  return `<p class="dice">${junto(uno)}</p>${resto ? `<p>${junto(resto)}</p>` : ''}`;
}
// `sola`: Alba habló sin que le preguntaran. Si además falta plata, la cifra va en grande, desde su frase o desde los datos.
function cabeza(m, sola) {
  const falta = sola && m.tarjeta?.tipo === 'financiamiento' ? faltan(m.tarjeta.datos) : 0;
  if (!falta) return frases(m.texto);
  const primera = m.texto.match(/^.+?[.!?](?=\s|$)/s)?.[0] ?? m.texto;
  return `<div class="urgente">${/\$\d/.test(primera) ? '' : `<p class="cifra-grande">Faltan ${millones(falta)}</p>`}${frases(m.texto)}</div>`;
}
const burbuja = (m, ultima, sola, en3d, i) => m.de === 'gerente' ? `<article class="yo"><p>${esc(m.texto)}</p></article>`
  : `<article class="alba"><header><b>Alba</b><time datetime="${esc(m.cuando)}">${hora(m.cuando)}</time>${!sola && m.tarjeta?.tipo === 'financiamiento' ? en3d : ''}</header>${pasosHtml(trabajo.get(m.id)) || (ultima && m.tarjeta?.tipo === 'adverso' ? cadena(m.tarjeta.datos.agentes) : '')}${cabeza(m, sola)}${tarjeta(m.tarjeta, ultima, sola, en3d)}${ultima && !sola && !trabajo.get(m.id)?.length && m.tarjeta?.tipo === 'financiamiento' ? cadena(m.tarjeta.datos.agentes) : ''}${valoracion('gerente',m.cuando || i,enVivo ? m.id : null,null,m.voto,m.comentario)}</article>`;

// Los pasos de cada respuesta que se pidió en esta pantalla. Mientras contesta se preguntan seguido; después quedan con el mensaje.
const trabajo = new Map();
function seguirPasos(pedido) {
  let sigue = true, pasos = [];
  const mirar = async () => { try { const xs = await pasosDe(pedido); if (xs.length) pasos = xs; } catch { /* sin pasos que mostrar, la respuesta llega igual */ } };
  (async () => {
    while (sigue) {
      await mirar(); if (!sigue) return;
      const html = pasosHtml(pasos).replace(/<p>.*?<\/p>/, ''), lugar = $('#hilo .pensando .en-vivo');
      if (lugar && lugar.dicho !== html) { lugar.dicho = html; lugar.innerHTML = html; mostrarUltimo(false); }
      await new Promise(r => setTimeout(r, 350));
    }
  })();
  return async () => { sigue = false; await Promise.race([mirar(), new Promise(r => setTimeout(r, 1200))]); return pasos; };
}
// Vista Agentes: la oficina de los agentes en la mitad derecha, al lado de la conversación. Se carga recién al abrirla.
if (deNoche && enVivo) {
  const b = document.createElement('button'); b.type = 'button'; b.id = 'ver-agentes'; b.setAttribute('aria-expanded', 'false');
  const rotulo = abierta => { b.innerHTML = `${ROBOT}<span>${abierta ? 'Cerrar agentes' : 'Ver agentes'}</span>`; b.setAttribute('aria-expanded', String(abierta)); };
  rotulo(false); document.body.append(b);
  b.onclick = () => {
    const ya = $('#panel-agentes');
    if (ya) ya.remove(); else { const f = document.createElement('iframe'); f.id = 'panel-agentes'; f.title = 'Los agentes trabajando'; f.src = 'agentes.html?ver=ultima&panel=1'; document.body.append(f); }
    document.body.classList.toggle('con-agentes', !ya); rotulo(!ya);
  };
}
let vistos = [], ocupada = false, turno = 0;
const suave = () => quieto() ? 'auto' : 'smooth';
const propio = () => getComputedStyle($('#hilo')).overflowY === 'auto';   // en el celular se mueve la página entera
const aLaVista = () => $('#hilo').lastElementChild.getBoundingClientRect().top < $('#escribir').getBoundingClientRect().top - 60;
let desliza = false, tocada = false, destino = null;   // dónde dejó Bunker la conversación: si sigue ahí, la persona no se ha movido a leer otra cosa
function mostrarUltimo(primera) {   // deja a la vista el comienzo de lo último que dijo Alba
  const hilo = $('#hilo'), m = hilo.lastElementChild;
  const desde = m.previousElementSibling?.classList.contains('yo') ? m.previousElementSibling : m, techo = propio() ? hilo.getBoundingClientRect().top : $('body>header').offsetHeight;
  let sube = desde.getBoundingClientRect().top - techo - 18;
  const botones = m.querySelector('.decision .botones');   // «Sí» y «No» quedan a la vista aunque el texto sea largo
  if (botones) sube = Math.max(sube, botones.getBoundingClientRect().bottom - (propio() ? $('#escribir').getBoundingClientRect().top : innerHeight - $('#escribir').offsetHeight) + 16);
  if (propio()) {
    destino = Math.min(hilo.scrollTop + sube, hilo.scrollHeight - hilo.clientHeight);
    tocada = false; desliza = !primera && !quieto() && Math.abs(destino - hilo.scrollTop) >= 1;
    hilo.scrollTo({top: destino, behavior: primera ? 'auto' : suave()});
  } else if (!primera) scrollTo({top: scrollY + sube, behavior: suave()});
  $('#nuevo').hidden = true;
}
// Solo se toca lo que cambió: lo que la persona tiene abierto, enfocado o seleccionado queda igual.
// Lo marcado con data-aparte lo puso otra parte de la página: no se cuenta ni se borra, y queda donde estaba.
function poner(hilo, partes) {
  const suyos = [...hilo.children].filter(x => !x.dataset.aparte);
  partes.forEach((html, i) => {
    const ya = suyos[i];
    if (ya?.hecho === html) return;
    const t = document.createElement('template'); t.innerHTML = html;
    const n = t.content.firstElementChild; n.hecho = html;
    if (ya && !ya.matches('.vacio')) ya.replaceWith(n); else { ya?.remove(); hilo.append(n); }
  });
  for (const x of suyos.slice(partes.length)) x.remove();
}
function pintar(xs, pendiente) {
  const firma = xs.map(m => m.id).join() + (pendiente ?? '');
  if ($('#hilo').dataset.firma === firma) return;
  const hilo = $('#hilo'), primera = !('firma' in hilo.dataset), pregunto = Boolean(pendiente) || 'pendiente' in hilo.dataset;
  const sigue = propio() && (hilo.scrollHeight - hilo.scrollTop - hilo.clientHeight < 80 || Math.abs(hilo.scrollTop - destino) < 8);
  const ultima = xs.findLastIndex(m => m.de === 'asistente');
  activarVotos(hilo);
  poner(hilo, [...(xs.length || pendiente ? [] : [deNoche ? '<div class="vacio"><i class="cara" aria-hidden="true"></i><h2>¿En qué te ayudo?</h2><button type="button" data-bandeja>Ver los avisos que te dejé</button></div>' : '<div class="vacio"><h2>Nada urgente por ahora</h2><p>Alba está atenta a tus obras. Si algo se pone grave, te escribe aquí.</p></div>']), ...xs.map((m, i) => { const sola = xs[i - 1]?.de !== 'gerente', es = i === ultima && !pendiente; return burbuja(m, es, sola, es ? al3d(xs, i, sola) : '', i); }),
    ...(pendiente ? [`<article class="yo"><p>${esc(pendiente)}</p></article>`, '<article class="alba pensando"><header><b>Alba</b></header><p role="status">Revisando<i></i><i></i><i></i></p><div class="en-vivo"></div></article>'] : [])]);
  hilo.dataset.firma = firma;
  if (pendiente) hilo.dataset.pendiente = 1; else delete hilo.dataset.pendiente;
  if (!primera && !pregunto && !propio()) plegar(false);   // en el celular, el correo le deja el lugar a Alba
  // Cuando llega una respuesta nueva que es la demo de una obra, la obra queda de fondo. Con una tabla que leer, se abre con el botón.
  // Manda el mensaje de Alba, no el momento: si otra persona escribe en la misma conversación, la demo no se cierra.
  const nuevo = xs[ultima], visto = hilo.dataset.visto;
  if (!pendiente && String(nuevo?.id) !== visto) {
    hilo.dataset.visto = String(nuevo?.id);
    const ruta = primera ? '' : demoSola(nuevo?.tarjeta);
    if (ruta) abrirDemo(ruta); else if (!nuevo || DIBUJO[nuevo.tarjeta?.tipo]) cerrarDemo();   // una tabla necesita el ancho; una respuesta corta se lee sobre la obra
  }
  if (primera || pregunto || sigue) mostrarUltimo(primera);
  else if (xs.at(-1)?.de === 'asistente' && !aLaVista()) $('#nuevo').hidden = false;   // no se mueve a quien está leyendo: se le avisa
}
const ofrecerSimular = () => { $('#simular').hidden = Boolean(vistos.findLast(deAlba)?.tarjeta?.datos?.confirmar); };   // si hay un «¿Confirmas?», primero se decide
async function ponerseAlDia(pedido, t) {
  try { const xs = await pedido; if (t !== turno || ocupada) return; vistos = xs; pintar(vistos); cabecera3d(); ofrecerSimular(); $('#aviso').textContent = ''; }
  catch {
    if (t !== turno || ocupada) return;
    if (vistos.length) $('#aviso').textContent = 'Se perdió la conexión. Lo que ves puede estar atrasado.';
    else { $('#hilo').innerHTML = '<div class="vacio"><h2>No pudimos hablar con Alba</h2><p>No significa que tus obras estén bien: todavía no sabemos.</p><button type="button" class="pri" data-reintentar>Volver a intentar</button></div>'; delete $('#hilo').dataset.firma; }
  }
}
/** Escribir !clear deja la demo como recién abierta. Fuera de la demo no existe. */
async function deCero() {
  ocupada = true; turno++;
  $('#escribir .pri').setAttribute('aria-disabled', true); $('#aviso').textContent = 'Empezando de nuevo. Toma unos segundos…';
  try { await empezarDeNuevo(); try { sessionStorage.clear(); } catch { /* nada que borrar */ } location.replace(location.pathname); }
  catch (e) { ocupada = false; $('#escribir .pri').removeAttribute('aria-disabled'); $('#aviso').textContent = e.estado ? 'Aquí no se puede empezar de nuevo.' : 'No volvió a partir. Recarga la página.'; }
}
async function enviar(texto) {
  texto = texto.trim();
  if (!texto || ocupada || !enVivo) return;
  if (/^!clear$/i.test(texto)) return deCero();
  const para = direccion(texto);
  if (para === null) { if (texto !== 'Sí') { $('#texto').value ||= texto; crecer(); } return; }
  ocupada = true; turno++;
  $('#aviso').textContent = ''; $('#escribir .pri').setAttribute('aria-disabled', true); plegar(false);
  pintar(vistos, texto);
  let fallo = false;
  const pedido = [...crypto.getRandomValues(new Uint8Array(8))].map(b => b.toString(16).padStart(2, '0')).join(''), alTerminar = seguirPasos(pedido);
  let dicho = null;
  try { dicho = await decir(texto, vistos.findLast(m => m.de === 'asistente')?.id ?? null, para, pedido, porContar); porContar = null; } catch { fallo = true; }
  const pasos = await alTerminar(); if (dicho?.id) trabajo.set(dicho.id, pasos);
  ocupada = false;
  const o = obras(), m = mensajes(), t = turno;   // la respuesta no espera la vuelta que iba a medias
  await Promise.allSettled([o, m]);
  await Promise.all([ponerseAlDia(m, t), verObras(o, t)]);
  verCorreo();
  $('#escribir .pri').removeAttribute('aria-disabled');
  if (fallo) {
    // Si la respuesta se perdió en el camino, puede que el mensaje sí haya llegado: se mira antes de ofrecer repetirlo.
    const llego = vistos.slice(-2).some(m => m.de === 'gerente' && m.texto === texto);
    pintar(vistos);
    if (!llego) {
      const otro = $('#texto').value.trim();
      $('#texto').value ||= texto; crecer();
      $('#aviso').textContent = otro ? `No llegó tu mensaje «${texto}». Lo que escribías sigue aquí.` : 'Tu mensaje no llegó. Lo dejamos escrito para que lo mandes de nuevo.';
    }
  }
}
const crecer = () => { const t = $('#texto'); t.style.height = 'auto'; t.style.height = `${Math.min(t.scrollHeight + 2, 160)}px`; };
const esperar = () => { $('#aviso').textContent = $('#texto').value.trim() ? 'Espera a que Alba termine: tu mensaje sigue aquí.' : 'Espera a que Alba termine.'; };   // se borra cuando contesta
const mandar = () => { const t = $('#texto').value; if (!t.trim()) return; if (ocupada) return esperar(); $('#texto').value = ''; crecer(); enviar(t); };

const rapidas = xs => xs.map(p => `<button type="button" data-decir="${p}">${p}</button>`).join('');
$('#sugerencias').innerHTML = rapidas(PREGUNTAS);
$('#simular').insertAdjacentHTML('beforeend', rapidas(SIMULAR));
const angosta = matchMedia('(max-width:980px)'), acomodar = () => $(angosta.matches ? '#sugerencias' : '.lado').append($('#simular'));   // en el celular van en la misma fila que las preguntas: no empujan la conversación
angosta.onchange = acomodar; acomodar();
$('#escribir').onsubmit = e => { e.preventDefault(); mandar(); };
$('#texto').oninput = crecer;
$('#texto').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('#escribir').requestSubmit(); } };
const visto = () => { if (!$('#nuevo').hidden && aLaVista()) $('#nuevo').hidden = true; };
$('#hilo').addEventListener('scroll', visto, {passive: true}); addEventListener('scroll', visto, {passive: true});
document.onclick = e => {
  const b = e.target.closest('[data-decir],[data-reintentar],[data-llegar],[data-plegar],[data-copiar],#nuevo');
  if (!b) return;
  if (b.id === 'nuevo') { mostrarUltimo(); return $('#hilo').focus({preventScroll: true}); }
  if ('llegar' in b.dataset) return llegar();
  if ('plegar' in b.dataset) return plegar(!abierto);
  if ('copiar' in b.dataset) return copiar(b);
  if (b.dataset.decir) { if (ocupada) esperar(); else enviar(b.dataset.decir); if (document.activeElement?.id !== 'enviar-a') $('#texto').focus({preventScroll: true}); } else alDia();
};
if (!enVivo) { $('.ejemplo').textContent = 'Conversación grabada'; $('.ejemplo').hidden = false; for (const x of document.querySelectorAll('#escribir button,#escribir textarea,#simular button')) x.disabled = true; }
let vuelta = Promise.resolve();   // de a una: una respuesta atrasada no puede devolver la pantalla a lo de antes
async function refrescar(primera) {
  if (!primera) await revisarCorreo();
  const t = turno, o = obras(), m = mensajes(), listo = Promise.allSettled([o, m]);
  // El semáforo y Alba cambian a la vez. Si Alba se demora, el semáforo no la espera más de 3 segundos.
  if (!primera) await Promise.race([listo, new Promise(r => setTimeout(r, 3000))]);
  const dicho = ponerseAlDia(m, t);
  await Promise.all([dicho, verObras(o, t), primera && revisarCorreo(dicho)]);   // primero los mensajes: dicen si el cambio viene de una decisión
  verCorreo();
}
const alDia = primera => vuelta = vuelta.then(() => refrescar(primera));
addEventListener('bunker:al-dia', () => alDia());   // otra parte de la página hizo algo que cambia la obra
new ResizeObserver(() => document.body.style.setProperty('--caja', `${$('#escribir').offsetHeight}px`)).observe($('#escribir'));   // en el celular la caja va fija: el hilo termina más arriba
// Si el correo aparece o se pliega, la conversación cambia de alto: lo último de Alba se vuelve a acomodar, salvo que la persona se haya movido.
for (const x of ['scrollend', 'wheel', 'touchstart', 'pointerdown', 'keydown']) $('#hilo').addEventListener(x, () => { desliza = false; tocada ||= x !== 'scrollend'; }, {passive: true});
document.fonts.addEventListener('loadingdone', () => { if (propio() && destino !== null && !tocada) mostrarUltimo(true); });   // con la letra definitiva el texto mide otra cosa
new ResizeObserver(() => { if (propio() && destino !== null && (desliza || Math.abs($('#hilo').scrollTop - destino) < 8)) mostrarUltimo(true); }).observe($('#hilo'));
const CADA = 4000;   // por si llega un correo o Alba tiene algo nuevo que decir
async function vigilar() { if (!document.hidden && !ocupada && !llegando) await alDia(); setTimeout(vigilar, CADA); }
ofreceCorreo().then(si => { ofrece = si; if (llegados) verCorreo(); }, () => {});
// Al ir al 3D o a la oficina se anota dónde estaba la persona; al volver, la conversación sigue ahí.
alIr3d(() => 'gerente.html');
const VOLVER = 'bunker-volver', detalles = () => [...document.querySelectorAll('#hilo details')];
document.addEventListener('click', e => {
  if (!e.target.closest('a[href^="obra3d"],.entrada') || e.ctrlKey || e.metaKey || e.shiftKey) return;
  const hilo = $('#hilo');
  try { sessionStorage.setItem(VOLVER, JSON.stringify({ultimo: vistos.at(-1)?.id, alto: propio() ? hilo.scrollTop : scrollY, sigue: Math.abs(hilo.scrollTop - destino) < 8, abierto, cambios, escrito: $('#texto').value, detalles: detalles().map(d => d.open)})); } catch { /* sin memoria del navegador, vuelve a lo último */ }
});
addEventListener('pageshow', e => { if (e.persisted) try { sessionStorage.removeItem(VOLVER); } catch { /* nada que borrar */ } });   // el navegador ya dejó todo como estaba
let vuelve = null;
try { vuelve = JSON.parse(sessionStorage.getItem(VOLVER)); sessionStorage.removeItem(VOLVER); } catch { /* empieza de cero */ }
if (vuelve) { Object.assign(cambios, vuelve.cambios); if (enVivo) $('#texto').value = vuelve.escrito; crecer(); }
function retomar() {
  if (!vuelve || vuelve.ultimo !== vistos.at(-1)?.id) return;   // si Alba dijo algo nuevo, eso va primero
  plegar(vuelve.abierto);
  detalles().forEach((d, i) => { d.open = Boolean(vuelve.detalles[i]); });
  if (propio()) { $('#hilo').scrollTop = vuelve.alto; destino = vuelve.sigue ? $('#hilo').scrollTop : null; } else scrollTo(0, vuelve.alto);
  $('.ver3d')?.focus({preventScroll: true});
}
alDia(true).then(retomar).then(() => { if (enVivo) setTimeout(vigilar, CADA); });
