// Opciones del Consejero ante un pago más tardío. Toda cifra sale de las API; aquí no se calcula la caja.
const BASE = `http://${location.hostname}`, API = `${BASE}:19005`, AGENTES = `${BASE}:19007`;
const OBRA = new URLSearchParams(location.search).get('obra') || 'edificio-t3-constructora';
const CONTRATISTA = OBRA.replace(/constructora$/, 'contratista');
const COMPRA = 'materiales__terminaciones_out';
const DESTINO = {calendario: 'la inmobiliaria', traspaso: 'los contratistas y proveedores', compra: 'el proveedor', linea: 'el banco'};
const EJEMPLO = 'Estimados: por el cierre de año, el estado de pago 10 se pagará el 14 de febrero. Saludos.';
const ROJO = '#c2410c', VERDE = '#008066', GRIS = '#6b7a75';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const plata = n => `${Math.round(n) < 0 ? '−' : ''}$${Math.abs(Math.round(n)).toLocaleString('es-CL')} M`;
let obra, aviso, elegida, corregido = null, ocupado = false;   // corregido: mensaje que la persona editó

async function pedir(url, cuerpo) {
  const r = await fetch(url, cuerpo && {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(cuerpo)});
  if (!r.ok) {
    const {detail} = await r.json().catch(() => ({}));
    throw new Error(typeof detail === 'string' ? detail : `el servidor respondió ${r.status}`);
  }
  return r.json();
}
const mes = m => {
  const [a, mm] = obra.mes_inicio.split('-').map(Number);
  return new Date(a, mm - 2 + m, 1).toLocaleDateString('es-CL', {month: 'short'}).replace('.', '');
};

// series: [nombre, color, meses, punteada]. Al terminar una serie se mantiene su último saldo.
function grafico(titulo, series) {
  const desde = obra.mes_actual, n = 9, A = 520, H = 250, iz = 62, de = 12, ar = 12, ab = 28;
  const datos = series.map(([nombre, color, meses, guion]) => ({nombre, color, guion,
    v: Array.from({length: n}, (_, i) => (meses.find(x => x.mes === desde + i) ?? meses.at(-1)).saldo)}));
  const todos = datos.flatMap(d => d.v), paso = [10, 20, 50, 100, 200, 250, 500, 1000, 2000, 5000].find(p => (Math.max(0, ...todos) - Math.min(0, ...todos)) / p <= 5) ?? 10000;
  const tope = Math.ceil(Math.max(0, ...todos) / paso) * paso, piso = Math.floor(Math.min(0, ...todos) / paso) * paso;
  const x = i => iz + i * (A - iz - de) / (n - 1), y = v => ar + (tope - v) * (H - ar - ab) / (tope - piso || 1);
  const marcas = []; for (let v = piso; v <= tope; v += paso) marcas.push(v);
  return `<section><h2>${titulo}</h2><svg viewBox="0 0 ${A} ${H}" role="img" aria-label="${titulo}. Las cifras están en la tabla.">
    ${marcas.map(v => `<line x1="${iz}" x2="${A - de}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? '#dfe5de' : '#14211f'}" stroke-width="${v ? 1 : 1.5}"/><text class="eje" x="${iz - 8}" y="${y(v) + 5}" text-anchor="end">${v < 0 ? '−' : ''}$${Math.abs(v).toLocaleString('es-CL')}</text>`).join('')}
    ${datos[0].v.map((_, i) => `<text class="eje" x="${x(i)}" y="${H - 6}" text-anchor="middle">${mes(desde + i)}</text>`).join('')}
    ${[...datos].sort((a, b) => !!a.guion - !!b.guion).map(d => `<path d="${d.v.map((v, i) => `${i ? 'L' : 'M'}${x(i)} ${y(v)}`).join('')}" fill="none" stroke="${d.color}" stroke-width="${d.guion ? 2 : 3}" ${d.guion ? 'stroke-dasharray="6 4"' : ''}/>`).join('')}</svg>
    <p class="leyenda">${datos.map(d => `<span><i style="border-color:${d.color};border-top-style:${d.guion ? 'dashed' : 'solid'}"></i>${esc(d.nombre)}</span>`).join('')}</p>
    <details><summary>Ver como tabla</summary><table><tr><th>Mes</th>${datos.map(d => `<th>${esc(d.nombre)}</th>`).join('')}</tr>
    ${datos[0].v.map((_, i) => `<tr><td>${mes(desde + i)}</td>${datos.map(d => `<td>${plata(d.v[i])}</td>`).join('')}</tr>`).join('')}</table></details></section>`;
}

const efecto = (quien, c) => !c ? `<span><small>${quien}</small>Sin datos</span>`
  : `<span class="${c.sin_caja ? 'mal' : ''}"><small>${quien}, peor mes</small><b>${plata(c.saldo_peor)}</b><small>${esc(c.mes_peor)}</small></span>`;
function detalle(o) {
  const d = o.datos;
  return {calendario: `Pago a ${d.dias_pago} días como máximo`, traspaso: `Mueve sus pagos ${d.semanas} semanas`,
    compra: `${plata(d.compra ?? 0)} en ${esc(d.partida)}`, linea: `Hasta ${plata(d.monto ?? 0)}`}[o.id] ?? '';
}
const costo = n => n > 0.5 ? `Cuesta ${plata(n)}` : n < -0.5 ? `Ahorra ${plata(-n)}` : 'Sin costo financiero';

function lista(p, fija) {
  return `<fieldset class="opciones"><legend>${fija ? 'Lo que se comparó' : 'Elige qué hacer'}</legend>${p.opciones.map(o => `<label class="opcion">
    <input type="radio" name="opcion" value="${esc(o.id)}" ${o.id === elegida ? 'checked' : ''} ${fija ? 'disabled' : ''}>
    <span>${o.id === p.recomendada ? '<span class="sello">Recomendada</span>' : ''}<b>${esc(o.nombre)}</b><small>${detalle(o)}</small></span>
    ${efecto('Constructora', o.constructora)}${efecto('Contratista', o.contratista)}<span><small>Costo</small>${costo(o.costo)}</span>
    ${o.por_que_no.length ? `<span class="porque">No la recomiendo: ${esc(o.por_que_no.join('; '))}.</span>` : ''}</label>`).join('')}</fieldset>`;
}
function curvas(p) {
  const o = p.opciones.find(x => x.id === elegida), con = p.seguimiento === 'aplicado' ? 'Con lo acordado' : 'Con esta opción';
  return grafico('Caja de la constructora', [[`Pago a ${p.evento.dias_pactados} días`, GRIS, p.antes.meses, true],
      [`Pago a ${p.evento.dias_pago} días, sin actuar`, ROJO, p.sin_actuar.meses, true], ...(o ? [[con, VERDE, o.constructora.meses]] : [])])
    + (p.contratista_hoy ? grafico('Caja del contratista', [['Como estaba', GRIS, p.contratista_hoy.meses, true], ...(o?.contratista ? [[con, VERDE, o.contratista.meses]] : [])]) : '');
}
const campoNombre = '<label for="persona">Tu nombre</label><input id="persona" required maxlength="80" autocomplete="name">';

function formDecision(p) {
  const propia = elegida && elegida === p.opcion;
  return `<section class="panel"><h2>Tu decisión</h2><form id="decidir">
    ${propia ? `<label for="mensaje">Mensaje para ${DESTINO[elegida]}. Puedes corregirlo</label><textarea id="mensaje" maxlength="2000" required>${esc(corregido ?? p.mensaje)}</textarea>`
      : elegida ? `<p>Elegiste otra opción. Al aprobar, el agente redacta el mensaje para ${DESTINO[elegida]} y podrás leerlo antes de enviarlo.</p>` : '<p>Ninguna opción alcanza por sí sola. Elige una o rechaza.</p>'}
    ${campoNombre}<label for="motivo">Motivo (obligatorio si rechazas)</label><input id="motivo" maxlength="300">
    <div class="botones"><button class="pri" value="aprobar" ${elegida && !cajaCambio(aviso) ? '' : 'disabled'}>Aprobar esta opción</button><button value="rechazar">Rechazar todo</button></div>
    <p>${cajaCambio(aviso) ? `<b>${YA_NO} aprobar.</b> Calcula de nuevo aquí abajo.` : '<small>Aprobar no envía nada ni cambia la proyección. Eso ocurre cuando confirmes la respuesta.</small>'}</p></form></section>`;
}
function formRespuesta(p) {
  const trabada = p.seguimiento === 'no_aceptado';   // se anotó que no, y algo falló antes de proponer lo que sigue
  const nota = trabada ? '<b>Quedó anotado que no aceptaron, pero falta la propuesta que sigue.</b> Aprieta «No aceptaron» para reintentar, o calcula de nuevo aquí abajo.'
    : cajaCambio(aviso) ? `<b>${YA_NO} aplicar.</b> Calcula de nuevo aquí abajo. Si no aceptaron, anótalo.` : '';
  return `<section class="panel"><h2>Mensaje listo para ${DESTINO[p.opcion]}</h2><p class="borrador">${esc(p.mensaje)}</p>
    <button id="copiar" type="button">Copiar mensaje</button><p>Aprobó <b>${esc(aviso.decidido_por)}</b>. Envíalo tú y anota aquí qué respondieron.</p>
    <form id="responder">${nota && `<p>${nota}</p>`}${campoNombre}<div class="botones"><button class="pri" value="si" ${nota ? 'disabled' : ''}>Aceptaron</button><button value="no">No aceptaron</button></div></form></section>`;
}
function formEvento(texto, boton, dias = 75) {
  return `<section class="panel"><h2>${texto}</h2><form id="evento"><label for="dias">¿A cuántos días avisó que pagará la inmobiliaria?</label>
    <input class="dias" id="dias" type="number" min="1" max="365" value="${dias}" required><button class="pri">${boton}</button></form></section>`;
}

// El agente lee el correo y saca la fecha. Los días a mano quedan de respaldo.
function formCorreo(cobro) {
  return `<section class="panel"><h2>¿Escribió la inmobiliaria?</h2><p>${esc(cobro.id)}, por ${plata(cobro.monto)}, sigue sin fecha de pago.</p>
    <form id="correo"><label for="texto">Pega aquí su correo</label><textarea id="texto" maxlength="5000" required></textarea>
    <div class="botones"><button class="pri">Que lo lea Bunker</button><button type="button" id="ejemplo">Usar un correo de ejemplo</button></div></form>
    <details><summary>Prefiero escribir los días</summary>${formEvento('¿Cambió el plazo de pago?', 'Ver qué pasa')}</details></section>`;
}

// Ya aprobado, pedir otra propuesta dejaría este caso sin cerrar: solo se ofrece si la caja cambió y ya no se puede aplicar.
const cajaCambio = a => a.vigente === false;   // lo dice el agente: compara la obra y el contratista
const YA_NO = 'La caja cambió después de esta propuesta, así que ya no se puede';

function pintar() {
  // Una propuesta reemplazada ya terminó: se muestra la caja de hoy.
  const p = aviso?.propuesta.seguimiento === 'reemplazado' ? null : aviso?.propuesta, main = $('#consejo');
  if (!p || p.seguimiento === 'cerrado') {
    const c = obra.caja;
    main.innerHTML = `<div><h1>${esc(obra.nombre)}: ${c.mes_sin_caja ? 'falta caja' : 'la caja alcanza'}</h1>
      <p>En el peor mes queda en ${plata(c.saldo_peor)}.</p>${p ? `<p><b>${esc(aviso.decidido_por)}</b> rechazó la última propuesta: ${esc(aviso.motivo)}</p>` : ''}</div>
      <div class="dos">${grafico('Caja de la constructora', [['Proyección vigente', VERDE, c.meses]])}${obra.cobro ? formCorreo(obra.cobro) : formEvento('¿Cambió el plazo de pago?', 'Ver qué pasa')}</div>`;
  } else {
    const fija = p.seguimiento !== 'espera_decision', listo = p.seguimiento === 'aplicado', s = p.sin_actuar;
    const recalcula = !fija || cajaCambio(aviso) || p.seguimiento === 'no_aceptado';
    const titulo = listo ? 'Acuerdo aplicado a la proyección' : fija ? 'Esperando la respuesta' : `Falta caja desde ${esc(s.sin_caja)}`;
    main.innerHTML = `<div><h1>${titulo}</h1><p>${listo ? `${esc(p.opciones.find(o => o.id === p.opcion)?.nombre)}. Lo aprobó <b>${esc(aviso.decidido_por)}</b>. La respuesta la anotó <b>${esc(p.respuesta?.persona)}</b>.` : esc(aviso.mensaje)}</p></div>
      <div class="dos" id="curvas">${curvas(p)}</div>${lista(p, fija)}
      ${listo ? formEvento('¿Volvió a cambiar el plazo?', 'Calcular de nuevo') : fija ? formRespuesta(p) : `<div id="accion">${formDecision(p)}</div>`}
      ${listo || !recalcula ? '' : `<details ${fija || cajaCambio(aviso) ? 'open' : ''}><summary>¿Cambió el plazo o la caja? Calcular de nuevo</summary>${formEvento('Reemplazar esta propuesta', 'Calcular de nuevo', p.evento.dias_pago)}</details>`}`;
  }
}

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
  const nombre = $('#persona').value, motivo = $('#motivo').value;
  $('#curvas').innerHTML = curvas(aviso.propuesta); $('#accion').innerHTML = formDecision(aviso.propuesta);
  $('#persona').value = nombre; $('#motivo').value = motivo;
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
      if (r.resultado === 'sin_novedad') throw new Error(`Leí «${r.frase}». No cambia el plazo que ya conocíamos.`);
    });
  }
  if (ev.target.id === 'evento') {
    const dias = Number($('#dias').value);
    return hacer(b, 'Calculando y redactando…', async () => {
      const compra = obra.partidas.some(x => x.id === COMPRA) ? COMPRA : null;
      const r = await pedir(`${AGENTES}/proyectos/${encodeURIComponent(OBRA)}/consejero`, {dias_pago: dias, contratista: obra.contratista, compra_partida: compra,
        visto: aviso ? `${aviso.id} ${aviso.propuesta.seguimiento}` : ''});
      if (r.resultado === 'sin_problema') throw final(`Con pago a ${dias} días la caja igual alcanza. No hay nada que decidir.`);
    });
  }
  if (!persona) return falla(new Error('Escribe tu nombre.'));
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

function falla(e) { $('#error').hidden = false; $('#error').textContent = e.message === 'Failed to fetch' ? 'No hay conexión con Bunker. Revisa los puertos 19005 y 19007 y recarga.' : e.message; scrollTo(0, 0); }
const estadoDe = a => a && `${a.id} ${a.propuesta.seguimiento} ${cajaCambio(a)}`;
async function cargar(soloSiCambio) {
  const id = encodeURIComponent(OBRA), previo = obra && estadoDe(aviso);
  const [o, caja, avisos, obras, cobros] = await Promise.all([pedir(`${API}/proyectos/${id}`), pedir(`${API}/proyectos/${id}/caja`), pedir(`${AGENTES}/avisos?proyecto=${id}`), pedir(`${API}/proyectos`),
    pedir(`${AGENTES}/proyectos/${id}/cobros`).catch(() => [])]);   // sin cobros anotados, queda el formulario de días
  obra = {...o, caja, contratista: CONTRATISTA !== OBRA && obras.some(x => x.id === CONTRATISTA) ? CONTRATISTA : null,
    cobro: cobros.find(x => !x.pagado && !x.pago_anunciado) ?? null};
  const nuevo = avisos.find(a => a.propuesta?.agente === 'consejero') ?? null;   // vienen del más nuevo al más antiguo
  if (soloSiCambio && estadoDe(nuevo) === previo) return;
  // Si es la misma propuesta y solo cambió la caja, lo que la persona escribió sigue ahí.
  const misma = nuevo?.id === aviso?.id && nuevo?.propuesta.seguimiento === 'espera_decision' && $('#decidir');
  const escrito = misma && [$('#persona').value, $('#motivo').value];
  aviso = nuevo;
  if (!misma) { corregido = null; elegida = aviso?.propuesta.opcion; }
  pintar();
  if (escrito) [$('#persona').value, $('#motivo').value] = escrito;
}
cargar().catch(e => { $('#consejo').innerHTML = ''; falla(e); });
