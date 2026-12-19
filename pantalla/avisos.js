// Los avisos que Bunker deja para cada cargo. A la izquierda, qué hay y con qué urgencia; a la derecha, uno a la vez y su decisión.
import {listar, historial, decidir} from './avisos-datos.js';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const mayus = s => s && s[0].toUpperCase() + s.slice(1);
const numero = s => /^\d+(\.\d+)?$/.test(s) ? Number(s).toLocaleString('es-CL', {useGrouping: 'always'}) : s;
const punto = s => /[.!?]$/.test(s) ? s : `${s}.`;
const cifras = s => esc(s).replace(/−?\$[\d.]*\d/g, '<span class="monto-aviso">$&</span>');
const URGENCIA = {critica: ['Crítica', 'Actuar a la brevedad'], media: ['Media', 'Durante el día'], baja: ['Baja', 'Durante la semana']};
const ESTADO = {aprobado: 'Aprobado', rechazado: 'Rechazado', resuelto: 'Resuelto', borrador: 'Solo para saber', por_decidir: 'Espera decisión'};
const PASO = {creado: 'Bunker lo avisó', actualizado: 'Bunker lo actualizó', resuelto: 'El problema ya no apareció', aprobado: 'lo aprobó', rechazado: 'lo rechazó'};
// Los cargos con avisos. Cuando haya sesión, el cargo lo dice el servidor y este selector desaparece.
const cargos = () => [...new Set(avisos.map(a => a.para))].sort((a, b) => a.localeCompare(b, 'es'));
const id = a => `${a.obra_id}/${a.clave}`, pide = a => a.estado === 'por_decidir', mio = a => a.para === cargo, cerrado = a => !pide(a) && a.estado !== 'borrador';
const cuando = t => new Date(t).toLocaleString('es-CL', {day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'America/Santiago'});

let avisos = [], registro = [], cargo = '', rechazando = false, motivo = '', noticia = '';

function respaldo(r) {
  const distinto = /^El agente leyó (.+?) y (.+) dice (.+)$/.exec(r), calza = /^Calza con: (.+)$/.exec(r);
  if (distinto) return `<div class="respaldo mal"><h3>Dos fuentes no calzan</h3><dl><div><dt>Lo que leyó Bunker</dt><dd>${esc(numero(distinto[1]))}</dd></div><div><dt>${esc(distinto[2])}</dt><dd>${esc(numero(distinto[3]))}</dd></div></dl><p>Revisa cuál es la correcta antes de aprobar.</p></div>`;
  if (calza) return `<div class="respaldo bien"><h3>Otra fuente lo confirma</h3><p>${esc(calza[1])}</p></div>`;
  if (/^Sin segunda fuente/.test(r)) return '<div class="respaldo una"><h3>Sin una segunda fuente</h3><p>Bunker no encontró otro documento que lo confirme. Compruébalo antes de aprobar.</p></div>';
  if (/^sin revisar/i.test(r)) return '<div class="respaldo una"><h3>Falta revisarlo</h3><p>El supervisor no pudo comparar el dato con otra fuente. Compruébalo antes de aprobar.</p></div>';
  if (!r) return '';
  return `<div class="respaldo"><h3>Respaldo</h3><p>${esc(r)}</p></div>`;
}

const enlace = a => `<li><a href="#${encodeURIComponent(id(a))}" data-nivel="${esc(a.severidad)}" data-estado="${esc(a.estado)}"><b>${esc(a.titulo)}</b><span>${esc(a.para)}</span><em>${ESTADO[a.estado] ?? esc(a.estado)}</em></a></li>`;
const grupo = (titulo, lista, nivel = '', nota = '') => lista.length ? `<h2 data-nivel="${nivel}">${titulo}${nota && `<small>${nota}</small>`}</h2><ul>${lista.map(enlace).join('')}</ul>` : '';
function pintarLista() {
  const n = avisos.filter(a => pide(a) && mio(a)).length, abiertos = avisos.filter(a => !cerrado(a)).sort((a, b) => pide(b) - pide(a));
  $('#lista').innerHTML = `<h1>${n === 0 ? 'Nada espera tu decisión' : n === 1 ? '1 aviso espera tu decisión' : `${n} avisos esperan tu decisión`}</h1>
    ${avisos.length ? `<p class="soy"><label for="cargo">Ves los avisos como</label><select id="cargo">${cargos().map(c => `<option ${c === cargo ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></p>` : ''}
    ${Object.entries(URGENCIA).map(([s, [nivel, plazo]]) => grupo(plazo, abiertos.filter(a => a.severidad === s && mio(a)), s, `Urgencia ${nivel.toLowerCase()}`)).join('')}
    ${grupo('De otros cargos', abiertos.filter(a => !mio(a)))}${grupo('Ya cerrados', avisos.filter(cerrado))}`;
  if ($('#cargo')) $('#cargo').onchange = e => {
    cargo = e.target.value; rechazando = false; noticia = '';
    history.replaceState(null, '', location.pathname + location.search);
    pintarLista(); pintarDetalle(); $('#cargo').focus();
  };
}

function decision(a) {
  if (a.estado === 'borrador') return '<div class="decidir quieto"><h3>Solo para saber</h3><p>No hay nada que aprobar. Queda como borrador: no se envió.</p></div>';
  if (a.estado === 'resuelto') return '<div class="decidir quieto"><h3>Resuelto</h3><p>En la última revisión este problema ya no apareció. No hay nada que decidir.</p></div>';
  if (!pide(a)) {
    const otro = avisos.find(x => pide(x) && mio(x));
    return `<div class="decidir hecho" role="status"><h3>${ESTADO[a.estado] ?? esc(a.estado)}</h3>
      ${a.decision ? `<p>Decidió: <b>${esc(a.decision.decidio)}</b>, el ${cuando(a.decision.cuando)}.${a.decision.motivo ? ` «${esc(a.decision.motivo)}»` : ''}</p>` : ''}
      <p>${a.estado === 'aprobado' ? 'Quedó anotado. Bunker no envió nada: ahora le toca a una persona hacerlo.' : 'Quedó anotado. No se hará nada.'} Si el problema cambia, el aviso vuelve a quedar pendiente.</p>
      ${otro ? `<a class="boton pri" href="#${encodeURIComponent(id(otro))}">Ver el siguiente</a>` : ''}</div>`;
  }
  if (!mio(a)) return `<div class="decidir quieto"><h3>Decide otro cargo</h3><p>Esta decisión le toca a: <b>${esc(a.para)}</b>. Puedes leer el aviso, pero no aprobarlo ni rechazarlo.</p></div>`;
  return `<form class="decidir" novalidate><h3>¿Qué decides?</h3><p>Queda a nombre de: <b>${esc(cargo)}</b></p>
    ${rechazando ? `<label for="motivo">¿Por qué no?</label><textarea id="motivo" maxlength="400" rows="3" placeholder="Por ejemplo: ya se conversó con la inmobiliaria" aria-describedby="falta">${esc(motivo)}</textarea>` : ''}
    <p id="falta" role="alert"></p>
    <div class="botones">${rechazando ? '<button class="pri">Guardar el rechazo</button><button type="button" id="volver">Volver</button>'
      : `<button class="pri">${a.motivo || a.respaldo ? 'Aprobar la recomendación' : 'Aprobar'}</button><button type="button" id="rechazar">Rechazar</button>`}</div>
    <p class="nada"><b>${rechazando ? 'Rechazar' : 'Aprobar'} no envía nada.</b> Solo deja anotada tu decisión.</p></form>`;
}

// Qué pasó con este aviso. Si entonces decía otra cosa, se puede ver: así se sabe qué se aprobó.
function pasos(a) {
  if (!registro) return '<section class="historial"><h3>Historial</h3><p>No pudimos traerlo. El aviso sí está al día.</p></section>';
  const suyos = registro.filter(r => id(r) === id(a)).reverse();
  return suyos.length ? `<section class="historial"><h3>Historial</h3><ol>${suyos.map(r => `<li><span>${cuando(r.cuando)}</span><div>${r.cargo ? `<b>${esc(r.cargo)}</b> ` : ''}${PASO[r.que] ?? esc(r.que)}${r.motivo ? `: «${esc(r.motivo)}»` : ''}${
    r.huella !== a.huella ? `<details><summary>Qué decía entonces</summary><p><b>${esc(r.contenido.titulo)}</b></p><p>${esc(punto(r.contenido.texto))}</p></details>` : ''}</div></li>`).join('')}</ol></section>` : '';
}

function pintarDetalle(foco) {
  let pedido = '';
  try { pedido = decodeURIComponent(location.hash.slice(1)); } catch {}
  const a = avisos.find(x => id(x) === pedido) ?? (pedido ? null : avisos.find(x => pide(x) && mio(x)) ?? avisos.find(x => mio(x) && !cerrado(x)) ?? avisos[0]);
  document.body.classList.toggle('abierto', Boolean(pedido && a));
  document.querySelectorAll('#lista a').forEach(x => x.removeAttribute('aria-current'));
  if (!a) {
    $('#detalle').innerHTML = avisos.length ? '<div class="vacio"><h2>Ese aviso ya no está</h2><p>Elige otro de la lista.</p></div>'
      : '<div class="vacio"><h2>Sin avisos por ahora</h2><p>Bunker no ha dejado ninguno. Cuando encuentre un problema, aparecerá aquí con su respaldo y qué conviene hacer.</p></div>';
    return;
  }
  document.querySelector(`#lista a[href="#${CSS.escape(encodeURIComponent(id(a)))}"]`)?.setAttribute('aria-current', 'true');
  const [nivel, plazo] = URGENCIA[a.severidad] ?? [mayus(a.severidad), mayus(a.plazo)];
  $('#detalle').innerHTML = `<a class="atras" href="#">← Todos los avisos</a>
    ${noticia ? `<p class="noticia" role="alert" tabindex="-1">${esc(noticia)}</p>` : ''}
    <p class="urgencia" data-nivel="${esc(a.severidad)}"><b>${plazo}</b> Urgencia ${nivel.toLowerCase()}</p>
    <h2 class="titular" tabindex="-1">${cifras(a.titulo)}</h2>
    <p class="para">Para: <b>${esc(a.para)}</b></p>
    <div class="cuerpo"><div class="lectura">
      <section class="recomienda"><h3>${a.motivo || a.respaldo ? 'Qué recomienda Bunker' : 'Qué pasó'}</h3><p>${cifras(punto(a.texto))}</p></section>
      ${respaldo(a.respaldo)}${a.motivo ? `<p class="porque"><b>Por qué te llega:</b> ${esc(punto(a.motivo[0].toLowerCase() + a.motivo.slice(1)))}</p>` : ''}
      <p class="canal">Saldría por ${esc(a.canal_previsto)}, que todavía no está conectado. <b>${a.enviado ? 'Enviado' : 'Sin enviar'}</b>. ${a.datos_al ? `Datos del ${cuando(a.datos_al)}.` : 'No sabemos de cuándo son los datos.'}</p>${pasos(a)}</div>
    ${decision(a)}</div>`;
  const form = $('form.decidir');
  if (form) {
    form.onsubmit = e => { e.preventDefault(); guardar(a, form); };
    const cambiar = (si, foco) => () => { rechazando = si; pintarDetalle(); $(foco).focus(); };
    if (rechazando) { $('#volver').onclick = cambiar(false, '#rechazar'); $('#motivo').oninput = e => { motivo = e.target.value; }; } else $('#rechazar').onclick = cambiar(true, '#motivo');
  }
  if (foco) { $('.titular').focus({preventScroll: true}); scrollTo(0, 0); }
}

const traer = async () => { [avisos, registro] = await Promise.all([listar(), historial().catch(() => null)]); };
const fijar = a => history.replaceState(null, '', `#${encodeURIComponent(id(a))}`);

async function guardar(a, form) {
  const falta = texto => { $('#falta').textContent = texto; };
  if (rechazando && !motivo.trim()) { falta('Escribe el motivo: queda junto a tu decisión.'); $('#motivo').setAttribute('aria-invalid', 'true'); $('#motivo').focus(); return; }
  const botones = form.querySelectorAll('button');
  botones.forEach(b => { b.disabled = true; });
  falta(''); noticia = '';
  try {
    await decidir({obra_id: a.obra_id, clave: a.clave, huella: a.huella, decision: rechazando ? 'rechazado' : 'aprobado', cargo, motivo: rechazando ? motivo.trim() : ''});
  } catch (x) {
    // 409: lo que la persona leyó ya no vale. Se trae el aviso de nuevo y decide otra vez, mirando lo nuevo.
    if (x.codigo === 409 && await traer().then(() => true, () => false)) {
      const nuevo = avisos.find(y => id(y) === id(a));
      noticia = nuevo && pide(nuevo) ? 'Este aviso cambió, léelo de nuevo. Tu decisión no se guardó.' : 'Este aviso ya se cerró. Tu decisión no se guardó.';
      if (nuevo && !pide(nuevo)) rechazando = false;
      fijar(a); pintarLista(); pintarDetalle();
      scrollTo(0, 0); $('#detalle').scrollTop = 0; $('.noticia')?.focus({preventScroll: true});
      return;
    }
    botones.forEach(b => { b.disabled = false; });
    return falta(x.codigo === 403 ? `Esta decisión le toca a: ${a.para}.` : x.codigo === 409 ? 'Este aviso cambió y no pudimos traer el nuevo. Recarga la página.' : 'No se guardó tu decisión. Revisa la conexión e inténtalo otra vez.');
  }
  Object.assign(a, {estado: rechazando ? 'rechazado' : 'aprobado', decision: {decidio: cargo, motivo: rechazando ? motivo.trim() : '', cuando: new Date().toISOString()}});   // ya quedó guardado: si ahora falla la lectura, igual se muestra
  rechazando = false; motivo = '';
  await traer().catch(() => {});
  fijar(a); pintarLista(); pintarDetalle();
  $('.decidir').tabIndex = -1; $('.decidir').focus();
}

async function partir() {
  $('#lista').innerHTML = '<p class="cargando" role="status">Buscando avisos…</p>';
  try { await traer(); }
  catch {
    $('#lista').innerHTML = '<h1>No pudimos traer los avisos</h1><p>No significa que esté todo bien: todavía no sabemos. <button type="button" class="pri">Volver a intentar</button></p>';
    $('#lista button').onclick = partir; $('#detalle').innerHTML = ''; return;
  }
  if (!cargos().includes(cargo)) cargo = avisos.find(pide)?.para ?? avisos[0]?.para ?? '';
  pintarLista(); pintarDetalle();
}
addEventListener('hashchange', () => { rechazando = false; motivo = noticia = ''; pintarDetalle(Boolean(location.hash.slice(1))); });
partir();
