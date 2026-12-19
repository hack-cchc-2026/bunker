import test from 'node:test';
import assert from 'node:assert/strict';
import * as G from '../pantalla/alba-guion.js';

const caja = (saldo_peor, mes_peor, sin_caja = null) => ({saldo_peor, mes_peor, sin_caja});
const p = {seguimiento: 'espera_decision', ronda: 0, recomendada: 'calendario', mensaje: 'Hola.', evento: {dias_pago: 75, dias_pactados: 30},
  sin_actuar: caja(-314.9, 'marzo de 2027', 'enero de 2027'), contratista_hoy: caja(21.4, 'febrero de 2027'), opciones: [
    {id: 'calendario', nombre: 'Calendario', datos: {dias_pago: 45}, constructora: caja(190.2, 'febrero de 2027'), contratista: caja(21.4, 'febrero de 2027'), costo: 0, por_que_no: []},
    {id: 'traspaso', nombre: 'Traspaso', datos: {semanas: 4}, constructora: caja(60.2, 'marzo de 2027'), contratista: caja(-35.7, 'marzo de 2027', 'enero de 2027'), costo: 0, por_que_no: ['el contratista queda sin caja en enero de 2027']},
    {id: 'linea', nombre: 'Línea', datos: {monto: 323}, constructora: caja(0, 'enero de 2027'), contratista: caja(21.4, 'febrero de 2027'), costo: 28.8, por_que_no: []}]};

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
  assert.match(G.opcion(p, 'linea'), /justo a cero.*29 millones/s);
  assert.ok(!/undefined|NaN|\[object/.test([t, tr, G.comparar(p), G.contratista(p), G.mensaje(p), G.opcion(p, 'compra')].join()));
});
test('si no aceptaron, lo dice y pasa a la siguiente', () => {
  const t = G.estado({}, {...p, ronda: 1, recomendada: 'linea', opciones: p.opciones.slice(1)});
  assert.match(t, /No aceptaron/); assert.match(t, /323 millones/);
  assert.match(G.opcion({...p, ronda: 1, opciones: p.opciones.slice(1)}, 'calendario'), /no la aceptó/);
});
