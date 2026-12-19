import test from 'node:test';
import assert from 'node:assert/strict';
import * as G from '../pantalla/alba-guion.js';

const caja = (saldo_peor, mes_peor, sin_caja = null) => ({saldo_peor, mes_peor, sin_caja});
const p = {seguimiento: 'espera_decision', ronda: 0, recomendada: 'calendario', mensaje: 'Hola.', evento: {dias_pago: 75, dias_pactados: 30},
  sin_actuar: caja(-314.9, 'marzo de 2027', 'enero de 2027'), contratista_hoy: caja(21.4, 'febrero de 2027'), opciones: [
    {id: 'calendario', nombre: 'Calendario', datos: {dias_pago: 45}, constructora: caja(190.2, 'febrero de 2027'), contratista: caja(21.4, 'febrero de 2027'), costo: 0, por_que_no: []},
    {id: 'traspaso', nombre: 'Traspaso', datos: {semanas: 4}, constructora: caja(60.2, 'marzo de 2027'), contratista: caja(-35.7, 'marzo de 2027', 'enero de 2027'), costo: 0, por_que_no: ['el contratista queda sin caja en enero de 2027']},
    {id: 'linea', nombre: 'Línea', datos: {monto: 319}, constructora: caja(0, 'enero de 2027'), contratista: caja(21.4, 'febrero de 2027'), costo: 14.9, por_que_no: []}]};

test('entiende las preguntas de la demo', () => {
  for (const [frase, accion, dias] of [
    ['¿Cómo estamos?', 'estado'], ['Alba, ¿qué pasa si nos pagan a 75 días?', 'atraso', 75], ['y si pagan a setenta y cinco días', 'atraso', 75],
    ['¿y si la inmobiliaria paga en sesenta días?', 'atraso', 60], ['¿Y si les pagamos más tarde a los contratistas?', 'traspaso'], ['¿qué pasa con el contratista?', 'contratista'],
    ['pagarle 30 días después al contratista', 'traspaso'], ['¿y una línea de crédito?', 'linea'], ['¿y si compramos antes las terminaciones?', 'compra'],
    ['¿qué me recomiendas?', 'recomendada'], ['muéstrame las opciones', 'comparar'], ['léeme el mensaje', 'mensaje'], ['cállate', 'callar']]) {
    const r = G.entender(frase); assert.equal(r?.accion, accion, frase); if (dias) assert.equal(r.dias, dias, frase);
  }
});
test('decidir nunca se confunde con otra acción', () => {
  for (const f of ['Aprueba el calendario', 'aprobar la línea de crédito', 'rechaza todo', 'envía el mensaje', 'mándale el correo a la inmobiliaria', 'la inmobiliaria aceptó', 'firma el acuerdo', 'págale al contratista'])
    assert.equal(G.entender(f)?.accion, 'decidir', f);
});
test('lo que no calza no se adivina', () => { for (const f of ['cuéntame un chiste', 'asdf']) assert.equal(G.entender(f), null, f); });
test('los días salen de la frase', () => {
  for (const [f, n] of [['a 75 días', 75], ['noventa días', 90], ['cuarenta y cinco', 45], ['en dos meses', 60], ['una opción', null], ['nada', null]]) assert.equal(G.diasEn(f), n, f);
});
test('dice las cifras de los datos y a quién perjudica', () => {
  const t = G.estado({}, p); for (const x of ['75 días', 'enero de 2027', '315 millones', '45 días', '190 millones', 'Tú decides']) assert.ok(t.includes(x), x);
  const tr = G.opcion(p, 'traspaso'); for (const x of ['60 millones', 'contratista', 'sin caja desde enero', '36 millones', 'No la recomiendo']) assert.ok(tr.includes(x), x);
  assert.match(G.opcion(p, 'linea'), /justo a cero.*15 millones/s);
  assert.ok(!/undefined|NaN|\[object/.test([t, tr, G.comparar(p), G.contratista(p), G.mensaje(p), G.opcion(p, 'compra')].join()));
});
test('«no tiene costo» es solo para cero', () => {
  assert.deepEqual([0, .396, .5, 15, -.3, undefined].map(G.costo), ['No tiene costo financiero.', 'Cuesta menos de un millón de pesos.', 'Cuesta menos de un millón de pesos.',
    'Cuesta 15 millones de pesos.', 'Ahorra menos de un millón de pesos.', 'No tengo calculado el costo.']);
});
test('si no aceptaron, lo dice y pasa a la siguiente', () => {
  const t = G.estado({}, {...p, ronda: 1, recomendada: 'linea', opciones: p.opciones.slice(1)});
  assert.match(t, /No aceptaron/); assert.match(t, /319 millones/);
  assert.match(G.opcion({...p, ronda: 1, opciones: p.opciones.slice(1)}, 'calendario'), /no la aceptó/);
});

test('en vivo: sigue el guion del pitch, frase por frase', () => {
  for (const [dicho, marca, dias] of [
    ['Con pago a 30 días, la caja de la constructora nunca baja de 419 millones', 'grafico'], ['Hoy la inmobiliaria avisa que pagará a 75 días', 'atraso', 75], ['avisa que pagará a setenta y cinco días', 'atraso', 75],
    ['Hoy llega este correo', 'correo'], ['Bunker lo lee', 'leer'], ['Bunker recalcula: falta caja desde enero, y en marzo faltan 315 millones', 'constructora'], ['Ahora compara opciones', 'opciones'],
    ['Una es pagar más tarde a los contratistas', 'elegir_traspaso'], ['Miren los dos gráficos. La constructora se salva', 'constructora'],
    ['La constructora se salva. Pero el contratista eléctrico queda sin caja en enero', 'contratista'], ['Recomienda otra', 'recomendada'],
    ['acordar con la inmobiliaria un pago a 45 días como máximo', 'elegir_calendario'], ['El mensaje ya está escrito. El gerente lo corrige, pone su nombre y aprueba', 'decision'],
    ['propone la siguiente, una línea de crédito que cuesta 15 millones', 'elegir_linea']]) {
    const s = G.senalDe(dicho); assert.equal(s?.marca, marca, dicho); assert.equal(s.dias, dias, dicho);
  }
  for (const f of ['Buenos días a todos', 'Nadie queda sin problemas', 'Gracias']) assert.equal(G.senalDe(f), null, f);
});
test('tras rechazar, no dice que la caja alcanza', () => {
  const t = G.estado({nombre: 'X', caja: caja(419, 'julio de 2027'), sigue: p}, null);
  assert.match(t, /el atraso sigue.*75 días.*315 millones/s); assert.ok(!t.includes('alcanza'));
});
test('solo contesta si la nombran', () => {
  assert.equal(G.paraAlba('Alba, ¿qué me recomiendas?'), '¿qué me recomiendas?'); assert.equal(G.paraAlba('oye Alba cómo estamos'), 'cómo estamos');
  for (const f of ['la caja baja', 'los albañiles cobran tarde', 'Alba']) assert.equal(G.paraAlba(f), null, f);
});
test('«para» solo la calla si es la orden completa', () => {
  for (const f of ['para', 'Para ya', 'Alba, para', '¡Para!', 'cállate']) assert.equal(G.entender(f)?.accion, 'callar', f);
  for (const f of ['¿Qué opciones hay para esta obra?', '¿Cuánto falta para marzo?', '¿Qué es lo mejor para el contratista?']) assert.notEqual(G.entender(f)?.accion, 'callar', f);
  assert.notEqual(G.entender('¿Cómo quedó el mandante?')?.accion, 'decidir'); assert.equal(G.entender('manda el mensaje')?.accion, 'decidir');
});
test('tras un rechazo, si la caja cambió, pide calcular de nuevo', () => {
  const t = G.estado({nombre: 'X', caja: caja(419, 'julio de 2027'), sigue: null, cambio: 75}, null);
  assert.match(t, /la caja cambió.*75 días.*calcular de nuevo/s); assert.ok(!t.includes('alcanza'));
});

test('los labios siguen la letra', () => {
  for (const [t, i, v] of [['mamá', 0, 'PP'], ['mamá', 3, 'aa'], ['cinco', 0, 'SS'], ['caja', 0, 'KK'], ['chile', 0, 'CH'], ['chile', 1, 'CH'], ['hoy', 0, 'O'], ['año', 1, 'nn'], ['a b', 1, null], ['fin.', 3, null]]) assert.equal(G.bocaDe(t, i), v, `${t}[${i}]`);
  assert.ok(G.bocaDe('75', 0)); assert.equal(G.bocaDe('ah', 1), null);
});

test('lo que el micrófono oye en vez de «Alba»', () => {
  for (const n of ['Alma', 'alva', 'Al va', 'oye alma']) assert.equal(G.paraAlba(`${n} qué me recomiendas`), 'qué me recomiendas');
  assert.equal(G.paraAlba('alma de constructor'), null);
  assert.equal(G.paraAlba('el alma de la caja'), null);
});

test('un mes y medio no es un mes', () => {
  assert.deepEqual(G.entender('y si nos pagan a dos meses y medio'), {accion: 'atraso', dias: 75});
  assert.equal(G.diasEn('un mes y medio'), 45);
  assert.equal(G.diasEn('3 meses y medio'), 105);
  assert.equal(G.diasEn('dos meses'), 60);
});

test('preguntar por el acuerdo no reemplaza el caso', () => {
  for (const f of ['y si acordamos 45 días con la inmobiliaria', 'acordar un pago a 45 días', 'negociemos 45 días'])
    assert.equal(G.entender(f).accion, 'calendario');
  assert.deepEqual(G.entender('y si nos pagan a 75 días'), {accion: 'atraso', dias: 75});
});

test('presentar a Alba no es llamarla', () => {
  for (const f of ['Ella es Alba la analista financiera de Bunker', 'ella es Alba me sigue mientras hablo y explica la caja no decide', 'se llama Alba y cuida la caja',
    'Alba la analista financiera', 'Ella es Alba este es un edificio de 80 departamentos con pago a 30 días', 'alma de la caja', 'al va a faltar caja en enero'])
    assert.equal(G.paraAlba(f), null, f);
  for (const f of ['ella es Alba la analista financiera Alba cómo está la caja', 'Alba cómo está la caja', 'hola alma cómo está la caja']) assert.equal(G.paraAlba(f), 'cómo está la caja', f);
});

test('una cifra que no es un plazo no abre un atraso', () => {
  for (const f of ['cuánto falta en el mes 3', 'qué pasa el mes 10', 'cómo está la caja del mes 12', 'los 319 millones del peor mes', 'qué pasa con el estado de pago 10', 'son 10 uf al mes por obra'])
    assert.notEqual(G.entender(f)?.accion, 'atraso', f);
  for (const [f, n] of [['a 2 meses', 60], ['dos meses y quince días', 75], ['mes y medio', 45], ['este edificio de 80 departamentos se paga a 30 días', 30], ['el estado de pago 10 se paga a 75 días', 75]])
    assert.equal(G.diasEn(f), n, f);
});

test('acuerdo, atraso y por qué', () => {
  for (const f of ['y si acordáramos 45 días', 'y si acuerdan 45 días', 'y si pactamos 45 días', 'y si acordamos que nos pagan a 45 días']) assert.equal(G.entender(f).accion, 'calendario', f);
  for (const [f, n] of [['qué pasa si no respetan el acuerdo y pagan a 75 días', 75], ['la inmobiliaria no respetó el acuerdo nos paga a 90 días', 90], ['y si no logramos negociar y pagan a 90 días', 90], ['cambió el calendario de pago a 75 días', 75]])
    assert.deepEqual(G.entender(f), {accion: 'atraso', dias: n}, f);
  for (const f of ['por qué 45 días', 'por qué recomiendas 45 días', 'por qué no 60 días']) assert.equal(G.entender(f).accion, 'recomendada', f);
});

test('preguntas de un jurado que no pueden fallar', () => {
  for (const [f, n] of [['a 75 días en los próximos tres meses', 75], ['en dos meses más nos pagan a setenta y cinco días', 75], ['a 60 días en vez de un mes', 60], ['en ciento veinte días', 120]]) assert.equal(G.diasEn(f), n, f);
  for (const [f, a, d] of [['Alba la inmobiliaria paga a 90 días', 'atraso', 90], ['Alba la línea de crédito cuánto cuesta', 'linea'], ['Alba la caja cómo está', 'estado'], ['Alba una pregunta qué pasa si nos pagan a 90 días', 'atraso', 90],
    ['Alba cuánta caja queda en seis meses', 'estado'], ['Alba y si rompen el acuerdo y se demoran 90 días', 'atraso', 90]]) {
    const o = G.entender(G.paraAlba(f) ?? ''); assert.equal(o?.accion, a, f); if (d) assert.equal(o.dias, d, f);
  }
});

// T31, segunda revisión: en una frase puede haber más de un plazo, y otras cifras que no son plazos.
test('la cifra corregida, negada o anterior no cuenta', () => {
  for (const [f, n] of [['No son 75 días, son 60', 60], ['no son setenta y cinco días son sesenta', 60], ['a 75 días, perdón, 60 días', 60], ['a 75 días, no, a 60 días', 60], ['son 60 días, no 75 días', 60],
    ['no pagan a 75 días, pagan a 60', 60], ['en vez de 30 días nos pagan a 75', 75], ['nos pagan a 75 días en vez de 30 días', 75], ['antes pagaban a 30 días y ahora pagan a 75 días', 75],
    ['el contrato dice 30 días pero pagan a 75 días', 75], ['subieron el plazo de 30 a 75 días', 75], ['se atrasan 15 días más, o sea pagan a 45 días', 45], ['no nos pagan a dos meses, nos pagan a 75 días', 75], ['a 60 días, ¿no?', 60]])
    assert.deepEqual(G.entender(f), {accion: 'atraso', dias: n}, f);
  for (const f of ['no son 75 días', 'no quiero 75 días', 'se atrasan 15 días más']) assert.notEqual(G.entender(f)?.accion, 'atraso', f);
});
test('si quedan dos plazos distintos, pregunta en vez de adivinar', () => {
  for (const [f, ...plazos] of [['nos pagan a 60 o 75 días', 60, 75], ['pagan a 60 días o a tres meses', 60, 90], ['a 75 días no a 60 días', 75, 60], ['entre 60 y 75 días', 60, 75], ['unos pagan a 60 días y otros a 90 días', 60, 90]]) {
    assert.deepEqual(G.entender(f), {accion: 'dudar', plazos}, f); assert.equal(G.diasEn(f), null, f);
  }
  assert.match(G.FRASES.dudar([60, 75]), /60 y 75 días\. ¿A cuántos días/);
  assert.deepEqual(G.entender('pagan a 75 días, sí, 75 días'), {accion: 'atraso', dias: 75});
});
test('si dicen cuánto se atrasan, pregunta el plazo total', () => {
  for (const f of ['pagan 15 días más tarde', 'pagan con 20 días de retraso', 'un atraso de 45 días', 'se atrasan 15 días más', 'pagan con dos meses de atraso']) assert.deepEqual(G.entender(f), {accion: 'dudar', plazos: []}, f);
  assert.match(G.FRASES.dudar([]), /¿A cuántos días te van a pagar, en total\?/);
  assert.deepEqual(G.entender('pagan 45 días más tarde, o sea a 75 días'), {accion: 'atraso', dias: 75});
  for (const [f, n] of [['pagan a 75 días después del estado de pago', 75], ['pagan a 75 días después del estado de pago 10', 75], ['pagan 75 días después de la factura', 75], ['pagan a 60 días después de facturar', 60]]) assert.deepEqual(G.entender(f), {accion: 'atraso', dias: n}, f);
  assert.deepEqual(G.entender('pagan 15 días después'), {accion: 'dudar', plazos: []});
  for (const f of ['faltan 5 días para que paguen', 'llevo 20 días esperando el pago']) assert.notEqual(G.entender(f)?.accion, 'atraso', f);
});
test('entiende en letras todos los plazos hasta 199 días', () => {
  const u = ['', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve'], d = ['', '', 'veinte', 'treinta', 'cuarenta', 'cincuenta', 'sesenta', 'setenta', 'ochenta', 'noventa'];
  const diez = ['diez', 'once', 'doce', 'trece', 'catorce', 'quince', 'dieciséis', 'diecisiete', 'dieciocho', 'diecinueve'], veinti = {2: 'dós', 3: 'trés', 6: 'séis'};
  const decir = n => n < 10 ? u[n] : n < 20 ? diez[n - 10] : n % 10 === 0 ? d[n / 10] : n < 30 ? 'veinti' + (veinti[n % 10] ?? u[n % 10]) : `${d[Math.floor(n / 10)]} y ${u[n % 10]}`;
  for (let n = 2; n < 200; n++) { const t = n < 100 ? decir(n) : n === 100 ? 'cien' : `ciento ${decir(n - 100)}`; assert.equal(G.diasEn(`me pagan a ${t} días`), n, t); }
});
test('un porcentaje, un monto o la duración de la obra no son un plazo, y mirar la caja no es un atraso', () => {
  for (const f of ['pagan el 50%', 'pagan el 80 por ciento', 'me pagan 1.500 millones', 'me pagan $200', 'el plazo de la obra es de 18 meses', 'la obra dura dieciocho meses', 'pagan 8 semanas tarde', 'cómo está la caja a 30 días', 'qué significa pagar a 45 días', 'qué pasó hace 10 días'])
    assert.ok(!['atraso', 'dudar'].includes(G.entender(f)?.accion), f);
  for (const [f, n] of [['me pagan el 50% a 60 días', 60], ['nos deben 315 millones y pagan a 60 días', 60], ['el plazo de la obra cambió y nos pagan a 75 días', 75], ['cómo queda la caja si pagan a 75 días', 75]]) assert.deepEqual(G.entender(f), {accion: 'atraso', dias: n}, f);
});
