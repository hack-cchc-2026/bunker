import {conectarDemo, demo, esDemo} from './demo.js';
import {leerDecisiones,guardarDecisiones} from './decisiones.js';
import {control,escenario} from './fases.js';
import {cartera,chat,detalle as detalleObra,conectar} from './obras.js';
// Mockup navegable. Las cifras vienen de datos.js (motor, agentes y datos/); aquí solo se muestran. Nada se guarda ni se envía.
import {home, conectarHome} from './home.js';
import D from './datos.js';
import {CASOS, barra} from './casos.js';
import {maqueta} from './maqueta.js';
import {vistaChat, alMostrar, preguntarDesdeInicio} from './chat.js';

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const n = (x, d = 0) => x.toLocaleString('es-CL', {minimumFractionDigits: d, maximumFractionDigits: d});
const mm = (x) => `${x < 0 ? '−' : ''}$${n(Math.abs(x) / 1e6, 1)} millones`;
const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const mes = (f) => `${MES[+f.slice(5, 7) - 1]} ${f.slice(0, 4)}`;
const dia = (f) => f.slice(0, 10).split('-').reverse().join('-');

const TRAZO = {
  inicio: 'M3 11l9-8 9 8M5 9.5V21h14V9.5M10 21v-6h4v6', obras: 'M4 21V8l8-5 8 5v13M2 21h20M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01M8 13h.01M16 13h.01',
  reporte: 'M6 3h9l4 4v14H6zM14 3v5h5M9 17v-3M12.5 17v-6M16 17v-2',
  general: 'M4 20h16M6 20V10M11 20V5M16 20v-8',
  global: 'M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18', agentes: 'M6 8h12v11H6zM12 8V4M9 4h6M10 13h.01M14 13h.01M3 12v4M21 12v4',
  integraciones: 'M9 3v5M15 3v5M6 8h12v4a6 6 0 01-12 0zM12 18v4', caja: 'M3 6h18v12H3zM12 9.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5M6 12h.01M18 12h.01', financiamiento: 'M4 10h16M12 3l9 5H3zM6 10v8M10 10v8M14 10v8M18 10v8M3 21h18',
  contratos: 'M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5', materiales: 'M3 8l9-5 9 5v9l-9 5-9-5zM3 8l9 5 9-5M12 13v9', planificacion: 'M4 5h16v16H4zM4 10h16M8 3v4M16 3v4M8 14h5M11 17h5',
  supervisor: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4', orquestador: 'M12 8a3 3 0 100 .01M5 16a2.5 2.5 0 100 .01M19 16a2.5 2.5 0 100 .01M10 10.5l-3 4M14 10.5l3 4', buzon: 'M3 6h18v13H3zM3 7l9 7 9-7',
  notificaciones: 'M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4', alba: 'M4 5h16v11H10l-5 4v-4H4zM8 10h8M8 13h5', chispa: 'M11 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM19 16v5M16.5 18.5h5', abajo: 'M6 9l6 6 6-6', flecha: 'M9 5l7 7-7 7', si: 'M5 12l5 5 9-10', candado: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 017 0v3',
};
const ico = (k) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${TRAZO[k]}"/></svg>`;

// --- obras
const OBRAS = {
  edificio: {color: 'rojo', luz: 'Mal'},
  'mall-poniente': {color: 'amarillo', luz: 'Ojo'},
  'edificio-norte': {color: 'verde', luz: 'Bien'},
};
for (const [id, o] of Object.entries(OBRAS)) Object.assign(o, D.obras[id], {id, etapa: 1});
const caso = (id) => CASOS.find((c) => c.id === id);
// Las dos obras de los otros casos: no tienen caja por mes ni contrato cargado
function deCaso(id, luz, aviso, vistas) {
  const c = caso(id);
  return {id, nombre: c.nombre, color: 'rojo', luz, etapa: c.etapa, tipo: 'vivienda', vistas, partidas: [], avisos: [{agente: 'alba', id: c.aviso, severidad: 'critica', impacto_clp: null, titulo: aviso, accion_recomendada: `${c.salidas[0][0]}. ${c.salidas[0][1]}`, decide: c.decide, evidencia: c.evidencia.map(([nombre, valor, documento]) => ({ref: 'x', nombre, valor, documento}))}]};
}
const filas = (cab, f) => `<div class="desliza"><table><tr>${cab.map((x, i) => `<th class="${i ? 'num' : ''}">${x}</th>`).join('')}</tr>${f.map((x) => `<tr>${x.map((y, i) => `<td class="${i ? 'num' : ''}">${y}</td>`).join('')}</tr>`).join('')}</table></div>`;
const nota = (t, d) => `<section class="hoja"><h2>${t}</h2><p>${d}</p></section>`;
const MIRADOR = deCaso('mirador', 'Mal', 'Si firmas, pierdes $320 millones', {
  etapa: () => etapasDe(0, [dl([['Nos ofrecen', '$2.400 millones'], ['Construir cuesta', '$2.720 millones'], ['Resultado', '−$320 millones'], ['Plazo para responder', '24 horas']]), '<p>Parte si se firma el contrato.</p>', '<p>Todavía no aplica.</p>'], 'mirador'),
  caja: () => `<section class="hoja"><h2>Presupuesto de la oferta</h2><p style="margin:4px 0 14px">En millones de pesos. La caja por mes se arma al firmar.</p>${filas(['Partida', 'Al ofertar', 'Hoy', 'Diferencia'], [['Excavación', '$100', '$600', '+$500'], ['Acero', '$160', '$220', '+$60'], ['Edificación', '$1.800', '$1.800', '$0'], ['Adicionales', '$100', '$100', '$0'], ['<b>Costo total</b>', '<b>$2.160</b>', '<b>$2.720</b>', '<b>+$560</b>'], ['<b>Resultado con $2.400</b>', '<b>$240</b>', '<b>−$320</b>', '<b>−$560</b>']])}</section>`,
  planificacion: () => nota('Todavía no hay programa', 'Se arma si se firma el contrato.'),
  desviaciones: () => `<section class="hoja"><h2>Lo que cambió desde la oferta</h2>${filas(['Supuesto', 'Al ofertar', 'Hoy'], [['Profundidad de excavación', '2 m', '6 m'], ['Volumen de excavación', '4.000 m³', '12.000 m³'], ['Excavación, por m³', '$25.000', '$50.000'], ['Acero, por kilo', '$1.600', '$2.200']])}</section>`,
});
const BARRAS = [['Estructura', '2026-10-01', '2027-01-27'], ['Cubierta', '2027-01-28', '2027-02-26'], ['Redes interiores', '2027-01-28', '2027-02-16'], ['Terminaciones', '2027-02-27', '2027-04-07'], ['Carpetas de entrega', '2027-04-08', '2027-05-07', '2027-03-19', '2027-04-17'], ['Revisión final', '2027-05-08', '2027-05-12', '2027-04-18', '2027-04-22']];
const COLEGIO = deCaso('colegio', 'Mal', 'Colegio va 57 días tarde', {
  etapa: () => etapasDe(1, [dl([['Fecha prometida', '16-03-2027']]), dl([['Va para el', '12-05-2027'], ['Estructura', '35 % de 100 %'], ['Con la propuesta', '22-04-2027'], ['Atraso que queda', '37 días']]), '<p>Parte con la recepción de la obra.</p>'], 'colegio'),
  caja: () => nota('La caja de Colegio no está cargada', 'Este caso parte de una carta Gantt, que no trae montos. Conecta Google Sheets para verla.') + '<p style="margin-top:14px"><a class="boton" href="#/integraciones/sheets">Ver Google Sheets</a></p>',
  planificacion: () => { const a = Date.parse('2026-10-01'), z = Date.parse('2027-06-01'), x = (f) => (Date.parse(f) - a) / (z - a) * 100, b = (i, f, k) => `<div class="b ${k}" style="left:${x(i)}%;width:${x(f) - x(i) + .4}%"></div>`;
    return `<section class="hoja"><div class="barra"><h2>Cómo va y cómo quedaría</h2><div class="leyenda"><span><i style="--c:var(--apagado);height:12px"></i>Como va hoy</span><span><i style="--c:var(--serie);height:12px"></i>Con la propuesta</span><span><i style="--c:#fff;width:3px;height:16px"></i>Hoy</span></div></div><div class="desliza"><div class="gantt ocho"><div class="f"><span></span><div class="ejes">${[9, 10, 11, 0, 1, 2, 3, 4].map((m) => `<span>${MES[m]}</span>`).join('')}</div></div>${BARRAS.map(([t, i, f, i2, f2]) => `<div class="f"><b>${t}</b><div class="pista">${b(i, f, '')}${i2 ? b(i2, f2, 'nueva') : ''}<div class="hoyl" style="left:${x('2026-12-19')}%"></div></div></div>`).join('')}</div></div></section>`; },
  desviaciones: () => `<section class="hoja"><h2>Partidas con atraso</h2>${filas(['Partida', 'Qué pasa', 'Días de atraso'], [['Estructura', 'Va en 35 %, debería ir en 100 %', '57'], ['Cubierta', 'Debió partir el 2 de diciembre', '17'], ['Redes interiores', 'Debió partir el 2 de diciembre', '17']])}</section>`,
});
{ const otras = {...OBRAS}; for (const k in OBRAS) delete OBRAS[k]; Object.assign(OBRAS, {mirador: MIRADOR, colegio: COLEGIO}, otras); }
const dibujo = (c, giro) => maqueta(['T1', 'T2', 'T3'][c.etapa], giro, c.altura);
const SEV = {critica: 0, media: 1, baja: 2};
const ESTADO = {critica: ['rojo', 'Mal'], media: ['amarillo', 'Ojo'], baja: ['amarillo', 'Ojo']};
const PLAZO = {critica: 'Actuar a la brevedad', media: 'Durante el día', baja: 'Durante la semana'};
const ETAPA = [['T1', 'Planificación'], ['T2', 'Ejecución'], ['T3', 'Postobra']];
const decisiones = Object.fromEntries(leerDecisiones().map(f=>[f.obra+f.id,f.estado]));
function decidir(k,estado) {
  if (estado) decisiones[k]=estado;
  else delete decisiones[k];
  guardarDecisiones(OBRAS,decisiones);
}

// Qué noticia se muestra y qué escenario ya calculado del modelo la acompaña
const NOTICIAS = [
  {id: 'tpm', v: '4,75 %', corto: 'TPM', titulo: 'El Banco Central subió la tasa a 4,75 %', ef: 'Encarece la línea del banco', baja: 'Estaba en 4,5 % hasta el 15 de diciembre. Edificio T3 evalúa usar la línea del banco y factoring para cubrir su falta de caja.', obras: ['edificio'], ir: 'caja'},
  {id: 'materiales', v: '+5 %', corto: 'Materiales, anual', titulo: 'Los materiales suben más que la UF', ef: '1 punto más que la UF', baja: 'Subieron 5 % y la UF 4 %. Un contrato reajustado por UF deja sin cubrir cerca de 1 punto.', obras: ['mirador', 'edificio', 'mall-poniente', 'edificio-norte'], ir: 'planificacion'},
  {id: 'conflictos', v: 'Sin lectura', corto: 'Petróleo Brent', titulo: 'Escenario de tensión en Ormuz', ef: 'Encarece diésel y fletes', baja: 'Simulación de alza en diésel, asfalto, plásticos y fletes.', obras: ['edificio', 'mall-poniente', 'edificio-norte'], ir: 'caja', caso: 'guerra_petroleo'},
  {id: 'acero', v: '−3,4 %', corto: 'Acero, anual', titulo: 'El acero bajó 3,4 % en un año', ef: 'Comprar cuesta menos', baja: 'Dato de junio de 2026. Es un buen momento para cotizar el fierro que falta.', obras: []},
  {id: 'ceec', v: '31-12-2026', corto: 'Crédito CEEC', titulo: 'El crédito tributario a constructoras termina este mes', ef: 'Prórroga sin confirmar', baja: 'Hay una prórroga propuesta, todavía sin confirmar. Afecta a viviendas con subsidio.', obras: [], ir: 'situacion'},
  {id: 'uf', v: '$41.574', corto: 'UF', titulo: 'UF al 18 de diciembre', ef: 'Protege contratos en UF', baja: 'Protege si el contrato está en UF, pero no cubre alzas mayores a la inflación.', obras: []},
  {id: 'dolar', v: '$1.012,7', corto: 'Dólar', titulo: 'Dólar al 18 de diciembre', ef: 'Encarece lo importado', baja: 'Sube los materiales importados y la maquinaria.', obras: ['edificio'], ir: 'caja', caso: 'aranceles'},
  {id: 'cobre', v: 'US$ 5,25', corto: 'Cobre, la libra', titulo: 'Cobre al 18 de diciembre', ef: 'Encarece cables y cañerías', baja: 'Cuando sube, encarece la instalación eléctrica y la gasfitería.', obras: []},
  {id: 'ipc', v: '4,8 %', corto: 'Inflación, 12 meses', titulo: 'La inflación llegó a 4,8 % en 12 meses', ef: 'Sube costos en pesos', baja: 'Dato de noviembre de 2026. Sube los costos que se pagan en pesos.', obras: []},
  {id: 'remuneraciones', v: '+11,1 %', corto: 'Sueldos, anual', titulo: 'Los sueldos de la construcción suben 11,1 %', ef: 'Encarece mano de obra', baja: 'Dato corregido de abril de 2026; sin corregir, 6,7 %. Sube la mano de obra y los subcontratos.', obras: []},
  {id: 'credito_inmobiliarias', v: '90 %', corto: 'Crédito', titulo: 'La mayoría de los bancos no cambió sus condiciones para constructoras', ef: 'Sin cambios', baja: 'Tercer trimestre de 2026. Un 30 % fue más flexible con las inmobiliarias.', obras: []},
];
let leido = '';
// Dólar y cobre del día, si el servidor ya los leyó. La tasa solo se contrasta: si cambia, la noticia la escribe una persona.
async function mercadoAlDia() {
  const r = await fetch('/v1/mercado', {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(5000)});
  const m = r.ok ? await r.json() : {};
  if (!m.leido) return;
  const largo = (f) => new Date(`${f}T12:00`).toLocaleDateString('es-CL', {day: 'numeric', month: 'long'});
  for (const [id, nom] of [['dolar', 'Dólar'], ['cobre', 'Cobre']]) {
    const c = m.cifras[id], x = noticia(id);
    if (c) { Object.assign(x, {v: c.valor, titulo: `${nom} al ${largo(c.fecha)}`}); Object.assign(D.variables[id], {fuente: c.url, nombreFuente: c.fuente}); }
  }
  const brent=m.cifras.petroleo;
  if(brent) Object.assign(noticia('conflictos'),{v:brent.valor,titulo:'Brent promedio mensual al '+largo(brent.fecha),baja:'Banco Central de Chile. Revisar compras pendientes.'});
  leido = `Dólar y cobre se actualizan solos. Última lectura: ${largo(m.leido.slice(0, 10))}, ${m.leido.slice(11, 16)}.`;
  if (location.hash.startsWith('#/macroeconomia')) pintar();
}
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
// El dibujo de cada programa. Gmail y Planillas se reconocen por su forma; los demás muestran para qué sirven, no su logo.
const DIBUJO = {
  gmail: '<path d="M4 19V7l8 6 8-6v12" fill="none" stroke="#ea4335" stroke-width="3" stroke-linejoin="round"/><path d="M4 8v11" stroke="#4285f4" stroke-width="3" stroke-linecap="round"/><path d="M20 8v11" stroke="#34a853" stroke-width="3" stroke-linecap="round"/>',
  sheets: '<path d="M5 2h10l5 5v15H5z" fill="#1a9b52"/><path d="M15 2l5 5h-5z" fill="#8ed1ab"/><path d="M8 11h9v8H8zM8 15h9M12.500 11v8" fill="none" stroke="#fff" stroke-width="1.500"/>',
  iconstruye: 'M3 4h3l2.500 11h10L21 7H7M10 19.500h.01M17 19.500h.01', procore: 'M4 21h16M8 21V4M5 7h15M8 4l9 3M17 7v5M15 12h4v3h-4z',
  calidad: 'M8 4H5v17h14V4h-3M8 2.500h8v4H8zM8.500 14l2.500 2.500 4.500-5', bodega: 'M3 21V9l9-5 9 5v12M7 21v-9h10v9M7 16.500h10', mercadopublico: 'M3 21h18M4 10h16M12 3l9 5H3zM6 10v8M12 10v8M18 10v8', metaads: 'M3 10v4h4l9 5V5L7 10zM19.500 9a4 4 0 010 6M7 14l1.500 6h2.500L9.500 15.500', whatsapp: 'M4 20l1.300-4A8 8 0 1112 20a8 8 0 01-4-1zM9 9.500c0 3 2.500 5.500 5.500 5.500',
  buk: 'M9 11a3.500 3.500 0 100-7 3.500 3.500 0 000 7zM2.500 20c0-4 2.500-6 6.500-6s6.500 2 6.500 6M16 4.500a3.500 3.500 0 010 6M18 14.500c2.300.8 3.500 2.600 3.500 5.500',
};
const dibujoApp = (a) => `<span class="logo" style="background:${a.g ? a.c : '#fff'}" aria-hidden="true">${a.g ? `<svg class="i" viewBox="0 0 24 24"><path d="${DIBUJO[a.id]}"/></svg>` : `<svg viewBox="0 0 24 24">${DIBUJO[a.id]}</svg>`}</span>`;
const pausados = new Set(), sinObra = new Set();

const APPS = [
  {id: 'gmail', n: 'Gmail', l: 'G', c: '#b3361e', g: 0, on: true, que: 'Correos de la inmobiliaria con cambios en los pagos.', lee: 'Solo la casilla que elijas', ag: ['buzon']},
  {id: 'sheets', n: 'Google Sheets', l: 'S', c: '#1a7a43', g: 0, on: true, que: 'Planilla de caja, presupuesto y avance.', lee: 'Solo las planillas que elijas', ag: ['caja', 'financiamiento', 'planificacion']},
  {id: 'iconstruye', n: 'iConstruye', l: 'iC', c: '#0052a3', g: 1, que: 'Compras, contratos y facturas.', lee: 'Órdenes de compra y contratos', ag: ['contratos', 'materiales']},
  {id: 'procore', n: 'Procore', l: 'P', c: '#9a4a00', g: 1, que: 'Programa, avance y documentos de la obra.', lee: 'Programa y avance', ag: ['planificacion', 'contratos']},
  {id: 'calidad', n: 'Calidad Cloud', l: 'CC', c: '#17697a', g: 1, que: 'Inspecciones y control de calidad.', lee: 'Inspecciones y observaciones', ag: ['planificacion']},
  {id: 'bodega', n: 'Bodega Mobile', l: 'BM', c: '#6a4c93', g: 1, que: 'Entradas, salidas y stock de bodega.', lee: 'Movimientos y conteos', ag: ['materiales']},
  {id: 'buk', n: 'Buk', l: 'B', c: '#2f3846', g: 1, que: 'Costo mensual de remuneraciones.', lee: 'Totales por obra, sin datos de personas', ag: ['caja']},
  {id: 'mercadopublico', n: 'Mercado Público', l: 'MP', c: '#1f4e8c', g: 2, ver: 'obras-estado', que: 'Obras del Estado adjudicadas: montos, plazos y mandantes.', lee: 'Solo datos públicos', ag: []},
  {id: 'metaads', n: 'Meta Ads', l: 'MA', c: '#2b5fb8', g: 2, que: 'Gasto en campañas y contactos por proyecto en venta.', lee: 'Gasto y resultados, sin datos de personas', ag: ['caja']},
  {id: 'whatsapp', n: 'WhatsApp', l: 'W', c: '#1b7f4d', g: 2, que: 'Pregúntale a Alba por tus obras desde el teléfono.', lee: 'Solo lo que le escribas a Alba', no: 'Aprobar, pagar ni escribirle a otras personas', ag: ['alba']},
];

const MENU = [['', 'Inicio', 'inicio'], ['obras', 'Obras', 'obras'], ['general', 'General', 'general'], ['macroeconomia', 'Macroeconomía', 'global'], ['agentes', 'Agentes', 'agentes'], ['integraciones', 'Integraciones', 'integraciones'], ['reporte', 'Reporte', 'reporte']];
const TABS = [['situacion','Resumen'], ['caja','Finanzas'], ['planificacion','Planificación'], ['riesgos','Decisiones']];
const SUB = {
  obras: () => Object.values(OBRAS).map((o) => [o.id, o.nombre, abiertos(o), o.color]),
  agentes: () => Object.entries(AG).map(([k, x]) => [k, x.n]),
  integraciones: () => APPS.map((a) => [a.id, a.n]),
};
const abierto = new Set();
const avisosDe = (o) => [...o.avisos].sort((a, b) => SEV[a.severidad] - SEV[b.severidad] || (b.impacto_clp || 0) - (a.impacto_clp || 0));
const abiertos = (o) => o.avisos.filter((a) => !decisiones[o.id + a.id]).length;
const enJuego = (a) => a.agente === 'financiamiento' ? 'de costo' : 'en juego';
const luz = (o) => `<span class="luz ${o.color}">${o.luz}</span>`;
const tramo = (hoy = 1) => `<div class="tramo">${ETAPA.map(([t, nom], i) => `<span class="${i < hoy ? 'ya' : i === hoy ? 'hoy' : ''}"><i></i>${t} ${nom}</span>`).join('')}</div>`;

// --- vistas
let filtro = 'todas';
const cara = (k, sev = '') => `<span class="cara ${sev}">${ico(k)}</span>`;
const frase = (t) => { const i = t.search(/[.:] /); return esc(i > 30 ? t.slice(0, i) : t); };
const DATO = {dias_avisados: 'Días de pago avisados', pagado_clp: 'Pagado', multa: 'Multa por día', avance_pct: 'Avance real', despachado: 'Despachado', en_bodega: 'En bodega', avance: 'Avance', presentado: 'Presentado', total_clp: 'Total', retenido_clp: 'Retenido', dias_pago: 'Plazo pactado', descuento_mensual_pct: 'Descuento del factoring'};
const deAgente = (k) => k === 'alba' ? 'Alba' : `Agente de ${AG[k].n}`;
function porque(a) {
  return `<details class="pq"><summary>¿En qué se basa?</summary><ul>${a.evidencia.map((e) => { const k = e.ref.split('/').pop(), v = e.valor; return `<li><b>${e.nombre || DATO[k] || 'Dato'}: ${typeof v !== 'number' ? (/^\d{4}-/.test(v) ? dia(v) : esc(v)) : /clp/.test(k) ? `$${n(v)}` : k === 'avance' ? `${n(v * 100)} %` : /pct|multa/.test(k) ? `${n(v, v % 1 ? 2 : 0)} %` : n(v)}</b>${e.cita ? ` «${esc(e.cita)}» Página ${e.pagina} del contrato.` : ''}<br><small>${e.documento ? `${e.nombre ? 'Fuente' : 'Segunda fuente'}: ${esc(e.documento)}` : 'Sin segunda fuente: conviene confirmarlo'}</small></li>`; }).join('')}</ul></details>`;
}
function filaAviso(o, a) {
  return `<li class="msj">${cara(a.agente, a.severidad)}<div><p class="quien"><b>${deAgente(a.agente)}</b> en ${o.nombre}<span class="luz ${ESTADO[a.severidad][0]}">${ESTADO[a.severidad][1]}</span></p><div class="globo"><a class="todo" href="#/obras/${o.id}/riesgos/${encodeURIComponent(a.id)}">${esc(a.titulo)}</a><p class="sug"><span>Sugiere: ${frase(a.accion_recomendada)}</span></p>${porque(a)}</div></div></li>`;
}
const filaNoticia = (x) => `<li class="msj">${cara('global')}<div><p class="quien"><b>Alba</b> sobre la economía<span class="etq">${x.obras.length ? `Toca a ${x.obras.length > 2 ? `${x.obras.length} obras` : x.obras.map((k) => OBRAS[k].nombre).join(' y ')}` : 'Para saber'}</span></p><div class="globo"><a class="todo noti" href="#/macroeconomia/${x.id}">${x.titulo}</a><p class="sug"><span>${x.baja}</span></p></div></div></li>`;
function listaAlertas() {
  const deObra = Object.values(OBRAS).flatMap((o) => avisosDe(o).map((a) => ({a, o}))).filter(({a, o}) => !decisiones[o.id + a.id]).sort((x, y) => SEV[x.a.severidad] - SEV[y.a.severidad] || (y.a.impacto_clp || 0) - (x.a.impacto_clp || 0));
  const macro = ['tpm', 'materiales', 'conflictos', 'ceec'].map(noticia);
  const fila = ({a, o}) => filaAviso(o, a);
  if (filtro === 'obras') return deObra.map(fila).join('');
  if (filtro === 'economia') return macro.map(filaNoticia).join('');
  return deObra.slice(0, 4).map(fila).join('') + macro.slice(0, 1).map(filaNoticia).join('') + deObra.slice(4, 5).map(fila).join('') + macro.slice(1, 2).map(filaNoticia).join('');
}
const min = (t) => t.charAt(0).toLowerCase() + t.slice(1);
function cartaCaso(c) {
  const d = decisiones[c.id + c.aviso];
  return `<a class="caso" href="#/obras/${c.id}/riesgos/${encodeURIComponent(c.aviso)}" data-maqueta="${c.id}"><svg viewBox="0 0 400 300" aria-hidden="true">${dibujo(c, 0)}</svg><div><h2>${c.nombre}<span class="luz ${d ? 'amarillo' : 'rojo'}">${d ? 'Decidido' : 'Mal'}</span></h2><p class="que">${c.corto}</p><p class="haz">Alba sugiere ${min(c.salidas[0][0])}.</p></div><b class="cifra num">${c.cifra}</b><span class="flecha">${ico('flecha')}</span></a>`;
}
const ECON = [['tpm', 'rojo', 'La tasa subió', 'Pedir plata al banco cuesta más'], ['materiales', 'rojo', 'Los materiales subieron', 'Construir cuesta más'], ['conflictos', 'rojo', 'El petróleo subió', 'Diésel y fletes cuestan más'], ['acero', 'verde', 'El acero bajó', 'Comprar fierro cuesta menos'], ['credito_inmobiliarias', 'verde', 'El crédito sigue disponible', 'El 90 % de los bancos no cambió sus condiciones']];
const otraObra = (o) => `<a class="linea" href="#/obras/${o.id}/${abiertos(o) ? 'riesgos' : 'situacion'}">${luz(o)}<span><b>${o.nombre}</b><small>${abiertos(o) ? `${abiertos(o)} cosas por revisar, sin urgencia` : 'Nada que decidir'}</small></span><span class="flecha">${ico('flecha')}</span></a>`;
let yaHablo = false;
const letra = (t) => yaHablo ? t : t.split(' ').map((p, i) => `<span class="pal" style="--i:${i}">${p}</span>`).join(' ');
const ORBE = '<span class="orbe" aria-hidden="true"></span>';
function recado(c) {
  const k = c.id + c.aviso, d = decisiones[k];
  return `<article class="recado"><div><p class="voz">${c.voz}</p><p>${c.lei}</p>${d ? `<p class="hecho">${ico('si')}<span>${d === 'Aprobado' ? `Listo, lo anoté. El siguiente paso lo da una persona: ${min(c.decide)}.` : 'Bien, no hago nada. Te lo recuerdo en el próximo reporte.'}</span></p><div class="acc"><button data-deshacer="${esc(k)}">Deshacer</button></div>` : `<p class="haria">${c.haria}</p><div class="acc"><button class="pri" data-decidir="Aprobado" data-clave="${esc(k)}">Sí, hazlo</button><button data-pregunta="¿Qué opciones tengo en ${c.nombre}?">¿Qué otras opciones hay?</button><button data-decidir="Rechazado" data-clave="${esc(k)}">Ahora no</button></div>`}</div><a class="foto" href="#/obras/${c.id}" data-maqueta="${c.id}"><svg viewBox="0 0 400 300" aria-hidden="true">${dibujo(c, 0)}</svg><span>${c.nombre}<span class="luz ${d ? 'amarillo' : 'rojo'}">${d ? 'Decidido' : 'Mal'}</span></span></a></article>`;
}
function inicio() {
  const faltan = CASOS.filter((c) => !decisiones[c.id + c.aviso]).length;
  const t = ['Listo. Ya decidiste sobre las tres obras.', 'Queda una obra que está mal.', 'Quedan dos obras que están mal.', 'Buenos días. Revisé tus cinco obras y tres están mal.'][faltan];
  const html = `<div class="carta ${yaHablo ? '' : 'nueva'}"><header class="dice-alba">${ORBE}<div><p class="yo-soy">Alba, tu agente</p><h1>${letra(t)}</h1><details class="hice"><summary>Qué revisé</summary><ol><li>Leí el correo de la inmobiliaria y cambié el plazo de pago a 75 días.</li><li>Calculé la caja de cada obra que la tiene cargada.</li><li>Abrí la carta Gantt de Colegio y el estudio de suelo de Mirador.</li><li>Pedí a los cinco agentes que revisaran y comparé sus datos con una segunda fuente.</li><li>Preparé las salidas. No envié, pagué ni firmé nada.</li></ol></details></div></header>
  ${[...CASOS].reverse().map(recado).join('')}
  <section class="recado solo"><div><p class="voz">Lo demás puede esperar.</p><p><a href="#/obras/mall-poniente/riesgos">Mall Poniente</a> tiene dos cosas por revisar, sin urgencia. <a href="#/obras/edificio-norte">Edificio Norte</a> va bien.</p>
  <p>Afuera, tres cosas te perjudican: subieron <a href="#/macroeconomia/tpm">la tasa</a>, <a href="#/macroeconomia/materiales">los materiales</a> y <a href="#/macroeconomia/conflictos">el petróleo</a>. Una te ayuda: <a href="#/macroeconomia/acero">el acero bajó en el país</a> (dato de junio). Sirve para pelear la cotización cara de Mirador.</p><div class="acc"><a class="boton" href="#/reporte">Ver el reporte</a></div></div></section>
  <form id="pide"><label class="saltar" for="pide-t">Escríbele a Alba</label><input id="pide-t" placeholder="Respóndele a Alba o pídele algo" autocomplete="off" maxlength="300"><button class="pri">Enviar</button></form></div>`;
  yaHablo = true;
  return html;
}
function reporte() {
  return `<div class="cabeza"><div><h1>El reporte que llega al correo</h1><p>Un correo con los avisos y un PDF con los tres casos. Aquí es un ejemplo: no se envió.</p></div></div><article class="correo"><header><span class="cara">${ico('alba')}<i>${ico('chispa')}</i></span><div><h2>Tres obras necesitan una decisión</h2><small>De: Bunker. Para: gerencia. Domingo 20 de diciembre, 8:00</small></div></header>
  <div class="texto"><p>Hola:</p><p>Revisé tus obras. Estas tres necesitan que decidas:</p><ul>${CASOS.map((c) => `<li><b>${c.nombre}: ${c.cifra}.</b> ${c.corto}. Propuesta: ${c.salidas[0][0].charAt(0).toLowerCase() + c.salidas[0][0].slice(1)}.</li>`).join('')}</ul><p>El detalle está en el PDF adjunto. No firmé, pagué ni envié nada a terceros.</p><p>Alba, de Bunker</p></div>
  <a class="adjunto" href="reporte-bunker.pdf" target="_blank"><span class="logo" style="background:#cf3200">PDF</span><span><b>reporte-bunker.pdf</b><small>4 páginas. Resumen y una página por caso</small></span><span class="etq ok">Abrir</span></a></article>`;
}

function obras() {
  return cartera(Object.values(OBRAS),avisosDe,caso);
}

function contexto(id,fase) {
  const o = OBRAS[id];
  if (!/^T[123]$/.test(fase)) return o;
  const etapa = Number(fase[1])-1;
  return etapa===o.etapa ? o : {...o,etapa,simulada:true};
}
function simularPestana(o,tab) {
  const d=escenario(o), cierre=o.etapa===2;
  if (tab==='riesgos') {
    const accion=cierre ? d.responder('multas') : d.responder('cemento sube 20%');
    return nota(cierre?'Verificar cumplimiento':'Evaluar el alza del cemento', accion)
      + nota('Antes de decidir',cierre?'Confirma el pago y la cláusula de multa con el contrato.':'Escenario de +20 %. Contrasta las cotizaciones antes de ajustar el presupuesto.');
  }
  if (tab==='planificacion' && !cierre) return nota('Programa pendiente','La simulación de cemento no trae una carta Gantt. Vuelve al corte de la obra para revisar el programa disponible.');
  return `<section class="hoja"><h2>${cierre?(tab==='caja'?'Flujo de pagos':'Calendario de pagos'):'Presupuesto de cemento'}</h2>
    <p>${cierre && tab==='caja'?d.flujo:d.resumen}</p>${dl(d.filas)}</section>`;
}
function contenido(o,tab,aviso) {
  const lista=avisosDe(o), pendientes=lista.filter(a=>!decisiones[o.id+a.id]);
  if(tab==='situacion') return detalleObra(o,pendientes.slice(0,2),caso(o.id),porque,mm,pendientes.length,lista);
  let principal;
  if(o.simulada) principal=simularPestana(o,tab);
  else if(tab==='riesgos') principal=riesgos(o,aviso);
  else {
    const vista=o.vistas?.[tab] || (tab==='caja'?caja:planificacion);
    const aplica = o.id==='mirador' ? tab==='caja' : tab==='planificacion';
    const extra=o.vistas ? (aplica ? o.vistas.desviaciones() : '') : desviaciones(o,tab);
    principal=vista(o)+(extra?`<details class="comparar"><summary>${tab==='caja'?'Ver diferencias de montos y plazos':'Ver desviaciones de avance y materiales'}</summary>${extra}</details>`:'');
  }
  if(!o.simulada && tab==='caja') principal+=`<details class="comparar"><summary>Condiciones e hitos de la obra</summary>${(o.vistas?.etapa || etapa)(o)}</details>`;
  return `<div class="panel-obra con-chat"><div class="contenido-obra">${principal}</div>${chat(o,tab)}</div>`;
}
function obra(id, tab = 'situacion', aviso) {
  if (!Object.hasOwn(OBRAS, id) || !TABS.some(([k]) => k === tab)) return noHay();
  const o = contexto(id,aviso);
  const sufijo=o.simulada?'/T'+(o.etapa+1):'';
  const cant=abiertos(o);
  const accesoAlba='<button type="button" class="ir-alba">Preguntar a Alba ↓</button>';
  return `<a class="volver" href="#/obras">← Obras</a>
    <div class="cabeza cab-obra"><div><h1>${o.nombre}</h1><p>${o.simulada?'Simulación':'Datos'} al ${o.contrato && !o.simulada ? dia(o.contrato.fecha) : '19-12-2026'}</p></div>
    ${control(o)} ${o.simulada?`<a class="volver" href="#/obras/${id}/${tab}">Volver al corte de la obra</a>`:luz(o)}
    ${accesoAlba}<a class="volver" href="/home#/presupuesto" target="_top" data-presupuesto="${id}">Presupuesto</a><button id="exportar-obra">Exportar</button></div>
    <nav class="pestanas" style="display:flex" aria-label="${o.nombre}">${TABS.map(([k,t])=>`<a href="#/obras/${id}/${k}${sufijo}" ${k===tab?'aria-current="page"':''}>${t}${k==='riesgos' && !o.simulada && cant?' ('+cant+')':''}</a>`).join('')}</nav>
    ${contenido(o,tab,aviso)}`;
}
function etapasDe(hoy, cuerpos, id) {
  const t = [['T1', 'Antes', 'De la oferta al inicio de faenas'], ['T2', 'Durante', 'Del inicio a la recepción'], ['T3', 'Después', 'De la recepción al último cobro']];
  return `<div class="etapas">${t.map(([k, n, d], i) => `<section class="hoja etapa ${i === hoy ? 'hoy' : ''}"><header><b>${k}</b><span class="etq ${i === hoy ? 'ok' : ''}">${i < hoy ? 'Terminada' : i === hoy ? 'Hoy' : 'Pendiente'}</span></header><h2>${n}</h2><p>${d}</p>${cuerpos[i]}${i === hoy ? `<a class="boton pri" style="margin-top:16px" href="#/obras/${id}/riesgos">Ver lo que hay que decidir</a>` : ''}</section>`).join('')}</div>`;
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
  for (let k = lo; k <= hi; k += 200) s += `<line x1="${L}" x2="${W - R}" y1="${y(k)}" y2="${y(k)}" stroke="${k ? '#E4E0D8' : '#5F6573'}" stroke-width="${k ? 1 : 1.5}"/><text x="${L - 10}" y="${y(k) + 4}" text-anchor="end">${k < 0 ? '−' : ''}$${Math.abs(k)}</text>`;
  meses.forEach((f, i) => { if (i % (cel ? 4 : 2) === 0) s += `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${MES[+f.slice(5, 7) - 1]}${i && f.slice(5, 7) !== '01' ? '' : ` ${f.slice(0, 4)}`}</text>`; });
  for (const q of series) s += `<polyline fill="none" stroke="${q.c}" stroke-width="2.5" stroke-linejoin="round" points="${q.d.map((p, i) => `${x(i)},${y(p.saldo / 1e6)}`).join(' ')}"/>`;
  const ult = series.at(-1), min = ult.d.reduce((a, p, i) => p.saldo < ult.d[a].saldo ? i : a, 0);
  s += `<circle cx="${x(min)}" cy="${y(ult.d[min].saldo / 1e6)}" r="5" fill="${ult.c}" stroke="#FFFFFF" stroke-width="2"/><text class="dir" x="${x(min)}" y="${y(ult.d[min].saldo / 1e6) - 13}" text-anchor="middle">${mm(ult.d[min].saldo)}</text><line class="cruz" y1="${T}" y2="${H - B}" stroke="#5F6573" visibility="hidden"/>`;
  grafico.ahora = {series, x, W, L, R, meses};
  return `${series.length > 1 ? `<div class="leyenda">${series.map((q) => `<span><i style="--c:${q.c}"></i>${q.n}</span>`).join('')}</div>` : ''}<div class="grafico" tabindex="0" role="img" aria-label="Saldo de caja por mes. La tabla de abajo tiene todos los valores"><svg viewBox="0 0 ${W} ${H}">${s}</svg><div class="tip" hidden></div></div>
  <details><summary>Ver la tabla</summary><div class="desliza"><table><tr><th>Mes</th>${series.map((q) => `<th class="num">${q.n}</th>`).join('')}</tr>${meses.map((f, i) => `<tr><td>${mes(f)}</td>${series.map((q) => `<td class="num">${mm(q.d[i].saldo)}</td>`).join('')}</tr>`).join('')}</table></div></details>`;
}
function caja(o) {
  const N = 12, malo = o.meta.peor_saldo_clp < 0, base = {n: 'Si paga a 30 días', c: '#2F4A6D', d: D.caja[30].slice(0, N)};
  const s = o.salidas, orden = malo ? [...s.opciones].sort((a, b) => (b.id === s.recomendada) - (a.id === s.recomendada) || b.alcanza - a.alcanza) : [];
  return `<div class="dos"><section class="hoja"><h2>${malo ? `La caja cruza cero en ${mes(o.meta.cruza_en)}` : 'La caja no baja de cero'}</h2><p style="margin:4px 0 14px;color:var(--gris)">Saldo a fin de mes en millones de pesos. Las obras con el mismo plazo comparten una serie de ejemplo.</p>${grafico(malo ? [base, {n: 'Si paga a 75 días, como avisó', c: '#B8622E', d: D.caja[75].slice(0, N)}] : [{...base, n: 'Saldo'}])}</section>
  <div class="pila"><section class="hoja">${dl(malo ? [['Primer mes sin caja', mes(o.meta.cruza_en)], ['Peor mes', mes(o.meta.peor_mes)], ['Falta', mm(-o.meta.peor_saldo_clp)], ['La caja aguanta pagos hasta a', `${s.equilibrio_dias} días`]] : [['Pagan a', `${o.pago.dias_avisados} días`], ['Peor mes, a 6 meses', mes(o.meta.peor_mes)], ['Saldo en ese mes', mm(o.meta.peor_saldo_clp)]])}</section>
  ${malo ? `<section class="hoja"><h2>Salidas</h2><p>Primero pide un calendario de pago a 45 días: no cuesta. Si no aceptan:</p><ul class="opciones" style="margin-top:14px">${orden.map((x) => `<li class="${x.id === s.recomendada ? 'si' : ''}"><b>${esc(x.nombre)}</b><span class="num">${x.costo_clp ? mm(x.costo_clp) : 'Sin costo'}</span><small>${x.id === s.recomendada ? 'La que menos cuesta, de las que alcanzan' : x.alcanza ? 'Alcanza' : x.por_que_no ? 'No alcanza el cupo de $200 millones' : 'No alcanza'}</small></li>`).join('')}</ul><p style="margin:12px 0"><small>Costo en 10 meses, con tasas supuestas.</small></p><a class="boton pri" href="#/obras/edificio/riesgos/${encodeURIComponent('financiamiento/pago/salida')}">Revisar y decidir</a></section>` : ''}</div></div>`;
}
function riesgos(o, marcado) {
  const lista = avisosDe(o).sort((a,b)=>Number(!!decisiones[o.id+a.id])-Number(!!decisiones[o.id+b.id]));
  if (!lista.length) return `<section class="hoja"><h2>No hay riesgos abiertos</h2><p>Los cinco agentes revisaron la obra y no encontraron nada que decidir.</p></section>`;
  return `<h2 class="titulo-decisiones">${abiertos(o)} pendientes · ${lista.length-abiertos(o)} revisadas</h2><div class="pila" style="gap:12px">${lista.map((a) => {
    const d = decisiones[o.id + a.id];
    return `<article class="riesgo ${a.severidad} ${a.id === marcado ? 'marcado' : ''}" data-aviso="${esc(a.id)}">${cara(a.agente, a.severidad)}<div><p class="quien"><a href="#/agentes/${a.agente}"><b>${deAgente(a.agente)}</b></a><span class="luz ${ESTADO[a.severidad][0]}">${ESTADO[a.severidad][1]}</span></p><h3>${esc(a.titulo)}</h3><p class="sug"><span>Sugiere: ${esc(a.accion_recomendada)}</span></p>${porque(a)}<small>Decide: ${esc(a.decide)}</small><div class="acc">${d ? `<span class="etq ok">${d}</span><button data-deshacer="${esc(o.id + a.id)}">Deshacer</button>` : `<button class="pri" data-decidir="Aprobado" data-clave="${esc(o.id + a.id)}">Aprobar</button><button data-decidir="Rechazado" data-clave="${esc(o.id + a.id)}">Rechazar</button>`}</div></div><div class="monto num">${a.impacto_clp ? `${mm(a.impacto_clp)}<small>${enJuego(a)}</small>` : ''}</div></article>`;
  }).join('')}</div>`;
}
function planificacion(o) {
  const a = Date.parse('2026-10-01'), z = Date.parse('2027-08-01'), pos = (f) => (Date.parse(f) - a) / (z - a) * 100, hoy = pos('2026-12-18');
  const at = (p) => o.avisos.find((x) => x.agente === 'planificacion' && x.id.includes(p.id));
  return `<section class="hoja"><div class="barra"><h2>Programa de la obra</h2><div class="leyenda"><span><i style="--c:var(--apagado);height:12px"></i>Programado</span><span><i style="--c:var(--serie);height:12px"></i>Avance real</span><span><i style="--c:#fff;width:3px;height:16px"></i>Hoy</span></div></div><div class="desliza"><div class="gantt"><div class="f"><span></span><div class="ejes">${[9, 10, 11, 0, 1, 2, 3, 4, 5, 6].map((m) => `<span>${MES[m]}</span>`).join('')}</div></div>
  ${o.partidas.map((p) => `<div class="f"><span><b>${p.nombre.split(',')[0]}</b><br><small>${p.nombre.split(',')[1] || ''}</small></span><div class="pista" title="${p.nombre}: ${dia(p.inicio)} a ${dia(p.termino)}, avance ${p.avance_pct} %"><div class="b" style="left:${pos(p.inicio)}%;width:${pos(p.termino) - pos(p.inicio)}%"><i style="width:${p.avance_pct}%"></i></div><div class="hoyl" style="left:${hoy}%"></div></div></div>`).join('')}</div></div></section>
  <section class="hoja desliza" style="margin-top:20px"><table><tr><th>Partida</th><th>Inicio</th><th>Término</th><th class="num">Programado</th><th class="num">Real</th><th>Estado</th></tr>${o.partidas.map((p) => `<tr><td>${p.nombre}${p.critica ? ' <span class="etq">Crítica</span>' : ''}</td><td class="num" style="text-align:left">${dia(p.inicio)}</td><td class="num" style="text-align:left">${dia(p.termino)}</td><td class="num">${p.avance_programado_pct} %</td><td class="num">${p.avance_pct} %</td><td>${at(p) ? `<a href="#/obras/${o.id}/riesgos/${encodeURIComponent(at(p).id)}">${at(p).titulo.match(/entre (\d+) y (\d+) días/)?.[0].replace('entre', 'Entre') ?? 'Atrasada'} de atraso</a>` : p.avance_programado_pct ? 'Al día' : 'Por empezar'}</td></tr>`).join('')}</table></section>`;
}
function desviaciones(o,tab) {
  const av = o.partidas.filter((p) => p.avance_programado_pct), mat = o.materiales.map((m) => ({...m, debe: m.avance * m.presupuesto_total, usado: m.despachado - m.en_bodega}));
  const riel = (real, plan, max, mal) => `<div class="riel ${mal ? 'mal' : ''}"><i style="width:${real / max * 100}%"></i><b style="left:calc(${plan / max * 100}% - 1px)"></b></div>`;
  const dif = (x, u) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${n(Math.abs(x))} ${u}`;
  const plata = [['Días para que paguen', o.pago.dias_pactados, o.pago.dias_avisados, 'días']];
  return `<div class="leyenda" style="margin-bottom:14px"><span><i style="--c:var(--serie);height:12px"></i>Real</span><span><i style="--c:var(--falta);height:12px"></i>Real, con desviación en contra</span><span><i style="--c:#fff;width:3px;height:16px"></i>Lo planificado</span></div><div class="dos" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))">
  ${tab==='planificacion'?`  <section class="hoja"><h2>Avance de la obra</h2><div class="desv">${av.map((p) => `<div class="d"><span>${p.nombre}</span><b class="num">${dif(p.avance_pct - p.avance_programado_pct, 'puntos')}</b>${riel(p.avance_pct, p.avance_programado_pct, 100, p.avance_pct < p.avance_programado_pct)}<small>${p.avance_pct} % real, ${p.avance_programado_pct} % programado</small></div>`).join('')}</div></section>
  <section class="hoja"><h2>Materiales usados</h2><div class="desv">${mat.map((m) => `<div class="d"><span>${m.nombre}</span><b class="num">${dif(Math.round(m.usado - m.debe), m.unidad)}</b>${riel(m.usado, m.debe, Math.max(m.usado, m.debe) * 1.2, o.avisos.some((a) => a.id === `materiales/${m.id}/sobreconsumo`))}<small>${n(m.usado)} usados, ${n(m.debe)} según el avance</small></div>`).join('')}</div></section>
`:`  <section class="hoja"><h2>Pagos</h2><div class="desv">${plata.map(([t, p, r, u]) => `<div class="d"><span>${t}</span><b class="num">${r === p ? 'Sin cambio' : dif(r - p, u)}</b>${riel(r, p, 90, r > p)}<small>${r} avisados, ${p} pactados</small></div>`).join('')}</div>${o.meta.peor_saldo_clp < 0 ? `<p style="margin-top:16px">Esta es la desviación que deja a la obra sin caja. <a href="#/obras/${o.id}/caja">Ver la caja</a></p>` : ''}</section>`}</div>`;
}

// Suma mes a mes las tres obras que tienen caja cargada
function general() {
  const con = Object.values(OBRAS)
    .filter(o => D.caja[o.pago?.dias_avisados])
    .map(o => ({o, d: D.caja[o.pago.dias_avisados].slice(0, 12)}));
  if (!con.length || !con[0].d.length || con.some(c => c.d.length !== con[0].d.length ||
      c.d.some((x, i) => x.mes !== con[0].d[i].mes || !Number.isFinite(x.saldo)))) {
    return nota('Caja general', 'Faltan saldos comparables para los mismos meses.');
  }
  const total = con[0].d.map((x, i) => ({mes: x.mes, saldo: con.reduce((s, c) => s + c.d[i].saldo, 0)})), peor = total.reduce((a, b) => b.saldo < a.saldo ? b : a), bien = peor.saldo > 0;
  return `<div class="cabeza"><div><h1>${bien ? 'El saldo conjunto es positivo' : 'El saldo conjunto llega a cero o menos'}</h1><p>Proyección de ${con.length} de ${Object.keys(OBRAS).length} obras. Quedan fuera ${Object.values(OBRAS).filter(o => !con.some(c => c.o === o)).map(o => o.nombre).join(' y ')}.</p></div><span class="luz ${bien ? 'amarillo' : 'rojo'}">${bien ? 'Ojo' : 'Mal'}</span></div>
  <div class="dos"><section class="hoja"><h2>Caja de las obras incluidas</h2><p style="margin:4px 0 14px">Saldo a fin de mes en millones de pesos. Las obras con el mismo plazo comparten una serie de ejemplo.</p>${grafico([{n: 'Saldo', c: '#2F4A6D', d: total}])}</section>
  <section class="hoja"><h2>Obra por obra, en ${mes(peor.mes)}</h2>${con.map(({o, d}) => { const v = d.find((x) => x.mes === peor.mes).saldo; return `<a class="linea" href="#/obras/${o.id}/caja"><span class="luz ${v < 0 ? 'rojo' : 'verde'}">${v < 0 ? 'Mal' : 'Bien'}</span><b>${o.nombre}</b><span class="num val">${mm(v)}</span></a>`; }).join('')}<div class="linea"><span></span><b>Total de las obras incluidas</b><b class="num">${mm(peor.saldo)}</b></div><p style="margin-top:12px"><small>Para usar esa plata en Edificio T3, finanzas debe confirmar que se puede mover entre obras.</small></p></section></div>`;
}
function macro() {
  const otras = NOTICIAS.filter((x) => !ECON.some((e) => e[0] === x.id));
  return `<div class="cabeza"><div><h1>Macroeconomía</h1><p>Qué está pasando afuera y si te ayuda o te perjudica.</p>${leido ? `<p><small>${leido}</small></p>` : ''}</div></div><section class="hoja">${ECON.map(([id, c, t, d]) => `<a class="linea" href="#/macroeconomia/${id}"><span class="luz ${c}">${c === 'rojo' ? 'Mal' : 'Bien'}</span><span><b>${t}</b><small>${d}</small></span><span class="num val">${noticia(id).v}</span></a>`).join('')}</section>
  <details class="mas hoja"><summary>Ver otros datos</summary>${otras.map((x) => `<a class="linea" href="#/macroeconomia/${x.id}"><span></span><span><b>${x.titulo}</b><small>${x.ef}</small></span><span class="num val">${x.v}</span></a>`).join('')}</details>`;
}
function unaNoticia(id) {
  const x = noticia(id), d = x && detalle(id);
  if (!x) return noHay();
  const e = D.escenarios, caso = x.caso && e[x.caso];
  const fuente = d.nombreFuente || new URL(d.fuente).hostname.replace('www.', '');
  return `<a class="volver" href="#/macroeconomia">← Macroeconomía</a><div class="cabeza"><div><h1>${x.titulo}</h1><p>${x.baja}</p></div></div><div class="dos"><div class="pila"><section class="hoja"><h2>Qué significa para cada uno</h2><div class="cadena"><div><h3>Constructora</h3><p>${esc(d.constructora)}</p></div><div><h3>Inmobiliaria</h3><p>${esc(d.inmobiliaria)}</p></div><div><h3>Contratista</h3><p>${esc(d.contratista)}</p></div></div></section>
  ${caso ? `<section class="hoja"><h2>Si empeora: efecto en Edificio T3</h2><p>${esc(caso.nombre)}.</p><div class="cifras" style="margin-top:16px"><div><small>Peor saldo, sin ese escenario</small><span class="gordo num">$${n(e.hoy.peor)} millones</span><small>${e.hoy.mes}</small></div><div><small>En ese escenario</small><span class="gordo num">$${n(caso.peor)} millones</span><small>${caso.mes}</small></div></div><p style="margin-top:14px"><small>Simulación: los dos saldos suponen pagos a 30 días. No incluyen el atraso a 75 días ni el costo de tomar una línea del banco.</small></p></section>` : ''}</div>
  <div class="pila"><section class="hoja"><small>Último dato</small><span class="gordo num">${x.v}</span><p style="margin-top:10px"><a href="${esc(d.fuente)}" target="_blank" rel="noopener">Ver la fuente: ${esc(fuente)}</a></p></section><section class="hoja"><h2>Obras que toca</h2><div>${x.obras.length ? x.obras.map((k) => `<a class="obra-f" href="#/obras/${k}/${x.ir}"><span><b>${OBRAS[k].nombre}</b>${luz(OBRAS[k])}</span><small>Ver ${TABS.find((t) => t[0] === x.ir)[1].toLowerCase()}</small></a>`).join('') : '<p>Ninguna obra tiene una alerta por este dato.</p>'}</div></section></div></div>`;
}

function agentes(id) {
  if (!id && self !== top) return ''; // La barra abre la oficina en vivo.
  if (!id) return `<div class="cabeza"><div><h1>Oficina de agentes</h1>
    <p>Explora la oficina o entra a Economía. Selecciona un personaje para conocer su función.</p></div>
    <a class="boton" href="#/agentes/caja">Fichas y permisos</a></div>
    <iframe class="oficina-agentes" title="Oficina interactiva de Bunker · Demostración sin eventos en vivo" src="../agentes.html?modo=muestra"></iframe>`;
  if (!Object.hasOwn(AG, id)) return noHay();
  const a = AG[id];
  if (!a) return noHay();
  const act = !pausados.has(id), hall = Object.values(OBRAS).flatMap((o) => o.avisos.filter((x) => x.agente === id).map((x) => ({x, o})));
  const fijo = (t) => `<span class="der candado">${ico('candado')}${t}</span>`;
  const per = [[`Leer`, a.lee, '<span class="der etq ok">Permitido</span>'], ['Proponer', a.propone, '<span class="der etq ok">Permitido</span>'],
    ['Guardar', a.guarda || 'No cambia ningún dato', a.guarda ? '<span class="der etq ok">Limitado</span>' : fijo('No puede')], ['Redactar borradores', a.redacta ? 'Para que una persona los revise' : 'No escribe mensajes', a.redacta ? '<span class="der etq ok">Permitido</span>' : fijo('No puede')],
    ['Aprobar, enviar, pagar o firmar', 'Siempre lo hace una persona', fijo('Bloqueado')]];
  return `<div class="cabeza"><div><a class="volver" href="#/agentes">← Volver a la oficina</a><h1>Fichas y permisos</h1></div></div><div class="agentes"><section class="hoja lista" style="padding:16px 12px">${['Revisan cada obra', 'Coordinan', 'Conversa contigo'].map((g, i) => `<h3>${g}</h3>${Object.entries(AG).filter(([, x]) => x.g === i).map(([k, x]) => `<a href="#/agentes/${k}" ${k === id ? 'aria-current="page"' : ''}><span class="sello">${ico(k)}</span>${x.n}${pausados.has(k) ? '<span class="etq">En pausa</span>' : ''}</a>`).join('')}`).join('')}</section>
  <div class="pila"><section class="hoja"><div class="barra"><h2>${a.n}</h2><label style="display:flex;gap:10px;align-items:center">${act ? 'Activo' : 'En pausa'}<input class="sw" type="checkbox" data-pausa="${id}" ${act ? 'checked' : ''}></label></div><p>${a.que}</p></section>
  <section class="hoja"><h2>Permisos</h2><ul class="perm">${per.map(([t, d, x]) => `<li><b>${t}</b><small>${esc(d)}</small>${x}</li>`).join('')}</ul></section>
  <section class="hoja"><h2>Obras que puede ver</h2><ul class="perm">${Object.values(OBRAS).map((o) => `<li><b>${o.nombre}</b><small>${a.g === 0 ? 'Con un permiso de cinco minutos por revisión' : 'Solo de tu empresa'}</small><input class="sw der" type="checkbox" aria-label="${a.n} puede ver ${o.nombre}" data-ver="${id}/${o.id}" ${sinObra.has(`${id}/${o.id}`) ? '' : 'checked'}></li>`).join('')}</ul></section>
  ${hall.length ? `<section class="hoja"><h2>Lo último que encontró</h2><ul class="mensajes">${hall.map(({x, o}) => filaAviso(o, x)).join('')}</ul></section>` : ''}</div></div>
  <section class="hoja desliza" style="margin-top:20px"><h2>Todos los permisos</h2><table class="matriz"><tr><th>Agente</th><th>Lee</th><th>Propone</th><th>Guarda</th><th>Redacta</th><th>Envía, paga o firma</th></tr>${Object.entries(AG).map(([k, x]) => `<tr><td><a href="#/agentes/${k}">${x.n}</a></td>${[1, 1, x.guarda, x.redacta, 0].map((s) => s ? `<td>${ico('si')}<span class="saltar">Sí</span></td>` : '<td class="no">No</td>').join('')}</tr>`).join('')}</table></section>`;
}

function integraciones(marcada) {
  const carta = (a) => `<article class="hoja app ${a.id === marcada ? 'marcado' : ''}"><header>${dibujoApp(a)}<div><h3>${a.n}</h3><small>${a.ver ? 'Datos públicos cargados' : a.on ? 'Conectada (simulado)' : 'Sin conectar'}</small></div></header><p>${a.que}</p><div class="etqs">${a.ag.map((k) => `<a class="etq" href="#/agentes/${k}">${ico(k)}${AG[k].n}</a>`).join('')}</div>${a.ver ? `<a class="boton" target="_top" href="/alba-nueva.html#/${a.ver}">Ver obras</a>` : `<button class="${a.on ? '' : 'pri'}" data-app="${a.id}">${a.on ? 'Administrar' : 'Conectar'}</button>`}</article>`;
  return `<div class="cabeza"><div><h1>Integraciones</h1><p>Bunker lee lo que tu empresa ya usa. Cada conexión dice qué agentes reciben los datos.</p></div></div><h2 class="grupo" style="margin-top:0">Google</h2><div class="integra">${APPS.filter((a) => !a.g).map(carta).join('')}</div><h2 class="grupo">Software de construcción</h2><div class="integra">${APPS.filter((a) => a.g === 1).map(carta).join('')}</div><h2 class="grupo">Mercado y canales</h2><div class="integra">${APPS.filter((a) => a.g === 2).map(carta).join('')}</div>`;
}
const noHay = () => `<div class="cabeza"><div><h1>No encontramos esta página</h1><p><a href="#/">Volver al inicio</a></p></div></div>`;

// --- navegación y eventos
function menu(sec, a, b, total, sufijo) {
  const aqui = (x) => x ? 'aria-current="page"' : '';
  $('#menu').innerHTML = MENU.map(([k, t, i]) => {
    const ab = abierto.has(k), sub = SUB[k]?.();
    return `<div class="sec ${k === sec ? 'activa' : ''}"><div class="fila"><a href="#/${k}" data-sec="${k}" title="${t}" ${aqui(k === sec && (!a || !sub))}>${ico(i)}<span class="t">${t}</span>${k === 'obras' && total ? `<span class="cuenta" aria-label="${total} alertas">${total}</span>` : ''}</a>${sub ? `<button data-abre="${k}" aria-expanded="${ab}" aria-controls="sub-${k}" aria-label="${ab ? 'Cerrar' : 'Abrir'} ${t}">${ico('abajo')}</button>` : ''}</div>
    ${sub ? `<ul id="sub-${k}" ${ab ? '' : 'hidden'}>${sub.map(([id, nom, c, color]) => { const ac = k === sec && a === id; return `<li><a href="#/${k}/${id}" ${aqui(ac && k !== 'obras')} ${ac ? 'class="en"' : ''}>${color ? `<span class="luz ${color}"></span>` : ''}${nom}${c ? `<span class="n">${c}</span>` : ''}</a>${k === 'obras' && ac ? `<ul>${TABS.map(([tk, tn]) => `<li><a href="#/obras/${id}/${tk}${sufijo}" ${aqui(tk === b)}>${tn}</a></li>`).join('')}</ul>` : ''}</li>`; }).join('')}</ul>` : ''}</div>`;
  }).join('');
  const cel = innerWidth < 820, ancho = cel ? document.body.classList.contains('cajon') : !document.body.classList.contains('corto');
  $('#barras').setAttribute('aria-expanded', ancho); $('#barras').title = ancho ? 'Cerrar el menú' : 'Abrir el menú';
}
let liberarVisor;
function pintar(mover) {
  let ruta;
  try { ruta = location.hash.replace(/^#\/?/, '').split('/').map(decodeURIComponent); }
  catch { ruta = ['invalida']; }
  if (Object.hasOwn(Object.prototype, ruta[0])) ruta = ['invalida'];
  // Conserva los enlaces anteriores sin volver a introducir pestañas.
  if (ruta[0]==='obras') {
    if (ruta[2]==='etapa') ruta[2]='situacion';
    if (ruta[2]==='desviaciones') ruta[2]=ruta[1]==='mirador'?'caja':'planificacion';
  }
  const [sec = '', a, b, c] = ruta;
  document.body.classList.toggle('b-chat', sec === 'chat');
  const total = Object.values(OBRAS).reduce((s, o) => s + abiertos(o), 0);
  menu(sec, a, b || 'situacion', total, /^T[123]$/.test(c) ? '/'+c : '');
  const v = {'': inicio, inicio: () => home(OBRAS, CASOS, decisiones, dibujo), obras: () => b === 'demo' && esDemo(a) ? demo(a) : a ? obra(a, b, c) : obras(), general, macroeconomia: () => a ? unaNoticia(a) : macro(), reporte, chat: () => vistaChat({otras: [[['mall-poniente', 'Mall Poniente'], 'amarillo', 'Ojo', '2 cosas por revisar'], [['edificio-norte', 'Edificio Norte'], 'verde', 'Bien', 'Nada que decidir']], decidido: (c) => decisiones[c.id + c.aviso], decidir: (c) => { decidir(c.id + c.aviso, 'Aprobado'); }}), agentes: () => agentes(a), integraciones: () => integraciones(a)}[sec] || noHay;
  liberarVisor?.();
  $('#vista').innerHTML = v();
  liberarVisor = $('.panel-obra') ? conectar(contexto(a,c),avisosDe(OBRAS[a]),caso(a),decisiones) : null;
  $('#variante').innerHTML = [['', 'A', 'Panel'], ['chat', 'B', 'Chat']].map(([k, l, t]) => `<a href="#/${k}" ${(k === 'chat') === (sec === 'chat') ? 'aria-current="true"' : ''} title="Variante ${l}: ${t}"><b>${l}</b><span class="t">${t}</span></a>`).join('');
  const fase = $('#fase-obra');
  const acceso=$('.ir-alba');
  if(acceso) acceso.onclick=()=>$('.chat-obra input').focus();
  if (fase) fase.onclick = e => {
    const boton=e.target.closest('button[data-fase]');
    if (!boton || boton.getAttribute('aria-pressed')==='true') return;
    window.addEventListener('hashchange',()=>$('#fase-obra [aria-pressed="true"]')?.focus({preventScroll:true}),{once:true});
    location.hash = '#/obras/'+a+'/'+(b || 'situacion')+'/'+boton.dataset.fase;
  };
  if (sec === 'inicio') conectarHome(preguntarDesdeInicio);
  if ($('.dm')) conectarDemo(a);
  if (self !== top) parent.postMessage({seccionCartera: location.hash}, location.origin);
  if (sec === 'chat') alMostrar();
  if (self !== top) {
    $('#vista').insertAdjacentHTML('afterbegin', '<p class="nota-demo">Demo · Datos de ejemplo · Decisiones de ejemplo en esta pestaña</p>');

  }
  $('.pestanas [aria-current], .lista [aria-current]')?.scrollIntoView({block: 'nearest', inline: 'center'});
  if (mover) { const m = $('.marcado'); if (m) m.scrollIntoView({block: 'center'}); else scrollTo(0, 0); $('#vista').focus({preventScroll: true}); }
}
$('.saltar').addEventListener('click', e => {
  e.preventDefault();
  $('#vista').focus();
});
let reloj;
function decir(t) { const p = $('#aviso'); p.textContent = t; p.classList.add('ver'); clearTimeout(reloj); reloj = setTimeout(() => p.classList.remove('ver'), 3500); }
function abrir(a) {
  const d = $('#dialogo');
  d.innerHTML = `<h2 id="dialogo-titulo">${a.on ? a.n : `Conectar ${a.n}`}</h2><ul class="perm"><li><b>Qué lee</b><small>${a.lee}</small></li><li><b>Qué no puede hacer</b><small>${a.no || 'Escribir, enviar ni borrar'}</small></li><li><b>Quién recibe los datos</b><small>${a.ag.map((k) => AG[k].n).join(', ')}</small></li></ul><div class="acc"><button data-cerrar>Cancelar</button><button class="pri" data-enchufe="${a.id}">${a.on ? 'Desconectar' : 'Conectar'}</button></div>`;
  d.showModal();
}
document.addEventListener('click', (e) => {
  const sec = e.target.closest('[data-sec]')?.dataset.sec;
  if (sec) { abierto.add(sec); document.body.classList.remove('corto'); if (location.hash.replace(/^#\//, '') === sec) pintar(); return; }
  if (!e.target.closest('aside')) document.body.classList.remove('cajon');
  const b = e.target.closest('button'), q = b?.dataset;
  if (!q) return;
  if (b.id === 'barras') { document.body.classList.toggle(innerWidth < 820 ? 'cajon' : 'corto'); pintar(); return; }
  if (q.abre) { abierto.has(q.abre) ? abierto.delete(q.abre) : abierto.add(q.abre); pintar(); $(`[data-abre=${q.abre}]`).focus(); }
  if (q.filtro) { filtro = q.filtro; pintar(); $(`[data-filtro=${filtro}]`).focus(); }
  if (q.decidir) { decidir(q.clave,q.decidir); const y = scrollY; pintar(); scrollTo(0, y); decir('Decisión de ejemplo en esta pestaña. No se envía ni se paga nada.'); }
  if (q.pregunta) preguntarDesdeInicio(q.pregunta);
  if (q.deshacer) { decidir(q.deshacer); pintar(); }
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
document.addEventListener('submit', (e) => { if (e.target.id !== 'pide') return; e.preventDefault(); const t = $('#pide-t').value; if (t.trim()) preguntarDesdeInicio(t); });
// El último movimiento del cuadro basta para calcular el giro o leer la curva.
const reducir = matchMedia('(prefers-reduced-motion:reduce)');
let cuadro;
document.addEventListener('pointermove', e => {
  cancelAnimationFrame(cuadro);
  const m = e.target.closest?.('[data-maqueta]'), g = e.target.closest?.('.grafico');
  const x = e.clientX;
  cuadro = requestAnimationFrame(() => {
    if (m?.isConnected && !reducir.matches) {
      const q = m.getBoundingClientRect();
      if (q.width) m.querySelector('svg').innerHTML = dibujo(caso(m.dataset.maqueta), ((x - q.left) / q.width - .5) * .55);
    }
    if (!g?.isConnected) {
      const t = $('.tip');
      if (t && !t.hidden) { t.hidden = true; $('.cruz').setAttribute('visibility', 'hidden'); }
      return;
    }
    const {W, L, R, meses} = grafico.ahora, r = g.getBoundingClientRect();
    if (!r.width) return;
    const i = Math.round(((x - r.left) / r.width * W - L) / (W - L - R) * (meses.length - 1));
    if (g.querySelector('.tip').hidden || i !== Number(g.dataset.i)) cruz(i);
  });
});
document.addEventListener('keydown', (e) => { if (e.target.matches?.('.grafico') && /Arrow(Left|Right)/.test(e.key)) { e.preventDefault(); cruz(+(e.target.dataset.i ?? -1) + (e.key === 'ArrowRight' ? 1 : -1)); } });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && document.body.classList.contains('cajon')) { document.body.classList.remove('cajon'); pintar(); $('#barras').focus(); } });
addEventListener('hashchange', () => {
  const [sec, a] = location.hash.slice(2).split('/');
  if (a) abierto.add(sec);
  // En el celular el cajón queda abierto al tocar una sección, para elegir dentro de ella
  if (a || !sec) document.body.classList.remove('cajon');
  pintar(true);
});
{ const s = location.hash.slice(2).split('/')[0]; if (s) abierto.add(s); }
pintar();

mercadoAlDia().catch(() => {});   // sin servidor queda lo cargado a mano
if (self !== top) document.documentElement.classList.add('en-marco');   // dentro de la aplicación manda el menú de afuera

document.addEventListener('click', e => {
  const a = e.target.closest('[data-presupuesto]');
  if (!a || self === top || e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  const url = new URL('/presupuesto.html',location.href);
  url.searchParams.set('obra',a.dataset.presupuesto);
  url.searchParams.set('nombre',OBRAS[a.dataset.presupuesto].nombre);
  parent.postMessage({bunkerIr:url.href},location.origin);
});
