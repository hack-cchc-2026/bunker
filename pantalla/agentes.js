// Qué hicieron los agentes, contado con los eventos que anotaron los servicios (GET /v1/eventos). No decide nada.
// Solo pide dos cosas, y con un clic: las preguntas rápidas. Usan las mismas rutas que la vista del gerente.
// Regla: cada movimiento sale de un evento. Si un evento no está, ese paso no se muestra.
import {alIr3d, enlacesAl3d} from './simulacion.js';
import {historia as obraConHistoria} from './agentes-historia.js';
import {DESPIERTOS, ECONOMIA, OBRA, oficina} from './agentes-oficina.js';
const $ = s => document.querySelector(s);
const junto = t => String(t ?? '').replace(/−\$/g, '−\u2060$').replace(/(\d) (millones|días|s)\b/g, '$1\u00a0$2');   // una cifra no se corta entre dos líneas
const nodo = (tipo, texto = '', datos = {}) => { const n = document.createElement(tipo); n.textContent = junto(texto); Object.assign(n.dataset, datos); return n; };   // siempre como texto
const NOMBRE = {caja: 'Caja', financiamiento: 'Financiamiento', contratos: 'Contratos', materiales: 'Materiales', planificacion: 'Planificación', buzon: 'Buzón',
  mundo: 'Mundo', chile: 'Chile', comuna: 'Comuna', normas: 'Normas', visita: 'Alba',
  historico: 'Histórico', orquestador: 'Orquestador', supervisor: 'Supervisor', notificaciones: 'Notificaciones', alba: 'Alba', gerente: 'Gerente general', economia: 'Economía'};
const CINCO = ['caja', 'financiamiento', 'contratos', 'materiales', 'planificacion'];
const TEMA = {financiamiento: 'cómo financiarse', obra: 'cómo van las obras', detalle: 'un problema de la obra', cosa: 'un problema de la obra', explicar: 'por qué pasa', macro: 'el informe de la Cámara', borradores: 'los borradores',
  esperar: 'dejarlo para después', aprobar: 'aprobar', rechazar: 'rechazar', saludo: 'un saludo', capacidades: 'qué puede hacer', crear_obra: 'crear una obra', sin_dato: 'un dato que Bunker no tiene', seguimiento: 'sigue lo anterior', decision: 'responde a lo que Alba preguntó', respaldo: 'de qué documento sale', tpm: 'el alza de la TPM', tpm_ventas: 'las ventas si sube la tasa', simulacion: 'una simulación en 3D'};
const REPOSO = id => ({gerente: 'Espera el aviso de Alba', economia: 'Información pública', mundo: 'Dólar y cobre', chile: 'TPM y construcción', comuna: 'Casas nuevas', normas: 'Jornada laboral', visita: ''})[id] ?? 'Descansando';
const muestra = new URLSearchParams(location.search).get('modo') === 'muestra';
if (muestra) document.body.classList.add('muestra-oficina');
if (new URLSearchParams(location.search).get('panel') === '1') document.body.classList.add('en-panel');   // al lado de la conversación con Alba
const EJEMPLO = muestra ? null : await pedir('ejemplo/historia', {espera: 3000}).catch(e => e.estado === 404 ? null : {falla: true});   // la obra con historia existe solo en la demo
if (!EJEMPLO) { delete NOMBRE.historico; delete OBRA.PUESTOS.historico; delete OBRA.OBJETOS.archivador; }
const COLOR = {trabaja: '#ffd24a', hecho: '#5fe3bf', duda: '#ffd24a', falla: '#ff4d2e'};
const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
const cuantos = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const minuscula = t => t ? t[0].toLowerCase() + t.slice(1) : t;
const punto = t => /[.!?»]$/.test(t) ? t : `${t}.`;
const segundos = ms => ms < 10 ? 'menos de 0,01 s' : `${(ms / 1000).toLocaleString('es-CL', {maximumFractionDigits: ms < 100 ? 2 : 1})} s`;
const hora = t => new Date(t).toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Santiago'});

const etiquetas = Object.fromEntries(Object.entries(NOMBRE).map(([id, n]) => {
  const enEconomia = id in ECONOMIA.PUESTOS, abre = enEconomia && id !== 'visita' || id === 'historico';
  const e = nodo(abre ? 'button' : 'div', '', {quien: id, estado: 'quieto'}); e.className = 'etq'; if (abre) e.type = 'button'; else e.ariaHidden = 'true';
  e.append(nodo('b', n), nodo('span', REPOSO(id))); $(enEconomia ? '#sala-economia .etiquetas' : '#sala-obra .etiquetas').append(e); return [id, e];
}));
const salas = {}, sala = id => salas[id in ECONOMIA.PUESTOS ? 'economia' : 'obra'];
let enFicha = null, anotado = [], escena, obras = {}, historias = [], ultima = [], vistas = null, tocando = false, apurado = false;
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
  if (id === enFicha) pintarPerfil();
  sala(id).poner(id, {trabaja: estado === 'trabaja', duerme: estado === 'quieto' && id in OBRA.PUESTOS && !DESPIERTOS.includes(id), luz: id === 'visita' ? null : COLOR[estado] ?? null});
}
const gesto = (id, pose) => sala(id).poner(id, {pose: pose === 'descansa' && sala(id) === salas.economia && id !== 'economia' ? 'parado' : pose});
function trabajar(id, texto, pose = 'teclea') { poner(id, 'trabaja', texto); gesto(id, pose); }
function terminar(id, estado, texto, chico) { poner(id, estado, texto, chico); gesto(id, 'descansa'); }
function limpiar() {
  laHistoria.cerrar();
  for (const s of Object.values(salas)) s.reiniciar();
  for (const id in NOMBRE) poner(id, 'quieto', REPOSO(id)); $('#relato').replaceChildren();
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
const muro = {};   // los cuatro monitores de la pared; lo que dicen sale de agentes-economia.json y, la TPM, del último evento
const pantallaTpm = ({antes_pct: antes, ahora_pct: hoy, fecha: dia, ejemplo}) => { muro.chile.lineas = [[pct(hoy), 30, 20, '#fff', true], [`TPM${antes == null ? '' : `, antes ${pct(antes)}`}`, 43, 9], [ejemplo ? 'Ejemplo' : fecha(dia) ? `Desde el ${fecha(dia)}` : '', 54, 8.5]]; };
async function economia(c) {
  const {antes_pct: antes, ahora_pct: hoy, ejemplo} = c.datos, dia = fecha(c.datos.fecha), eco = salas.economia;
  poner('alba', 'trabaja', 'Va a Economía'); await escena.salir('alba');
  eco.entrar('visita'); await Promise.all([camara('economia'), eco.ir('visita', 'chile', null)]);
  trabajar('chile', 'Busca la TPM', 'parado'); await espera(400);
  if (!hayTpm(c)) { terminar('chile', 'falla', 'Sin el dato'); paso('Economía no entregó la TPM.', {ms: c.ms, tono: 'falla'}); await espera(600); }
  else {
    pantallaTpm(c.datos); eco.prender('CHILE'); eco.poner('chile', {lleva: 'hoja'});
    poner('chile', 'trabaja', antes == null ? `TPM: ${pct(hoy)}` : `TPM: ${pct(antes)} → ${pct(hoy)}`, {texto: [ejemplo && 'Ejemplo', dia && `Desde el ${dia}`].filter(Boolean).join(' · ') || 'Información pública', duda: ejemplo});
    paso(`Alba pasó a la sala de Economía. Chile mostró la TPM: ${antes == null ? pct(hoy) : `de ${pct(antes)} a ${pct(hoy)}`}${dia ? `, desde el ${dia}` : ''}. ${ejemplo ? 'El alza es un ejemplo.' : 'Es información pública cargada a mano, igual para todas las empresas.'}`, {ms: c.ms, tono: c.estado});
    await espera(2000); terminar('chile', 'hecho', etiquetas.chile.children[1].textContent); eco.poner('chile', {lleva: null});
  }
  eco.poner('visita', {lleva: hayTpm(c) ? 'hoja' : null}); await eco.salir('visita');
  escena.entrar('alba', hayTpm(c) ? 'hoja' : null); camara('obra');   // sigue caminando mientras la cámara vuelve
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
      if (decide) paso(c.estado === 'ok' ? `La decisión del gerente quedó registrada. ${h.fin?.datos?.correo ? 'Nada se paga.' : 'Nada se envía y nada se paga.'}` : 'La decisión no quedó registrada.', {ms: c.ms, tono: c.estado});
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
      await escena.ir('alba', 'orquestador');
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
  const {como, tema, ia_en_documentos: busco} = de(h, 'entendio').datos, {borradores, correo, pide_confirmar: confirma} = h.fin.datos, consultados = [...new Set(h.ev.filter(e => e.que === 'comparo').map(e => e.quien))];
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
  paso(borradores ? `Alba dejó ${cuantos(borradores, 'borrador', 'borradores')} para copiar. ${correo ? 'Esos borradores no se envían.' : 'Nada se envía.'}` : confirma ? 'Alba pidió confirmar antes de registrar. Todavía no se decide nada.' : h.fin.datos.tarjeta === 'respaldo' ? 'Alba le respondió al gerente y citó el documento.' : h.fin.datos.tarjeta === 'simulacion' ? 'Alba le dejó al gerente una simulación. Se abre con «Simulación lista».' : 'Alba le respondió al gerente.');
  if (correo) paso(correo === 'enviado' ? 'Salió por correo el aviso aprobado, a la dirección que escribió el gerente.' : 'El correo con el aviso aprobado no quedó enviado. La aprobación sí.', {tono: correo === 'enviado' ? 'ok' : 'falla'});
  if (!consultados.length) paso('No consultó a ninguno de los cinco agentes.', {tono: 'nota'});
  await espera(1600); await escena.volver('alba');
}
const laHistoria = obraConHistoria({$, nodo, poner, trabajar, terminar, paso, espera, escena: () => escena, cuantos, minuscula, punto, fecha, NOMBRE});
const CUENTA = {correo, pregunta, saludo, revision: revisar, historia: laHistoria.contar};
const TITULO = {correo: 'Llegó un correo', pregunta: 'Una pregunta a Alba', saludo: 'Alba habla primero', revision: 'Revisión de una obra', historia: 'Llegó un documento'};
const titulo = h => de(h, 'decidio') ? 'El gerente decidió' : TITULO[h.tipo];

const boton = toca => { const b = $('#repetir'); b.lastElementChild.textContent = toca ? 'Ir al final' : 'Ver de nuevo'; if (toca) b.dataset.tocando = ''; else delete b.dataset.tocando; };
alIr3d(() => `agentes.html${donde === 'economia' ? '#economia' : ''}`);

// ---- Dos salas y una puerta. La cámara acompaña el trabajo hasta que la persona navega a mano; «Seguir» la retoma.
let donde = location.hash === '#economia' ? 'economia' : 'obra', foco = 'obra', siguiendo = true, cambio = 0;
const VECINA = {obra: 'economia', economia: 'obra'}, PASA = quieto ? 0 : 550;
const verSeguir = () => { $('#seguir').hidden = !tocando || siguiendo; };
function ubicar() {
  $('#oficina').dataset.sala = donde;
  for (const s in VECINA) $(`#sala-${s}`).inert = s !== donde;
  cerrarFicha();
}
async function mostrar(nueva) {
  if (nueva === donde) return;
  const este = ++cambio, conFoco = document.activeElement?.closest('.sala'); donde = nueva;
  for (const s of Object.values(salas)) s.mirar(true);
  ubicar(); if (conFoco) $(`#sala-${nueva} .puerta`).focus({preventScroll: true});
  await new Promise(ok => setTimeout(ok, apurado ? 0 : PASA));
  if (este === cambio) salas[VECINA[donde]]?.mirar(false);
}
const direccion = s => s === 'economia' ? '#economia' : location.pathname + location.search;
function camara(s) { if (s !== 'obra') laHistoria.cerrar(); foco = s; verSeguir(); if (!siguiendo || s === donde) return Promise.resolve(); history.replaceState(null, '', direccion(s)); return mostrar(s); }
function navegar(s, {atras = false} = {}) {
  if (s === donde) return;
  siguiendo = false; verSeguir(); if (!atras) history.pushState(null, '', direccion(s)); mostrar(s);
}
for (const s in VECINA) {
  $(`#sala-${s} .puerta`).onclick = () => { for (const x of Object.values(salas)) { x.abrir(true); setTimeout(() => x.abrir(false), 800); } setTimeout(() => navegar(VECINA[s]), quieto ? 0 : 180); };
}
$('#seguir').onclick = () => { siguiendo = true; verSeguir(); camara(foco); $('#repetir').focus(); };
addEventListener('popstate', () => navegar(location.hash === '#economia' ? 'economia' : 'obra', {atras: true}));

// ---- La ficha de cada personaje. En Economía: valor, fecha y fuente. En la obra: su rol, qué hace ahora y lo último que anotó.
let datos = {}, abrio = null;
function cerrarFicha() { if ($('#ficha').hidden) return; const volver = $('#ficha').contains(document.activeElement); $('#ficha').hidden = true; enFicha = null; if (volver) abrio?.focus({preventScroll: true}); }
function abrirFicha(id) {
  const d = datos[id]; if (!d) return;
  $('#sala-economia').append($('#ficha')); delete $('#ficha').dataset.lado; enFicha = null;
  abrio = etiquetas[id]; $('#ficha h2').textContent = NOMBRE[id]; $('#ficha-frase').textContent = junto(d.frase); $('#ficha dl').replaceChildren(...d.cifras.map(c => {
    const x = nodo('div'), a = nodo('a', c.fuente); Object.assign(a, {href: c.url, target: '_blank', rel: 'noopener'});
    const dd = nodo('dd'); dd.append(nodo('strong', c.valor), nodo('span', [c.detalle, c.fecha].filter(Boolean).join(' · ')), a); x.append(nodo('dt', c.nombre), dd); return x;
  }));
  $('#ficha').hidden = false; $('#ficha').scrollTop = 0; $('#ficha').scrollIntoView({block: 'nearest'}); $('#cerrar').focus({preventScroll: true});
}
const ROL = {   // lo que hace y hasta dónde llega. Igual que en backend/README.md
  caja: ['Calcula cuándo falta plata en la obra, cuánta y qué salida conviene.', 'Solo avisa: no mueve plata. Son reglas, sin IA.'],
  financiamiento: ['Si pagan tarde, compara poner caja propia, usar la línea del banco o hacer factoring, con el costo de cada una.', 'Compara y recomienda: no contrata nada. Son reglas, sin IA.'],
  contratos: ['Revisa pagos, retenciones y plazos contra lo que dice el contrato.', 'Solo avisa: no firma ni reclama. Son reglas, sin IA.'],
  materiales: ['Compara guías, bodega y avance. Avisa si hay material de más o si se va a acabar.', 'Solo avisa: no compra. Son reglas, sin IA.'],
  planificacion: ['Compara el avance de cada partida con el programa de la obra y calcula los días de atraso.', 'Solo avisa: no cambia el programa. Son reglas, sin IA.'],
  buzon: ['Lee en el correo a cuántos días van a pagar, guarda el dato y pide la revisión.', 'Si tiene dudas, no adivina: lo revisa una persona. No contesta correos.'],
  orquestador: ['Reparte el trabajo entre los cinco agentes y junta lo que encuentran.', 'Los agentes no hablan entre sí: todo pasa por aquí. No decide por el gerente.'],
  supervisor: ['Compara cada dato que citan los agentes con una segunda fuente.', 'Si no hay otra fuente, lo dice. Solo revisa lo que un agente avisó.'],
  notificaciones: ['Deja los avisos en la bandeja y guarda lo que decide el gerente.', 'Son borradores: no envía nada.'],
  historico: ['Guarda las versiones de la obra de ejemplo y avisa si algo no calza.', 'No corrige ni aprueba.'],
  alba: ['Le habla al gerente: avisa, responde y pide confirmar antes de registrar.', 'No calcula, no envía y no paga. La IA le ayuda solo cuando sus reglas no bastan para entender la pregunta.'],
  gerente: ['Recibe el aviso de Alba y decide.', 'No es un agente: es la persona. Sin su sí, nada queda aprobado.'],
};
// Lo que cada uno anotó, en una frase. Si el evento ya trae su resumen, se muestra ese; si no dice nada, no aparece.
const total = ({confirmada: si, contradicha: no, sin_contraste: sin, sin_revisar: falta}) => [si && cuantos(si, 'confirmado', 'confirmados'), no && cuantos(no, 'contradicho', 'contradichos'), sin && `${sin} sin segunda fuente`, falta && `${falta} sin revisar`].filter(Boolean).join(', ');
const HIZO = {reparte: d => `Les pidió revisar la obra a ${d.agentes.length} agentes`, contrasto: d => `Comparó los avisos: ${total(d.total)}`, guardo: d => `Dejó ${cuantos(d.cuantos, 'aviso', 'avisos')} en la bandeja`,
  recibio: (d, id) => id === 'buzon' ? 'Recibió un correo' : '', fin: (d, id) => id !== 'alba' ? '' : d.borradores ? `Dejó ${cuantos(d.borradores, 'borrador', 'borradores')} para el gerente` : d.pide_confirmar ? 'Le pidió al gerente que confirme' : 'Le respondió al gerente'};
const DEL_GERENTE = {recibio: 'Le escribió a Alba', decidio: 'Registró una decisión'};
function loQueHizo(id) {
  const suyos = id === 'gerente' ? anotado.filter(e => e.quien === 'alba' && e.que === 'recibio' || e.que === 'decidio' && e.estado === 'ok').map(e => ({...e, ms: null, texto: DEL_GERENTE[e.que]}))
    : anotado.filter(e => e.quien === id).map(e => ({...e, texto: e.resumen || (e.estado === 'falla' ? 'No pudo terminar' : HIZO[e.que]?.(e.datos, id))}));
  return suyos.filter(e => e.texto).slice(-2).reverse();
}
function pintarPerfil() {
  const id = enFicha, fila = (nombre, fuerte, chico) => { const x = nodo('div'), dd = nodo('dd'); dd.append(nodo('strong', fuerte)); if (chico) dd.append(nodo('span', chico)); x.append(nodo('dt', nombre), dd); return x; };
  const [, ahora, mas] = etiquetas[id].children, hechos = loQueHizo(id);
  $('#ficha h2').textContent = NOMBRE[id]; $('#ficha-frase').textContent = ROL[id][0];
  $('#ficha dl').replaceChildren(fila('Hasta dónde llega', '', ROL[id][1]), fila('Ahora', ahora.textContent, mas?.textContent),
    ...hechos.length ? hechos.map((e, i) => fila(i ? 'Antes' : 'Lo último que hizo', e.texto, [hora(e.momento), obras[e.obra], e.ms != null && `demoró ${segundos(e.ms)}`].filter(Boolean).join(' · '))) : [fila('Lo último que hizo', 'Todavía no ha hecho nada')]);
}
function abrirPerfil(id) {
  if (!ROL[id]) return;
  laHistoria.cerrar(); $('#sala-obra').append($('#ficha')); enFicha = id; abrio = $('#repetir'); pintarPerfil();
  const o = $('#oficina').getBoundingClientRect(), e = etiquetas[id].getBoundingClientRect();
  $('#ficha').dataset.lado = e.left + e.width / 2 > o.left + o.width / 2 ? 'izquierdo' : 'derecho';   // no tapa a quien se tocó
  $('#ficha').hidden = false; $('#ficha').scrollTop = 0; $('#ficha').scrollIntoView({block: 'nearest'}); $('#cerrar').focus({preventScroll: true});
}
{
  const c = $('#sala-obra canvas'), bajo = e => {
    const r = c.getBoundingClientRect(), porNombre = Object.keys(ROL).find(id => { const x = etiquetas[id]?.getBoundingClientRect(); return x?.width && !etiquetas[id].matches('.fuera, .visita') && e.clientX >= x.left && e.clientX <= x.right && e.clientY >= x.top && e.clientY <= x.bottom; });
    return porNombre ?? salas.obra?.quien(e.clientX - r.left, e.clientY - r.top);
  };
  c.onclick = e => { const id = bajo(e); if (id) abrirPerfil(id); }; c.onmousemove = e => { c.style.cursor = bajo(e) ? 'pointer' : ''; };
}
addEventListener('pointerdown', e => { if (!e.target.closest?.('#ficha')) cerrarFicha(); });
document.addEventListener('visibilitychange', () => { if (document.hidden) cerrarFicha(); });
$('#cerrar').onclick = cerrarFicha; $('#ficha').onkeydown = e => { if (e.key === 'Escape') cerrarFicha(); };
for (const id in ECONOMIA.PUESTOS) if (id !== 'visita') etiquetas[id].onclick = () => abrirFicha(id);
{
  const c = $('#sala-economia canvas'), bajo = e => { const r = c.getBoundingClientRect(), id = salas.economia?.quien(e.clientX - r.left, e.clientY - r.top); return id === 'visita' ? null : id; };
  c.onclick = e => { const id = bajo(e); if (id) abrirFicha(id); }; c.onmousemove = e => { c.style.cursor = bajo(e) ? 'pointer' : ''; };
}

// ---- La cola: se cuenta una historia a la vez. Si Alba habla a raíz de un correo, sigue sobre la misma escena.
const sigue = (h, previa) => h.tipo === 'saludo' && ['correo', 'revision'].includes(previa?.tipo);
const apurarSalas = si => Object.values(salas).forEach(s => s.apurar(si));
function alFinal() { apurado = true; apurarSalas(true); apurar.splice(0).forEach(f => f()); }
// Si mientras tanto pasó otra cosa, la de ahora se completa de inmediato y se pasa a la nueva. Ningún paso queda fuera del relato.
const apurarSiHayOtra = () => { if (tocando && cola.some(h => !sigue(h, ultima[0]))) alFinal(); };
async function tocar() {
  if (tocando) return;
  tocando = true;
  while (cola.length) {
    const h = cola.shift(), misma = sigue(h, ultima.at(-1));
    if (!misma) { limpiar(); if (donde === 'obra') siguiendo = true; camara('obra'); $('#titulo').textContent = titulo(h); $('#cuando').textContent = h.r ? `${h.r.nombre} · ${hora(h.r.momento)}. ${h.r.rotulo}` : h.repite ? [`Así trabajaron a las ${hora(h.ev[0].momento)}`, obras[h.obra]].filter(Boolean).join(' · ') : [obras[h.obra], hora(h.ev[0].momento)].filter(Boolean).join(' · '); $('#duracion').hidden = false; $('#duracion').replaceChildren('Reproducido más lento. Duración real: ', nodo('b', segundos(h.fin.ms ?? 0)));
      ultima = [h]; } else if (!ultima.includes(h)) ultima = [...ultima, h];
    document.body.dataset.reproduce = h.id; boton(true); $('#repetir').disabled = false; ahora(); apurarSiHayOtra();
    try { await CUENTA[h.tipo](h); } catch (e) { console.error(e); paso('No pudimos mostrar este paso.', {tono: 'falla'}); }
    for (const id in NOMBRE) if (etiquetas[id].dataset.estado === 'trabaja') terminar(id, 'hecho', etiquetas[id].children[1].textContent);
    apurado = false; apurarSalas(false); apurar.length = 0;
  }
  tocando = false; delete document.body.dataset.reproduce; verSeguir(); boton(false); ahora();
  siTermino();
}
function repetir(otra) { ultima = []; cola.unshift(...otra.map(h => ({...h, repite: true}))); if (tocando) alFinal(); else tocar(); }
$('#repetir').onclick = () => {
  if (tocando) { alFinal(); return; }
  siguiendo = true;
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
// La obra con historia: la respuesta trae el ciclo completo. Un segundo clic no hace llegar nada: se vuelve a contar lo que pasó.
const deHistoria = r => ({id: `historia-${r.paso}`, tipo: 'historia', ev: [{momento: r.momento}], fin: {ms: r.ms}, r});
function ofrecerPaso() {
  const b = $('[data-rapida=historia]'), p = EJEMPLO.pasos?.find(x => !x.hecho) ?? EJEMPLO.pasos?.at(-1);
  if (p) { b.textContent = p.frase; b.dataset.paso = p.id; b.hidden = false; }
}
async function leerHistoria() {   // si al abrir no respondió, se sigue intentando y se dice
  try { if (EJEMPLO.falla) { Object.assign(EJEMPLO, await pedir('ejemplo/historia')); delete EJEMPLO.falla; } laHistoria.guardar(EJEMPLO); poner('historico', 'quieto', REPOSO('historico')); ofrecerPaso(); }
  catch { if (!tocando) poner('historico', 'falla', 'No responde'); setTimeout(leerHistoria, 4000); }
}
RAPIDA.historia = async () => {
  const {paso: id} = $('[data-rapida=historia]').dataset;
  avisar('Llegó un documento a la obra de ejemplo. Los servicios lo están revisando.');
  const r = await pedir('ejemplo/historia', {espera: 100_000, cuerpo: {paso: id}}).catch(async e => {
    if (e.estado === 409) { Object.assign(EJEMPLO, await pedir('ejemplo/historia')); laHistoria.guardar(EJEMPLO); ofrecerPaso(); }   // la demo partió de nuevo con esta página abierta
    throw e;
  });
  if (r.repetido) avisar(`Ese documento ya había llegado. Así trabajaron a las ${hora(r.momento)}.`);
  EJEMPLO.pasos.find(p => p.id === id).hecho = r.hecho; ofrecerPaso();
  corre.listo = true; cola.push(deHistoria(r)); tocar(); apurarSiHayOtra();
};
if (EJEMPLO) etiquetas.historico.onclick = () => laHistoria.abrir(etiquetas.historico);
for (const b of botones) b.onclick = async () => {
  if (corre) return;
  const esta = corre = {tipo: b.dataset.rapida, historia: b.dataset.rapida === 'correo' ? 'correo' : 'pregunta', listo: false, hecho: false, leido: false, nota: '', falla: false, dijo: '', plazo: 0};
  botones.forEach(x => x.setAttribute('aria-disabled', 'true')); siguiendo = true;
  try {
    await RAPIDA[esta.tipo]();
    if (corre !== esta) return;
    esta.hecho = true;
    if (corre === esta && !esta.listo) esta.plazo = setTimeout(() => { if (corre === esta && !esta.listo) soltar('Listo, pero no pudimos mostrar los pasos.', true); }, 12_000);
  } catch (e) { console.warn(e.message); if (corre === esta) soltar(esta.tipo === 'correo' ? 'No pudimos completar la revisión. Intenta de nuevo.' : esta.tipo === 'historia' ? 'La obra de ejemplo no respondió. Intenta de nuevo.' : 'Alba no respondió. Intenta de nuevo.', true); }
};
// El correo de ejemplo existe solo con datos inventados: si no, ese botón no aparece.
const ofrecer = () => pedir('ejemplo/correo').then(() => { $('[data-rapida=correo]').hidden = false; }, e => { if (e.estado !== 404) setTimeout(ofrecer, 4000); });

// ---- Mirar: una lectura por segundo.
const PIDE_VER = new URLSearchParams(location.search).get('ver') === 'ultima';
let conexion = 'Conectando…', tono = '', enlazada = null;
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
  if (!corre && (document.hidden || window.frameElement?.hidden)) {
    setTimeout(mirar, 1000);
    return;
  }
  const pedida = corre?.hecho ? corre : null;
  try {
    const {eventos, sin_respuesta: faltan} = await pedir('eventos');
    conexion = faltan.length ? `Sin registro de: ${faltan.map(f => NOMBRE[f === 'asistente' ? 'alba' : f]).join(', ')}` : ''; tono = 'falla';
    anotado = eventos; historias = armar(eventos);
    if (historias.some(h => h.obra && !obras[h.obra])) try { obras = Object.fromEntries((await pedir('semaforo')).map(o => [o.obra_id, o.nombre])); } catch { /* sin el nombre, el relato se entiende igual */ }
    const listas = historias.filter(h => h.fin);
    // Los enlaces al 3D dependen de la conversación, que el registro no trae. Se lee solo si Alba dejó una simulación o unos borradores, y una vez por historia.
    const u = listas.some(h => ['simulacion', 'borradores'].includes(h.fin.datos?.tarjeta)) && listas.findLast(h => ['pregunta', 'saludo'].includes(h.tipo));
    if (u && u.id !== enlazada) pedir('conversacion', {espera: 45_000}).then(({mensajes}) => { enlazada = u.id; enlacesAl3d(mensajes); }, () => {});
    // El último correo de 75 días y, si Alba habló justo después, su aviso.
    const c = listas.findLastIndex(h => h.tipo === 'correo' && /\b75 días/.test(de(h, 'leyo')?.resumen));
    if (c >= 0) delCorreo = listas.slice(c, c + 2).filter((h, n) => !n || sigue(h, listas[c]));
    if (!vistas) {   // al abrir no se reproduce sola una historia vieja: queda a un botón
      vistas = new Set(historias.map(h => h.id));
      const ultimaTpm = eventos.findLast(hayTpm); if (ultimaTpm) pantallaTpm(ultimaTpm.datos);
      const i = listas.findLastIndex(h => h.tipo !== 'saludo' || !listas.length), base = i < 0 ? listas.slice(-1) : listas.slice(i).filter((h, n) => !n || sigue(h, listas[i]));
      if (EJEMPLO?.ultimo && !(base[0]?.fin.momento > EJEMPLO.ultimo.momento) && !PIDE_VER) base.splice(0, Infinity, deHistoria(EJEMPLO.ultimo));   // lo último pudo ser en la obra de ejemplo
      ultima = base; $('#repetir').disabled = !base.length;
      $('#titulo').textContent = 'Los agentes en vivo';
      paso('Elige una pregunta rápida o escríbele a Alba en la vista del gerente. Aquí verás quién trabaja.', {tono: 'nota'});
      if (base.length) paso(`Lo último fue a las ${hora(base[0].ev[0].momento)}: ${minuscula(titulo(base[0]))}${obras[base[0].obra] ? `, ${obras[base[0].obra]}` : ''}. Puedes repetirlo.`, {tono: 'nota'});
      else paso('Todavía no ha pasado nada.', {tono: 'nota'});
      if (PIDE_VER) {   // se llega desde Alba: se ve de inmediato lo que hicieron con la última pregunta
        history.replaceState(null, '', location.pathname + location.hash);
        const p = listas.findLast(h => h.tipo === 'pregunta'); if (p ?? base.length) repetir(p ? [p] : base);
      }
    }
    for (const h of historias) {
      if (vistas.has(h.id)) continue;
      if (h.fin) { vistas.add(h.id); abiertas.delete(h.id); cola.push(h); if (corre?.historia === h.tipo) corre.listo = true; } else if (!abiertas.has(h.id)) abiertas.set(h.id, {tipo: h.tipo, desde: Date.now()});
    }
    if (cola.length) { tocar(); apurarSiHayOtra(); }
    if (enFicha) pintarPerfil();
    if (pedida) { pedida.leido = true; siTermino(); }
  } catch { conexion = 'Sin conexión con Bunker. Reintentando…'; tono = 'falla'; }
  ahora(); setTimeout(mirar, 1000);
}
// Un guiño escondido: al escribir «habbo», todos menos Alba cambian de dibujo. Las hojas se piden recién ahí (scripts/dibujar_extras.py).
const EXTRAS = ['orquestador', 'financiamiento', 'caja', 'contratos', 'materiales', 'planificacion', 'supervisor', 'notificaciones', 'buzon', 'historico', 'gerente'];
let tecleado = '', disfraz = false, extras = null, apagarCartel = 0;
async function disfrazar() {
  const si = disfraz = !disfraz;
  extras ??= Promise.all(EXTRAS.map(async (id, i) => { const img = new Image(); img.src = `oficina/extra_${i + 1}.png`; try { await img.decode(); return [id, img]; } catch { return null; } }));
  const hojas = Object.fromEntries((await extras).filter(Boolean));
  if (si !== disfraz) return;                                     // lo apagaron mientras cargaba
  salas.obra.disfrazar(si ? hojas : null); document.body.dataset.disfraz = si ? 'si' : 'no';
  $('#hotel')?.remove(); clearTimeout(apagarCartel);
  if (!si) return;
  const p = Object.assign(document.createElement('p'), {id: 'hotel', textContent: 'Modo hotel'}); p.setAttribute('role', 'status');
  $('#oficina').append(p); apagarCartel = setTimeout(() => p.remove(), 2000);
}
addEventListener('keydown', e => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1 || e.target.closest?.('input, textarea, select, [contenteditable]')) return;
  tecleado = (tecleado + e.key.toLowerCase()).slice(-5);
  if (tecleado === 'habbo' && salas.obra) { tecleado = ''; disfrazar(); }
});
// Dólar y cobre del día, si el servidor ya los leyó. Si no, quedan los cargados a mano, con su fecha.
async function alDia(cifras) {
  try {
    const r = await fetch('/v1/mercado', {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(3000)}), hoy = r.ok ? (await r.json()).cifras : {};
    ['dolar', 'cobre'].forEach((id, i) => { const x = hoy[id]; if (x) Object.assign(cifras[i], {valor: x.valor, fecha: `Valor del ${x.fecha.split('-').reverse().join('-')}`, fuente: x.fuente, url: x.url}); });
  } catch { /* sin servidor: lo cargado a mano */ }
}
try {
  ubicar();
  datos = await (await fetch('agentes-economia.json')).json();
  await alDia(datos.mundo.cifras);
  const {mundo: {cifras: [dolar, cobre]}, comuna, normas} = datos, BLANCO = '#fff';
  muro.mundo = {x: -205, titulo: 'MUNDO', tono: '#ffcd83', lineas: [[dolar.valor, 24.5, 12.5, BLANCO, true], [dolar.nombre, 33, 7.5], [cobre.valor, 46, 12.5, BLANCO, true], [`${cobre.nombre}, ${cobre.fecha.slice(-10)}`, 55, 7.5]]};
  muro.chile = {x: -102, titulo: 'CHILE', tono: '#8dcaff', lineas: []}; pantallaTpm(datos.chile.tpm);
  muro.comuna = {x: 8, titulo: 'COMUNA', tono: '#76ebbb', lineas: comuna.muro.map((t, i) => [t, [22, 35, 45, 55][i], [8, 12, 8, 8][i], i === 1 ? BLANCO : null, i === 1])};
  muro.normas = {x: 111, titulo: 'NORMAS', tono: '#ebafff', lineas: normas.muro.map((t, i) => [t, [22, 36, 46, 55][i], [8, 14, 8, 8][i], i === 1 ? BLANCO : null, i === 1])};
  const abrir = (s, plano, mas) => oficina($(`#sala-${s} canvas`), etiquetas, {quieto, ritmo: RITMO, sala: plano, rotulo: $(`#sala-${s} .puerta`), ...mas});
  [salas.obra, salas.economia] = await Promise.all([abrir('obra', OBRA), abrir('economia', ECONOMIA, {muros: Object.values(muro), carteles: [{x: -204, texto: 'Macro: el país y el mundo'}, {x: 8, texto: 'Micro: tu mercado'}]})]);
  escena = salas.obra;
  await document.fonts.ready; for (const s in salas) salas[s].mirar(s === donde);
  $('#carga').remove(); limpiar(); document.body.dataset.lista = Object.values(salas).flatMap(s => s.sinCamino()).join('; ') || 'si';
  if (!muestra) {
    mirar(); ofrecer(); if (EJEMPLO) leerHistoria();
  }
  if (new URLSearchParams(location.search).get('extra') === '1') disfrazar();
} catch (e) { console.error(e); $('#carga').textContent = 'No pudimos dibujar la oficina. Recarga la página.'; }
