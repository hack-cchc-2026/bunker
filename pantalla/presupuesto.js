import { clave, consumo, serie, validar } from './presupuesto-modelo.js';
import { graficos } from './presupuesto-graficos.js';

const $ = (id) => document.getElementById(id);
const esc = (v) =>
  String(v ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll(
    '"',
    '&quot;',
  );
const n = (v) => v.toLocaleString('es-CL', { maximumFractionDigits: 2 });
const clp = (v) => (v < 0 ? '−' : '') + '$' + n(Math.abs(Math.round(v)));
const color = (v) => v > 0 ? 'rojo' : v < 0 ? 'verde' : '';
const delta = (v) => '<span class="' + color(v) + '">' + (v > 0 ? '+' : '') + clp(v) + '</span>';
const boton = (accion, i, texto) => '<button data-' + accion + '="' + i + '">' + texto + '</button>';
const tabla = (titulos, filas) =>
  '<div class="scroll"><table><thead><tr>' + titulos.map((t) => '<th>' + t + '</th>').join('') +
  '</tr></thead><tbody>' +
  filas.map((f) => '<tr>' + f.map((c) => '<td>' + c + '</td>').join('') + '</tr>').join('') +
  '</tbody></table></div>';
const params = new URLSearchParams(location.search);
let cartera, obra, corte, consultas = [], editando;
async function api(datos) {
  const r = await fetch('/v1/presupuesto', {
    method: datos ? 'PUT' : 'GET',
    headers: { 'X-Bunker-Pantalla': '1', 'Content-Type': 'application/json' },
    body: datos ? JSON.stringify(datos) : undefined,
    cache: 'no-store',
  });
  if (!r.ok) {
    throw Error(
      r.status === 409
        ? 'Otra sesión guardó cambios. Recarga antes de volver a registrar.'
        : r.status === 422
        ? 'Revisa las cifras, el mes y las partidas repetidas.'
        : 'No se pudo acceder al presupuesto. Revisa la conexión y la sesión.',
    );
  }
  return r.json();
}
function consultar(texto) {
  return boton('consulta', consultas.push(texto) - 1, 'Consultar a Alba');
}
function materiales(lista) {
  if (!lista.length) return '';
  const filas = lista.map((m, i) => {
    const { usado, previsto, impacto } = consumo(m);
    const porcentaje = 100 * usado / m.presupuesto_total;
    return [
      esc(m.nombre),
      '<progress max="100" value="' + porcentaje + '"></progress> ' + n(porcentaje) + ' %',
      n(previsto) + ' ' + esc(m.unidad),
      n(usado) + ' ' + esc(m.unidad),
      clp(m.precio_clp),
      delta(impacto),
      boton('material', i, 'Usar en corte') + ' ' +
      consultar(
        'En ' + obra.nombre + ', ' + m.nombre + ' registra ' + n(usado) + ' ' + m.unidad +
          ' usados frente a ' + n(previsto) + ' previstos. La diferencia valorizada es ' + clp(impacto) +
          '. ¿Qué debo verificar en bodega y en obra?',
      ),
    ];
  });
  return '<article><small>EJEMPLO DE LA OBRA</small><h2>Consumo de materiales</h2><p>Consumo según avance frente a despachos menos existencias. La diferencia se valoriza a precio de referencia y se investiga por separado del presupuesto.</p>' +
    tabla([
      'Material',
      'Utilizado del total',
      'Previsto',
      'Usado',
      'Precio unitario',
      'Diferencia',
      'Revisión',
    ], filas) + '</article>';
}
function detalle(c, historial) {
  const tarjeta = (titulo, v, nota, tono = '') =>
    '<div><span>' + titulo + '</span><strong class="' + tono + '">' + clp(v) + '</strong><span>' + nota +
    '</span></div>';
  const filas = c.datos.map((
    f,
    i,
  ) => [
    esc(f.partida),
    f.mes,
    n(f.avance) + ' %',
    clp(f.base),
    clp(f.ajuste),
    clp(f.vigente),
    clp(f.gasto),
    clp(f.proyeccion),
    delta(f.brecha),
    boton('editar', i, 'Editar') + ' ' + boton('nuevo', i, 'Otro mes'),
  ]);
  const compras = c.datos.filter((f) => f.cantidad).map(
    (f) => [
      esc(f.partida),
      n(f.cantidad),
      clp(f.precioBase),
      clp(f.precioReal),
      '<span class="' + color(f.diferencia) + '">' + n(100 * (f.precioReal / f.precioBase - 1)) + ' %</span>',
      delta(f.diferencia),
    ],
  );
  return '<div class="tarjetas">' +
    tarjeta('Presupuesto vigente', c.vigente, 'Original ' + clp(c.base) + ' · Reajustes ' + clp(c.ajuste)) +
    tarjeta('Gasto acumulado', c.gasto, 'Pagado ' + clp(c.pagado)) +
    tarjeta('Costo al término', c.proyeccion, 'Proyección ingresada por partida') +
    tarjeta(
      'Brecha proyectada',
      c.brecha,
      c.brecha > 0
        ? 'Sobre el presupuesto vigente'
        : c.brecha < 0
        ? 'Bajo el presupuesto vigente'
        : 'En presupuesto',
      color(c.brecha),
    ) + '</div>' +
    graficos(historial.filter((f) => f.mes <= c.mes)) +
    '<article><h2>Partidas</h2><p>Último corte de cada partida hasta el mes seleccionado. El avance se pondera por presupuesto vigente. Rojo indica sobrecosto proyectado.</p>' +
    tabla([
      'Partida',
      'Corte',
      'Avance',
      'Original',
      'Reajuste',
      'Vigente',
      'Gasto',
      'Proyección',
      'Brecha',
      'Registro',
    ], filas) +
    '<h3>Decisiones y seguimiento</h3>' +
    c.datos.map((f, i) =>
      '<details><summary>' + esc(f.partida) + ' · ' + delta(f.brecha) + '</summary><p>Pagado ' +
      clp(f.pagado) + ' · Por pagar ' + clp(f.gasto - f.pagado) + ' · Comprometido sin facturar ' +
      clp(f.comprometido) + '</p><p>' + esc(f.decision || 'Sin decisión registrada.') + '</p>' +
      boton('editar', i, 'Anotar decisión') + ' ' +
      consultar(
        'Revisa el corte ' + f.mes + ' de ' + obra.nombre + ', partida ' + f.partida +
          '. Presupuesto vigente ' + clp(f.vigente) + ', gasto ' + clp(f.gasto) + ', avance ' + n(f.avance) +
          ' %, proyección ' + clp(f.proyeccion) + ', brecha ' + clp(f.brecha) +
          '. ¿Qué medidas recomiendas con estas cifras?',
      ) + '</details>'
    ).join('') + '</article>' +
    '<article><h2>Compras por partida</h2><p>Impacto del precio sobre la cantidad comprada. Ya puede estar incluido en el gasto.</p>' +
    (compras.length
      ? tabla(['Partida', 'Cantidad', 'Precio previsto', 'Precio real', 'Variación', 'Impacto'], compras)
      : 'Registra cantidad y precios unitarios en el corte para comparar.') +
    '</article>' +
    '<div class="tarjetas">' + tarjeta('Pagado', c.pagado, 'Incluido en el gasto') +
    tarjeta('Por pagar', c.gasto - c.pagado, 'Gasto pendiente de pago') +
    tarjeta('Comprometido', c.comprometido, 'Aún sin facturar') +
    tarjeta(
      'Saldo disponible',
      c.vigente - c.gasto - c.comprometido,
      'Vigente menos gasto y compromisos',
      color(c.gasto + c.comprometido - c.vigente),
    ) + '</div>';
}
function mostrar(id, mes) {
  consultas = [];
  obra = cartera.obras.find((o) => o.id === id);
  $('crear').disabled = false;
  $('agregar').disabled = !obra;
  $('obra').replaceChildren(...cartera.obras.map((o) => new Option(o.nombre, o.id)));
  if (!obra) $('obra').prepend(new Option('Selecciona una obra', ''));
  $('obra').value = obra?.id || '';
  $('estado').textContent = obra
    ? 'Cortes ingresados en esta vista · Valores acumulados en pesos chilenos.'
    : 'Crea el presupuesto de ' + (params.get('nombre') || 'una obra') + ' o selecciona otra obra.';
  if (!obra) {
    $('panel').innerHTML = '';
    return;
  }
  const historial = serie(obra.filas);
  corte = historial.find((c) => c.mes === mes) || historial.at(-1);
  $('panel').innerHTML =
    (corte
      ? '<div class="linea"><h2>' + esc(obra.nombre) + '</h2><label>Hasta <select id="mes">' +
        historial.map((c) => '<option>' + c.mes + '</option>').join('') + '</select></label></div>' +
        detalle(corte, historial) +
        '<article><h2>Cómo cambió la brecha</h2><p>Una reducción puede deberse a un reajuste o a cambios en las partidas. No implica por sí sola un ahorro.</p>' +
        tabla(
          ['Mes', 'Vigente', 'Costo proyectado', 'Brecha', 'Cambio mensual'],
          historial.map((
            c,
            i,
          ) => [
            c.mes,
            clp(c.vigente),
            clp(c.proyeccion),
            delta(c.brecha),
            i ? delta(c.brecha - historial[i - 1].brecha) : '—',
          ]),
        ) + '</article>'
      : '<article><h2>Registra la primera partida</h2><p>Ingresa el presupuesto original, el avance y los costos de un mes. Con el segundo corte podrás comparar la evolución.</p><button data-primero>Registrar corte</button></article>') +
    materiales(obra.materiales);
  if (corte) {
    $('mes').value = corte.mes;
    $('mes').onchange = (e) => mostrar(obra.id, e.target.value);
  }
}
const campos = {
  base: 'Presupuesto original',
  ajuste: 'Reajuste acumulado (+/−)',
  avance: 'Avance físico (%)',
  proyeccion: 'Costo final proyectado',
  gasto: 'Gasto acumulado',
  pagado: 'Ya pagado',
  comprometido: 'Compromisos sin facturar',
  cantidad: 'Cantidad comprada',
  precioBase: 'Precio unitario previsto',
  precioReal: 'Precio medio de compra',
};
function abrir(tipo, f = {}) {
  editando = tipo;
  $('titulo').textContent = tipo === 'obra'
    ? 'Nueva obra presupuestaria'
    : tipo === 'editar'
    ? 'Editar corte'
    : 'Registrar corte';
  const fija = tipo === 'editar';
  $('campos').innerHTML = tipo === 'obra'
    ? '<p>El alta crea una ficha para este control presupuestario.</p><label>Nombre de la obra<input name="nombre" maxlength="120" required value="' +
      esc(params.get('nombre') && !obra ? params.get('nombre') : '') + '"></label>'
    : '<p>Ingresa totales acumulados al cierre del mes. Incluye el gasto y los compromisos en la proyección. Para omitir compras, deja sus valores en cero.</p><div class="campos">' +
      '<label>Partida<input name="partida" maxlength="120" required ' + (f.partida ? 'readonly' : '') +
      ' value="' + esc(f.partida) + '"></label>' +
      '<label>Mes<input name="mes" type="month" required ' + (fija ? 'readonly' : '') + ' value="' +
      (fija ? f.mes : '') + '"></label>' +
      Object.entries(campos).map(([k, t]) =>
        '<label>' + t + '<input required name="' + k + '" type="number" step="any" ' +
        (k === 'ajuste' ? '' : 'min="0" ') + (k === 'avance' ? 'max="100" ' : '') + 'value="' +
        (f[k] ?? (['base', 'gasto', 'avance', 'proyeccion'].includes(k) ? '' : 0)) + '"></label>'
      ).join('') +
      '</div><label>Decisión o medida de seguimiento<textarea name="decision" maxlength="500">' +
      esc(fija ? f.decision : '') + '</textarea></label>';
  $('error').textContent = '';
  if (tipo !== 'obra') {
    const estimar = document.createElement('button');
    estimar.type = 'button';
    estimar.textContent = 'Estimar costo final según avance';
    const nota = document.createElement('p');
    nota.textContent =
      'Estimación lineal opcional. Divide el gasto por la fracción ejecutada y cubre como mínimo lo ya comprometido.';
    estimar.onclick = () => {
      const v = $('formulario').elements;
      const avance = v.avance.valueAsNumber,
        gasto = v.gasto.valueAsNumber,
        pendiente = v.comprometido.valueAsNumber;
      if (!(avance > 0 && avance <= 100 && gasto >= 0 && pendiente >= 0)) {
        $('error').textContent = 'Ingresa avance mayor que cero, gasto y compromisos para estimar.';
        return;
      }
      $('error').textContent = '';
      v.proyeccion.value = Math.ceil(Math.max(gasto * 100 / avance, gasto + pendiente));
      v.proyeccion.focus();
    };
    $('campos').append(estimar, nota);
  }
  $('editor').showModal();
}
$('formulario').onsubmit = async (e) => {
  e.preventDefault();
  const datos = Object.fromEntries(new FormData(e.currentTarget));
  const copia = structuredClone(cartera);
  let id = obra?.id;
  $('guardar').disabled = true;
  try {
    if (editando === 'obra') {
      const nombre = datos.nombre.trim();
      if (!nombre || copia.obras.some((o) => clave(o.nombre) === clave(nombre))) {
        throw Error('Usa un nombre de obra nuevo.');
      }
      id =
        (!obra && nombre === params.get('nombre') && /^[a-zA-Z0-9_-]{1,64}$/.test(params.get('obra') || ''))
          ? params.get('obra')
          : 'obra-' + crypto.getRandomValues(new Uint32Array(3)).join('-');
      copia.obras.push({ id, nombre, filas: [], materiales: [] });
    } else {
      datos.partida = datos.partida.trim();
      for (const k of Object.keys(campos)) datos[k] = Number(datos[k]);
      const problema = validar(datos);
      if (problema) throw Error(problema);
      const filas = copia.obras.find((o) => o.id === id).filas;
      const i = filas.findIndex((f) => f.mes === datos.mes && clave(f.partida) === clave(datos.partida));
      if (i >= 0 && editando !== 'editar') {
        throw Error('Ya existe ese corte. Selecciona el mes y usa Editar.');
      }
      if (i < 0) filas.push(datos);
      else filas[i] = datos;
    }
    cartera = await api(copia);
    mostrar(id, datos.mes);
    $('editor').close();
    $('estado').textContent = 'Guardado · ' + obra.nombre + ' · Pesos chilenos';
  } catch (error) {
    $('error').textContent = error.message;
  } finally {
    $('guardar').disabled = false;
  }
};
$('cerrar').onclick = () => $('editor').close();
$('crear').onclick = () => abrir('obra');
$('agregar').onclick = () => abrir('nuevo');
$('obra').onchange = (e) => mostrar(e.target.value);
$('panel').onclick = (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  const d = b.dataset;
  if ('material' in d) {
    const m = obra.materiales[d.material];
    const previo = corte?.datos.find((f) => clave(f.partida) === clave(m.nombre));
    abrir(
      'nuevo',
      previo ||
        {
          partida: m.nombre,
          base: m.presupuesto_total * m.precio_clp,
          avance: m.avance * 100,
          precioBase: m.precio_clp,
        },
    );
    if (!previo) {
      $('campos').querySelector('p').textContent = 'Referencia de ejemplo: ' + n(m.presupuesto_total) + ' ' +
        m.unidad + ' a ' + clp(m.precio_clp) +
        ' por unidad. Confirma los valores y completa el gasto y la proyección. Indica la cantidad comprada solo si conoces el precio real.';
    }
  }
  if ('primero' in d) abrir('nuevo');
  if ('editar' in d) abrir('editar', corte.datos[d.editar]);
  if ('nuevo' in d) abrir('nuevo', corte.datos[d.nuevo]);
  if ('consulta' in d) {
    const texto = consultas[d.consulta];
    if (self !== top) parent.postMessage({ consultaPresupuesto: texto }, location.origin);
    else window.prompt('Copia esta consulta en Alba', texto);
  }
};
window.addEventListener('message', (e) => {
  if (e.origin === location.origin && e.source === parent && e.data?.presupuestoError) {
    $('estado').textContent = 'Revisa el borrador abierto en Alba antes de agregar una consulta.';
  }
});
$('crear').disabled = $('agregar').disabled = true;
try {
  cartera = await api();
  if (cartera.obras.some((o) => o.materiales.length)) {
    $('ambito').textContent = 'Demo compartida · Usa solo datos de prueba.';
  }
  mostrar(params.get('obra') || cartera.obras[0]?.id);
} catch (error) {
  $('estado').textContent = error.message;
}
