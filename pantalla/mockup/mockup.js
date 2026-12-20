// Mockup navegable. Las cifras vienen de datos.js (motor, agentes y datos/); aquí solo se muestran. Nada se guarda ni se envía.
import D from './datos.js';

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const n = (x, d = 0) => x.toLocaleString('es-CL', {minimumFractionDigits: d, maximumFractionDigits: d});
const mm = (x) => `${x < 0 ? '−' : ''}$${n(Math.abs(x) / 1e6, 1)} millones`;
const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const mes = (f) => `${MES[+f.slice(5, 7) - 1]} ${f.slice(0, 4)}`;
const dia = (f) => f.slice(0, 10).split('-').reverse().join('-');

const TRAZO = {
  inicio: 'M3 11l9-8 9 8M5 9.5V21h14V9.5M10 21v-6h4v6', obras: 'M4 21V8l8-5 8 5v13M2 21h20M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01M8 13h.01M16 13h.01',
  global: 'M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18', agentes: 'M6 8h12v11H6zM12 8V4M9 4h6M10 13h.01M14 13h.01M3 12v4M21 12v4',
  integraciones: 'M9 3v5M15 3v5M6 8h12v4a6 6 0 01-12 0zM12 18v4', caja: 'M3 6h18v12H3zM12 9.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5M6 12h.01M18 12h.01', financiamiento: 'M4 10h16M12 3l9 5H3zM6 10v8M10 10v8M14 10v8M18 10v8M3 21h18',
  contratos: 'M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5', materiales: 'M3 8l9-5 9 5v9l-9 5-9-5zM3 8l9 5 9-5M12 13v9', planificacion: 'M4 5h16v16H4zM4 10h16M8 3v4M16 3v4M8 14h5M11 17h5',
  supervisor: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4', orquestador: 'M12 8a3 3 0 100 .01M5 16a2.5 2.5 0 100 .01M19 16a2.5 2.5 0 100 .01M10 10.5l-3 4M14 10.5l3 4', buzon: 'M3 6h18v13H3zM3 7l9 7 9-7',
  notificaciones: 'M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4', alba: 'M4 5h16v11H10l-5 4v-4H4zM8 10h8M8 13h5', flecha: 'M9 5l7 7-7 7', si: 'M5 12l5 5 9-10', candado: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 017 0v3',
};
const ico = (k) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${TRAZO[k]}"/></svg>`;

// --- obras
const OBRAS = {
  edificio: {color: 'rojo', luz: 'Falta caja'},
  'mall-poniente': {color: 'amarillo', luz: 'Por revisar'},
  'edificio-norte': {color: 'verde', luz: 'Al día'},
};
for (const [id, o] of Object.entries(OBRAS)) Object.assign(o, D.obras[id], {id});
const SEV = {critica: 0, media: 1, baja: 2};
const PLAZO = {critica: 'Actuar a la brevedad', media: 'Durante el día', baja: 'Durante la semana'};
const ETAPA = [['T1', 'Antes'], ['T2', 'Durante'], ['T3', 'Después']];
const decisiones = {};

// Qué noticia se muestra y qué escenario ya calculado del modelo la acompaña
const NOTICIAS = [
  {id: 'tpm', v: '4,75 %', corto: 'TPM', titulo: 'El Banco Central subió la tasa a 4,75 %', ef: 'Encarece la línea del banco', baja: 'Estaba en 4,5 % hasta el 15 de diciembre. Edificio T3 evalúa usar la línea del banco y factoring para cubrir su falta de caja.', obras: ['edificio'], ir: 'caja'},
  {id: 'materiales', v: '+5 %', corto: 'Materiales, anual', titulo: 'Los materiales suben más que la UF', ef: '1 punto más que la UF', baja: 'Subieron 5 % y la UF 4 %. Un contrato reajustado por UF deja sin cubrir cerca de 1 punto.', obras: ['edificio', 'mall-poniente', 'edificio-norte'], ir: 'desviaciones'},
  {id: 'conflictos', v: 'US$ 89,66', corto: 'Petróleo Brent', titulo: 'El petróleo sube por la tensión en Ormuz', ef: 'Encarece diésel y fletes', baja: 'Brent al 17 de diciembre. Sube el diésel, el asfalto, los plásticos y los fletes.', obras: ['edificio', 'mall-poniente', 'edificio-norte'], ir: 'caja', caso: 'guerra_petroleo'},
  {id: 'ceec', v: '31-12-2026', corto: 'Crédito CEEC', titulo: 'El crédito tributario a constructoras termina este mes', ef: 'Prórroga sin confirmar', baja: 'Hay una prórroga propuesta, todavía sin confirmar. Afecta a viviendas con subsidio.', obras: [], ir: 'etapa'},
  {id: 'uf', v: '$41.574', corto: 'UF', titulo: 'UF al 18 de diciembre', ef: 'Protege contratos en UF', baja: 'Protege si el contrato está en UF, pero no cubre alzas mayores a la inflación.', obras: []},
  {id: 'dolar', v: '$1.012,7', corto: 'Dólar', titulo: 'Dólar al 18 de diciembre', ef: 'Encarece lo importado', baja: 'Sube los materiales importados y la maquinaria.', obras: ['edificio'], ir: 'caja', caso: 'aranceles'},
  {id: 'ipc', v: '4,8 %', corto: 'Inflación, 12 meses', titulo: 'La inflación llegó a 4,8 % en 12 meses', ef: 'Sube costos en pesos', baja: 'Dato de noviembre de 2026. Sube los costos que se pagan en pesos.', obras: []},
  {id: 'remuneraciones', v: '+11,1 %', corto: 'Sueldos, anual', titulo: 'Los sueldos de la construcción suben 11,1 %', ef: 'Encarece mano de obra', baja: 'Dato corregido de abril de 2026; sin corregir, 6,7 %. Sube la mano de obra y los subcontratos.', obras: []},
  {id: 'credito_inmobiliarias', v: '90 %', corto: 'Crédito', titulo: 'La mayoría de los bancos no cambió sus condiciones para constructoras', ef: 'Sin cambios', baja: 'Tercer trimestre de 2026. Un 30 % fue más flexible con las inmobiliarias.', obras: []},
];
const noticia = (id) => NOTICIAS.find((x) => x.id === id);
const matCifra = D.macro.cifras.find((c) => c.id === 'materiales_vs_uf');
const detalle = (id) => id === 'materiales' ? {fuente: D.macro.informes[matCifra.hoy.informe].url, nombreFuente: `Cámara Chilena de la Construcción, página ${matCifra.hoy.pagina}`, inmobiliaria: 'Casi nulo a suma alzada, salvo que la constructora falle', constructora: 'Se come su margen: el precio está cerrado', contratista: 'Se come su margen si también cerró precio'} : D.variables[id];

// --- agentes: lo mismo que hace cada servicio de backend/
const AG = {
  caja: {n: 'Caja', g: 0, que: 'Dice cuándo faltará caja, cuánto y qué salida conviene.', lee: 'Caja, plazos de pago y contratista', propone: 'Una salida para cubrir la falta'},
  financiamiento: {n: 'Financiamiento', g: 0, que: 'Compara caja propia, línea del banco y factoring.', lee: 'Caja, línea del banco y cotización de factoring', propone: 'La combinación que menos cuesta'},
  contratos: {n: 'Contratos', g: 0, que: 'Revisa pagos, retenciones y plazos contra el contrato.', lee: 'Condiciones del contrato y estados de pago', propone: 'Cobrar, corregir o confirmar un dato'},
  materiales: {n: 'Materiales', g: 0, que: 'Detecta material de más y material por acabarse.', lee: 'Despachos, bodega y avance', propone: 'Contar, reponer o revisar'},
  planificacion: {n: 'Planificación', g: 0, que: 'Calcula los días de atraso de cada partida.', lee: 'Programa y avance de la obra', propone: 'Cómo recuperar los días'},
  orquestador: {n: 'Orquestador', g: 1, que: 'Corre a los agentes, suma sus efectos en la caja y ordena por prioridad.', lee: 'Lo que encontraron los agentes', propone: 'Vigilar, avisar o escalar'},
  supervisor: {n: 'Supervisor', g: 1, que: 'Compara cada dato con una segunda fuente, sin ver qué concluyó el agente.', lee: 'Solo la evidencia y su segunda fuente', propone: 'Marcar lo que no calza'},
  buzon: {n: 'Buzón', g: 1, que: 'Lee en un correo a cuántos días pagarán. Si hay duda, no adivina.', lee: 'El correo que le llega', propone: 'Pedir una revisión de la obra', guarda: 'Solo los días de pago avisados'},
  notificaciones: {n: 'Notificaciones', g: 1, que: 'Deja borradores para el cargo que decide y sube lo que nadie resolvió a tiempo.', lee: 'Los avisos ya revisados', propone: 'A quién avisar y con qué urgencia', redacta: true, guarda: 'La decisión y quién la tomó'},
  alba: {n: 'Alba', g: 2, que: 'Conversa con el gerente, explica y pide confirmar.', lee: 'Avisos, semáforo y documentos citables', propone: 'Comparar salidas con otro supuesto', redacta: true, guarda: 'Tu decisión, solo si la confirmas'},
};
const pausados = new Set(), sinObra = new Set();

const APPS = [
  {id: 'gmail', n: 'Gmail', l: 'G', c: '#b3361e', g: 0, on: true, que: 'Correos de la inmobiliaria con cambios en los pagos.', lee: 'Solo la casilla que elijas', ag: ['buzon']},
  {id: 'sheets', n: 'Google Sheets', l: 'S', c: '#1a7a43', g: 0, on: true, que: 'Planilla de caja, presupuesto y avance.', lee: 'Solo las planillas que elijas', ag: ['caja', 'financiamiento', 'planificacion']},
  {id: 'iconstruye', n: 'iConstruye', l: 'iC', c: '#0052a3', g: 1, que: 'Compras, contratos y facturas.', lee: 'Órdenes de compra y contratos', ag: ['contratos', 'materiales']},
  {id: 'procore', n: 'Procore', l: 'P', c: '#9a4a00', g: 1, que: 'Programa, avance y documentos de la obra.', lee: 'Programa y avance', ag: ['planificacion', 'contratos']},
  {id: 'calidad', n: 'Calidad Cloud', l: 'CC', c: '#17697a', g: 1, que: 'Inspecciones y control de calidad.', lee: 'Inspecciones y observaciones', ag: ['planificacion']},
  {id: 'bodega', n: 'Bodega Mobile', l: 'BM', c: '#6a4c93', g: 1, que: 'Entradas, salidas y stock de bodega.', lee: 'Movimientos y conteos', ag: ['materiales']},
  {id: 'buk', n: 'Buk', l: 'B', c: '#2f3846', g: 1, que: 'Costo mensual de remuneraciones.', lee: 'Totales por obra, sin datos de personas', ag: ['caja']},
];

const MENU = [['', 'Inicio', 'inicio'], ['obras', 'Obras', 'obras'], ['global', 'Global', 'global'], ['agentes', 'Agentes', 'agentes'], ['integraciones', 'Integraciones', 'integraciones']];
const TABS = [['etapa', 'Etapa'], ['caja', 'Caja'], ['riesgos', 'Riesgos'], ['planificacion', 'Planificación'], ['desviaciones', 'Desviaciones']];
const avisosDe = (o) => [...o.avisos].sort((a, b) => SEV[a.severidad] - SEV[b.severidad] || (b.impacto_clp || 0) - (a.impacto_clp || 0));
const abiertos = (o) => o.avisos.filter((a) => !decisiones[o.id + a.id]).length;
const enJuego = (a) => a.agente === 'financiamiento' ? 'de costo' : 'en juego';
const luz = (o) => `<span class="luz ${o.color}">${o.luz}</span>`;
const tramo = () => `<div class="tramo">${ETAPA.map(([t, nom], i) => `<span class="${['ya', 'hoy', ''][i]}"><i></i>${t} ${nom}</span>`).join('')}</div>`;

// --- vistas
let filtro = 'todas';
function filaAviso(o, a) {
  return `<li><a class="${a.severidad}" href="#/obras/${o.id}/riesgos/${encodeURIComponent(a.id)}"><span class="sello">${ico(a.agente)}</span><span><strong>${esc(a.titulo)}</strong><small>${o.nombre}. ${PLAZO[a.severidad]}. Decide: ${esc(a.decide)}</small></span><span class="monto">${a.impacto_clp ? `${mm(a.impacto_clp)} <small>${enJuego(a)}</small>` : ''}</span><span class="flecha">${ico('flecha')}</span></a></li>`;
}
const filaNoticia = (x) => `<li><a class="noti" href="#/global/${x.id}"><span class="sello">${ico('global')}</span><span><strong>${x.titulo}</strong><small>Economía. ${x.obras.length ? `Toca a ${x.obras.length === 3 ? 'tus tres obras' : x.obras.map((k) => OBRAS[k].nombre).join(' y ')}` : 'Para saber'}</small></span><span class="monto">${x.v}</span><span class="flecha">${ico('flecha')}</span></a></li>`;
function listaAlertas() {
  const deObra = Object.values(OBRAS).flatMap((o) => avisosDe(o).map((a) => ({a, o}))).filter(({a, o}) => !decisiones[o.id + a.id]).sort((x, y) => SEV[x.a.severidad] - SEV[y.a.severidad] || (y.a.impacto_clp || 0) - (x.a.impacto_clp || 0));
  const macro = NOTICIAS.slice(0, 4);
  const fila = ({a, o}) => filaAviso(o, a);
  if (filtro === 'obras') return deObra.map(fila).join('');
  if (filtro === 'economia') return macro.map(filaNoticia).join('');
  return deObra.slice(0, 2).map(fila).join('') + macro.slice(0, 1).map(filaNoticia).join('') + deObra.slice(2, 5).map(fila).join('') + macro.slice(1, 3).map(filaNoticia).join('');
}
function inicio() {
  const m = OBRAS.edificio.meta, dec = decisiones['edificiocaja/falta'], lista = dec !== 'Aprobado';
  return `<section class="portada"><div><h1>${lista ? 'A Edificio T3 le faltará caja desde enero' : 'Ya decidiste sobre Edificio T3'}</h1><p>${lista ? `La inmobiliaria avisó que pagará a 75 días, no a 30. En marzo de 2027 faltarían ${mm(-m.peor_saldo_clp)}.` : 'Falta la respuesta de la inmobiliaria. La caja no cambia hasta que acepte.'}</p></div><a class="boton" href="#/obras/edificio/caja">Ver la caja y las salidas</a></section>
  <section class="macro" aria-label="Economía">${['tpm', 'materiales', 'conflictos', 'uf', 'dolar', 'ipc'].map(noticia).map((x) => `<a href="#/global/${x.id}"><span>${x.corto}</span><b class="num">${x.v}</b><span class="ef">${x.ef}</span></a>`).join('')}</section>
  <div class="dos"><section class="hoja"><div class="barra"><h2>Alertas</h2><div class="filtro" role="group" aria-label="Filtrar alertas">${[['todas', 'Principales'], ['obras', 'Obras'], ['economia', 'Economía']].map(([k, t]) => `<button data-filtro="${k}" aria-pressed="${k === filtro}">${t}</button>`).join('')}</div></div><ul class="alertas">${listaAlertas()}</ul></section>
  <section class="hoja"><h2>Tus obras</h2><div>${Object.values(OBRAS).map((o) => `<a class="obra-f" href="#/obras/${o.id}"><span><b>${o.nombre}</b>${luz(o)}</span><small>${ETAPA[1].join(' ')}. ${abiertos(o) ? `${abiertos(o)} ${abiertos(o) === 1 ? 'alerta' : 'alertas'}` : 'Sin alertas'}</small></a>`).join('')}</div></section></div>`;
}

function obras() {
  return `<div class="cabeza"><div><h1>Obras</h1><p>Primero, la que necesita una decisión.</p></div></div><div class="obras">${Object.values(OBRAS).map((o) => `<a class="hoja" href="#/obras/${o.id}"><div class="fila"><h2>${o.nombre}</h2>${luz(o)}</div><div><small>Caja en el peor mes (${mes(o.meta.peor_mes)})</small><span class="gordo num ${o.meta.peor_saldo_clp < 0 ? 'rojo-t' : ''}">${mm(o.meta.peor_saldo_clp)}</span></div>${tramo()}<small>${o.tipo === 'mall' ? 'Mall' : 'Vivienda'}. ${abiertos(o) ? `${abiertos(o)} ${abiertos(o) === 1 ? 'alerta abierta' : 'alertas abiertas'}` : 'Sin alertas abiertas'}</small></a>`).join('')}</div>`;
}

function obra(id, tab = 'etapa', aviso) {
  const o = OBRAS[id];
  if (!o) return noHay();
  const cuerpo = {etapa, caja, riesgos, planificacion, desviaciones}[tab] || etapa;
  return `<a class="volver" href="#/obras">← Obras</a><div class="cabeza"><div><h1>${o.nombre}</h1><p>${o.tipo === 'mall' ? 'Mall' : 'Vivienda'}. Datos al ${dia(o.contrato.fecha)}</p></div>${luz(o)}</div>
  <nav class="pestanas" style="display:flex" aria-label="${o.nombre}">${TABS.map(([k, t]) => `<a href="#/obras/${id}/${k}" ${k === tab ? 'aria-current="page"' : ''}>${t}${k === 'riesgos' && abiertos(o) ? ` (${abiertos(o)})` : ''}</a>`).join('')}</nav>${cuerpo(o, aviso)}`;
}
const dl = (f) => `<dl>${f.map(([a, b]) => `<div><dt>${a}</dt><dd class="num">${b}</dd></div>`).join('')}</dl>`;
function etapa(o) {
  const c = o.contrato.condiciones, ret = o.contrato.estados_de_pago.reduce((s, e) => s + e.retenido_clp, 0), ep = o.contrato.estados_de_pago.find((e) => e.id === 'ep-10');
  const fin = o.id === 'edificio';
  return `<div class="etapas"><section class="hoja etapa"><header><b>T1</b><span class="etq">Terminada</span></header><h2>Antes</h2><p>De la oferta al inicio de faenas</p>${dl([['Contrato firmado', dia(c.dias_pago.fecha)], ['Plazo de pago pactado', `${c.dias_pago.valor} días`], ['Retención', `${c.retencion.valor} %`], ['Multa por día', `${n(c.multa.valor, 2)} %`]])}</section>
  <section class="hoja etapa hoy"><header><b>T2</b><span class="etq ok">Hoy</span></header><h2>Durante</h2><p>Del inicio a la recepción</p>${dl([['Plazo de pago avisado', `${o.pago.dias_avisados} días`], ['Estado de pago 10', mm(ep.total_clp)], ['Presentado', dia(ep.presentado)], ...o.partidas.slice(0, 3).map((p) => [p.nombre.split(',')[0], `${p.avance_pct} % de ${p.avance_programado_pct} %`])])}<a class="boton pri" style="margin-top:16px" href="#/obras/${o.id}/${abiertos(o) ? 'riesgos' : 'planificacion'}">${abiertos(o) ? 'Ver lo que hay que decidir' : 'Ver el programa'}</a></section>
  <section class="hoja etapa"><header><b>T3</b><span class="etq">Pendiente</span></header><h2>Después</h2><p>De la recepción al último cobro</p>${dl([...(fin ? [['Fin de obra previsto', 'ago 2027'], ['Recepción prevista', 'oct 2027']] : []), ['Retenciones por recuperar', mm(ret)], ['Saldos y garantías', 'Sin cerrar']])}</section></div>`;
}

function grafico(series) {
  const cel = innerWidth < 820, W = cel ? 360 : 760, H = cel ? 260 : 300, L = cel ? 48 : 62, R = 14, T = 16, B = 28, meses = series[0].d.map((x) => x.mes), v = series.flatMap((s) => s.d.map((x) => x.saldo / 1e6));
  const lo = Math.min(0, Math.floor(Math.min(...v) / 200) * 200), hi = Math.ceil(Math.max(...v) / 200) * 200;
  const x = (i) => L + i * (W - L - R) / (meses.length - 1), y = (k) => T + (hi - k) * (H - T - B) / (hi - lo);
  let s = '';
  for (let k = lo; k <= hi; k += 200) s += `<line x1="${L}" x2="${W - R}" y1="${y(k)}" y2="${y(k)}" stroke="${k ? '#e3e8ef' : '#2f3846'}" stroke-width="${k ? 1 : 1.5}"/><text x="${L - 10}" y="${y(k) + 4}" text-anchor="end">${k < 0 ? '−' : ''}$${Math.abs(k)}</text>`;
  meses.forEach((f, i) => { if (i % (cel ? 4 : 2) === 0) s += `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${MES[+f.slice(5, 7) - 1]}${i && f.slice(5, 7) !== '01' ? '' : ` ${f.slice(0, 4)}`}</text>`; });
  for (const q of series) s += `<polyline fill="none" stroke="${q.c}" stroke-width="2.5" stroke-linejoin="round" points="${q.d.map((p, i) => `${x(i)},${y(p.saldo / 1e6)}`).join(' ')}"/>`;
  const ult = series.at(-1), min = ult.d.reduce((a, p, i) => p.saldo < ult.d[a].saldo ? i : a, 0);
  s += `<circle cx="${x(min)}" cy="${y(ult.d[min].saldo / 1e6)}" r="5" fill="${ult.c}" stroke="#fff" stroke-width="2"/><text class="dir" x="${x(min)}" y="${y(ult.d[min].saldo / 1e6) - 13}" text-anchor="middle">${mm(ult.d[min].saldo)}</text><line class="cruz" y1="${T}" y2="${H - B}" stroke="#586579" visibility="hidden"/>`;
  grafico.ahora = {series, x, W, L, R, meses};
  return `${series.length > 1 ? `<div class="leyenda">${series.map((q) => `<span><i style="--c:${q.c}"></i>${q.n}</span>`).join('')}</div>` : ''}<div class="grafico" tabindex="0" role="img" aria-label="Saldo de caja por mes. La tabla de abajo tiene todos los valores"><svg viewBox="0 0 ${W} ${H}">${s}</svg><div class="tip" hidden></div></div>
  <details><summary>Ver la tabla</summary><div class="desliza"><table><tr><th>Mes</th>${series.map((q) => `<th class="num">${q.n}</th>`).join('')}</tr>${meses.map((f, i) => `<tr><td>${mes(f)}</td>${series.map((q) => `<td class="num">${mm(q.d[i].saldo)}</td>`).join('')}</tr>`).join('')}</table></div></details>`;
}
function caja(o) {
  const N = 12, malo = o.meta.peor_saldo_clp < 0, base = {n: 'Si paga a 30 días', c: '#006edc', d: D.caja[30].slice(0, N)};
  const s = o.salidas, orden = malo ? [...s.opciones].sort((a, b) => (b.id === s.recomendada) - (a.id === s.recomendada) || b.alcanza - a.alcanza) : [];
  return `<div class="dos"><section class="hoja"><h2>${malo ? 'La caja cruza cero en enero' : 'La caja no baja de cero'}</h2><p style="margin:4px 0 14px;color:var(--gris)">Saldo a fin de mes, en millones de pesos</p>${grafico(malo ? [base, {n: 'Si paga a 75 días, como avisó', c: '#df3601', d: D.caja[75].slice(0, N)}] : [{...base, n: 'Saldo'}])}</section>
  <div class="pila"><section class="hoja">${dl(malo ? [['Primer mes sin caja', mes(o.meta.cruza_en)], ['Peor mes', mes(o.meta.peor_mes)], ['Falta', mm(-o.meta.peor_saldo_clp)], ['La caja aguanta pagos hasta a', `${s.equilibrio_dias} días`]] : [['Pagan a', `${o.pago.dias_avisados} días`], ['Peor mes, a 6 meses', mes(o.meta.peor_mes)], ['Saldo en ese mes', mm(o.meta.peor_saldo_clp)]])}</section>
  ${malo ? `<section class="hoja"><h2>Salidas</h2><p>Primero pide un calendario de pago a 45 días: no cuesta. Si no aceptan:</p><ul class="opciones" style="margin-top:14px">${orden.map((x) => `<li class="${x.id === s.recomendada ? 'si' : ''}"><b>${esc(x.nombre)}</b><span class="num">${x.costo_clp ? mm(x.costo_clp) : 'Sin costo'}</span><small>${x.id === s.recomendada ? 'La que menos cuesta, de las que alcanzan' : x.alcanza ? 'Alcanza' : x.por_que_no ? 'No alcanza el cupo de $200 millones' : 'No alcanza'}</small></li>`).join('')}</ul><p style="margin:12px 0"><small>Costo en 10 meses, con tasas supuestas.</small></p><a class="boton pri" href="#/obras/edificio/riesgos/${encodeURIComponent('financiamiento/pago/salida')}">Revisar y decidir</a></section>` : ''}</div></div>`;
}
function riesgos(o, marcado) {
  const lista = avisosDe(o);
  if (!lista.length) return `<section class="hoja"><h2>No hay riesgos abiertos</h2><p>Los cinco agentes revisaron la obra y no encontraron nada que decidir.</p></section>`;
  return `<div class="pila" style="gap:12px">${lista.map((a) => {
    const d = decisiones[o.id + a.id], e = a.evidencia[0];
    return `<article class="riesgo ${a.severidad} ${a.id === marcado ? 'marcado' : ''}" data-aviso="${esc(a.id)}"><span class="sello">${ico(a.agente)}</span><div><h3>${esc(a.titulo)}</h3><small>Lo encontró <a href="#/agentes/${a.agente}">${AG[a.agente].n}</a>. ${PLAZO[a.severidad]}. Decide: ${esc(a.decide)}</small><p>${esc(a.accion_recomendada)}</p>${e?.cita ? `<p><small>Contrato, página ${e.pagina}: «${esc(e.cita)}»</small></p>` : ''}<div class="acc">${d ? `<span class="etq ok">${d}</span><button data-deshacer="${esc(o.id + a.id)}">Deshacer</button>` : `<button class="pri" data-decidir="Aprobado" data-clave="${esc(o.id + a.id)}">Aprobar</button><button data-decidir="Rechazado" data-clave="${esc(o.id + a.id)}">Rechazar</button>`}</div></div><div class="monto num">${a.impacto_clp ? `${mm(a.impacto_clp)}<small>${enJuego(a)}</small>` : ''}</div></article>`;
  }).join('')}</div>`;
}
function planificacion(o) {
  const a = Date.parse('2026-10-01'), z = Date.parse('2027-08-01'), pos = (f) => (Date.parse(f) - a) / (z - a) * 100, hoy = pos('2026-12-18');
  const at = (p) => o.avisos.find((x) => x.agente === 'planificacion' && x.id.includes(p.id));
  return `<section class="hoja"><div class="barra"><h2>Programa de la obra</h2><div class="leyenda"><span><i style="--c:#bcd7f5;height:12px"></i>Programado</span><span><i style="--c:#006edc;height:12px"></i>Avance real</span><span><i style="--c:#0b1f3a;width:3px;height:16px"></i>Hoy</span></div></div><div class="desliza"><div class="gantt"><div class="f"><span></span><div class="ejes">${[9, 10, 11, 0, 1, 2, 3, 4, 5, 6].map((m) => `<span>${MES[m]}</span>`).join('')}</div></div>
  ${o.partidas.map((p) => `<div class="f"><span><b>${p.nombre.split(',')[0]}</b><br><small>${p.nombre.split(',')[1] || ''}</small></span><div class="pista" title="${p.nombre}: ${dia(p.inicio)} a ${dia(p.termino)}, avance ${p.avance_pct} %"><div class="b" style="left:${pos(p.inicio)}%;width:${pos(p.termino) - pos(p.inicio)}%"><i style="width:${p.avance_pct}%"></i></div><div class="hoyl" style="left:${hoy}%"></div></div></div>`).join('')}</div></div></section>
  <section class="hoja desliza" style="margin-top:20px"><table><tr><th>Partida</th><th>Inicio</th><th>Término</th><th class="num">Programado</th><th class="num">Real</th><th>Estado</th></tr>${o.partidas.map((p) => `<tr><td>${p.nombre}${p.critica ? ' <span class="etq">Crítica</span>' : ''}</td><td class="num" style="text-align:left">${dia(p.inicio)}</td><td class="num" style="text-align:left">${dia(p.termino)}</td><td class="num">${p.avance_programado_pct} %</td><td class="num">${p.avance_pct} %</td><td>${at(p) ? `<a href="#/obras/${o.id}/riesgos/${encodeURIComponent(at(p).id)}">${at(p).titulo.match(/entre (\d+) y (\d+) días/)?.[0].replace('entre', 'Entre') ?? 'Atrasada'} de atraso</a>` : p.avance_programado_pct ? 'Al día' : 'Por empezar'}</td></tr>`).join('')}</table></section>`;
}
function desviaciones(o) {
  const av = o.partidas.filter((p) => p.avance_programado_pct), mat = o.materiales.map((m) => ({...m, debe: m.avance * m.presupuesto_total, usado: m.despachado - m.en_bodega}));
  const riel = (real, plan, max, mal) => `<div class="riel ${mal ? 'mal' : ''}"><i style="width:${real / max * 100}%"></i><b style="left:calc(${plan / max * 100}% - 1px)"></b></div>`;
  const dif = (x, u) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${n(Math.abs(x))} ${u}`;
  const plata = [['Días para que paguen', o.pago.dias_pactados, o.pago.dias_avisados, 'días']];
  return `<div class="leyenda" style="margin-bottom:14px"><span><i style="--c:#006edc;height:12px"></i>Real</span><span><i style="--c:#df3601;height:12px"></i>Real, con desviación en contra</span><span><i style="--c:#0b1f3a;width:3px;height:16px"></i>Lo planificado</span></div><div class="dos" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))">
  <section class="hoja"><h2>Avance de la obra</h2><div class="desv">${av.map((p) => `<div class="d"><span>${p.nombre}</span><b class="num">${dif(p.avance_pct - p.avance_programado_pct, 'puntos')}</b>${riel(p.avance_pct, p.avance_programado_pct, 100, p.avance_pct < p.avance_programado_pct)}<small>${p.avance_pct} % real, ${p.avance_programado_pct} % programado</small></div>`).join('')}</div></section>
  <section class="hoja"><h2>Materiales usados</h2><div class="desv">${mat.map((m) => `<div class="d"><span>${m.nombre}</span><b class="num">${dif(Math.round(m.usado - m.debe), m.unidad)}</b>${riel(m.usado, m.debe, Math.max(m.usado, m.debe) * 1.2, o.avisos.some((a) => a.id === `materiales/${m.id}/sobreconsumo`))}<small>${n(m.usado)} usados, ${n(m.debe)} según el avance</small></div>`).join('')}</div></section>
  <section class="hoja"><h2>Pagos</h2><div class="desv">${plata.map(([t, p, r, u]) => `<div class="d"><span>${t}</span><b class="num">${r === p ? 'Sin cambio' : dif(r - p, u)}</b>${riel(r, p, 90, r > p)}<small>${r} avisados, ${p} pactados</small></div>`).join('')}</div>${o.meta.peor_saldo_clp < 0 ? `<p style="margin-top:16px">Esta es la desviación que deja a la obra sin caja. <a href="#/obras/${o.id}/caja">Ver la caja</a></p>` : ''}</section></div>`;
}

function global(id) {
  if (id) return unaNoticia(id);
  return `<div class="cabeza"><div><h1>Global</h1><p>Lo que pasa en la economía y qué cambia en tus obras. Es contexto: ninguna cifra mueve tu caja sin que una persona la apruebe.</p></div></div><div class="noticias">${NOTICIAS.map((x) => `<a class="noticia" href="#/global/${x.id}"><h2>${x.titulo}</h2><b class="v num">${x.v}</b><p>${x.baja}</p>${x.obras.length ? `<span class="etqs">${x.obras.map((k) => `<span class="etq">${OBRAS[k].nombre}</span>`).join('')}</span>` : ''}</a>`).join('')}</div>`;
}
function unaNoticia(id) {
  const x = noticia(id), d = x && detalle(id);
  if (!x) return noHay();
  const e = D.escenarios, caso = x.caso && e[x.caso];
  const fuente = d.nombreFuente || new URL(d.fuente).hostname.replace('www.', '');
  return `<a class="volver" href="#/global">← Global</a><div class="cabeza"><div><h1>${x.titulo}</h1><p>${x.baja}</p></div></div><div class="dos"><div class="pila"><section class="hoja"><h2>Qué significa para cada uno</h2><div class="cadena"><div><h3>Constructora</h3><p>${esc(d.constructora)}</p></div><div><h3>Inmobiliaria</h3><p>${esc(d.inmobiliaria)}</p></div><div><h3>Contratista</h3><p>${esc(d.contratista)}</p></div></div></section>
  ${caso ? `<section class="hoja"><h2>Si empeora: efecto en Edificio T3</h2><p>${esc(caso.nombre)}.</p><div class="cifras" style="margin-top:16px"><div><small>Peor saldo, sin ese escenario</small><span class="gordo num">$${n(e.hoy.peor)} millones</span><small>${e.hoy.mes}</small></div><div><small>En ese escenario</small><span class="gordo num">$${n(caso.peor)} millones</span><small>${caso.mes}</small></div></div><p style="margin-top:14px"><small>Simulación: los dos saldos suponen pagos a 30 días. No incluyen el atraso a 75 días ni el costo de tomar una línea del banco.</small></p></section>` : ''}</div>
  <div class="pila"><section class="hoja"><small>Último dato</small><span class="gordo num">${x.v}</span><p style="margin-top:10px"><a href="${esc(d.fuente)}" target="_blank" rel="noopener">Ver la fuente: ${esc(fuente)}</a></p></section><section class="hoja"><h2>Obras que toca</h2><div>${x.obras.length ? x.obras.map((k) => `<a class="obra-f" href="#/obras/${k}/${x.ir}"><span><b>${OBRAS[k].nombre}</b>${luz(OBRAS[k])}</span><small>Ver ${TABS.find((t) => t[0] === x.ir)[1].toLowerCase()}</small></a>`).join('') : '<p>Ninguna obra tiene una alerta por este dato.</p>'}</div></section></div></div>`;
}

function agentes(id = 'caja') {
  const a = AG[id];
  if (!a) return noHay();
  const act = !pausados.has(id), hall = Object.values(OBRAS).flatMap((o) => o.avisos.filter((x) => x.agente === id).map((x) => ({x, o})));
  const fijo = (t) => `<span class="der candado">${ico('candado')}${t}</span>`;
  const per = [[`Leer`, a.lee, '<span class="der etq ok">Permitido</span>'], ['Proponer', a.propone, '<span class="der etq ok">Permitido</span>'],
    ['Guardar', a.guarda || 'No cambia ningún dato', a.guarda ? '<span class="der etq ok">Limitado</span>' : fijo('No puede')], ['Redactar borradores', a.redacta ? 'Para que una persona los revise' : 'No escribe mensajes', a.redacta ? '<span class="der etq ok">Permitido</span>' : fijo('No puede')],
    ['Aprobar, enviar, pagar o firmar', 'Siempre lo hace una persona', fijo('Bloqueado')]];
  return `<div class="cabeza"><div><h1>Agentes</h1><p>Qué hace cada uno y hasta dónde llega solo.</p></div></div><div class="agentes"><section class="hoja lista" style="padding:16px 12px">${['Revisan cada obra', 'Coordinan', 'Conversa contigo'].map((g, i) => `<h3>${g}</h3>${Object.entries(AG).filter(([, x]) => x.g === i).map(([k, x]) => `<a href="#/agentes/${k}" ${k === id ? 'aria-current="page"' : ''}><span class="sello">${ico(k)}</span>${x.n}${pausados.has(k) ? '<span class="etq">En pausa</span>' : ''}</a>`).join('')}`).join('')}</section>
  <div class="pila"><section class="hoja"><div class="barra"><h2>${a.n}</h2><label style="display:flex;gap:10px;align-items:center">${act ? 'Activo' : 'En pausa'}<input class="sw" type="checkbox" data-pausa="${id}" ${act ? 'checked' : ''}></label></div><p>${a.que}</p></section>
  <section class="hoja"><h2>Permisos</h2><ul class="perm">${per.map(([t, d, x]) => `<li><b>${t}</b><small>${esc(d)}</small>${x}</li>`).join('')}</ul></section>
  <section class="hoja"><h2>Obras que puede ver</h2><ul class="perm">${Object.values(OBRAS).map((o) => `<li><b>${o.nombre}</b><small>${a.g === 0 ? 'Con un permiso de cinco minutos por revisión' : 'Solo de tu empresa'}</small><input class="sw der" type="checkbox" aria-label="${a.n} puede ver ${o.nombre}" data-ver="${id}/${o.id}" ${sinObra.has(`${id}/${o.id}`) ? '' : 'checked'}></li>`).join('')}</ul></section>
  ${hall.length ? `<section class="hoja"><h2>Lo último que encontró</h2><ul class="alertas">${hall.map(({x, o}) => filaAviso(o, x)).join('')}</ul></section>` : ''}</div></div>
  <section class="hoja desliza" style="margin-top:20px"><h2>Todos los permisos</h2><table class="matriz"><tr><th>Agente</th><th>Lee</th><th>Propone</th><th>Guarda</th><th>Redacta</th><th>Envía, paga o firma</th></tr>${Object.entries(AG).map(([k, x]) => `<tr><td><a href="#/agentes/${k}">${x.n}</a></td>${[1, 1, x.guarda, x.redacta, 0].map((s) => s ? `<td>${ico('si')}<span class="saltar">Sí</span></td>` : '<td class="no">No</td>').join('')}</tr>`).join('')}</table></section>`;
}

function integraciones() {
  const carta = (a) => `<article class="hoja app"><header><span class="logo" style="background:${a.c}">${a.l}</span><div><h3>${a.n}</h3><small>${a.on ? 'Conectada (simulado)' : 'Sin conectar'}</small></div></header><p>${a.que}</p><div class="etqs">${a.ag.map((k) => `<a class="etq" href="#/agentes/${k}">${AG[k].n}</a>`).join('')}</div><button class="${a.on ? '' : 'pri'}" data-app="${a.id}">${a.on ? 'Administrar' : 'Conectar'}</button></article>`;
  return `<div class="cabeza"><div><h1>Integraciones</h1><p>Bunker lee lo que tu empresa ya usa. Cada conexión dice qué agentes reciben los datos.</p></div></div><h2 class="grupo" style="margin-top:0">Google</h2><div class="integra">${APPS.filter((a) => !a.g).map(carta).join('')}</div><h2 class="grupo">Software de construcción</h2><div class="integra">${APPS.filter((a) => a.g).map(carta).join('')}</div>`;
}
const noHay = () => `<div class="cabeza"><div><h1>No encontramos esta página</h1><p><a href="#/">Volver al inicio</a></p></div></div>`;

// --- navegación y eventos
function pintar(mover) {
  const [sec = '', a, b, c] = location.hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent);
  const total = Object.values(OBRAS).reduce((s, o) => s + abiertos(o), 0);
  $('#menu').innerHTML = MENU.map(([k, t, i]) => `<a href="#/${k}" ${k === sec ? 'aria-current="page"' : ''}>${ico(i)}${t}${k === 'obras' && total ? `<span class="cuenta" aria-label="${total} alertas">${total}</span>` : ''}</a>`).join('');
  const v = {'': inicio, obras: () => a ? obra(a, b, c) : obras(), global: () => global(a), agentes: () => agentes(a), integraciones}[sec] || noHay;
  $('#vista').innerHTML = v();
  $('.pestanas [aria-current], .lista [aria-current]')?.scrollIntoView({block: 'nearest', inline: 'center'});
  if (mover) { const m = $('.marcado'); if (m) m.scrollIntoView({block: 'center'}); else scrollTo(0, 0); $('#vista').focus({preventScroll: true}); }
}
let reloj;
function decir(t) { const p = $('#aviso'); p.textContent = t; p.classList.add('ver'); clearTimeout(reloj); reloj = setTimeout(() => p.classList.remove('ver'), 3500); }
function abrir(a) {
  const d = $('#dialogo');
  d.innerHTML = `<h2 id="dialogo-titulo">${a.on ? a.n : `Conectar ${a.n}`}</h2><ul class="perm"><li><b>Qué lee</b><small>${a.lee}</small></li><li><b>Qué no puede hacer</b><small>Escribir, enviar ni borrar</small></li><li><b>Quién recibe los datos</b><small>${a.ag.map((k) => AG[k].n).join(', ')}</small></li></ul><div class="acc"><button data-cerrar>Cancelar</button><button class="pri" data-enchufe="${a.id}">${a.on ? 'Desconectar' : 'Conectar'}</button></div>`;
  d.showModal();
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('button'), q = b?.dataset;
  if (!q) return;
  if (q.filtro) { filtro = q.filtro; pintar(); $(`[data-filtro=${filtro}]`).focus(); }
  if (q.decidir) { decisiones[q.clave] = q.decidir; pintar(); decir(`${q.decidir}. Es un mockup: nada se envía ni se paga.`); }
  if (q.deshacer) { delete decisiones[q.deshacer]; pintar(); }
  if (q.app) abrir(APPS.find((a) => a.id === q.app));
  if ('cerrar' in q) $('#dialogo').close();
  if (q.enchufe) { const a = APPS.find((x) => x.id === q.enchufe); a.on = !a.on; $('#dialogo').close(); pintar(); decir(`${a.n}: ${a.on ? 'conectada' : 'desconectada'}. Es una simulación.`); }
});
document.addEventListener('change', (e) => {
  const {pausa, ver} = e.target.dataset, k = pausa || ver;
  if (!k) return;
  const s = pausa ? pausados : sinObra, sel = `[data-${pausa ? 'pausa' : 'ver'}="${k}"]`;
  e.target.checked ? s.delete(k) : s.add(k);
  pintar(); $(sel).focus(); decir('Cambio de ejemplo: no se guarda.');
});
function cruz(i) {
  const g = $('.grafico'), {series, x, W, meses} = grafico.ahora, t = g.querySelector('.tip'), l = g.querySelector('.cruz');
  i = Math.max(0, Math.min(meses.length - 1, i)); g.dataset.i = i;
  l.setAttribute('x1', x(i)); l.setAttribute('x2', x(i)); l.setAttribute('visibility', 'visible');
  t.innerHTML = `<b>${mes(meses[i])}</b>${series.map((q) => `<br>${q.n}: ${mm(q.d[i].saldo)}`).join('')}`; t.hidden = false;
  const an = g.clientWidth, me = t.offsetWidth / 2; t.style.left = `${Math.max(me, Math.min(an - me, x(i) / W * an))}px`;
}
document.addEventListener('pointermove', (e) => {
  const g = e.target.closest?.('.grafico'), t = $('.tip');
  if (!g) { if (t && !t.hidden) { t.hidden = true; $('.cruz').setAttribute('visibility', 'hidden'); } return; }
  const {W, L, R, meses} = grafico.ahora, r = g.getBoundingClientRect();
  cruz(Math.round(((e.clientX - r.left) / r.width * W - L) / (W - L - R) * (meses.length - 1)));
});
document.addEventListener('keydown', (e) => { if (e.target.matches?.('.grafico') && /Arrow(Left|Right)/.test(e.key)) { e.preventDefault(); cruz(+(e.target.dataset.i ?? -1) + (e.key === 'ArrowRight' ? 1 : -1)); } });
addEventListener('hashchange', () => pintar(true));
pintar();
