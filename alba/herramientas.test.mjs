// node --test alba/*.test.mjs    Las herramientas de la conversación, contra API de mentira.
import assert from 'node:assert/strict';
import test from 'node:test';
import {salvedades} from '../pantalla/salvedades.js';
import {buscar, costo, crear, mes, saldo, SIN_ACCESO, SIN_LECTURA} from '../pantalla/alba-herramientas.js';

const OBRAS = [{id: 'edificio-t3-constructora', nombre: 'Edificio T3', rol: 'constructora'}, {id: 'edificio-t3-contratista', nombre: 'Edificio T3', rol: 'contratista'}, {id: 'casas-sur-constructora', nombre: 'Casas del Sur', rol: 'constructora'}];
const T3 = {nombre: 'Edificio T3', mes_inicio: '2026-03-01', supuestos: [], partidas: [{id: 'materiales__terminaciones_out'}]};
const CAJA = {mes_sin_caja: null, mes_peor: 17, saldo_peor: 419.2};
const HOY = {30: CAJA, 60: {mes_sin_caja: 11, fecha_sin_caja: 'enero de 2027', mes_peor: 12, saldo_peor: -66.6}, 45: {mes_sin_caja: null, mes_peor: 12, saldo_peor: 190.2}, 75: {mes_sin_caja: 11, fecha_sin_caja: 'enero de 2027', mes_peor: 13, saldo_peor: -314.9}};
const propuesta = (dias, seguimiento = 'espera_decision') => ({agente: 'consejero', seguimiento, evento: {dias_pago: dias, dias_pactados: 30}, recomendada: 'calendario',
  sin_actuar: {sin_caja: 'enero de 2027', mes_peor: 'marzo de 2027', saldo_peor: -314.9},
  opciones: [{id: 'calendario', nombre: 'Acordar un calendario', datos: {dias_pago: 45}, constructora: {saldo_peor: 190.2, mes_peor: 'febrero de 2027'}, contratista: {sin_caja: null}, costo: 0.1, por_que_no: []},
    {id: 'traspaso', nombre: 'Pagar más tarde', datos: {semanas: 4}, constructora: {saldo_peor: 60, mes_peor: 'marzo de 2027'}, contratista: {sin_caja: 'febrero de 2027', saldo_peor: -36.4}, costo: 0, por_que_no: ['Deja sin caja al contratista']},
    {id: 'linea', nombre: 'Usar una línea de crédito', datos: {monto: 319}, constructora: {saldo_peor: 0, mes_peor: 'enero de 2027'}, contratista: {sin_caja: null}, costo: 15, por_que_no: []}]});

function armar({avisos = [], fallas = {}, resultado = 'pendiente', ...resto} = {}) {
  const llamadas = [], marcas = [], estado = {avisos};
  const pedir = async (url, cuerpo) => {
    llamadas.push([url, cuerpo]);
    for (const [parte, codigo] of Object.entries(fallas)) if (url.includes(parte)) throw Object.assign(new Error('detalle interno de otra empresa'), {codigo});
    if (url === '/c/proyectos') return OBRAS;
    if (url.endsWith('/caja')) return CAJA;
    if (url.endsWith('/diagnostico')) return {hoy: HOY[cuerpo.variables.pago_atrasado.actual]};
    if (url.includes('/avisos')) return estado.avisos;
    if (url.endsWith('/consejero') && resultado !== 'pendiente') return {resultado, aviso: null, recomendada: null};
    if (url.endsWith('/consejero')) { estado.avisos = [{id: 9, propuesta: propuesta(cuerpo.dias_pago)}]; return {resultado: 'pendiente'}; }
    return T3;
  };
  return {h: crear({pedir, API: '/c', AGENTES: '/a', obra: 'edificio-t3-constructora', senalar: m => marcas.push(m), ...resto}), llamadas, marcas};
}
const pidioConsejo = l => l.some(([u]) => u.endsWith('/consejero'));

test('meses y montos se dicen como los diría una persona', () => {
  assert.equal(mes('2026-03-01', 17), 'julio de 2027');
  assert.equal(mes('2026-03-01', 11), 'enero de 2027');
  assert.deepEqual([saldo(-314.9), saldo(419.2), saldo(-0.2), saldo(1234)], ['faltan 315 millones de pesos', 'quedan 419 millones de pesos', 'queda justo en cero', 'quedan 1.234 millones de pesos']);
});

test('ver_caja trae la cifra del servidor, redondeada', async () => {
  const {h, marcas} = armar(), r = JSON.parse(await h.ver_caja({}));
  assert.deepEqual(r.proyeccion_vigente, {situacion: 'la caja alcanza', peor_mes: 'julio de 2027', en_el_peor_mes: 'quedan 419 millones de pesos'});
  assert.deepEqual(marcas, ['aviso']);
});

test('una obra que no está en la lista no se consulta ni se confirma', async () => {
  const {h, llamadas} = armar();
  for (const obra of ['Edificio Arrayán', 'la obra de Pedro', '../avisos']) assert.equal(await h.ver_caja({obra}), SIN_ACCESO);
  assert.deepEqual([...new Set(llamadas.map(([u]) => u))], ['/c/proyectos']);
  assert.equal(buscar(OBRAS, 'casas del sur', 'edificio-t3-constructora').id, 'casas-sur-constructora');
  assert.equal(buscar(OBRAS, 'mi obra', 'edificio-t3-constructora').id, 'edificio-t3-constructora');
});

test('401, 403 y 404 dicen lo mismo; otra falla no trae cifras ni detalles', async () => {
  for (const codigo of [401, 403, 404]) assert.equal(await armar({fallas: {'/caja': codigo}}).h.ver_caja(), SIN_ACCESO);
  for (const codigo of [500, undefined]) assert.equal(await armar({fallas: {'/caja': codigo}}).h.ver_caja(), SIN_LECTURA);
});

test('si la caja alcanza, simular no guarda nada', async () => {
  const {h, llamadas} = armar(), r = JSON.parse(await h.simular_atraso({dias: 45}));
  assert.equal(r.en_el_peor_mes, 'quedan 190 millones de pesos');
  assert.equal(pidioConsejo(llamadas), false);
});

test('si falta caja, simular deja la propuesta y cuenta la salida', async () => {
  const {h, llamadas, marcas} = armar(), r = JSON.parse(await h.simular_atraso({dias: 75}));
  assert.equal(r.en_el_peor_mes, 'faltan 315 millones de pesos'); assert.equal(r.peor_mes, 'marzo de 2027');
  assert.equal(r.salida.recomendada, 'Acordar un calendario: pago a 45 días como máximo'); assert.match(r.salida.estado, /^dejé una propuesta/);
  assert.deepEqual(llamadas.find(([u]) => u.endsWith('/consejero'))[1], {dias_pago: 75, contratista: 'edificio-t3-contratista', compra_partida: 'materiales__terminaciones_out', visto: ''});
  assert.ok(marcas.includes('aviso'));
});

test('no pasa por encima de lo aprobado ni de quien está decidiendo', async () => {
  const aprobado = armar({avisos: [{id: 3, propuesta: propuesta(60, 'espera_respuesta')}]});
  assert.match(JSON.parse(await aprobado.h.simular_atraso({dias: 75})).salida, /aprobada/);
  const firmando = armar({ocupada: () => true});
  assert.match(JSON.parse(await firmando.h.simular_atraso({dias: 75})).salida, /escribiendo su decisión/);
  const igual = armar({avisos: [{id: 3, propuesta: propuesta(75)}]});
  assert.match(JSON.parse(await igual.h.simular_atraso({dias: 75})).salida.estado, /^no dejé una nueva/);
  for (const x of [aprobado, firmando, igual]) assert.equal(pidioConsejo(x.llamadas), false);
});

test('preguntar por 60 días con un anuncio de 75 da la cifra de 60, no las opciones de 75', async () => {
  const {h} = armar({resultado: 'solo_pregunta', avisos: [{id: 3, propuesta: propuesta(75)}]}), texto = await h.simular_atraso({dias: 60}), r = JSON.parse(texto);
  assert.equal(r.en_el_peor_mes, 'faltan 67 millones de pesos'); assert.equal(r.peor_mes, 'febrero de 2027');
  assert.match(r.salida, /No guardé nada.*pendiente es la de 75 días.*No hay una salida calculada para 60/);
  assert.doesNotMatch(texto, /ver_opciones|315|190/);
});

test('quien solo puede ver recibe la cifra igual', async () => {
  const r = JSON.parse(await armar({fallas: {'/consejero': 403}}).h.simular_atraso({dias: 75}));
  assert.equal(r.en_el_peor_mes, 'faltan 315 millones de pesos'); assert.match(r.salida, /no tiene permiso.*No se guardó nada/);
});

test('un plazo raro se pregunta, no se adivina', async () => {
  const {h, llamadas} = armar();
  for (const dias of [undefined, null, '', 'muchos', 0, -5, 900, 4.5]) assert.match(await h.simular_atraso({dias}), /a cuántos días/);
  assert.equal(llamadas.length, 0);
});

test('ver_opciones dice a quién perjudica cada una', async () => {
  const r = JSON.parse(await armar({avisos: [{id: 1, propuesta: propuesta(75)}]}).h.ver_opciones());
  assert.equal(r.recomendada, 'Acordar un calendario');
  assert.match(r.opciones[1].contratista, /faltan 36 millones/); assert.equal(r.opciones[1].por_que_no, 'Deja sin caja al contratista');
  assert.match(await armar().h.ver_opciones(), /No hay opciones/);
});

test('el saldo del acuerdo de pago nunca llega sin su límite, con la cifra que muestra la pantalla', async () => {
  const entero = {sin_caja: 'febrero de 2027', mes_peor: 'febrero de 2027', saldo_peor: -66.6}, con = (cambio = {}) => { const p = {...propuesta(75), ...cambio}; p.opciones[0].entero = entero; return {avisos: [{id: 1, propuesta: p}]}; };
  const LIMITE = 'hay que fijar la fecha de cada pago: si un pago llega entero en el segundo mes, podrían faltar 67 millones de pesos en febrero de 2027';
  const {h} = armar(con()), r = JSON.parse(await h.ver_opciones());
  assert.equal(r.condicion, LIMITE); assert.equal(r.opciones[0].condicion, LIMITE);   // junto a la recomendada, no solo al final
  for (const o of r.opciones.slice(1)) assert.equal(o.condicion, undefined);
  assert.equal(JSON.parse(await h.simular_atraso({dias: 75})).salida.condicion, 'hay que fijar la fecha de cada pago');   // ahí no da el saldo: corto, para oírlo
  assert.equal(JSON.parse(await h.simular_atraso({dias: 45})).condicion, LIMITE);     // «¿con 45 días quedo tranquilo?»
  assert.ok(salvedades(con().avisos[0].propuesta.opciones[0]).includes('67 millones</span> en febrero de 2027'));
  const otra = JSON.parse(await armar(con({recomendada: 'linea'})).h.ver_opciones());  // también si el acuerdo es la segunda salida
  assert.equal(otra.condicion, undefined); assert.equal(otra.si_no_aceptan.condicion, LIMITE);
  // Sin esa cifra se pide igual fijar las fechas, y no se inventa un monto.
  assert.equal(JSON.parse(await armar().h.simular_atraso({dias: 45})).condicion, 'hay que fijar la fecha de cada pago');
});

test('si no aceptan, la siguiente salida es la que sirve, no la que perjudica a otro', async () => {
  const r = JSON.parse(await armar({avisos: [{id: 1, propuesta: propuesta(75)}]}).h.ver_opciones());
  assert.deepEqual(r.si_no_aceptan, {nombre: 'Usar una línea de crédito', detalle: 'línea de hasta 319 millones de pesos', tu_caja: 'queda justo en cero en el peor mes, enero de 2027', costo: 'cuesta 15 millones de pesos'});
  const solo = propuesta(75); solo.opciones.pop();
  assert.equal(JSON.parse(await armar({avisos: [{id: 1, propuesta: solo}]}).h.ver_opciones()).si_no_aceptan, 'ninguna otra alcanza por sí sola');
});

test('dice que el mensaje está escrito solo si se ve en pantalla', async () => {
  const p = {...propuesta(75), mensaje: 'Les proponemos…'}, pide = x => armar(x).h.mostrar({vista: 'decision'});
  assert.match(await pide({avisos: [{id: 1, propuesta: p}]}), /ya está escrito en pantalla.*no se envía nada/);
  assert.match(await pide({avisos: [{id: 1, propuesta: {...p, seguimiento: 'espera_respuesta'}}]}), /mensaje aprobado está escrito.*copiarlo/);
  for (const x of [{}, {avisos: [{id: 1, propuesta: {...p, seguimiento: 'cerrado'}}]}, {avisos: [{id: 1, propuesta: p}], mensajeVisible: () => false}, {fallas: {'/avisos': 500}}])
    assert.match(await pide(x), /^La decisión.*no hay un mensaje escrito/);
});

test('ver_opciones y la alerta no repiten una propuesta vieja', async () => {
  const x = armar({avisos: [{id: 1, vigente: false, propuesta: propuesta(75)}]});
  assert.match(await x.h.ver_opciones(), /cambió/);
  assert.equal(JSON.parse(await x.h.ver_caja()).alerta, undefined);
});

test('mostrar solo acepta las vistas de la lista, y no existe forma de decidir', async () => {
  const {h, marcas, llamadas} = armar();
  for (const vista of ['aprobar', '__proto__', 'constructor', undefined]) assert.equal(await h.mostrar({vista}), 'Esa vista no existe.');
  await h.mostrar({vista: 'decision'});
  assert.deepEqual(marcas, ['decision']); assert.equal(llamadas.some(([, cuerpo]) => cuerpo), false);
  assert.deepEqual(Object.keys(h), ['ver_obras', 'ver_caja', 'simular_atraso', 'ver_opciones', 'mostrar']);
});

test('«sin costo» es solo para cero: lo que no llega a un millón también se dice', () => {
  assert.deepEqual([0, .3, .5, 14.9, -.3, -3.9, undefined].map(costo), ['sin costo financiero', 'cuesta menos de un millón de pesos', 'cuesta menos de un millón de pesos',
    'cuesta 15 millones de pesos', 'ahorra menos de un millón de pesos', 'ahorra 4 millones de pesos', 'costo sin calcular']);
});
