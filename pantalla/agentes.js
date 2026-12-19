// Qué hicieron los agentes, contado con los eventos que anotaron los servicios (GET /v1/eventos). No decide nada.
// Solo pide dos cosas, y con un clic: las preguntas rápidas. Usan las mismas rutas que la vista del gerente.
// Regla: cada movimiento sale de un evento. Si un evento no está, ese paso no se muestra.
import {DESPIERTOS, oficina} from './agentes-oficina.js';
const $ = s => document.querySelector(s);
const junto = t => String(t ?? '').replace(/−\$/g, '−\u2060$').replace(/(\d) (millones|días|s)\b/g, '$1\u00a0$2');   // una cifra no se corta entre dos líneas
const nodo = (tipo, texto = '', datos = {}) => { const n = document.createElement(tipo); n.textContent = junto(texto); Object.assign(n.dataset, datos); return n; };   // siempre como texto
const NOMBRE = {caja: 'Caja', financiamiento: 'Financiamiento', contratos: 'Contratos', materiales: 'Materiales', planificacion: 'Planificación', buzon: 'Buzón',
  orquestador: 'Orquestador', supervisor: 'Supervisor', notificaciones: 'Notificaciones', alba: 'Alba', gerente: 'Gerente general', economia: 'Economía'};
const CINCO = ['caja', 'financiamiento', 'contratos', 'materiales', 'planificacion'];
const TEMA = {financiamiento: 'cómo financiarse', obra: 'cómo van las obras', detalle: 'un problema de la obra', cosa: 'un problema de la obra', explicar: 'por qué pasa', macro: 'el informe de la Cámara', borradores: 'los borradores',
  esperar: 'dejarlo para después', aprobar: 'aprobar', rechazar: 'rechazar', saludo: 'un saludo', sin_dato: 'un dato que Bunker no tiene', seguimiento: 'sigue lo anterior', decision: 'responde a lo que Alba preguntó', respaldo: 'de qué documento sale', tpm: 'el alza de la TPM'};
const REPOSO = id => ({gerente: 'Espera el aviso de Alba', economia: 'Información pública'})[id] ?? 'Descansando';
const COLOR = {trabaja: '#ffd24a', hecho: '#5fe3bf', duda: '#ffd24a', falla: '#ff4d2e'};
const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
const cuantos = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const minuscula = t => t ? t[0].toLowerCase() + t.slice(1) : t;
const punto = t => /[.!?»]$/.test(t) ? t : `${t}.`;
const segundos = ms => ms < 10 ? 'menos de 0,01 s' : `${(ms / 1000).toLocaleString('es-CL', {maximumFractionDigits: ms < 100 ? 2 : 1})} s`;
const hora = t => new Date(t).toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Santiago'});

const etiquetas = Object.fromEntries(Object.entries(NOMBRE).map(([id, n]) => {
  const e = nodo('div', '', {quien: id, estado: 'quieto'}); e.className = 'etq';
  e.append(nodo('b', n), nodo('span', REPOSO(id))); $('#etiquetas').append(e); return [id, e];
}));
let escena, obras = {}, historias = [], ultima = [], vistas = null, tocando = false, apurado = false;
const cola = [], abiertas = new Map();

// ---- De eventos a historias. Una historia es un pedido completo: un correo, una pregunta o Alba hablando primero.
function armar(eventos) {
  const porVuelta = new Map();
  for (const e of eventos) if (e.vuelta) porVuelta.set(e.vuelta, [...porVuelta.get(e.vuelta) ?? [], e]);
  return [...porVuelta].map(([id, ev]) => {
    const hay = (quien, que) => ev.some(e => e.quien === quien && e.que === que);
    // Manda quién empezó, no quién aparece: al aprobar, Alba también consulta al buzón.
    const tipo = hay('buzon', 'recibio') ? 'correo' : hay('alba', 'recibio') ? 'pregunta' : hay('alba', 'hablo') ? 'saludo' : hay('orquestador', 'reparte') ? 'revision' : null;
    const raiz = {correo: 'buzon', pregunta: 'alba', saludo: 'alba', revision: 'orquestador'}[tipo];
    return {id, ev, tipo, fin: ev.findLast(e => e.quien === raiz && e.que === 'fin'), obra: ev.find(e => e.obra)?.obra};
  }).filter(h => h.tipo);
}
const de = (h, que, quien) => h.ev.find(e => e.que === que && (!quien || e.quien === quien));

// ---- Lo que se ve en la oficina
const RITMO = 1.65;   // con este ritmo, el correo y el aviso de Alba caben juntos en 20 segundos
const espera = ms => apurado ? Promise.resolve() : new Promise(ok => { const t = setTimeout(ok, quieto ? Math.min(ms, 500) : ms / RITMO); apurar.push(() => { clearTimeout(t); ok(); }); });
const apurar = [];
function poner(id, estado, texto, chico) {
  const e = etiquetas[id]; e.dataset.estado = estado; e.children[1].textContent = junto(texto);
  e.children[2]?.remove(); if (chico) { const s = nodo('small', chico.texto); if (chico.duda) s.dataset.duda = ''; e.append(s); }
  escena.poner(id, {trabaja: estado === 'trabaja', duerme: estado === 'quieto' && !DESPIERTOS.includes(id), luz: COLOR[estado] ?? null});
}
const gesto = (id, pose) => escena.poner(id, {pose});
function trabajar(id, texto, pose = 'teclea') { poner(id, 'trabaja', texto); gesto(id, pose); }
function terminar(id, estado, texto, chico) { poner(id, estado, texto, chico); gesto(id, 'descansa'); }
function limpiar() {
  escena.reiniciar(); for (const id in NOMBRE) poner(id, 'quieto', REPOSO(id)); $('#relato').replaceChildren();
}
function paso(texto, {tono = 'ok', ms} = {}) {
  const li = nodo('li', texto, {tono});
  if (ms != null) li.append(' ', nodo('time', segundos(ms)));
  $('#relato').append(li); li.scrollIntoView({block: 'nearest'}); return li;
}
const abajo = () => { const r = $('#relato'); if (r.scrollHeight > r.clientHeight) r.scrollTop = r.scrollHeight; };

async function revisar(h) {
  const agentes = h.ev.filter(e => e.que === 'reviso');
  if (!agentes.length) return;
  trabajar('orquestador', 'Pide revisar la obra');
  const li = paso(`El orquestador les pidió revisar a los ${agentes.length === 5 ? 'cinco' : agentes.length} a la vez.`), ul = nodo('ul'); li.append(ul);
  await Promise.all(agentes.map(a => escena.volar('orquestador', a.quien, {dura: .6})));
  agentes.forEach(a => trabajar(a.quien, 'Trabajando…'));
  await espera(1000);
  const mayor = Math.max(1, ...agentes.map(a => a.ms ?? 0));   // llegan en su orden real, estirado para poder leerlo
  let t = 0;
  for (const a of agentes.toSorted((x, y) => (x.ms ?? 0) - (y.ms ?? 0))) {
    const toca = (a.ms ?? 0) / mayor * 900; await espera(Math.max(180, toca - t)); t = toca;
    const n = a.datos.cuantos, mas = n > 1 ? {texto: `y ${cuantos(n - 1, 'aviso más', 'avisos más')}`} : null;
    terminar(a.quien, a.estado === 'ok' ? 'hecho' : a.estado, a.estado === 'ok' ? n ? `Encontró: ${minuscula(a.resumen)}` : 'No encontró problemas' : a.estado === 'falla' ? 'No respondió' : a.resumen, mas);
    const item = nodo('li', '', {tono: a.estado}); item.append(nodo('b', `${NOMBRE[a.quien]}: `), punto(a.estado === 'falla' ? `no pudo revisar. ${a.resumen}` : minuscula(a.resumen)), ' ', nodo('time', a.ms == null ? '' : segundos(a.ms)));
    ul.append(item); abajo();
    if (a.estado !== 'falla') escena.volar(a.quien, 'orquestador');
  }
  if (agentes.some(a => a.estado === 'falla')) paso('El agente que falló queda en rojo. Los demás siguieron.', {tono: 'falla'});
  await espera(1000);

  const s = de(h, 'contrasto');
  if (s) {
    poner('orquestador', 'trabaja', 'Lleva la evidencia'); await escena.ir('orquestador', 'supervisor');
    trabajar('supervisor', 'Compara con otra fuente', 'lee'); escena.poner('orquestador', {lleva: null}); await espera(1000);
    const {confirmada: si, contradicha: no, sin_contraste: sin, sin_revisar: falta} = s.datos.total;
    const partes = [si && cuantos(si, 'confirmado', 'confirmados'), no && cuantos(no, 'contradicho', 'contradichos'), sin && `${sin} sin segunda fuente`, falta && `${falta} sin revisar`].filter(Boolean);
    const frase = partes.length > 1 ? `${partes.slice(0, -1).join(', ')} y ${partes.at(-1)}` : partes[0];
    for (const [id, v] of Object.entries(s.datos.veredictos)) {
      const raro = v.contradicha || v.sin_contraste || v.sin_revisar, e = etiquetas[id];
      const dice = [v.confirmada && `✓ ${cuantos(v.confirmada, 'confirmado', 'confirmados')}`, v.contradicha && `✗ ${cuantos(v.contradicha, 'contradicho', 'contradichos')}`, v.sin_contraste && `${v.sin_contraste} sin otra fuente`, v.sin_revisar && `${v.sin_revisar} sin revisar`].filter(Boolean).join(' · ');
      poner(id, e.dataset.estado, e.children[1].textContent, {texto: dice, duda: raro});
    }
    terminar('supervisor', s.estado === 'falla' ? 'falla' : 'hecho', `Avisos: ${frase}`); gesto('supervisor', 'muestra');
    paso(`El supervisor comparó cada aviso con una segunda fuente: ${frase}.`, {ms: s.ms, tono: s.estado === 'falla' ? 'falla' : no || sin ? 'duda' : 'ok'});
    await espera(700); gesto('supervisor', 'descansa');
    await escena.volver('orquestador');
  }
  const p = de(h, 'proyecto');
  if (p) {
    trabajar('orquestador', 'Junta todo'); await escena.volar('orquestador', 'caja', {dura: .5});
    const e = etiquetas.caja, antes = [e.dataset.estado, e.children[1].textContent, e.children[2] && {texto: e.children[2].textContent, duda: 'duda' in e.children[2].dataset}];
    if (p.estado !== 'falla') { trabajar('caja', 'Proyecta la caja con todo junto'); await espera(800); terminar('caja', ...antes); await escena.volar('caja', 'orquestador', {dura: .5}); }
    terminar('orquestador', p.estado === 'falla' ? 'falla' : 'hecho', p.resumen.split('. ')[0]);
    paso(`${punto(p.resumen)}${p.estado === 'falla' ? '' : ' Lo calculó el agente de caja.'}`, {ms: p.ms, tono: p.estado}); await espera(900);
  }
  const n = de(h, 'guardo');
  if (n) {
    await escena.ir('orquestador', 'notificaciones'); trabajar('notificaciones', 'Guarda los avisos'); await espera(500);
    const {cuantos: k, perdidos} = n.datos;
    terminar('notificaciones', n.estado === 'falla' ? 'falla' : 'hecho', `${cuantos(k, 'aviso', 'avisos')} en la bandeja`);
    paso(`Notificaciones dejó ${cuantos(k, 'aviso', 'avisos')} en la bandeja.${perdidos ? ` No llegaron ${perdidos}.` : ''} Nada se envía.`, {ms: n.ms, tono: n.estado});
    await escena.volver('orquestador');
  }
}

async function correo(h) {
  const leyo = de(h, 'leyo'), fallo = h.fin.estado === 'falla' && h.fin.resumen;
  poner('buzon', 'trabaja', 'Llegó un correo'); paso('Llegó un correo al buzón.');
  await escena.volar(null, 'buzon', {sobre: true, dura: .8});
  trabajar('buzon', 'Lee el correo', 'lee'); await espera(900);
  if (leyo?.estado === 'ok') {
    terminar('buzon', 'hecho', leyo.resumen); paso(`El buzón leyó: ${minuscula(punto(leyo.resumen))} El dato quedó guardado.`, {ms: leyo.ms}); await espera(500);
  } else if (leyo) {
    terminar('buzon', 'duda', 'Lo revisa una persona'); paso(`${punto(leyo.resumen)} El buzón no cambió ningún dato y no pidió revisar.`, {tono: 'duda'}); return;
  }
  if (de(h, 'reparte')) {
    await escena.ir('buzon', 'orquestador', 'sobre'); poner('orquestador', 'trabaja', 'Recibe el dato'); await espera(200);
    const vuelve = escena.volver('buzon'); await revisar(h); await vuelve;
  }
  if (fallo) { if (leyo && !de(h, 'fin', 'orquestador')) terminar('orquestador', 'falla', 'No respondió'); else if (!leyo) terminar('buzon', 'falla', 'No pudo guardar el dato'); paso(punto(fallo), {tono: 'falla'}); }
}

/** Alba va a buscar lo que necesita. Cada visita es una consulta que hizo de verdad; una pregunta solo ocupa al agente consultado. */
// Economía: una cifra pública con su fecha, igual para todas las empresas. Solo se escribe lo que trae el evento.
const pct = n => `${Number(n).toLocaleString('es-CL', {minimumFractionDigits: 2, maximumFractionDigits: 2})}\u00a0%`;
const fecha = t => /^\d{4}-\d\d-\d\d/.test(t ?? '') ? t.slice(0, 10).split('-').reverse().join('-') : '';
const hayTpm = e => e?.quien === 'economia' && e.estado !== 'falla' && e.datos.ahora_pct != null;
function monitor({antes_pct: antes, ahora_pct: hoy}) { escena.monitor({valor: pct(hoy), nota: antes == null ? '' : `antes ${pct(antes)}`}); }
async function economia(c) {
  const {antes_pct: antes, ahora_pct: hoy, ejemplo} = c.datos, dia = fecha(c.datos.fecha);
  poner('alba', 'trabaja', 'Pide la TPM'); trabajar('economia', 'Busca la TPM', 'lee'); await espera(500);
  if (!hayTpm(c)) { terminar('economia', 'falla', 'Sin el dato'); paso('Economía no entregó la TPM.', {ms: c.ms, tono: 'falla'}); await espera(600); return; }
  monitor(c.datos); gesto('economia', 'muestra');
  poner('economia', 'trabaja', antes == null ? `TPM: ${pct(hoy)}` : `TPM: ${pct(antes)} → ${pct(hoy)}`, {texto: [ejemplo && 'Ejemplo inventado', dia && `Desde el ${dia}`].filter(Boolean).join(' · ') || 'Información pública', duda: ejemplo});
  paso(`Economía mostró la TPM: ${antes == null ? pct(hoy) : `de ${pct(antes)} a ${pct(hoy)}`}${dia ? `, desde el ${dia}` : ''}. ${ejemplo ? 'El alza es un ejemplo inventado.' : 'Es información pública cargada a mano, igual para todas las empresas.'}`, {ms: c.ms, tono: c.estado});
  await espera(1500);
}

async function consultar(h, guarda) {
  const tpm = h.ev.find(hayTpm);
  const compara = h.ev.filter(e => e.que === 'comparo');
  for (const c of h.ev.filter(e => ['consulto', 'correos', 'decidio'].includes(e.que))) {
    const mal = c.estado === 'falla';
    if (c.quien === 'notificaciones') {
      const antes = etiquetas.notificaciones, era = [antes.dataset.estado, antes.children[1].textContent], decide = c.que === 'decidio';
      poner('alba', 'trabaja', decide ? 'Registra la decisión' : 'Busca los avisos'); await escena.ir('alba', 'notificaciones');
      trabajar('notificaciones', decide ? 'Anota la decisión' : 'Muestra la bandeja', 'lee'); await espera(700);
      if (mal) terminar('notificaciones', 'falla', 'No respondió');
      else if (decide) terminar('notificaciones', c.estado === 'ok' ? 'hecho' : 'duda', c.estado === 'ok' ? 'Decisión registrada' : 'No quedó registrada');
      else if (guarda && era[0] !== 'quieto') terminar('notificaciones', ...era); else terminar('notificaciones', 'hecho', 'Mostró la bandeja');
      if (decide) paso(c.estado === 'ok' ? 'La decisión del gerente quedó registrada. Nada se envía y nada se paga.' : 'La decisión no quedó registrada.', {ms: c.ms, tono: c.estado});
      else paso(mal ? 'Alba no pudo leer la bandeja de avisos.' : 'Alba leyó la bandeja de avisos.', {ms: c.ms, tono: c.estado});
    } else if (c.quien === 'economia') {
      await economia(c);
    } else if (c.quien === 'biblioteca') {   // los documentos se leen en el puesto de Alba: la biblioteca no es un agente
      await escena.volver('alba'); trabajar('alba', 'Abre los documentos', 'lee'); await espera(1200);
      paso(mal ? 'Alba no pudo abrir los documentos de la obra.' : c.estado === 'duda' ? 'Alba buscó documentos de la obra y no hay.' : 'Alba abrió los documentos de la obra.', {ms: c.ms, tono: c.estado});
    } else if (c.quien === 'buzon' && c.que === 'correos') {
      await escena.volver('alba'); trabajar('alba', 'Lee los correos', 'lee'); await escena.volar('buzon', 'alba');
      if (mal) terminar('buzon', 'falla', 'No respondió'); else terminar('buzon', 'hecho', 'Mostró los correos');
      paso(mal ? 'Alba no pudo leer los correos que llegaron.' : 'Alba leyó los correos que llegaron.', {ms: c.ms, tono: c.estado});
    } else if (c.quien === 'buzon') {
      poner('alba', 'trabaja', 'Revisa el plazo vigente'); await escena.volver('alba'); await escena.volar('alba', 'buzon');
      if (mal) terminar('buzon', 'falla', 'No respondió'); else { trabajar('buzon', 'Da el plazo vigente'); await espera(700); terminar('buzon', 'hecho', 'Dio el plazo vigente'); await escena.volar('buzon', 'alba'); }
      paso(mal ? 'Alba no pudo comprobar el plazo de pago.' : 'Alba comprobó en el buzón el plazo de pago vigente.', {ms: c.ms, tono: c.estado});
    } else {
      poner('alba', 'trabaja', tpm ? 'Pide recalcular' : 'Pide la comparación');
      if (tpm) { await Promise.all([escena.ir('alba', 'orquestador'), escena.volar('economia', 'orquestador', {dura: 1})]); terminar('economia', 'hecho', etiquetas.economia.children[1].textContent); }
      else await escena.ir('alba', 'orquestador');
      const f = compara.at(-1);
      if (!f) { terminar('orquestador', c.estado === 'ok' ? 'hecho' : c.estado, mal ? 'No respondió' : c.resumen); paso(mal ? 'El orquestador no respondió.' : 'El orquestador no tuvo con qué comparar.', {tono: c.estado}); continue; }
      const deFinanzas = etiquetas.financiamiento, era = [deFinanzas.dataset.estado, deFinanzas.children[1].textContent, deFinanzas.children[2] && {texto: deFinanzas.children[2].textContent}];
      const delJefe = etiquetas.orquestador, jefe = [delJefe.dataset.estado, delJefe.children[1].textContent];
      trabajar('orquestador', 'Se lo pide a Financiamiento'); await escena.volar('orquestador', 'financiamiento');
      trabajar('financiamiento', tpm ? 'Recalcula con la TPM nueva' : 'Compara las salidas'); await espera(1300);
      if (guarda && era[0] !== 'quieto' && f.estado === 'ok') terminar('financiamiento', ...era); else terminar('financiamiento', f.estado === 'ok' ? 'hecho' : f.estado, f.resumen);
      if (f.estado !== 'falla') await escena.volar('financiamiento', 'orquestador');
      if (guarda && jefe[0] !== 'quieto') terminar('orquestador', ...jefe); else terminar('orquestador', 'hecho', 'Pasó la respuesta');
      paso(f.estado === 'falla' ? 'El agente de financiamiento no respondió.' : `El agente de financiamiento ${tpm && compara.length > 1 ? 'recalculó, suponiendo que el banco traspasa ese cambio a la línea' : 'comparó las salidas'}. ${punto(f.resumen)}`, {ms: f.ms, tono: f.estado}); await espera(600);
    }
  }
}

async function saludo(h) {
  trabajar('alba', 'Mira si hay novedades');
  await consultar(h, true);
  poner('alba', 'trabaja', 'Va donde el gerente'); await escena.ir('alba', 'gerente');
  poner('alba', 'hecho', `«${h.fin.resumen}»`); etiquetas.alba.classList.remove('anda'); gesto('gerente', 'lee'); poner('gerente', 'hecho', 'Escucha a Alba');
  paso(`Alba habló primero, al abrirse la conversación: «${h.fin.resumen}»`, {ms: h.fin.ms}); await espera(2600);
  terminar('gerente', 'duda', 'Decide'); await escena.volver('alba');
}

async function pregunta(h) {
  const {como, tema, ia_en_documentos: busco} = de(h, 'entendio').datos, {borradores, pide_confirmar: confirma} = h.fin.datos, consultados = [...new Set(h.ev.filter(e => e.que === 'comparo').map(e => e.quien))];
  poner('gerente', 'trabaja', 'Le escribe a Alba'); gesto('gerente', 'teclea'); paso('El gerente le escribió a Alba.'); await espera(600); await escena.volar('gerente', 'alba', {dura: .6});
  terminar('gerente', 'hecho', 'Espera la respuesta'); trabajar('alba', 'Lee el mensaje', 'lee'); await espera(800);
  const regla = {reglas: 'con reglas', ia_local: 'con la IA local', ia: 'con IA'}[como];
  poner('alba', 'trabaja', regla ? `Lo entendió ${regla}` : 'No lo entendió');
  paso(regla ? `Alba lo entendió ${regla}. Tema: ${TEMA[tema] ?? tema}.${busco ? ' Buscó en los documentos con ayuda de la IA.' : como === 'reglas' ? ' No usó IA.' : ''}${como !== 'reglas' && tema !== 'respaldo' ? ' Las reglas no bastaban; la IA solo eligió el tema.' : ''}`
    : `Alba no lo entendió${como === 'nadie_ni_ia' ? ': ni las reglas ni la IA encontraron un tema' : ' con sus reglas'}.${busco ? ' También buscó en los documentos con ayuda de la IA.' : ''}`, {tono: regla ? 'ok' : 'duda'});
  await espera(1100);
  await consultar(h, false);
  poner('alba', 'trabaja', 'Responde'); await escena.ir('alba', 'gerente'); etiquetas.alba.classList.remove('anda');
  terminar('gerente', confirma ? 'duda' : 'hecho', borradores ? `${cuantos(borradores, 'borrador', 'borradores')} para revisar` : confirma ? 'Decide' : 'Tiene la respuesta');
  poner('alba', 'hecho', borradores ? `Dejó ${cuantos(borradores, 'borrador', 'borradores')}` : confirma ? 'Pide confirmar' : 'Respondió');
  paso(borradores ? `Alba dejó ${cuantos(borradores, 'borrador', 'borradores')} para copiar. Nada se envía.` : confirma ? 'Alba pidió confirmar antes de registrar. Todavía no se decide nada.' : h.fin.datos.tarjeta === 'respaldo' ? 'Alba le respondió al gerente y citó el documento.' : 'Alba le respondió al gerente.');
  if (!consultados.length) paso('No consultó a ninguno de los cinco agentes.', {tono: 'nota'});
  await espera(1600); await escena.volver('alba');
}
const CUENTA = {correo, pregunta, saludo, revision: revisar};
const TITULO = {correo: 'Llegó un correo', pregunta: 'Una pregunta a Alba', saludo: 'Alba habla primero', revision: 'Revisión de una obra'};
const titulo = h => de(h, 'decidio') ? 'El gerente decidió' : TITULO[h.tipo];

// ---- La cola: se cuenta una historia a la vez. Si Alba habla a raíz de un correo, sigue sobre la misma escena.
const sigue = (h, previa) => h.tipo === 'saludo' && ['correo', 'revision'].includes(previa?.tipo);
function alFinal() { apurado = true; escena.apurar(true); apurar.splice(0).forEach(f => f()); }
// Si mientras tanto pasó otra cosa, la de ahora se completa de inmediato y se pasa a la nueva. Ningún paso queda fuera del relato.
const apurarSiHayOtra = () => { if (tocando && cola.some(h => !sigue(h, ultima[0]))) alFinal(); };
async function tocar() {
  if (tocando) return;
  tocando = true;
  while (cola.length) {
    const h = cola.shift(), misma = sigue(h, ultima.at(-1));
    if (!misma) { limpiar(); $('#titulo').textContent = titulo(h); $('#cuando').textContent = h.repite ? [`Así trabajaron a las ${hora(h.ev[0].momento)}`, obras[h.obra]].filter(Boolean).join(' · ') : [obras[h.obra], hora(h.ev[0].momento)].filter(Boolean).join(' · '); $('#duracion').hidden = false; $('#duracion').replaceChildren('Reproducido más lento. Duración real: ', nodo('b', segundos(h.fin.ms ?? 0)));
      ultima = [h]; } else if (!ultima.includes(h)) ultima = [...ultima, h];
    document.body.dataset.reproduce = h.id; $('#repetir').textContent = 'Ir al final'; $('#repetir').disabled = false; ahora(); apurarSiHayOtra();
    try { await CUENTA[h.tipo](h); } catch (e) { console.error(e); paso('No pudimos mostrar este paso.', {tono: 'falla'}); }
    for (const id in NOMBRE) if (etiquetas[id].dataset.estado === 'trabaja') terminar(id, 'hecho', etiquetas[id].children[1].textContent);
    apurado = false; escena.apurar(false); apurar.length = 0;
  }
  tocando = false; delete document.body.dataset.reproduce; $('#repetir').textContent = 'Repetir lo último'; ahora();
  siTermino();
}
function repetir(otra) { ultima = []; cola.unshift(...otra.map(h => ({...h, repite: true}))); if (tocando) alFinal(); else tocar(); }
$('#repetir').onclick = () => {
  if (tocando) { alFinal(); return; }
  repetir(ultima);
};

// ---- Preguntas rápidas: trabajo real, por las rutas de siempre. Una a la vez, y la siguiente espera a que termine de verse.
let corre = null, delCorreo = [];
const botones = [...document.querySelectorAll('[data-rapida]')];
const avisar = (texto, falla) => { $('#aviso').textContent = texto; $('#aviso').dataset.tono = falla ? 'falla' : ''; };
function soltar(texto = '', falla = false) { clearTimeout(corre?.plazo); corre = null; avisar(texto, falla); botones.forEach(b => b.removeAttribute('aria-disabled')); }
const siTermino = () => { if (corre?.listo && corre.leido && !tocando) { if (corre.dijo) paso(`Alba respondió: «${corre.dijo}»`); soltar(corre.nota, corre.falla); } };   // `listo`: llegó su historia. `leido`: se miró el registro después de terminar el pedido, así no queda nada por contar.
const RAPIDA = {
  async correo() {
    // Un mismo correo no llega dos veces. Si ya llegó, se vuelve a contar lo que pasó, con su hora.
    if ((await pedir('correos')).some(c => c.dias_avisados === 75)) {
      if (!delCorreo.length) return soltar('El correo ya llegó, pero Bunker ya no guarda el paso a paso.', true);
      avisar(`El correo ya había llegado. Así trabajaron a las ${hora(delCorreo[0].ev[0].momento)}.`);
      corre.listo = true; repetir(delCorreo); return;
    }
    avisar('Llegó el correo de ejemplo: los cinco están revisando la obra.');
    await pedir('ejemplo/correo', {espera: 95_000, cuerpo: {}});
    await pedir('conversacion', {espera: 45_000}).catch(() => { corre.nota = 'La revisión terminó, pero Alba no pudo avisar.'; corre.falla = true; });   // al abrirse la conversación, Alba habla primero
  },
  async pregunta() {
    avisar('Alba está respondiendo. La respuesta queda en la vista del gerente.');
    const r = await pedir('mensajes', {espera: 65_000, cuerpo: {texto: '¿Factoring o caja propia?'}});
    if (!r.tarjeta) { corre.nota = `Alba respondió: «${r.texto}»`; corre.falla = true; }   // sin una revisión no hay con qué comparar
  },
  async tpm() {
    avisar('Alba está respondiendo. La respuesta queda en la vista del gerente.');
    const r = await pedir('mensajes', {espera: 65_000, cuerpo: {texto: '¿Cómo me afecta el alza de la TPM?'}});
    const frases = r.texto.split(/(?<=[.?!])\s/);
    corre.dijo = frases[1] ?? frases[0];   // la primera repite lo que ya mostró Economía
  },
};
for (const b of botones) b.onclick = async () => {
  if (corre) return;
  const esta = corre = {tipo: b.dataset.rapida, historia: b.dataset.rapida === 'correo' ? 'correo' : 'pregunta', listo: false, hecho: false, leido: false, nota: '', falla: false, dijo: '', plazo: 0};
  botones.forEach(x => x.setAttribute('aria-disabled', 'true'));
  try {
    await RAPIDA[esta.tipo]();
    if (corre !== esta) return;
    esta.hecho = true;
    if (corre === esta && !esta.listo) esta.plazo = setTimeout(() => { if (corre === esta && !esta.listo) soltar('Listo, pero no pudimos mostrar los pasos.', true); }, 12_000);
  } catch (e) { console.warn(e.message); if (corre === esta) soltar(esta.tipo === 'correo' ? 'No pudimos completar la revisión. Intenta de nuevo.' : 'Alba no respondió. Intenta de nuevo.', true); }
};
// El correo de ejemplo existe solo con datos inventados: si no, ese botón no aparece.
const ofrecer = () => pedir('ejemplo/correo').then(() => { $('[data-rapida=correo]').hidden = false; }, e => { if (e.estado !== 404) setTimeout(ofrecer, 4000); });

// ---- Mirar: una lectura por segundo.
let conexion = 'Conectando…', tono = '';
function ahora() {
  const a = $('#ahora'), abierta = [...abiertas.values()].find(x => Date.now() - x.desde < 100_000);
  [a.textContent, a.dataset.tono] = conexion ? [conexion, tono] : tocando ? ['Mostrando lo que pasó', 'trabaja'] : abierta ? [abierta.tipo === 'pregunta' ? 'Alba está respondiendo ahora' : 'Los agentes están trabajando ahora', 'trabaja'] : ['En vivo: esperando', 'vivo'];
}
async function pedir(ruta, {espera: limite = 8000, cuerpo} = {}) {
  const r = await fetch(`/v1/${ruta}`, {method: cuerpo ? 'POST' : 'GET', headers: {'X-Bunker-Pantalla': '1', ...cuerpo && {'Content-Type': 'application/json'}}, body: cuerpo && JSON.stringify(cuerpo), signal: AbortSignal.timeout(limite)});
  if (!r.ok) throw Object.assign(new Error(`respondió ${r.status}`), {estado: r.status});
  return r.json();
}
async function mirar() {
  const pedida = corre?.hecho ? corre : null;
  try {
    const {eventos, sin_respuesta: faltan} = await pedir('eventos');
    conexion = faltan.length ? `Sin registro de: ${faltan.map(f => NOMBRE[f === 'asistente' ? 'alba' : f]).join(', ')}` : ''; tono = 'falla';
    historias = armar(eventos);
    if (historias.some(h => h.obra && !obras[h.obra])) try { obras = Object.fromEntries((await pedir('semaforo')).map(o => [o.obra_id, o.nombre])); } catch { /* sin el nombre, el relato se entiende igual */ }
    const listas = historias.filter(h => h.fin);
    // El último correo de 75 días y, si Alba habló justo después, su aviso.
    const c = listas.findLastIndex(h => h.tipo === 'correo' && /\b75 días/.test(de(h, 'leyo')?.resumen));
    if (c >= 0) delCorreo = listas.slice(c, c + 2).filter((h, n) => !n || sigue(h, listas[c]));
    if (!vistas) {   // al abrir no se reproduce sola una historia vieja: queda a un botón
      vistas = new Set(historias.map(h => h.id));
      const ultimaTpm = eventos.findLast(hayTpm); if (ultimaTpm) monitor(ultimaTpm.datos);   // lo último que se mostró, para no partir en blanco
      const i = listas.findLastIndex(h => h.tipo !== 'saludo' || !listas.length), base = i < 0 ? listas.slice(-1) : listas.slice(i).filter((h, n) => !n || sigue(h, listas[i]));
      ultima = base; $('#repetir').disabled = !base.length;
      $('#titulo').textContent = 'Los agentes en vivo';
      paso('Elige una pregunta rápida o escríbele a Alba en la vista del gerente. Aquí verás quién trabaja.', {tono: 'nota'});
      if (base.length) paso(`Lo último fue a las ${hora(base[0].ev[0].momento)}: ${minuscula(titulo(base[0]))}${obras[base[0].obra] ? `, ${obras[base[0].obra]}` : ''}. Puedes repetirlo.`, {tono: 'nota'});
      else paso('Todavía no ha pasado nada.', {tono: 'nota'});
    }
    for (const h of historias) {
      if (vistas.has(h.id)) continue;
      if (h.fin) { vistas.add(h.id); abiertas.delete(h.id); cola.push(h); if (corre?.historia === h.tipo) corre.listo = true; } else if (!abiertas.has(h.id)) abiertas.set(h.id, {tipo: h.tipo, desde: Date.now()});
    }
    if (cola.length) { tocar(); apurarSiHayOtra(); }
    if (pedida) { pedida.leido = true; siTermino(); }
  } catch { conexion = 'Sin conexión con Bunker. Reintentando…'; tono = 'falla'; }
  ahora(); setTimeout(mirar, 1000);
}
try {
  escena = await oficina($('#oficina canvas'), etiquetas, {quieto, ritmo: RITMO});
  await document.fonts.ready;
  $('#carga').remove(); limpiar(); document.body.dataset.lista = escena.sinCamino().join('; ') || 'si';
  mirar(); ofrecer();
} catch (e) { console.error(e); $('#carga').textContent = 'No pudimos dibujar la oficina. Recarga la página.'; }
