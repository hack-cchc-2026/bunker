// Opciones del Consejero ante un pago más tardío. Toda cifra sale de las API; aquí no se calcula la caja.
import {API, AGENTES, OBRA, sesion, obras, pedir, campoNombre} from './sesion.js';
import {salvedades} from './salvedades.js';
const CONTRATISTA = OBRA.replace(/constructora$/, 'contratista');
const COMPRA = 'materiales__terminaciones_out';
const DESTINO = {calendario: 'la inmobiliaria', traspaso: 'los contratistas y proveedores', compra: 'el proveedor', linea: 'el banco'};
const EJEMPLO = 'Estimados: por el cierre de año, el estado de pago 10 se pagará el 14 de febrero. Los siguientes se pagarán en el mismo plazo. Saludos.';
const ROJO = '#c2410c', VERDE = '#008066', GRIS = '#6b7a75';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const plata = n => `${n <= -.5 ? '−' : ''}$${Math.round(Math.abs(n)).toLocaleString('es-CL')} M`;
let obra, aviso, elegida, corregido = null, ocupado = false;   // corregido: mensaje que la persona editó

const mes = m => {
  const [a, mm] = obra.mes_inicio.split('-').map(Number);
  return new Date(a, mm - 2 + m, 1).toLocaleDateString('es-CL', {month: 'short'}).replace('.', '');
};

const millones = n => `$${Math.round(Math.abs(n)).toLocaleString('es-CL')} millones`;
const quieto = matchMedia('(prefers-reduced-motion: reduce)'), angosto = matchMedia('(max-width: 820px)');
let MESES = 9; const G = {};   // G: lo que cada gráfico necesita para moverse sin volver a dibujarse
// Se muestran 9 meses, o los que hagan falta para que se vea el peor de cada serie: la cifra del título siempre está en el gráfico.
const alcanzar = (...series) => { MESES = Math.max(9, ...series.map(s => { const v = s.filter(x => x.mes > obra.mes_actual); return v.length ? v.reduce((a, b) => b.saldo < a.saldo ? b : a).mes - obra.mes_actual + 1 : 0; })); };
const delCaso = p => [p.antes.meses, p.sin_actuar.meses, ...p.opciones.map(o => o.constructora.meses), ...(p.contratista_hoy ? [p.contratista_hoy.meses, ...p.opciones.filter(o => o.contratista).map(o => o.contratista.meses)] : [])];
// Al terminar una serie se mantiene su último saldo.
const serie = meses => Array.from({length: MESES}, (_, i) => (meses.find(x => x.mes === obra.mes_actual + i) ?? meses.at(-1)).saldo);
const peor = v => v.indexOf(Math.min(...v.slice(1)), 1);   // el primer mes ya está cerrado

// fijas: [nombre, color, meses, clase]. con: la serie que cambia al elegir. eje: todas las opciones, para que la escala no se mueva.
function grafico(id, titulo, alto, fijas, con, eje = []) {
  const A = angosto.matches ? 400 : innerWidth < 1700 ? 500 : 660, H = alto, iz = 58, de = 14, ar = 22, ab = 28;
  const quietas = fijas.map(([nombre, color, meses, clase]) => ({nombre, color, clase, v: serie(meses)}));
  const v = con && serie(con[1]), todos = [...quietas.flatMap(d => d.v), ...(v ?? []), ...eje.flatMap(serie), 0];
  const alta = Math.max(...todos), baja = Math.min(...todos);
  const paso = [10, 20, 50, 100, 200, 250, 500, 1000, 2000, 5000].find(p => (alta - baja) / p <= 5) ?? 10000;
  const tope = Math.ceil(alta / paso) * paso, piso = Math.floor(baja / paso) * paso;
  const x = i => iz + i * (A - iz - de) / (MESES - 1), y = n => ar + (tope - n) * (H - ar - ab) / (tope - piso || 1);
  const linea = w => w.map((n, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(n).toFixed(1)}`).join('');
  const area = w => `${linea(w)}L${x(MESES - 1)} ${y(0)}L${x(0)} ${y(0)}Z`;
  const marcas = []; for (let n = piso; n <= tope; n += paso) marcas.push(n);
  const todas = [...quietas, ...(con ? [{nombre: con[0], color: VERDE, v}] : [])];
  G[id] = {A, fondo: H - ab, x, y, linea, area, iz, de, v, quietas, nombre: con?.[0]};
  return `<section class="grafico" data-g="${id}"><h2>${titulo}</h2><div class="lienzo"><svg viewBox="0 0 ${A} ${H}" role="img" aria-label="${titulo}. Las cifras están en la tabla.">
    <defs><clipPath id="${id}-sobre"><rect x="0" y="-20" width="${A}" height="${y(0) + 20}"/></clipPath><clipPath id="${id}-bajo"><rect x="0" y="${y(0)}" width="${A}" height="${H}"/></clipPath></defs>
    ${marcas.map(n => `<line class="${n ? 'guia' : 'cero'}" x1="${iz}" x2="${A - de}" y1="${y(n)}" y2="${y(n)}"/><text class="eje" x="${iz - 8}" y="${y(n) + 5}" text-anchor="end">${n < 0 ? '−' : ''}$${Math.abs(n).toLocaleString('es-CL')}</text>`).join('')}
    ${Array.from({length: MESES}, (_, i) => `<text class="eje" x="${x(i)}" y="${H - 6}" text-anchor="middle">${mes(obra.mes_actual + i)}</text>`).join('')}
    ${quietas.map(d => `${d.clase === 'sin' ? `<path class="falta" clip-path="url(#${id}-bajo)" d="${area(d.v)}"/>` : ''}<path class="quieta" d="${linea(d.v)}" stroke="${d.color}"/>`).join('')}
    ${v ? `<path class="falta con-area" clip-path="url(#${id}-bajo)"/><path class="con" clip-path="url(#${id}-sobre)" stroke="${VERDE}"/><path class="con" clip-path="url(#${id}-bajo)" stroke="${ROJO}"/>` : ''}
    <line class="cursor" y1="${ar}" y2="${H - ab}" hidden/>
    ${quietas.filter(d => d.clase === 'sin').map(d => { const i = peor(d.v); return `<g class="marca sin"><circle cx="${x(i)}" cy="${y(d.v[i])}" r="5" fill="${d.color}"/><text x="${x(i)}" y="${y(d.v[i]) + 22}" text-anchor="middle" style="fill:${d.color}">${plata(d.v[i])}</text></g>`; }).join('')}
    ${v ? '<g class="marca mia"><circle r="6"/><text></text></g>' : ''}</svg><div class="dato" hidden></div></div>
    <p class="leyenda">${todas.map(d => `<span><i style="border-color:${d.color};border-top-style:${d.clase ? 'dashed' : 'solid'}"></i>${esc(d.nombre)}</span>`).join('')}</p>
    <details><summary>Ver como tabla</summary><div class="tabla">${tabla(id)}</div></details></section>`;
}
const series = g => [...g.quietas, ...(g.v ? [{nombre: g.nombre, v: g.v}] : [])];
function tabla(id) {
  const s = series(G[id]);
  return `<table><tr><th>Mes</th>${s.map(d => `<th>${esc(d.nombre)}</th>`).join('')}</tr>
    ${Array.from({length: MESES}, (_, i) => `<tr><td>${mes(obra.mes_actual + i)}</td>${s.map(d => `<td>${plata(d.v[i])}</td>`).join('')}</tr>`).join('')}</table>`;
}
function trazar(caja, g, v) {
  caja.querySelectorAll('.con').forEach(p => p.setAttribute('d', g.linea(v)));
  caja.querySelector('.con-area').setAttribute('d', g.area(v));
}
function marcar(caja, g) {
  const i = peor(g.v), m = caja.querySelector('.mia'), t = m.querySelector('text'), n = g.v[i], color = n <= -.5 ? ROJO : VERDE;
  m.querySelector('circle').setAttribute('cx', g.x(i)); m.querySelector('circle').setAttribute('cy', g.y(n)); m.querySelector('circle').setAttribute('fill', color);
  t.setAttribute('x', g.x(i)); t.setAttribute('y', g.y(n) + (n < 0 && g.y(n) + 26 < g.fondo ? 24 : -13)); t.style.fill = color; t.setAttribute('text-anchor', i === MESES - 1 ? 'end' : 'middle');
  t.textContent = plata(n);
  const sin = g.quietas.find(d => d.clase === 'sin');   // si mi curva va por debajo, su etiqueta taparía la otra
  caja.querySelector('.marca.sin')?.toggleAttribute('hidden', !!sin && g.v[peor(sin.v)] < sin.v[peor(sin.v)]);
}
// Da vida a los gráficos recién puestos en la página: curva, marca del peor mes y lectura al pasar el cursor.
function activar(entrada = true) {
  document.querySelectorAll('[data-g]').forEach(caja => {
    const g = G[caja.dataset.g], svg = caja.querySelector('svg'), dato = caja.querySelector('.dato'), cursor = caja.querySelector('.cursor');
    if (g.v) { const sin = g.quietas.find(d => d.clase === 'sin'); marcar(caja, g); if (sin && entrada) { g.vista = sin.v; animar(caja, g); } else trazar(caja, g, g.v); }   // al abrir, la curva sube desde «sin actuar»
    svg.onpointermove = ev => {
      const c = svg.getBoundingClientRect(), k = c.width / g.A, i = Math.max(0, Math.min(MESES - 1, Math.round(((ev.clientX - c.left) / k - g.iz) / (g.A - g.iz - g.de) * (MESES - 1))));
      cursor.removeAttribute('hidden'); cursor.setAttribute('x1', g.x(i)); cursor.setAttribute('x2', g.x(i));
      dato.hidden = false; dato.innerHTML = `<b>${mes(obra.mes_actual + i)}</b>${series(g).map(d => `<span>${esc(d.nombre)}</span><span>${plata(d.v[i])}</span>`).join('')}`;
      const px = g.x(i) * k; dato.style.left = `${Math.max(0, px + 14 + dato.offsetWidth > c.width ? px - dato.offsetWidth - 14 : px + 14)}px`;
    };
    svg.onpointerleave = () => { dato.hidden = true; cursor.setAttribute('hidden', ''); };
  });
}
// Lleva la curva de una opción a otra. La cifra de la marca y la tabla cambian de inmediato: solo se anima la línea.
function mover(id, meses) {
  const g = G[id], caja = document.querySelector(`[data-g="${id}"]`); if (!g?.v || !caja) return;
  g.vista ??= g.v; g.v = serie(meses); marcar(caja, g); caja.querySelector('.tabla').innerHTML = tabla(id); animar(caja, g);
}
function animar(caja, g) {
  const de = g.vista, turno = g.turno = (g.turno ?? 0) + 1, inicio = performance.now();
  if (quieto.matches || document.hidden) { g.vista = g.v; return trazar(caja, g, g.v); }
  trazar(caja, g, de);
  setTimeout(() => { if (turno === g.turno) { g.turno++; g.vista = g.v; trazar(caja, g, g.v); } }, 800);   // si el navegador va lento, igual termina en la cifra real
  requestAnimationFrame(function paso(ahora) {
    if (turno !== g.turno) return;
    const t = Math.min(1, Math.max(0, (ahora - inicio) / 700)), e = 1 - (1 - t) ** 4;
    g.vista = g.v.map((n, i) => de[i] + (n - de[i]) * e); trazar(caja, g, g.vista);
    if (t < 1) requestAnimationFrame(paso);
  });
}
function contar(el) {
  const fin = Number(el.dataset.n), inicio = performance.now();
  if (quieto.matches || document.hidden) return;
  let listo = false; setTimeout(() => { listo = true; el.textContent = millones(fin); }, 1000);
  requestAnimationFrame(function paso(ahora) {
    if (listo) return;
    const t = Math.min(1, Math.max(0, (ahora - inicio) / 900));
    el.textContent = millones(fin * (1 - (1 - t) ** 4));
    if (t < 1 && el.isConnected) requestAnimationFrame(paso);
  });
}

const efecto = (quien, c) => !c ? `<span><small>${quien}</small>Sin datos</span>`
  : `<span class="${c.sin_caja ? 'mal' : ''}"><small>${quien}</small><b>${plata(c.saldo_peor)}</b><small>${esc(c.mes_peor)}</small></span>`;
function detalle(o) {
  const d = o.datos;
  return {calendario: `Pago a ${d.dias_pago} días como máximo`, traspaso: `Mueve sus pagos ${d.semanas} semanas`,
    compra: `${plata(d.compra ?? 0)} en ${esc(d.partida)}`, linea: `Hasta ${plata(d.monto ?? 0)}`}[o.id] ?? '';
}
// «Sin costo» es solo para cero: lo que no llega a un millón se dice así, no se redondea a nada.
const corto = n => Math.abs(n) <= .5 ? 'menos de $1 millón' : `<span class="junto">${plata(Math.abs(n))}</span>`;
const costo = (n, cuesta = 'Cuesta ') => typeof n !== 'number' ? 'Costo sin calcular' : n > 0 ? `${cuesta}${corto(n)}` : n < 0 ? `Ahorra ${corto(n)}` : 'Sin costo financiero';

function lista(p, fija) {
  return `<fieldset class="opciones"><legend>${fija ? 'Lo que se comparó' : '¿Qué puedes hacer?'}</legend><p class="ayuda">${fija ? '' : 'Toca una opción y mira cómo cambia la caja. '}Las cifras son la caja en su peor mes.</p>${p.opciones.map(o => `<label class="opcion">
    <input type="radio" name="opcion" value="${esc(o.id)}" ${o.id === elegida ? 'checked' : ''} ${fija ? 'disabled' : ''}>
    <span class="nombre">${o.id === p.recomendada ? '<span class="sello">Recomendada</span>' : ''}<b>${esc(o.nombre)}</b><small>${detalle(o)}</small></span>
    <span class="datos">${efecto('Tu empresa', o.constructora)}${efecto('Contratista', o.contratista)}<span><small>Costo</small>${costo(o.costo)}</span></span>
    ${o.por_que_no.length ? `<span class="porque">No la recomiendo: ${esc(o.por_que_no.join('; '))}.</span>` : ''}</label>`).join('')}
    ${fija ? '' : '<a class="boton pri" href="#accion">Revisar y decidir</a>'}</fieldset>`;
}
const opcion = p => p.opciones.find(x => x.id === elegida);
function curvas(p) {
  const o = opcion(p), con = p.seguimiento === 'aplicado' ? 'Con lo acordado' : 'Con esta opción';
  alcanzar(...delCaso(p));
  return grafico('empresa', 'La caja de tu empresa', 320, [[`Pago a ${p.evento.dias_pactados} días`, GRIS, p.antes.meses, 'antes'],
      [`Pago a ${p.evento.dias_pago} días, sin actuar`, ROJO, p.sin_actuar.meses, 'sin']], o && [con, o.constructora.meses], p.opciones.map(x => x.constructora.meses))
    + (p.contratista_hoy ? grafico('contratista', 'La caja de tu contratista', 210, [['Como estaba', GRIS, p.contratista_hoy.meses, 'antes']],
      o?.contratista && [con, o.contratista.meses], p.opciones.filter(x => x.contratista).map(x => x.contratista.meses)) : '');
}
// La consecuencia en una frase, armada con lo que calculó el agente.
function veredicto(p) {
  const o = opcion(p); if (!o) return '';
  const c = o.constructora, k = o.contratista;
  const yo = c.sin_caja ? `Tu empresa queda sin caja en ${c.sin_caja}` : Math.round(c.saldo_peor) <= 0 ? 'Tu caja llega justo a cero' : `A fin de mes, tu caja no baja de ${millones(c.saldo_peor)}`;
  const el = !k ? '.' : k.sin_caja ? `${c.sin_caja ? ' y' : ', pero'} tu contratista queda sin caja en ${k.sin_caja}.` : c.sin_caja ? '. Tu contratista no queda en rojo.' : ' y tu contratista tampoco queda en rojo.';
  return `<p class="veredicto ${c.sin_caja || k?.sin_caja ? 'mal' : ''}">${esc((p.seguimiento === 'espera_respuesta' ? `Si aceptan, ${yo[0].toLowerCase()}${yo.slice(1)}` : yo) + el)}</p>${salvedades(o)}`;
}

function formDecision(p) {
  const propia = elegida && elegida === p.opcion;
  return `<section class="panel"><h2>Tu decisión</h2><form id="decidir" class="firma"><div>
    ${propia ? `<label for="mensaje">Mensaje para ${DESTINO[elegida]}. Puedes corregirlo</label><textarea id="mensaje" maxlength="2000" required>${esc(corregido ?? p.mensaje)}</textarea>`
      : elegida ? `<p>Elegiste otra opción. Al aprobar, el agente redacta el mensaje para ${DESTINO[elegida]} y podrás leerlo antes de enviarlo.</p>` : '<p>No hay una opción que recomendar. Revisa el motivo de cada una: elige o rechaza.</p>'}</div>
    <div>${campoNombre}<label for="motivo">Motivo (obligatorio si rechazas)</label><input id="motivo" maxlength="300">
    <div class="botones"><button class="pri" value="aprobar" ${elegida && !cajaCambio(aviso) ? '' : 'disabled'}>Aprobar esta opción</button><button value="rechazar">Rechazar todo</button></div>
    <p>${cajaCambio(aviso) ? `<b>${YA_NO} aprobar.</b> Calcula de nuevo aquí abajo.` : '<small>Aprobar no envía nada ni cambia la proyección. Eso ocurre cuando confirmes la respuesta.</small>'}</p></div></form></section>`;
}
function formRespuesta(p) {
  const trabada = p.seguimiento === 'no_aceptado';   // se anotó que no, y algo falló antes de proponer lo que sigue
  const nota = trabada ? '<b>Quedó anotado que no aceptaron, pero falta la propuesta que sigue.</b> Aprieta «No aceptaron» para reintentar, o calcula de nuevo aquí abajo.'
    : cajaCambio(aviso) ? `<b>${YA_NO} aplicar.</b> Calcula de nuevo aquí abajo. Si no aceptaron, anótalo.` : '';
  return `<section class="panel"><h2>Mensaje listo para ${DESTINO[p.opcion]}</h2><div class="firma"><div><p class="borrador">${esc(p.mensaje)}</p>
    <button id="copiar" type="button">Copiar mensaje</button></div>
    <form id="responder"><p>${nota || 'Envíalo tú y anota aquí qué respondieron.'}</p>${campoNombre}<div class="botones"><button class="pri" value="si" ${nota ? 'disabled' : ''}>Aceptaron</button><button value="no">No aceptaron</button></div></form></div></section>`;
}
function formEvento(texto, boton, dias = 75) {
  return `<section class="panel"><h2>${texto}</h2><form id="evento"><label for="dias">¿A cuántos días avisó que pagará la inmobiliaria?</label>
    <input class="dias" id="dias" type="number" min="1" max="365" value="${dias}" required><button class="pri">${boton}</button></form></section>`;
}

// El agente lee el correo y saca la fecha. Los días a mano quedan de respaldo.
function formCorreo(cobro, conDias = true) {
  return `<section class="panel"><h2>¿Escribió la inmobiliaria?</h2><p>${esc(cobro.id)}, por ${plata(cobro.monto)}, ${cobro.pago_anunciado ? `tiene pago anunciado para el ${esc(cobro.pago_anunciado.split('-').reverse().join('-'))}. Si volvieron a escribir, pega el correo nuevo` : 'sigue sin fecha de pago'}.</p>
    <form id="correo"><label for="texto">Pega aquí su correo</label><textarea id="texto" maxlength="5000" required></textarea>
    <div class="botones"><button class="pri">Que lo lea Bunker</button><button type="button" id="ejemplo">Usar un correo de ejemplo</button></div></form>
    ${conDias ? `<details><summary>Prefiero escribir los días</summary>${formEvento('¿Cambió el plazo de pago?', 'Ver qué pasa')}</details>` : ''}</section>`;
}

// Ya aprobado, pedir otra propuesta dejaría este caso sin cerrar: solo se ofrece si la caja cambió y ya no se puede aplicar.
const cajaCambio = a => a.vigente === false;   // lo dice el agente: compara la obra y el contratista
const YA_NO = 'La caja cambió después de esta propuesta, así que ya no se puede';

const PASOS = ['Aviso', 'Tu decisión', 'Respuesta', 'Caja actualizada'];
const pasos = n => `<ol class="pasos" aria-label="Avance del caso">${PASOS.map((t, i) => `<li class="${i < n ? 'hecho' : ''}" ${i === n ? 'aria-current="step"' : ''}>${t}${i < n ? '<span class="oculto">, listo</span>' : ''}</li>`).join('')}</ol>`;
const portada = (clase, paso, titulo, bajada, lado = '', prueba = '') => `<section class="portada ${clase}"><div class="ancho"><div><p class="obra">${esc(obra.nombre)}</p><h1>${titulo}</h1><p class="bajada">${bajada}</p>${prueba}</div>${lado}${paso == null ? '' : pasos(paso)}</div></section>`;
// Lo que leyó el agente en el correo, o el cobro que detectó solo: es la prueba de la alerta.
function evidencia(o) {
  if (!o?.texto) return '';
  return `<div class="leido">${o.cita ? `<small>Lo que leí en el correo</small><q>${esc(o.cita)}</q>` : '<small>Lo que detecté</small>'}<p>${esc(o.cita ? `${o.texto.split('. Su correo dice:')[0]}.` : o.texto)}</p>${o.cobro ? alcance(o.solo) : ''}</div>`;
}
// El correo habla de un cobro y la cuenta supone que los siguientes se atrasan igual: se dice, con las dos cifras.
function alcance(solo) {
  const otra = solo ? ` Si se atrasa solo este, en el peor mes ${solo.sin_caja ? 'faltan' : 'quedan'} ${millones(Math.abs(solo.saldo_peor))}.` : '';
  return `<p>Calculé que los pagos que vienen se atrasan igual.${otra}</p>`;
}
const contador = n => `<span class="cifra" data-n="${Math.abs(n)}">${millones(n)}</span>`;

function recomendacion(p) {
  const o = p.opciones.find(x => x.id === p.recomendada);
  if (!o) return '<aside class="consejo"><h2>No hay una opción que recomendar</h2><p>Revisa abajo cuánto ayuda cada una y por qué no la recomiendo.</p></aside>';
  return `<aside class="consejo"><p>Te recomiendo</p><h2>${esc(o.nombre)}</h2><p>${detalle(o)}. ${costo(o.costo)}.</p>
    <p class="cambio"><span><small>Si no haces nada</small><b>${plata(p.sin_actuar.saldo_peor)}</b></span><span><small>Con esta opción</small><b>${plata(o.constructora.saldo_peor)}</b></span></p>
    <a class="boton pri" href="#accion">Revisar y decidir</a></aside>`;
}

function pintar() {
  // Una propuesta reemplazada ya terminó: se muestra la caja de hoy.
  const p = aviso?.propuesta.seguimiento === 'reemplazado' ? null : aviso?.propuesta, main = $('#consejo');
  if (!p || p.seguimiento === 'cerrado') {
    // Rechazar no hace desaparecer el atraso: mientras la caja sea la misma, se sigue alertando.
    const c = obra.caja, sigue = p && aviso.vigente !== false && p.sin_actuar?.sin_caja ? p.sin_actuar : null;
    const rechazo = p ? ` <b>${esc(aviso.decidido_por)}</b> rechazó la última propuesta: «${esc(aviso.motivo)}».` : '';
    const cambio = p && cajaCambio(aviso) && p.sin_actuar?.sin_caja;   // las cifras del rechazo ya no valen
    alcanzar(c.meses, ...(sigue ? [sigue.meses] : []));
    main.innerHTML = (cambio ? portada('alerta sola', null, 'La caja cambió: hay que calcular de nuevo', `El aviso de pago a ${p.evento.dias_pago} días sigue, pero las cifras de esa propuesta ya no valen.${rechazo}`)
      : sigue ? portada('alerta sola', null, `Si pagan a ${p.evento.dias_pago} días, te faltan ${contador(sigue.saldo_peor)}`, `El peor mes es ${esc(sigue.mes_peor)} y la caja queda en rojo desde ${esc(sigue.sin_caja)}.${rechazo}`)
      : portada(c.mes_sin_caja ? 'alerta sola' : 'calma', null, c.mes_sin_caja ? `Te faltan ${contador(c.saldo_peor)}` : 'La caja alcanza', `En el peor mes queda en ${plata(c.saldo_peor)}.${rechazo}`))
      + `<div class="ancho mesa">${cambio ? `<div class="pila">${formEvento('Calcular con la caja de hoy', 'Calcular de nuevo', p.evento.dias_pago)}${obra.cobro ? formCorreo(obra.cobro, false) : ''}</div>` : obra.cobro ? formCorreo(obra.cobro) : formEvento('¿Cambió el plazo de pago?', 'Ver qué pasa')}<div class="dos">${grafico('empresa', 'La caja de tu empresa', 320,
        sigue ? [[`Pago a ${p.evento.dias_pago} días, sin actuar`, ROJO, sigue.meses, 'sin']] : [], ['Proyección vigente', c.meses])}</div></div>`;
  } else {
    const fija = p.seguimiento !== 'espera_decision', listo = p.seguimiento === 'aplicado', s = p.sin_actuar, o = opcion(p);
    const recalcula = !fija || cajaCambio(aviso) || p.seguimiento === 'no_aceptado';
    const plazo = p.origen && !p.origen.cita && !/anunció/.test(p.origen.texto) ? `El pago se atrasó. Calculé con ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}.` : `La inmobiliaria avisó que pagará a ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}.`;
    // Sin correo ni cobro atrasado nadie ha avisado nada: puede ser solo una pregunta.
    const rojo = p.origen ? `${plazo} Tu caja queda` : `Si la inmobiliaria paga a ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}, tu caja queda`;
    main.innerHTML = (listo ? portada(o?.constructora.sin_caja ? 'alerta' : 'calma', 4, o?.constructora.sin_caja ? `Acuerdo aplicado, pero te faltan ${contador(o.constructora.saldo_peor)}` : 'Acuerdo aplicado a la caja',
          `${esc(o?.nombre)}. Lo aprobó <b>${esc(aviso.decidido_por)}</b>. La respuesta la anotó <b>${esc(p.respuesta?.persona)}</b>.`)
      : fija ? portada('espera', 2, `Falta la respuesta ${`de ${DESTINO[p.opcion]}`.replace('de el ', 'del ')}`, `Aprobó <b>${esc(aviso.decidido_por)}</b>. La caja no cambia hasta que anotes qué respondieron.`)
      : portada('alerta', 1, `En ${esc(s.mes_peor)} te faltan ${contador(s.saldo_peor)}`, `${p.ronda ? 'No aceptaron la propuesta anterior; esta es la siguiente. ' : ''}${rojo} en rojo desde ${esc(s.sin_caja)}.`, recomendacion(p), evidencia(p.origen)))
      + (fija && !listo ? `<div class="ancho">${formRespuesta(p)}</div>` : '')
      + `<div class="ancho mesa">${lista(p, fija)}<div class="vista"><div id="veredicto" aria-live="polite">${veredicto(p)}</div><div id="curvas">${curvas(p)}</div></div></div>
      <div class="ancho">${listo ? formEvento('¿Volvió a cambiar el plazo?', 'Calcular de nuevo') : fija ? '' : `<div id="accion">${formDecision(p)}</div>`}
      ${listo || !recalcula ? '' : `<details class="otra" ${fija || cajaCambio(aviso) ? 'open' : ''}><summary>¿Cambió el plazo o la caja? Calcular de nuevo</summary>${formEvento('Reemplazar esta propuesta', 'Calcular de nuevo', p.evento.dias_pago)}</details>`}</div>`;
  }
  activar(); document.querySelectorAll('[data-n]').forEach(contar);
}
angosto.onchange = () => { if (!obra) return; if ($('#curvas')) { $('#curvas').innerHTML = curvas(aviso.propuesta); activar(false); } };

// El cálculo terminó bien y cerró el caso: lo cambió esta misma persona, no otra.
const final = texto => Object.assign(new Error(texto), {final: true});
// Una sola acción a la vez. Si algo falla, se lee el estado real: si otra persona ya decidió, se muestra; si no, queda lo escrito.
async function hacer(boton, texto, accion) {
  if (ocupado) return;
  ocupado = true; $('#error').hidden = true;
  const antes = boton.textContent; boton.textContent = texto; $('#consejo').inert = true;
  try { await accion(); await cargar(); scrollTo(0, 0); }
  catch (e) { const previo = aviso && `${aviso.id} ${aviso.propuesta.seguimiento}`;
    await cargar(true).catch(() => {});
    const otro = aviso && previo !== `${aviso.id} ${aviso.propuesta.seguimiento}`;
    falla(otro && !e.final ? new Error('Otra persona ya decidió o cambió este caso. Esto es lo que quedó.') : e); boton.textContent = antes; }
  finally { ocupado = false; $('#consejo').inert = false; }
}
// Enter no decide: el navegador usaría el primer botón, que es aprobar.
$('#consejo').onkeydown = ev => { if (ev.key === 'Enter' && ev.target.matches('#decidir input, #responder input')) ev.preventDefault(); };
$('#consejo').oninput = ev => { if (ev.target.id === 'mensaje') corregido = ev.target.value; };
$('#consejo').onchange = ev => {
  if (ev.target.name !== 'opcion') return;
  elegida = ev.target.value;
  const nombre = $('#persona')?.value, motivo = $('#motivo').value;
  const p = aviso.propuesta, o = opcion(p), faltaba = !G.empresa?.v || (o.contratista && G.contratista && !G.contratista.v);
  if (faltaba) { $('#curvas').innerHTML = curvas(p); activar(); }   // no había opción elegida: aún no existe la curva
  else { mover('empresa', o.constructora.meses); if (o.contratista) mover('contratista', o.contratista.meses); }
  $('#veredicto').innerHTML = veredicto(p); $('#accion').innerHTML = formDecision(p);
  if (!sesion) $('#persona').value = nombre; $('#motivo').value = motivo;
};
$('#consejo').onclick = async ev => {
  if (ev.target.id === 'ejemplo') { $('#texto').value = EJEMPLO; return $('#texto').focus(); }
  if (ev.target.id !== 'copiar') return;
  // Sin https el navegador no da acceso al portapapeles: se deja el texto seleccionado.
  try { await navigator.clipboard.writeText(aviso.propuesta.mensaje); ev.target.textContent = 'Copiado'; }
  catch { getSelection().selectAllChildren($('.borrador')); ev.target.textContent = 'Seleccionado: cópialo con Ctrl+C'; }
};
$('#consejo').onsubmit = ev => {
  ev.preventDefault();
  const b = ev.submitter ?? ev.target.querySelector('button'), p = aviso?.propuesta, persona = $('#persona')?.value.trim();
  if (ev.target.id === 'correo') {
    const texto = $('#texto').value.trim();
    return hacer(b, 'Leyendo el correo…', async () => {
      const r = await pedir(`${AGENTES}/proyectos/${encodeURIComponent(OBRA)}/correos`, {texto});
      if (r.resultado === 'sin_problema') throw final(`Leí «${r.frase}». Aun así la caja alcanza: no hay nada que decidir.`);
      if (r.resultado === 'sin_novedad') throw new Error(`Leí «${r.frase}». Anoté la fecha, y no hay nada nuevo que decidir.`);
    });
  }
  if (ev.target.id === 'evento') {
    const dias = Number($('#dias').value);
    return hacer(b, 'Calculando y redactando…', async () => {
      const compra = obra.partidas.some(x => x.id === COMPRA) ? COMPRA : null;
      const r = await pedir(`${AGENTES}/proyectos/${encodeURIComponent(OBRA)}/consejero`, {dias_pago: dias, contratista: obra.contratista, compra_partida: compra,
        visto: aviso ? `${aviso.id} ${aviso.propuesta.seguimiento}` : ''});
      if (r.resultado === 'solo_pregunta') throw final(`Con pago a ${dias} días ${r.sin_actuar.sin_caja ? `faltarían ${millones(r.sin_actuar.saldo_peor)} en ${r.sin_actuar.mes_peor}` : 'la caja alcanza'}, pero hay un cobro que se atrasa más. La alerta sigue. Si cambió la fecha, ${p?.seguimiento === 'espera_decision' ? 'rechaza esta propuesta y pega su correo' : 'pega su correo'}.`);
      if (r.resultado === 'sin_problema') throw final(`Con pago a ${dias} días la caja igual alcanza. No hay nada que decidir.`);
    });
  }
  if (!sesion && !persona) return falla(new Error('Escribe tu nombre.'));
  if (ev.target.id === 'responder') return hacer(b, 'Guardando…', () => pedir(`${AGENTES}/avisos/${aviso.id}/respuesta`, {acepta: b.value === 'si', persona}));
  const motivo = $('#motivo').value.trim() || null;
  if (b.value === 'rechazar') {
    if (!motivo) { falla(new Error('Para rechazar, escribe el motivo.')); return $('#motivo').focus(); }
    return hacer(b, 'Guardando…', () => pedir(`${AGENTES}/avisos/${aviso.id}/decidir`, {estado: 'rechazado', persona, motivo}));
  }
  const texto = $('#mensaje')?.value.trim(), cambios = {};
  if (elegida !== p.opcion) cambios.opcion = elegida;
  else if (texto !== p.mensaje.trim()) cambios.mensaje = texto;
  return hacer(b, 'Guardando…', () => pedir(`${AGENTES}/avisos/${aviso.id}/decidir`, {estado: Object.keys(cambios).length ? 'editado' : 'aprobado', persona, motivo, ...cambios}));
};

function falla(e) { $('#error').hidden = false; $('#error').textContent = e.message === 'Failed to fetch' ? 'No hay conexión con Bunker. Recarga la página.' : e.message; scrollTo(0, 0); }
const estadoDe = a => a && `${a.id} ${a.propuesta.seguimiento} ${cajaCambio(a)}`;
async function cargar(soloSiCambio) {
  const id = encodeURIComponent(OBRA), previo = obra && estadoDe(aviso);
  const [o, caja, avisos, cobros] = await Promise.all([pedir(`${API}/proyectos/${id}`), pedir(`${API}/proyectos/${id}/caja`), pedir(`${AGENTES}/avisos?proyecto=${id}`),
    pedir(`${AGENTES}/proyectos/${id}/cobros`).catch(() => [])]);   // sin cobros anotados, queda el formulario de días
  obra = {...o, caja, contratista: CONTRATISTA !== OBRA && obras.some(x => x.id === CONTRATISTA) ? CONTRATISTA : null,
    cobro: cobros.find(x => !x.pagado) ?? null};
  const nuevo = avisos.find(a => a.propuesta?.agente === 'consejero') ?? null;   // vienen del más nuevo al más antiguo
  if (soloSiCambio && estadoDe(nuevo) === previo) return;
  // Si es la misma propuesta y solo cambió la caja, lo que la persona escribió sigue ahí.
  const misma = nuevo?.id === aviso?.id && nuevo?.propuesta.seguimiento === 'espera_decision' && $('#decidir');
  const escrito = misma && [$('#persona')?.value, $('#motivo').value];
  aviso = nuevo;
  if (!misma) { corregido = null; elegida = aviso?.propuesta.opcion; }
  pintar();
  if (escrito) { if (!sesion) $('#persona').value = escrito[0]; $('#motivo').value = escrito[1]; }
}
cargar().catch(e => { $('#consejo').innerHTML = ''; falla(e); });
// La voz puede cambiar el caso: entonces se vuelve a leer, sin borrar lo que la persona escribe.
addEventListener('bunker:actualizar', ev => { if (!ocupado) ev.detail?.hecho(cargar(true).catch(() => {})); });
