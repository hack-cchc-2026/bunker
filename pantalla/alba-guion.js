// Qué entiende Alba y qué dice. Sin red ni DOM: se prueba con `node --test alba/`.
// Toda cifra que dice sale de los datos de las API; aquí no se calcula la caja ni se inventan montos.
// Las marcas [[así]] dicen en qué palabra cambia la pantalla.
export const ACCIONES = ['estado', 'atraso', 'calendario', 'traspaso', 'compra', 'linea', 'recomendada', 'comparar', 'contratista', 'mensaje', 'decidir', 'callar', 'ayuda'];

const plano = t => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const UNIDADES = {un: 1, uno: 1, cinco: 5, diez: 10, quince: 15, veinte: 20, veinticinco: 25, treinta: 30, cuarenta: 40, cincuenta: 50, sesenta: 60, setenta: 70, ochenta: 80, noventa: 90, cien: 100, ciento: 100};

const MESES = {un: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6};
function sumar(t) {
  let total = 0;
  for (const p of t.split(/[^a-z]+/)) if (p in UNIDADES && !(p.startsWith('un') && !total)) total += UNIDADES[p];
  return total;
}
/** Días dichos en la frase, en número o en palabras («setenta y cinco días»). Null si no hay. */
export function diasEn(texto) {
  // Fuera las cifras que no son un plazo: «estado de pago 10», «14 de febrero», «319 millones».
  const t = plano(texto).replace(/\b(estados? de pago|mes) (numero )?\d+/g, ' ').replace(/\b\d+ (de (enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)|millones|departamentos|uf|semanas|opciones)\b/g, ' ');
  const m = t.match(/\b(?:(\d{1,2}|un|dos|tres|cuatro|cinco|seis) )?mes(es)?( y medio)?(?: y (\d{1,2}|quince|diez) dias)?\b/);
  const meses = m && (m[1] ? MESES[m[1]] ?? Number(m[1]) : m[3] ? 1 : 0);
  const dichos = t.match(/\b(?:(\d{1,3})|((?:ciento )?(?:[a-z]+ y )?[a-z]+)) dias\b/), enDias = dichos && (dichos[1] ? Number(dichos[1]) : sumar(dichos[2]));
  if (enDias && !m?.[4]) return enDias;   // «a 75 días en los próximos tres meses» son 75
  if (meses) return meses * 30 + (m[3] ? 15 : 0) + (m[4] ? UNIDADES[m[4]] ?? Number(m[4]) : 0);
  const n = t.match(/\b(\d{1,3})\b/);
  return n ? Number(n[1]) : sumar(t) || null;
}

const ACUERDO = /\b(calendario|acuerd\w+|acord\w+|pact\w+|negoci(?!os?\b)\w+)\b/;
/** «¿Y si acordamos 45 días?» pregunta por esa opción; «no respetan el acuerdo y pagan a 75» es un atraso. */
const esAcuerdo = t => ACUERDO.test(t) && (!/\b(pag(a|an|ara|aran)|cambi\w+|demor\w+|atras\w+)\b/.test(t) || (/\b(acord|pact)\w+/.test(t) && !/\bno\b/.test(t)));

/** Reglas primero: rápidas y predecibles en vivo. Null si no calza ninguna, y ahí se consulta al modelo. */
export function entender(texto) {
  const t = plano(texto), dias = diasEn(texto), es = r => r.test(t);
  // «Para» suelto es una orden; «opciones para esta obra», no.
  if (es(/\b(callate|calla|silencio|detente|basta)\b/) || es(/^\W*(oye )?(alba\W+)?para(te)?( ya| ahi| por favor| alba)*\W*$/)) return {accion: 'callar'};
  // Decidir es de una persona. Va antes que el resto: «aprueba el calendario» no es «muéstrame el calendario».
  if (es(/\b(aprueb\w*|aprob\w*|rechaz\w*|envia\w*|manda(r|le|les|lo|selo)?\b|firma\w*|transfier\w*|acept\w*|paga(le|les)\b)/)) return {accion: 'decidir'};
  if (es(/\b(linea|credito|banco|prestamo)\b/)) return {accion: 'linea'};
  if (es(/\b(compr\w+|anticipad\w+|terminaciones|adelantar)\b/)) return {accion: 'compra'};
  if (es(/\b(contratistas?|subcontratistas?|proveedores|electrico)\b/))
    return {accion: es(/\b(tarde|atras\w+|traspas\w+|demor\w+|aplaz\w+|despues|patea\w*|pag\w+)\b/) ? 'traspaso' : 'contratista'};
  if (es(/\btraspas\w+/)) return {accion: 'traspaso'};
  // Un atraso nuevo reemplaza el caso abierto: preguntar por un acuerdo o por qué se recomienda un plazo no lo es.
  if (dias && es(/\b(dias?|pag\w+|plazo|atras\w+|demor\w+)\b/) && !esAcuerdo(t))
    return es(/\bpor que\b/) && !es(/\bpag(a|an|ara|aran)\b/) ? {accion: 'recomendada'} : {accion: 'atraso', dias};
  if (es(ACUERDO)) return {accion: 'calendario'};
  if (es(/\b(recomiend\w+|recomendacion|recomendada|aconsej\w+|conviene|que hago|que hacemos|que harias)\b/)) return {accion: 'recomendada'};
  if (es(/\b(opciones|alternativas|compar\w+)\b/)) return {accion: 'comparar'};
  if (es(/\b(mensaje|correo|carta|borrador)\b/)) return {accion: 'mensaje'};
  if (es(/\b(ayuda|que puedes|que sabes|quien eres)\b/)) return {accion: 'ayuda'};
  if (es(/\b(como (estamos|vamos|esta|va)|estado|situacion|resumen|que pasa|que paso|caja|hola|buen(os|as))\b/)) return {accion: 'estado'};
  return null;
}

const plata = n => { const v = Math.round(Math.abs(n)); return v === 1 ? 'un millón de pesos' : `${v.toLocaleString('es-CL')} millones de pesos`; };
const suCaja = (c, propia) => {
  const n = Math.round(c.saldo_peor);
  if (c.sin_caja) return `${propia ? 'te quedas sin caja' : 'se queda sin caja'} desde ${c.sin_caja}, y en ${c.mes_peor} ${propia ? 'te' : 'le'} faltan ${plata(n)}`;
  return n < 1 ? `${propia ? 'tu' : 'su'} caja llega justo a cero` : `${propia ? 'tu' : 'su'} caja no baja de ${plata(n)}`;
};
const QUE_ES = {
  calendario: d => `Acordar con la inmobiliaria un pago a ${d.dias_pago} días como máximo`,
  traspaso: d => `Pagar ${d.semanas} semanas más tarde a contratistas y proveedores`,
  compra: d => `Comprar por anticipado ${String(d.partida).split(':').pop().trim()}, por ${plata(d.compra)}`,
  linea: d => `Usar una línea de crédito de hasta ${plata(d.monto)}`,
};
const costo = n => n > 0.5 ? `Cuesta ${plata(n)}.` : n < -0.5 ? `Ahorra ${plata(n)}.` : 'No tiene costo financiero.';
const mayus = s => s[0].toUpperCase() + s.slice(1);

export function opcion(p, id) {
  const o = p.opciones.find(x => x.id === id);
  if (!o) return id === 'calendario' && p.ronda ? 'Esa opción ya no está: la inmobiliaria no la aceptó.' : 'Esa opción no está en este caso.';
  const c = o.contratista, antes = p.contratista_hoy;
  const otro = !c ? '' : c.sin_caja && !antes?.sin_caja ? `[[contratista]]Pero mira a tu contratista: ${suCaja(c, false)}. `
    : c.saldo_peor === antes?.saldo_peor ? '[[contratista]]A tu contratista no le cambia nada. ' : `[[contratista]]Tu contratista: ${suCaja(c, false)}. `;
  return `[[elegir_${id}]]${QUE_ES[id]?.(o.datos) ?? o.nombre}. [[constructora]]${mayus(suCaja(o.constructora, true))}. ${otro}[[opcion_${id}]]${costo(o.costo)} `
    + (id === p.recomendada ? 'Es la que recomiendo.' : o.por_que_no.length ? 'No la recomiendo.' : 'Sirve, pero hay una mejor.');
}

/** Lo que Alba cuenta al ver el caso. `obra.caja` trae la proyección vigente. */
export function estado(obra, p, quien = '') {
  if (!p || p.seguimiento === 'cerrado' || p.seguimiento === 'reemplazado') {
    const c = obra.caja, s = obra.sigue;
    if (s) return `[[aviso]]La propuesta se rechazó, pero el atraso sigue: si la inmobiliaria paga a ${s.evento.dias_pago} días, ${suCaja(s.sin_actuar, true)}. [[evento]]Si volvió a escribir, pega aquí su correo.`;
    if (obra.cambio) return `[[aviso]]La propuesta se rechazó, y después la caja cambió. [[evento]]El aviso de pago a ${obra.cambio} días sigue: hay que calcular de nuevo.`;
    return `[[grafico]]Reviso la caja de ${obra.nombre}. ` + (c.mes_sin_caja ? `Falta caja: en el peor mes faltan ${plata(c.saldo_peor)}.`
      : `Hoy alcanza: en el peor mes quedan ${plata(c.saldo_peor)}.`) + ' [[evento]]Si la inmobiliaria cambia el plazo de pago, dime a cuántos días.';
  }
  if (p.seguimiento === 'aplicado') return `[[grafico]]Quedó aplicado a la proyección. ${mayus(suCaja(obra.caja_nueva ?? p.opciones.find(o => o.id === p.opcion).constructora, true))}. Sigo mirando la caja cada mañana.`;
  if (p.seguimiento !== 'espera_decision') return `[[decision]]${quien ? `${quien} ya aprobó` : 'Ya está aprobado'}. El mensaje está listo, y lo envías tú. Cuando respondan, anótalo aquí.`;
  const s = p.sin_actuar, inicio = p.ronda ? '[[opciones]]No aceptaron, así que descarté esa opción y volví a comparar. '
    : `[[aviso]]Si la inmobiliaria paga a ${p.evento.dias_pago} días en vez de ${p.evento.dias_pactados}, ${suCaja(s, true)}. [[opciones]]Comparé ${p.opciones.length} opciones. `;
  if (!p.recomendada) return inicio + 'No hay una que pueda recomendar. Revisa el motivo de cada una.';
  const o = p.opciones.find(x => x.id === p.recomendada);
  return `${inicio}[[opcion_${o.id}]]Recomiendo esta: ${mayus(QUE_ES[o.id](o.datos)).replace(/^./, c => c.toLowerCase())}. ${mayus(suCaja(o.constructora, true))}. ${costo(o.costo)} [[decision]]Tú decides.`;
}

export const FRASES = {
  firmando: 'Ya empezaste a escribir tu decisión, así que no cambio nada. Si quieres otra opción, márcala tú.',
  ayuda: 'Soy Alba. Miro la caja de la obra y te muestro qué pasa si algo cambia. Pregúntame cómo estamos, qué pasa si te pagan a 75 días, o qué opción te conviene.',
  decidir: '[[decision]]Eso lo decides tú. Yo no apruebo, no rechazo y no envío nada. Escribe tu nombre y usa el botón.',
  noEntendi: 'No te entendí. Puedes preguntarme cómo estamos, por una opción, o qué pasa si te pagan más tarde.',
  sinCaso: '[[evento]]Primero dime a cuántos días pagará la inmobiliaria, y comparo las opciones.',
  esperaRespuesta: '[[decision]]Este caso espera la respuesta. Anótala primero, y después calculo otro plazo.',
  calculando: 'Dame un segundo, estoy calculando.',
};
export const comparar = p => `[[opciones]]Comparé ${p.opciones.length} opciones. ` + p.opciones.map(o =>
  `[[opcion_${o.id}]]${o.nombre}: ${o.id === p.recomendada ? 'es la que recomiendo' : o.por_que_no.length ? 'no, porque ' + o.por_que_no[0] : costo(o.costo).replace('.', '').toLowerCase()}.`).join(' ');
export const contratista = p => p.contratista_hoy ? `[[contratista]]Hoy, la caja de tu contratista ${p.contratista_hoy.sin_caja ? `se acaba en ${p.contratista_hoy.sin_caja}` : `no baja de ${plata(p.contratista_hoy.saldo_peor)}`}. Si le pagas más tarde, eso cambia.` : 'No tengo datos de tu contratista.';
export const mensaje = p => `[[decision]]Este es el borrador. ${p.mensaje} Puedes corregirlo antes de aprobar.`;

// --- En vivo: la persona cuenta el caso y la pantalla la sigue ---
// Cada señal dice qué mostrar al oír esas palabras. Se usa la última que aparece en la frase.
const SENALES = [
  [/pag\w+ (mucho )?mas tarde a (sus |los |tus )?(contratistas|proveedores)|traspas\w+ el atraso/g, 'elegir_traspaso'],
  [/linea de credito|credito del banco/g, 'elegir_linea'], [/compr\w+ (\w+ ){0,3}(anticipad\w+|antes)|por anticipado/g, 'elegir_compra'],
  [/calendario de pago|(45|cuarenta y cinco) dias|acordar con la inmobiliaria/g, 'elegir_calendario'], [/\brecomiend\w+ (otra|acordar|esta)/g, 'recomendada'],
  [/(electrico|contratista) (\w+ ){0,3}(queda|sin caja|quiebra)/g, 'contratista'], [/(los )?dos graficos/g, 'curvas'],
  [/constructora (\w+ ){0,2}(se salva|queda|sin caja)|falta caja|faltan? (\w+ ){0,2}millones|curva roja/g, 'constructora'],
  [/compara\w* (\w+ ){0,2}opciones|las opciones|(cuatro|tres|4|3) opciones/g, 'opciones'],
  [/mensaje (\w+ ){0,3}(escrito|listo)|el gerente (\w+ ){0,3}(decide|aprueba|corrige)|pone su nombre/g, 'decision'],
  [/nunca baja de|la caja alcanza|caja de la constructora/g, 'grafico'],
  [/(llega|llego|llega hoy|recib\w+) (\w+ ){0,3}correo/g, 'correo'], [/(lo lee|lee el correo|leerlo)/g, 'leer'],
];
/** Última señal de lo que va dicho, con los días si la inmobiliaria cambió el plazo. Null si no hay. */
export function senalDe(texto) {
  const t = plano(texto).replace(/[^a-z0-9ñ ]+/g, ' ').replace(/ +/g, ' ');
  let mejor = null;
  const ver = (en, marca, dias) => { if (!mejor || en >= mejor.en) mejor = {en, marca, dias}; };
  for (const [r, marca] of SENALES) for (const m of t.matchAll(r)) ver(m.index + m[0].length, marca);
  for (const m of t.matchAll(/(pag\w+|plazo) (\w+ ){0,3}?a ((?:\d{1,3}|[a-z]+(?: y [a-z]+)?)) dias/g)) {
    const dias = diasEn(m[3]); if (dias > 45) ver(m.index + m[0].length, 'atraso', dias);
  }
  return mejor && {marca: mejor.marca, ...(mejor.dias ? {dias: mejor.dias} : {})};
}
/** Si le hablan a ella («Alba, ¿qué me recomiendas?»), devuelve la pregunta. */
export function paraAlba(texto) {
  // Presentarla no es llamarla: «ella es Alba, la analista financiera». En una frase larga vale la primera vez que la llaman.
  const veces = [...texto.matchAll(/(?<=^|[\s,.¿¡])alba(?!\p{L})[\s,.:]*/giu)];
  for (const m of veces) {
    const pregunta = texto.slice(m.index + m[0].length).trim();
    if (pregunta.length > 2 && !/\b(es|llama|llamamos|presento a|presentamos a|de|el)\W*$/.test(plano(texto.slice(0, m.index))) && !/^((es )?(la|nuestra|una|tu) (analista|asistente)|me sigue)\b/i.test(pregunta)) return pregunta;
  }
  if (veces.length) return null;
  // El micrófono a veces oye «alma», «alva» o «al va». Solo vale al partir la frase y si lo que sigue es una orden conocida.
  const casi = texto.match(/^\s*(?:(?:oye|hola|ya|ok|bueno)[\s,]+)?(?:alma|alva|al\s+va|halva)(?!\p{L})(?!\s+(?:de|del|a)\s)[\s,.:]*(.*)$/isu);
  return casi && entender(casi[1]) ? casi[1].trim() : null;
}

// --- Labios del avatar ---
const BOCAS = {a: 'aa', e: 'E', i: 'I', y: 'I', o: 'O', u: 'U', w: 'U', p: 'PP', b: 'PP', m: 'PP', f: 'FF', v: 'FF', t: 'DD', d: 'DD', n: 'nn', ñ: 'nn', l: 'nn',
  s: 'SS', z: 'SS', c: 'KK', k: 'KK', q: 'KK', g: 'KK', j: 'KK', x: 'KK', r: 'RR'}, NUMERO = ['E', 'O', 'aa', 'I'];

/** Forma de la boca para la letra en esa posición. Null en pausas. */
export function bocaDe(texto, i) {
  const c = (texto[i] ?? '').toLowerCase().normalize('NFD').replace(/\u0301|\u0308/g, '').normalize('NFC'), sigue = (texto[i + 1] ?? '').toLowerCase();
  if (c === 'h') return (texto[i - 1] ?? '').toLowerCase() === 'c' ? 'CH' : bocaDe(texto, i + 1);
  if (c === 'c' && /[eiéí]/.test(sigue)) return 'SS';
  if (c === 'c' && sigue === 'h') return 'CH';
  if (/\d/.test(c)) return NUMERO[(Number(c) + i) % 4];   // una cifra se dice con varias sílabas
  return BOCAS[c] ?? null;
}
