// La caja de la obra como planilla: un mes por columna. Misma lógica que consejo.js, otra forma. Toda cifra sale de las API.
import {API, AGENTES, OBRA, sesion, obras, pedir, campoNombre} from './sesion.js';
import {salvedades} from './salvedades.js';
const CONTRATISTA = OBRA.replace(/constructora$/, 'contratista');
const COMPRA = 'materiales__terminaciones_out';
const DESTINO = {calendario: 'la inmobiliaria', traspaso: 'los contratistas y proveedores', compra: 'el proveedor', linea: 'el banco'};
const EJEMPLO = 'Estimados: por el cierre de año, el estado de pago 10 se pagará el 14 de febrero. Los siguientes se pagarán en el mismo plazo. Saludos.';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const plata = n => `${n <= -.5 ? '−' : ''}$${Math.round(Math.abs(n)).toLocaleString('es-CL')} M`;
let obra, aviso, elegida, corregido = null, ocupado = false;   // corregido: mensaje que la persona editó

const mes = m => {
  const [a, mm] = obra.mes_inicio.split('-').map(Number);
  return new Date(a, mm - 2 + m, 1).toLocaleDateString('es-CL', {month: 'short'}).replace('.', '');
};

const millones = n => `$${Math.round(Math.abs(n)).toLocaleString('es-CL')} millones`;
let MESES = 9; const G = {};
// Se muestran 9 meses, o los que hagan falta para que se vea el peor de cada serie: la cifra del título siempre está en el gráfico.
const alcanzar = (...series) => { MESES = Math.max(9, ...series.map(s => { const v = s.filter(x => x.mes > obra.mes_actual); return v.length ? v.reduce((a, b) => b.saldo < a.saldo ? b : a).mes - obra.mes_actual + 1 : 0; })); };
const delCaso = p => [p.antes.meses, p.sin_actuar.meses, ...p.opciones.map(o => o.constructora.meses), ...(p.contratista_hoy ? [p.contratista_hoy.meses, ...p.opciones.filter(o => o.contratista).map(o => o.contratista.meses)] : [])];
// Al terminar una serie se mantiene su último saldo.
const serie = meses => Array.from({length: MESES}, (_, i) => (meses.find(x => x.mes === obra.mes_actual + i) ?? meses.at(-1)).saldo);
const peor = v => v.indexOf(Math.min(...v.slice(1)), 1);   // el primer mes ya está cerrado

const DESTINO_CORTO = {calendario: 'la inmobiliaria', traspaso: 'los contratistas', compra: 'el proveedor', linea: 'el banco'};
const celda = (n, i, v) => `<span class="${n <= -.5 ? 'neg' : ''}${i === peor(v) ? ' peor' : ''}${i ? '' : ' cerrado'}">${n <= -.5 ? '−' : ''}${Math.round(Math.abs(n)).toLocaleString('es-CL')}</span>`;
const barra = (n, g) => `top:${100 * (g.tope - Math.max(n, 0)) / g.alto}%;height:${100 * Math.abs(n) / g.alto}%`;

// filas: [nombre, meses, clase]. «con» es la que cambia al elegir. eje: todas las opciones, para que la escala no se mueva.
function planilla(id, titulo, filas, eje = []) {
  const v = filas.map(f => serie(f[1])), todos = [...v.flat(), ...eje.flatMap(serie), 0], tope = Math.max(...todos) * 1.04, g = G[id] = {tope, alto: (tope - Math.min(...todos) * 1.04) || 1};
  const dibuja = filas.map((f, k) => [f[2], v[k]]).filter(f => f[0] !== 'antes' || filas.length === 1);
  return `<section class="grafico ${id}" data-g="${id}" style="--meses:${MESES}"><div class="fila cab"><h2>${titulo}${id === 'empresa' ? '<small>millones, a fin de mes</small>' : ''}</h2>${Array.from({length: MESES}, (_, i) => `<span>${mes(obra.mes_actual + i)}${i ? '' : '<small>cerrado</small>'}</span>`).join('')}</div>
    <div class="fila barras" aria-hidden="true"><span>${dibuja.length > 1 ? '<small class="clave"><i class="si"></i>Con la opción</small><small class="clave"><i class="no"></i>Sin hacer nada</small>' : ''}</span>${Array.from({length: MESES}, (_, i) => `<span><i class="cero" style="top:${100 * g.tope / g.alto}%"></i>${dibuja.map(([c, w]) => `<i class="b ${c}${w[i] < 0 ? ' neg' : ''}" style="${barra(w[i], g)}"></i>`).join('')}</span>`).join('')}</div>
    ${filas.map((f, k) => `<div class="fila ${f[2]}"><b>${esc(f[0])}</b>${v[k].map(celda).join('')}</div>`).join('')}</section>`;
}
// Al elegir otra opción cambian las barras y su fila. Las demás filas quedan quietas.
function mover(id, meses) {
  const g = G[id], caja = document.querySelector(`[data-g="${id}"]`), v = serie(meses);
  caja.querySelectorAll('.b.con').forEach((b, i) => { b.style.cssText = barra(v[i], g); b.classList.toggle('neg', v[i] < 0); });
  const fila = caja.querySelector('.fila.con'); fila.innerHTML = fila.querySelector('b').outerHTML + v.map(celda).join('');
}
function detalle(o) {
  const d = o.datos;
  return {calendario: `Pago a ${d.dias_pago} días como máximo`, traspaso: `Mueve sus pagos ${d.semanas} semanas`,
    compra: `${plata(d.compra ?? 0)} en ${esc(d.partida)}`, linea: `Hasta ${plata(d.monto ?? 0)}`}[o.id] ?? '';
}
// «Sin costo» es solo para cero: lo que no llega a un millón se dice así, no se redondea a nada.
const corto = n => Math.abs(n) <= .5 ? 'menos de $1 millón' : `<span class="junto">${plata(Math.abs(n))}</span>`;
const mayus = s => s[0].toUpperCase() + s.slice(1);
const costo = (n, cuesta = 'Cuesta ') => typeof n !== 'number' ? 'Costo sin calcular' : n > 0 ? `${cuesta}${corto(n)}` : n < 0 ? `Ahorra ${corto(n)}` : 'Sin costo financiero';

const opcion = p => p.opciones.find(x => x.id === elegida);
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
      : elegida ? `<p>Elegiste otra opción. Al aprobar, el agente redacta el mensaje para ${DESTINO[elegida]} y podrás leerlo antes de enviarlo.</p>` : '<p>Ninguna opción alcanza por sí sola. Elige una o rechaza.</p>'}</div>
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

function lista(p, fija) {
  const peorMes = c => c ? `<span class="num ${c.sin_caja ? 'neg' : ''}"><b>${plata(c.saldo_peor)}</b><small>${esc(c.mes_peor)}</small></span>` : '<span class="num">Sin datos</span>';
  return `<fieldset class="opciones"><legend>${fija ? 'Lo que se comparó' : 'Qué puedes hacer'}</legend><div class="opcion cab" aria-hidden="true"><span></span><span>${fija ? '' : 'Elige una y mira cómo cambia la planilla'}</span><span>Tu peor mes</span><span>Contratista</span><span>Costo</span></div>${p.opciones.map(o => `<label class="opcion">
    <input type="radio" name="opcion" value="${esc(o.id)}" ${o.id === elegida ? 'checked' : ''} ${fija ? 'disabled' : ''}>
    <span class="nombre"><b>${esc(o.nombre)}</b>${o.id === p.recomendada ? '<span class="sello">Recomendada</span>' : ''}<small>${detalle(o)}${o.por_que_no.length ? `. <span class="porque">No conviene: ${esc(o.por_que_no.join('; '))}.</span>` : ''}</small></span>
    ${peorMes(o.constructora)}${peorMes(o.contratista)}<span class="num">${o.costo === 0 ? 'Sin costo' : `<b>${mayus(costo(o.costo, ''))}</b>`}</span></label>`).join('')}</fieldset>`;
}
function curvas(p) {
  const o = opcion(p), con = p.seguimiento === 'aplicado' ? 'Con lo acordado' : 'Con la opción elegida';
  alcanzar(...delCaso(p));
  return planilla('empresa', 'Tu caja', [[`Si pagan a ${p.evento.dias_pactados} días`, p.antes.meses, 'antes'], [`Si pagan a ${p.evento.dias_pago} y no haces nada`, p.sin_actuar.meses, 'sin'], ...(o ? [[con, o.constructora.meses, 'con']] : [])], p.opciones.map(x => x.constructora.meses))
    + (p.contratista_hoy ? planilla('contratista', 'Caja de tu contratista', [['Como estaba', p.contratista_hoy.meses, 'antes'], ...(o?.contratista ? [[con, o.contratista.meses, 'con']] : [])], p.opciones.filter(x => x.contratista).map(x => x.contratista.meses)) : '');
}
const PASOS = ['Aviso', 'Tu decisión', 'Respuesta', 'Caja actualizada'];
const pasos = n => `<ol class="pasos" aria-label="Avance del caso">${PASOS.map((t, i) => `<li class="${i < n ? 'hecho' : ''}" ${i === n ? 'aria-current="step"' : ''}>${t}</li>`).join('')}</ol>`;
const portada = (clase, paso, titulo, bajada, prueba = '') => `<section class="portada ${clase}"><div class="obra"><span>${esc(obra.nombre)}</span>${paso == null ? '' : pasos(paso)}</div><h1>${titulo}</h1><p class="bajada">${bajada}</p>${prueba}</section>`;
const cifra = n => `<span class="cifra">${millones(n)}</span>`;

// La decisión completa a la primera mirada: qué conviene, cuánto queda, cuánto cuesta, quién decide y qué sigue. El detalle está más abajo.
function salida(p) {
  const o = p.opciones.find(x => x.id === p.recomendada), c = o?.constructora, dato = (t, v) => `<div><dt>${t}</dt><dd>${v}</dd></div>`;
  return `<div class="salida"><dl>${o ? dato('Bunker recomienda', `${esc(o.nombre)}<small>${detalle(o)}</small>`) + dato('Tu peor mes, si aceptan', `${plata(c.saldo_peor)}<small>${esc(c.mes_peor)}</small>`) + dato('Costo', mayus(costo(o.costo, ''))) : dato('Bunker no recomienda ninguna', 'Ninguna opción alcanza por sí sola')}${dato('Decide', 'Gerente de finanzas')}</dl>
    <div class="sigue"><button type="button" class="pri" id="revisar">Revisar y decidir</button><small>Aprobar no envía nada ni cambia la caja.</small></div></div>`;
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
    main.innerHTML = (cambio ? portada('alerta', null, 'La caja cambió: hay que calcular de nuevo', `El aviso de pago a ${p.evento.dias_pago} días sigue, pero las cifras de esa propuesta ya no valen.${rechazo}`)
      : sigue ? portada('alerta', null, `Si pagan a ${p.evento.dias_pago} días, te faltan ${cifra(sigue.saldo_peor)}`, `El peor mes es ${esc(sigue.mes_peor)} y la caja queda en rojo desde ${esc(sigue.sin_caja)}.${rechazo}`)
      : portada(c.mes_sin_caja ? 'alerta' : 'calma', null, c.mes_sin_caja ? `Te faltan ${cifra(c.saldo_peor)}` : 'La caja alcanza', `En el peor mes ${c.mes_sin_caja ? 'llega a' : 'quedan'} ${plata(c.saldo_peor)}.${rechazo}`))
      + `<div class="dos">${planilla('empresa', 'Tu caja', sigue ? [['Proyección vigente', c.meses, 'antes'], [`Si pagan a ${p.evento.dias_pago} y no haces nada`, sigue.meses, 'sin']] : [['Proyección vigente', c.meses, 'con']])}</div>`
      + (cambio ? formEvento('Calcular con la caja de hoy', 'Calcular de nuevo', p.evento.dias_pago) + (obra.cobro ? formCorreo(obra.cobro, false) : '') : obra.cobro ? formCorreo(obra.cobro) : formEvento('¿Cambió el plazo de pago?', 'Ver qué pasa'));
  } else {
    const fija = p.seguimiento !== 'espera_decision', listo = p.seguimiento === 'aplicado', s = p.sin_actuar, o = opcion(p);
    const recalcula = !fija || cajaCambio(aviso) || p.seguimiento === 'no_aceptado';
    const plazo = p.origen && !p.origen.cita && !/anunció/.test(p.origen.texto) ? `El pago se atrasó. Calculé con ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}.` : `La inmobiliaria avisó que pagará a ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}.`;
    // Sin correo ni cobro atrasado nadie ha avisado nada: puede ser solo una pregunta.
    const rojo = p.origen ? `${plazo} Tu caja queda` : `Si la inmobiliaria paga a ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}, tu caja queda`;
    main.innerHTML = (listo ? portada(o?.constructora.sin_caja ? 'alerta' : 'calma', 4, o?.constructora.sin_caja ? `Acuerdo aplicado, pero te faltan ${cifra(o.constructora.saldo_peor)}` : 'Acuerdo aplicado a la caja',
          `${esc(o?.nombre)}. Lo aprobó <b>${esc(aviso.decidido_por)}</b>. La respuesta la anotó <b>${esc(p.respuesta?.persona)}</b>.`)
      : fija ? portada('espera', 2, `Falta la respuesta ${`de ${DESTINO[p.opcion]}`.replace('de el ', 'del ')}`, `Aprobó <b>${esc(aviso.decidido_por)}</b>. La caja no cambia hasta que anotes qué respondieron.`)
      : portada('alerta', 1, `En ${esc(s.mes_peor)} te faltan ${cifra(s.saldo_peor)}`, `${p.ronda ? 'No aceptaron la propuesta anterior; esta es la siguiente. ' : ''}${rojo} en rojo desde ${esc(s.sin_caja)}.`, evidencia(p.origen) + salida(p)))
      + (fija && !listo ? formRespuesta(p) : '')
      + `<div id="curvas">${curvas(p)}</div><div id="veredicto" aria-live="polite">${veredicto(p)}</div>${lista(p, fija)}`
      + (listo ? formEvento('¿Volvió a cambiar el plazo?', 'Calcular de nuevo') : fija ? '' : `<div id="accion">${formDecision(p)}</div>`)
      + (listo || !recalcula ? '' : `<details class="otra" ${fija || cajaCambio(aviso) ? 'open' : ''}><summary>¿Cambió el plazo o la caja? Calcular de nuevo</summary>${formEvento('Reemplazar esta propuesta', 'Calcular de nuevo', p.evento.dias_pago)}</details>`);
  }
  registro();
}

// --- Registro: lo que hizo el agente y lo que decidió una persona. Sale de lo que guardaron las API. ---
function registro() {
  const p = aviso?.propuesta, l = [], yo = t => l.push(['Bunker', t]), persona = (n, t) => l.push([n, t, 'persona']), espera = t => l.push(['Pendiente', t, 'espera']);
  if (!p || ['cerrado', 'reemplazado'].includes(p.seguimiento)) {
    const c = obra.caja;
    yo(`Proyectó la caja: en el peor mes ${c.mes_sin_caja ? 'faltan' : 'quedan'} ${millones(c.saldo_peor)}`);
    if (p?.seguimiento === 'cerrado') persona(aviso.decidido_por, 'Rechazó la última propuesta');
    if (p?.seguimiento === 'cerrado' && cajaCambio(aviso) && p.sin_actuar?.sin_caja) espera('Calcular de nuevo: la caja cambió');
    else if (obra.cobro) espera(`${obra.cobro.id}: ${obra.cobro.pago_anunciado ? 'que llegue el pago anunciado' : 'saber cuándo lo pagan'}`);
  } else {
    const o = p.opciones.find(x => x.id === p.opcion), malas = p.opciones.filter(x => x.por_que_no.length).length;
    if (p.origen?.cita) yo('Leyó el correo de la inmobiliaria'); else if (p.origen?.texto) yo('Detectó que un pago se atrasa');
    if (p.ronda) l.push(['Contraparte', 'No aceptó la propuesta anterior', 'persona']);
    yo(`Calculó el plazo: ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}`);
    yo(p.sin_actuar.sin_caja ? `Proyectó la caja: faltan ${millones(p.sin_actuar.saldo_peor)} en ${p.sin_actuar.mes_peor}` : 'Proyectó la caja: alcanza');
    yo(`Comparó ${p.opciones.length} opciones${malas ? ` y desaconsejó ${malas}` : ''}`);
    if (o && p.mensaje) yo(`Redactó el mensaje para ${DESTINO_CORTO[o.id] ?? 'la contraparte'}`);
    if (p.seguimiento === 'espera_decision') espera('Tu decisión');
    else {
      persona(aviso.decidido_por, `Aprobó: ${o?.nombre ?? ''}`);
      if (p.seguimiento === 'aplicado') { persona(p.respuesta?.persona, 'Anotó que aceptaron'); yo('Actualizó la proyección de la caja'); }
      else espera(p.seguimiento === 'no_aceptado' ? 'Pedir la propuesta que sigue' : 'Anotar qué respondieron');
    }
  }
  $('#hizo ol').innerHTML = l.map(([q, t, c]) => `<li class="${c ?? ''}"><b>${esc(q)}</b>${esc(t)}</li>`).join(''); alFinal(); alPeor();
}
// En el celular no caben los 9 meses: parte mostrando el peor de tu caja. Las dos tablas comparten los meses de arriba, así que se mueven juntas.
const juntas = x => document.querySelectorAll('.grafico').forEach(g => { if (Math.abs(g.scrollLeft - x) > 1) g.scrollLeft = x; });
const alPeor = () => { const g = $('.grafico.empresa'), c = g && (g.querySelector('.sin .peor') ?? g.querySelector('.peor')); if (!c) return;
  const b = g.querySelector('.cab h2').offsetWidth; juntas(c.offsetLeft - b - (g.clientWidth - b - c.offsetWidth) / 2); };
$('#consejo').addEventListener('scroll', ev => { if (ev.target.matches?.('.grafico')) juntas(ev.target.scrollLeft); }, true);
const alFinal = () => { const h = $('#hizo'); h.scrollTop = h.scrollHeight; };   // lo pendiente queda siempre a la vista
new ResizeObserver(alFinal).observe($('#hizo'));
function ahora(texto) { const v = $('#hizo .ahora'); if (!texto) return v?.remove(); if (!v) $('#hizo ol').insertAdjacentHTML('beforeend', `<li class="ahora"><b>Bunker</b>${esc(texto)}</li>`); }

// El cálculo terminó bien y cerró el caso: lo cambió esta misma persona, no otra.
const final = texto => Object.assign(new Error(texto), {final: true});
// Una sola acción a la vez. Si algo falla, se lee el estado real: si otra persona ya decidió, se muestra; si no, queda lo escrito.
async function hacer(boton, texto, accion) {
  if (ocupado) return;
  ocupado = true; $('#error').hidden = true;
  const antes = boton.textContent; boton.textContent = texto; $('#consejo').inert = true; ahora(texto);
  try { await accion(); await cargar(); scrollTo(0, 0); }
  catch (e) { const previo = aviso && `${aviso.id} ${aviso.propuesta.seguimiento}`;
    await cargar(true).catch(() => {});
    const otro = aviso && previo !== `${aviso.id} ${aviso.propuesta.seguimiento}`;
    falla(otro && !e.final ? new Error('Otra persona ya decidió o cambió este caso. Esto es lo que quedó.') : e); boton.textContent = antes; }
  finally { ocupado = false; $('#consejo').inert = false; ahora(); }
}
// Enter no decide: el navegador usaría el primer botón, que es aprobar.
$('#consejo').onkeydown = ev => { if (ev.key === 'Enter' && ev.target.matches('#decidir input, #responder input')) ev.preventDefault(); };
// El navegador avisa en su propio idioma: aquí siempre en español y junto al campo.
$('#consejo').addEventListener('invalid', ev => { const v = ev.target.validity;
  ev.target.setCustomValidity(v.valueMissing ? 'Completa este campo.' : v.rangeUnderflow || v.rangeOverflow || v.stepMismatch || v.badInput ? 'Escribe un número entero entre 1 y 365.' : ''); }, true);
$('#consejo').oninput = ev => { ev.target.setCustomValidity?.(''); if (ev.target.id === 'mensaje') corregido = ev.target.value; };
$('#consejo').onchange = ev => {
  if (ev.target.name !== 'opcion') return;
  const habia = elegida; elegida = ev.target.value;
  const nombre = $('#persona')?.value, motivo = $('#motivo').value, p = aviso.propuesta, o = opcion(p);
  if (!habia || (o.contratista && !document.querySelector('.contratista .con'))) { $('#curvas').innerHTML = curvas(p); alPeor(); }   // aún no existía la fila que cambia
  else { mover('empresa', o.constructora.meses); if (o.contratista) mover('contratista', o.contratista.meses); }
  $('#veredicto').innerHTML = veredicto(p); $('#accion').innerHTML = formDecision(p);
  if (!sesion) $('#persona').value = nombre; $('#motivo').value = motivo;
};
$('#consejo').onclick = async ev => {
  if (ev.target.id === 'ejemplo') { $('#texto').value = EJEMPLO; $('#texto').setCustomValidity(''); return $('#texto').focus(); }
  if (ev.target.id === 'revisar') { $('.opciones').scrollIntoView({behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'}); return ($('.opciones input:checked') ?? $('.opciones input')).focus({preventScroll: true}); }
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
        visto: aviso ? `${aviso.id} ${aviso.propuesta.seguimiento}` : ''});   // si el caso ya cambió, el agente responde 409
      if (r.resultado === 'solo_pregunta') throw final(`Con pago a ${dias} días ${r.sin_actuar.sin_caja ? `faltarían ${millones(r.sin_actuar.saldo_peor)} en ${r.sin_actuar.mes_peor}` : 'la caja alcanza'}, pero hay un cobro que se atrasa más. La alerta sigue. Si cambió la fecha, ${p?.seguimiento === 'espera_decision' ? 'rechaza esta propuesta y pega su correo' : 'pega su correo'}.`);
      if (r.resultado === 'sin_problema') throw final(`Con pago a ${dias} días la caja igual alcanza. No hay nada que decidir.`);
    });
  }
  if (!sesion && !persona) { falla(new Error('Escribe tu nombre.')); return $('#persona').focus(); }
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

function falla(e) { $('#error').hidden = false; $('#error').textContent = e.message === 'Failed to fetch' ? 'No hay conexión con Bunker. Revisa la red y vuelve a intentarlo.' : e.message; scrollTo(0, 0); }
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
cargar().catch(e => { falla(e); $('#consejo').innerHTML = `<section class="portada espera"><h1>No pude cargar la obra</h1><p class="bajada">Esto no cambia lo que ya guardaste.</p></section><section class="panel"><button class="pri solo" onclick="location.reload()">Volver a intentar</button></section>`; });
// La voz puede cambiar el caso: entonces se vuelve a leer, sin borrar lo que la persona escribe.
addEventListener('bunker:actualizar', ev => { if (!ocupado) ev.detail?.hecho(cargar(true).catch(() => {})); });
