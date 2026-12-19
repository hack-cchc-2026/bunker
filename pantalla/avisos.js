// Los avisos que Bunker deja para cada cargo. A la izquierda, qué hay y con qué urgencia; a la derecha, uno a la vez y su decisión.
import {listar, decidir} from './avisos-datos.js';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const mayus = s => s && s[0].toUpperCase() + s.slice(1);
const numero = s => /^\d+(\.\d+)?$/.test(s) ? Number(s).toLocaleString('es-CL', {useGrouping: 'always'}) : s;
const cifras = s => esc(s).replace(/\$[\d.]*\d/g, '<span class="monto-aviso">$&</span>');
const URGENCIA = {critica: ['Crítica', 'Actuar a la brevedad'], media: ['Media', 'Durante el día'], baja: ['Baja', 'Durante la semana']};
const ESTADO = {aprobado: 'Aprobado', rechazado: 'Rechazado', borrador: 'Solo para saber', por_decidir: 'Espera decisión'};
const id = a => `${a.obra_id}/${a.clave}`, pide = a => a.estado === 'por_decidir', listo = a => a.estado === 'aprobado' || a.estado === 'rechazado';
const cuando = t => new Date(t).toLocaleString('es-CL', {day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'America/Santiago'});

let avisos = [], cargo = '', rechazando = false;

// El servicio manda la recomendación, el motivo y el respaldo en un solo texto. Si un día cambia la forma, se muestra entero.
export function partes(texto) {
  const m = /^([\s\S]*?)\.? Motivo del aviso: ([\s\S]*?)\. Respaldo: ([\s\S]*?)\.?$/.exec(texto);
  return m ? {accion: m[1], motivo: m[2], respaldo: m[3]} : {texto};
}
function respaldo(r) {
  const distinto = /^El agente leyó (.+?) y (.+) dice (.+)$/.exec(r), calza = /^Calza con: (.+)$/.exec(r);
  if (distinto) return `<div class="respaldo mal"><h3>Dos fuentes no calzan</h3><dl><div><dt>Lo que leyó Bunker</dt><dd>${esc(numero(distinto[1]))}</dd></div><div><dt>${esc(distinto[2])}</dt><dd>${esc(numero(distinto[3]))}</dd></div></dl><p>Revisa cuál es la correcta antes de aprobar.</p></div>`;
  if (calza) return `<div class="respaldo bien"><h3>Otra fuente lo confirma</h3><p>${esc(calza[1])}</p></div>`;
  if (/^Sin segunda fuente/.test(r)) return '<div class="respaldo una"><h3>Sin una segunda fuente</h3><p>Bunker no encontró otro documento que lo confirme. Compruébalo antes de aprobar.</p></div>';
  if (/^sin revisar/.test(r)) return '<div class="respaldo una"><h3>Falta revisarlo</h3><p>El supervisor no pudo comparar el dato con otra fuente. Compruébalo antes de aprobar.</p></div>';
  return `<div class="respaldo"><h3>Respaldo</h3><p>${esc(r)}</p></div>`;
}

const enlace = a => `<li><a href="#${encodeURIComponent(id(a))}" data-nivel="${esc(a.severidad)}" data-estado="${esc(a.estado)}"><b>${esc(a.titulo)}</b><span>${esc(a.para)}</span><em>${ESTADO[a.estado] ?? esc(a.estado)}</em></a></li>`;
function pintarLista() {
  const n = avisos.filter(pide).length, hechos = avisos.filter(listo);
  const grupos = Object.keys(URGENCIA).map(s => [s, avisos.filter(a => a.severidad === s && !listo(a)).sort((a, b) => pide(b) - pide(a))]).filter(([, g]) => g.length);
  $('#lista').innerHTML = `<h1>${n === 0 ? 'Nada espera una decisión' : n === 1 ? '1 aviso espera una decisión' : `${n} avisos esperan una decisión`}</h1>
    ${grupos.map(([s, g]) => `<h2 data-nivel="${s}">${URGENCIA[s][1]}<small>Urgencia ${URGENCIA[s][0].toLowerCase()}</small></h2><ul>${g.map(enlace).join('')}</ul>`).join('')}
    ${hechos.length ? `<h2>Ya decididos</h2><ul>${hechos.map(enlace).join('')}</ul>` : ''}`;
}

function decision(a) {
  if (a.estado === 'borrador') return '<div class="decidir quieto"><h3>Solo para saber</h3><p>No hay nada que aprobar. Queda como borrador: no se envió.</p></div>';
  if (listo(a)) {
    const otro = avisos.find(pide);
    return `<div class="decidir hecho" role="status"><h3>${ESTADO[a.estado]}</h3>${a.cargo ? `<p>Decidió: <b>${esc(a.cargo)}</b></p>` : ''}
      <p>${a.estado === 'aprobado' ? 'Quedó anotado. Bunker no envió nada: ahora le toca a una persona hacerlo.' : `Quedó anotado${a.motivo ? ': «' + esc(a.motivo) + '»' : ''}. No se hará nada.`} Si el problema cambia, el aviso vuelve a quedar pendiente.</p>
      ${otro ? `<a class="boton pri" href="#${encodeURIComponent(id(otro))}">Ver el siguiente</a>` : ''}</div>`;
  }
  return `<form class="decidir" novalidate><h3>¿Qué decides?</h3>
    <label for="cargo">Tu cargo</label><input id="cargo" maxlength="80" autocomplete="organization-title" value="${esc(cargo)}" placeholder="Por ejemplo: ${esc(a.para.toLowerCase())}" aria-describedby="falta">
    ${rechazando ? '<label for="motivo">¿Por qué no?</label><textarea id="motivo" maxlength="400" rows="3" placeholder="Por ejemplo: ya se conversó con la inmobiliaria" aria-describedby="falta"></textarea>' : ''}
    <p id="falta" role="alert"></p>
    <div class="botones">${rechazando ? '<button class="pri" value="rechazado">Guardar el rechazo</button><button type="button" id="volver">Volver</button>'
      : '<button class="pri" value="aprobado">Aprobar la recomendación</button><button type="button" id="rechazar">Rechazar</button>'}</div>
    <p class="nada"><b>${rechazando ? 'Rechazar' : 'Aprobar'} no envía nada.</b> Solo deja anotada tu decisión.</p></form>`;
}

function pintarDetalle(foco) {
  let pedido = '';
  try { pedido = decodeURIComponent(location.hash.slice(1)); } catch {}
  const a = avisos.find(x => id(x) === pedido) ?? (pedido ? null : avisos.find(pide) ?? avisos[0]);
  document.body.classList.toggle('abierto', Boolean(pedido && a));
  document.querySelectorAll('#lista a').forEach(x => x.removeAttribute('aria-current'));
  if (!a) {
    $('#detalle').innerHTML = avisos.length ? '<div class="vacio"><h2>Ese aviso ya no está</h2><p>Elige otro de la lista.</p></div>'
      : '<div class="vacio"><h2>Sin avisos por ahora</h2><p>Bunker no ha dejado ninguno. Cuando encuentre un problema, aparecerá aquí con su respaldo y qué conviene hacer.</p></div>';
    return;
  }
  document.querySelector(`#lista a[href="#${CSS.escape(encodeURIComponent(id(a)))}"]`)?.setAttribute('aria-current', 'true');
  const p = partes(a.texto), [nivel, plazo] = URGENCIA[a.severidad] ?? [mayus(a.severidad), mayus(a.plazo)];
  $('#detalle').innerHTML = `<a class="atras" href="#">← Todos los avisos</a>
    <p class="urgencia" data-nivel="${esc(a.severidad)}"><b>${plazo}</b> Urgencia ${nivel.toLowerCase()}</p>
    <h2 class="titular" tabindex="-1">${cifras(a.titulo)}</h2>
    <p class="para">Para: <b>${esc(a.para)}</b></p>
    <div class="cuerpo"><div class="lectura">
      ${p.accion ? `<section class="recomienda"><h3>Qué recomienda Bunker</h3><p>${cifras(p.accion)}.</p></section>${respaldo(p.respaldo)}<p class="porque"><b>Por qué te llega:</b> ${esc(p.motivo)}.</p>`
        : `<section class="recomienda"><h3>Qué pasó</h3><p>${cifras(p.texto)}</p></section>`}
      <p class="canal">Saldría por ${esc(a.canal_previsto)}, que todavía no está conectado. <b>${a.enviado ? 'Enviado' : 'Sin enviar'}</b>. Actualizado el ${cuando(a.actualizado)}.</p></div>
    ${decision(a)}</div>`;
  const form = $('form.decidir');
  if (form) {
    form.onsubmit = e => { e.preventDefault(); guardar(a, form); };
    $('#cargo').oninput = e => { cargo = e.target.value; };
    const cambiar = (si, foco) => () => { rechazando = si; pintarDetalle(); $(foco).focus(); };
    if (rechazando) $('#volver').onclick = cambiar(false, '#rechazar'); else $('#rechazar').onclick = cambiar(true, '#motivo');
  }
  if (foco) { $('.titular').focus({preventScroll: true}); scrollTo(0, 0); }
}

async function guardar(a, form) {
  const motivo = $('#motivo')?.value.trim() ?? '', falta = (texto, campo) => { $('#falta').textContent = texto; if (campo) { $(campo).setAttribute('aria-invalid', 'true'); $(campo).focus(); } };
  form.querySelectorAll('[aria-invalid]').forEach(x => x.removeAttribute('aria-invalid'));
  if (cargo.trim().length < 2) return falta('Escribe tu cargo: queda junto a la decisión.', '#cargo');
  if (rechazando && !motivo) return falta('Escribe el motivo: sirve para no repetir el mismo aviso.', '#motivo');
  const botones = form.querySelectorAll('button'), elegido = rechazando ? 'rechazado' : 'aprobado';
  botones.forEach(b => { b.disabled = true; });
  try {
    await decidir({obra_id: a.obra_id, clave: a.clave, decision: elegido, cargo: cargo.trim(), motivo});
    Object.assign(a, {estado: elegido, cargo: cargo.trim(), motivo});
    if (location.hash.slice(1) !== encodeURIComponent(id(a))) history.replaceState(null, '', `#${encodeURIComponent(id(a))}`);
    rechazando = false; pintarLista(); pintarDetalle();
    $('.decidir').tabIndex = -1; $('.decidir').focus();
  } catch (x) {
    botones.forEach(b => { b.disabled = false; });
    falta(x.codigo === 409 ? 'Otra persona ya lo decidió. Recarga la página para ver qué eligió.' : 'No se guardó tu decisión. Revisa la conexión e inténtalo otra vez.');
  }
}

async function partir() {
  $('#lista').innerHTML = '<p class="cargando" role="status">Buscando avisos…</p>';
  try { avisos = await listar(); }
  catch {
    $('#lista').innerHTML = '<h1>No pudimos traer los avisos</h1><p>No significa que esté todo bien: todavía no sabemos. <button type="button" class="pri">Volver a intentar</button></p>';
    $('#lista button').onclick = partir; $('#detalle').innerHTML = ''; return;
  }
  pintarLista(); pintarDetalle();
}
addEventListener('hashchange', () => { rechazando = false; pintarDetalle(Boolean(location.hash.slice(1))); });
partir();
