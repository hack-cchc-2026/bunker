import assert from 'node:assert/strict';
import test from 'node:test';
import {AVISO_MENSUAL, salvedades} from '../pantalla/salvedades.js';

const bien = {sin_caja: null}, plan = {id: 'calendario', constructora: bien};
test('el plan de pago dice cuánto puede faltar si los pagos llegan enteros, y muestra la nota legal', () => {
  const t = salvedades({...plan, nota: 'La ley da 30 días.', entero: {saldo_peor: -67.2, mes_peor: 'febrero de 2027', sin_caja: 'enero de 2027'}});
  for (const x of [AVISO_MENSUAL, 'entero en el segundo', 'podrían faltar', '$67 millones', 'febrero de 2027', 'La ley da 30 días.', 'No es asesoría legal.']) assert.ok(t.includes(x), x);
});
test('si la caja alcanza igual, no asusta; y un caso antiguo, sin la cifra, no la inventa', () => {
  assert.match(salvedades({...plan, entero: {saldo_peor: 21, mes_peor: 'mayo de 2027', sin_caja: null}}), /alcanza igual/);
  const t = salvedades(plan); assert.ok(t.includes(AVISO_MENSUAL) && !t.includes('faltar') && !t.includes('undefined'));
});
test('cada aviso sale solo cuando corresponde, y la nota no puede traer HTML', () => {
  assert.equal(salvedades({id: 'linea', constructora: bien, nota: null}), '');
  assert.equal(salvedades(undefined), '');
  const t = salvedades({id: 'traspaso', constructora: bien, nota: '<img src=x>'});
  assert.ok(!t.includes(AVISO_MENSUAL) && !t.includes('<img') && t.includes('&lt;img'));
});
