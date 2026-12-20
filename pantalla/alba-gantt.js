// La carta Gantt que subió la persona: cuándo termina de verdad, los problemas mayores, las barras antes y después, y el Excel mejorado.
// Todo viene calculado del servidor. Los textos del archivo entran con textContent, nunca como HTML.
import {ROBOT} from './agentes-chat.js';
import {abrirExcel} from './ventana-excel.js';
const dia = f => Date.parse(`${f}T00:00:00Z`) / 864e5, MESES = 'ene feb mar abr may jun jul ago sep oct nov dic'.split(' ');
const corta = f => new Date(`${f}T00:00:00Z`).toLocaleDateString('es-CL', {day: 'numeric', month: 'long', timeZone: 'UTC'});
const larga = f => `${corta(f)} de ${f.slice(0, 4)}`, dias = n => n === 1 ? '1 día' : `${n} días`, mayuscula = t => t[0].toUpperCase() + t.slice(1);

async function descargar(g, boton, aviso) {
  if (boton.ariaDisabled === 'true') return;
  boton.ariaDisabled = 'true'; aviso.textContent = 'Preparando el Excel…';
  try {
    const r = await fetch(`/v1/gantt/${g.id}`, {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(60_000)});
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || 'No pude preparar el Excel. Toca de nuevo');
    const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = g.descarga; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30_000); aviso.textContent = `Descargado: ${g.descarga}`;
  } catch (e) { aviso.textContent = e.name === 'TimeoutError' || e instanceof TypeError ? 'No pude descargarlo. Revisa la conexión y toca de nuevo.' : `${e.message}.`; }
  boton.ariaDisabled = 'false';
}

const paso = (nodo, quien, hizo, nivel, permiso) => { const li = nodo('li', `p-${nivel}`); li.innerHTML = ROBOT; li.append(nodo('div', '', '', nodo('b', '', quien), nodo('span', '', hizo)), nodo('em', '', permiso)); return li; };
// El archivo nuevo se escribe recién cuando la persona lo abre: ahí aparece el Escritor en el chat.
async function abrir(g, boton, aviso, pasos, nodo) {
  if (boton.ariaDisabled === 'true') return;
  boton.ariaDisabled = 'true'; aviso.textContent = 'Abriendo el archivo…';
  try {
    await abrirExcel({ruta: `/v1/gantt/${g.id}?ver=1`, bajar: (b, dice) => descargar(g, b, dice), nota: `${g.inventado ? 'Datos inventados. ' : ''}Es una propuesta: la aprueba el jefe de obra. Tu archivo original sigue igual.`,
      pasos: [['Lector', 'Leyó tu Excel. No puede cambiarlo', 'Solo lee', 'lee'], ['Planificador', 'Movió las fechas y explicó por qué', 'Propone', 'propone'], ['Escritor', 'Creó este archivo nuevo', 'Escribe una copia', 'escribe'], ['Tú', 'Revisas y apruebas con el jefe de obra', 'Decide', 'decide']]});
    if (!pasos.querySelector('.p-escribe')) pasos.append(paso(nodo, 'Escritor', 'Creó un archivo nuevo', 'escribe', 'Escribe una copia'));
    aviso.textContent = 'Es una propuesta: la aprueba el jefe de obra. No cambié nada en Bunker.';
  } catch (e) { aviso.textContent = e.name === 'TimeoutError' || e instanceof TypeError ? 'No pude abrirlo. Revisa la conexión y toca de nuevo.' : `${e.message}.`; }
  boton.ariaDisabled = 'false';
}

function barras(g, nodo) {
  const todas = g.barras.flatMap(b => [...b.antes, ...b.despues]).map(dia), hoy = dia(g.medido), a = Math.max(Math.min(...todas), hoy - 45), b = Math.max(...todas) + 1, x = d => Math.min(100, Math.max(0, (d - a) / (b - a) * 100));
  const barra = (clase, [i, t]) => { const n = nodo('i', clase); n.style.left = `${x(dia(i))}%`; n.style.width = `${Math.max(.8, x(dia(t) + 1) - x(dia(i)))}%`; return n; };
  const meses = nodo('div', 'g-meses'), f = new Date(a * 864e5), paso = Math.ceil((b - a) / 30.4 / 9); f.setUTCDate(1); f.setUTCMonth(f.getUTCMonth() + 1);
  for (; f / 864e5 < b - 12; f.setUTCMonth(f.getUTCMonth() + paso)) { const m = nodo('span', '', MESES[f.getUTCMonth()]); m.style.left = `${x(f / 864e5)}%`; meses.append(m); }
  const caja = nodo('div', 'g-barras', '', nodo('p', 'g-clave', '', nodo('span', 'antes', 'Antes'), nodo('span', 'despues', 'Mejorado'), g.barras.some(b => b.manda) && nodo('span', 'manda', 'Manda el término')), meses);
  caja.setAttribute('role', 'img'); caja.setAttribute('aria-label', `Barras de ${g.barras.length} partidas, antes y después`);
  for (const p of g.barras) {
    const linea = nodo('span', 'g-hoy'); linea.style.left = `${x(hoy)}%`;
    const despues = barra(`despues${p.manda ? ' manda' : ''}`, p.despues);
    caja.append(nodo('div', 'g-fila', '', nodo('b', '', p.nombre), nodo('div', 'g-pista', '', linea, barra('antes', p.antes), despues)));
  }
  if (g.mas_barras) caja.append(nodo('p', 'despues', `Y ${g.mas_barras === 1 ? 'una partida más' : `${g.mas_barras} partidas más`} en el Excel.`));
  return caja;
}

/** Agrega a `caja` lo que Alba entendió y propone. `nodo` es el de alba-archivos.js. */
export function gantt(g, caja, nodo) {
  const atraso = dia(g.real) - dia(g.plan), gana = g.ganados > 0, fecha = f => f.slice(0, 4) === g.real.slice(0, 4) ? corta(f) : larga(f), nada = !g.cambia && !g.cuantos;
  caja.classList.add('g-caja');
  if (g.inventado) caja.querySelector('header b').after(nodo('span', 'g-invento', 'Datos inventados'));
  const pasos = nodo('ol', 'cadena', '', paso(nodo, 'Lector', `Leyó ${g.partidas === 1 ? 'una partida' : `${g.partidas} partidas`}`, 'lee', 'Solo lee'), paso(nodo, 'Planificador', g.cuantos ? `Encontró ${g.cuantos === 1 ? 'un problema' : `${g.cuantos} problemas`}` : 'No encontró problemas', 'coordina', 'Propone'));
  pasos.setAttribute('aria-label', 'Quién trabajó en tu archivo'); caja.append(pasos);
  const cabeza = nodo('div', 'g-cabeza', '', gana ? nodo('h3', 'g-gana', '', nodo('strong', '', dias(g.ganados)), nodo('span', '', atraso > 0 ? 'se pueden recuperar' : 'antes'))
    : nodo('h3', '', !g.con_predecesoras ? 'Falta saber qué partida espera a cuál' : nada ? 'Está bien armada: no hay nada que mover' : g.cambia ? 'No hay días que ganar, pero sí pagos que ordenar' : 'No encontré días que recuperar moviendo fechas'));
  const fechas = nodo('div', 'g-fechas', '', nodo('p', '', '', nodo('small', '', 'Como está hoy, termina'), nodo('b', '', larga(g.real))));
  caja.append(cabeza);
  if (gana) fechas.append(nodo('p', 'mejor', '', nodo('small', '', 'Con el programa mejorado'), nodo('b', '', larga(g.mejor))));
  caja.append(fechas);
  caja.append(nodo('p', 'g-dice', [g.imposible ? `El plan original no se podía cumplir. Decía ${fecha(g.plan)}, pero hay partidas que parten antes de que termine lo que esperan.` : atraso > 0 ? `Tu Excel decía ${fecha(g.plan)}: va ${dias(atraso)} tarde.` : gana ? `Termina ${dias(g.ganados)} antes si se quitan las esperas${g.en_fila ? ' y se hace a la vez lo que no depende entre sí' : ''}.` : 'Es la misma fecha que dice tu Excel.',
    g.lento !== g.real && `Si sigue igual de lento, termina el ${fecha(g.lento)}.`, !g.con_predecesoras && 'Agrega una columna «Predecesoras» y te digo cuál frena a las demás.', g.mes && `El mes con más gasto baja de ${g.mes[0]} a ${g.mes[1]}.`].filter(Boolean).join(' ')));
  if (g.cuantos) {
    const lista = nodo('ol', 'g-problemas');
    for (const p of g.problemas) lista.append(nodo('li', '', '', nodo('span', 'g-tipo', mayuscula(p.tipo)), nodo('span', 'g-dias', p.dias ? dias(p.dias) : ''), p.partida && nodo('h4', '', p.partida), nodo('p', '', `${p.que}.`), nodo('p', 'g-propone', `${p.propone}.`)));
    caja.append(nodo('h4', 'g-titulo', `Encontré ${g.cuantos === 1 ? 'un problema' : `${g.cuantos} problemas`}${g.cuantos > 3 ? '. Los tres mayores:' : ''}`), lista);
  }
  if (g.barras.length) caja.append(barras(g, nodo));
  const boton = Object.assign(nodo('button', 'g-baja', 'Descargar Excel'), {type: 'button'}), abre = Object.assign(nodo('button', 'pri g-abre', g.cambia ? 'Abrir archivo mejorado' : 'Abrir el análisis'), {type: 'button'}), aviso = nodo('p', 'despues', 'Es una propuesta: la aprueba el jefe de obra. No cambié nada en Bunker.');
  aviso.setAttribute('role', 'status'); boton.onclick = () => descargar(g, boton, aviso); abre.onclick = () => abrir(g, abre, aviso, pasos, nodo);
  if (g.sin_leer) caja.append(nodo('p', 'duda', `No usé ${g.sin_leer === 1 ? 'una fila' : `${g.sin_leer} filas`}: ${g.no_leidas.slice(0, 2).map(x => `${x.nombre ? `«${x.nombre}»` : `la fila ${x.fila}`} ${x.motivo}`).join('; ')}${g.sin_leer > 2 ? '; y más abajo el resto' : ''}.`));
  if (g.quedan.length) caja.append(nodo('h4', 'g-titulo', 'Queda sin resolver'), nodo('ul', 'g-lista', '', ...g.quedan.map(p => nodo('li', '', `${p}.`))));
  if (g.preguntas.length) caja.append(nodo('h4', 'g-titulo', 'Para el jefe de obra'), nodo('ul', 'g-lista', '', ...g.preguntas.map(p => nodo('li', '', p))));
  const mas = nodo('details', 'g-entendi', '', nodo('summary', '', 'Qué entendí de tu archivo'), nodo('ul', 'g-lista', '', nodo('li', '', `Hoja «${g.hoja}», ${g.partidas === 1 ? 'una partida' : `${g.partidas} partidas`}. Avance medido el ${corta(g.medido)}.`), nodo('li', '', `Columnas: ${g.columnas.join(', ')}.`),
    g.con_predecesoras && g.mandan.length && nodo('li', '', `Hoy mandan el término: ${g.mandan.join(', ')}.`), ...g.dudas.map(d => nodo('li', '', `${d}.`)), ...g.no_leidas.map(x => nodo('li', '', `Fila ${x.fila}${x.nombre ? `, «${x.nombre}»` : ''}: ${x.motivo}.`)), nodo('li', '', 'Todo está en días corridos.')));
  cabeza.append(nodo('div', 'botones', '', abre, boton)); caja.querySelector('.g-dice').after(aviso); caja.append(mas);
}
