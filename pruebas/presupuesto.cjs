// Ejecutar desde pantalla con jsdom en NODE_PATH.
const { JSDOM } = require('jsdom');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { window: w } = new JSDOM(fs.readFileSync('presupuesto.html', 'utf8'), {
  url: 'http://localhost/presupuesto.html',
});
for (const k of ['window', 'document', 'location', 'Option', 'FormData', 'self', 'parent', 'top']) {
  global[k] = w[k];
}
const $ = (s) => document.querySelector(s);
$('dialog').showModal = function () {
  this.open = true;
};
$('dialog').close = function () {
  this.open = false;
};
const materiales =
  JSON.parse(fs.readFileSync('../backend/datos/ejemplos/constructora-piloto/edificio/materiales.json')).datos
    .materiales;
let db = { version: 0, obras: [{ id: 'edificio', nombre: 'Edificio T3', materiales, filas: [] }] };
global.fetch = async (url, o) => {
  assert.equal(url, '/v1/presupuesto');
  assert.equal(o.headers['X-Bunker-Pantalla'], '1');
  if (o.method === 'PUT') {
    const datos = JSON.parse(o.body);
    if (datos.version !== db.version) return { status: 409, ok: false };
    db = { ...datos, version: datos.version + 1 };
  }
  return { ok: true, json: () => structuredClone(db) };
};
async function registrar(campos) {
  for (const [k, v] of Object.entries(campos)) $('#formulario').elements[k].value = v;
  await $('#formulario').onsubmit({ preventDefault() {}, currentTarget: $('#formulario') });
}
(async () => {
  await import(process.cwd() + '/presupuesto.js');
  assert.match($('#panel').textContent, /6\.600\.000/);
  $('[data-material]').click();
  assert.equal($('[name=base]').value, '72000000');
  assert.equal($('[name=gasto]').value, '');
  $('[name=gasto]').value = 24600000;
  $('#campos button').click();
  assert.equal($('[name=proyeccion]').value, '98400000');
  $('#cerrar').click();
  $('#crear').click();
  await registrar({ nombre: 'Bosque <img>' });
  assert.equal(db.obras.length, 2);
  assert.equal($('#panel img'), null);
  assert.doesNotMatch($('#panel').textContent, /Porcelanato/);
  $('#agregar').click();
  await registrar({
    partida: 'Acero',
    mes: '2026-01',
    base: 1000,
    ajuste: 100,
    avance: 40,
    gasto: 550,
    pagado: 400,
    comprometido: 300,
    proyeccion: 1350,
    cantidad: 20,
    precioBase: 20,
    precioReal: 25,
  });
  assert.equal($('#error').textContent, '');
  assert.match($('#panel').textContent, /25 %/);
  assert.equal(document.querySelectorAll('svg').length, 2);
  $('[data-nuevo]').click();
  await registrar({ mes: '2026-02', proyeccion: 1200, decision: 'Renegociar <b>precio</b>' });
  assert.match($('#panel').textContent, /bajó \$150/);
  assert.equal($('#panel b'), null);
  $('#mes').value = '2026-01';
  $('#mes').dispatchEvent(new w.Event('change'));
  assert.match($('#panel').textContent, /\$250/);
  $('[data-editar]').click();
  await registrar({ pagado: 600 });
  assert.match($('#error').textContent, /pagado/);
  await registrar({ pagado: 450 });
  assert.equal(db.obras[1].filas[0].pagado, 450);
  $('[data-nuevo]').click();
  await registrar({ mes: '2026-02' });
  assert.match($('#error').textContent, /Ya existe/);
  db.version++;
  await registrar({ mes: '2026-03' });
  assert.match($('#error').textContent, /Otra sesión/);
  const { serie } = await import(process.cwd() + '/presupuesto-modelo.js');
  const f = db.obras[1].filas;
  const s = serie([...f, { ...f[0], partida: 'Madera', avance: 20 }]);
  assert.equal(s[1].avance, 30);
  assert.equal(s[1].brecha, 350);
  assert.equal(s[1].gastoPct, 50);
  console.log(
    'OK alta, consumo, dos meses, precio, reajuste, avance ponderado, gráfico, edición, duplicados, conflicto y texto seguro',
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
