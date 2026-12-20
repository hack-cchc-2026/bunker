// Los dos enlaces al 3D, iguales en la vista de Alba y en la oficina:
// «Ver la obra en 3D» está siempre y siempre es el Edificio T3. «Simulación lista» aparece solo cuando Alba preparó una.
const DESDE = 'bunker-desde';
// La obra en 3D: solo hay simulación de esta obra y con estos plazos. Cada plazo nuevo necesita su archivo en pantalla/ y en la puerta.
export const EN_3D = {obra_id: 'edificio', base: 75, plazos: [60, 75, 90]};
export const ruta3d = (momento, dias) => EN_3D.plazos.includes(dias) ? `obra3d.html?${dias === EN_3D.base ? '' : `dias=${dias}&`}momento=${momento}` : '';
export const DECIDIDO = 'rescate&decidido=1';
// El cálculo que calza con lo que se aprueba: una prueba con otros días no sirve.
export function calculoEn(vistos, a) {
  if (a.confirmar !== 'aprobado') return null;
  const texto = String(a.texto ?? ''), pesos = n => `$${String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, '.')}`;
  for (const m of [...vistos].reverse()) {
    const f = m.tarjeta?.tipo === 'financiamiento' && m.tarjeta.datos.obra_id === a.obra_id ? m.tarjeta.datos : null, o = f?.opciones.find(x => x.id === f.recomendada);
    if (o && texto.toLowerCase().includes(o.nombre.toLowerCase()) && (!o.costo_clp || texto.includes(pesos(o.costo_clp)))) return {f, o};
  }
  return null;
}
// Los días del último correo o carta que Bunker leyó de esta obra: el 3D se abre con ese plazo, si está calculado.
// Los nombres de los archivos que subiste viajan en la dirección, para que el 3D diga con cuál se mueve la obra.
let plazo = '', carta = '', diasCarta = null, programa = '', ultimos = [];
const GANTT = 'bunker-gantt';   // al volver del 3D, la pantalla recarga: así no se olvida tu Gantt
// Recargar la página es empezar de nuevo: se olvida.
try { if (performance.getEntriesByType('navigation')[0]?.type === 'reload') sessionStorage.removeItem(GANTT); programa = sessionStorage.getItem(GANTT) ?? ''; } catch { /* sin memoria, se sube de nuevo */ }
export function plazoLeido(cartas) {
  const c = cartas?.find(c => c.leido && c.obra_id === EN_3D.obra_id), dias = c?.dias_avisados;
  diasCarta = dias ?? null;
  plazo = EN_3D.plazos.includes(dias) && dias !== EN_3D.base ? `&dias=${dias}` : '';
  carta = c?.medio === 'archivo' ? `&carta=${encodeURIComponent(c.de)}` : '';
  enlacesAl3d(ultimos);
}
/** La simulación con tus archivos: el plazo de la carta y las partidas de la Gantt. Sin carta, el pago es el pactado. */
export const rutaConArchivos = (dias = diasCarta ?? 30) => programa || carta ? `obra3d.html?proyecto=t3&archivos=1&dias=${dias}${carta}${programa}` : '';
/** Lo que recién se confirmó, antes de que la pantalla vuelva a preguntar. */
export function cartaUsada(nombre, dias) { diasCarta = dias; carta = `&carta=${encodeURIComponent(nombre)}`; return rutaConArchivos(); }
/** La última carta Gantt que subiste del Edificio T3: sus partidas mueven el 3D. */
export function ganttLeida(nombre, g) {
  if (!/\bT3\b/i.test(g.obra_nombre ?? '')) return;
  programa = `&gantt=${encodeURIComponent(g.id)}&programa=${encodeURIComponent(nombre)}`;
  try { sessionStorage.setItem(GANTT, programa); } catch { /* sigue en esta página */ }
  enlacesAl3d(ultimos);
  return rutaConArchivos();
}
/** La obra con lo que se aprobó y, si subiste una Gantt, con sus partidas. */
export const rutaDecidida = dias => { const r = ruta3d(DECIDIDO, dias); return r && programa ? `${rutaConArchivos(dias)}&momento=${DECIDIDO}` : r; };
// Si ya se aprobó cómo cubrir la caja, abre la obra rescatada. Un aviso nuevo de Alba la vuelve a dejar por decidir. Pedir una simulación no la cambia.
function rutaDeLaObra(vistos) {
  let aviso = null, aprobado = null;
  vistos.forEach((m, i) => {
    if (m.de !== 'asistente') return;
    const t = m.tarjeta, suya = t?.datos?.obra_id === EN_3D.obra_id;
    if (t?.tipo === 'borradores' && aviso) aprobado = aviso;
    else if (t?.tipo === 'financiamiento' && suya && vistos[i - 1]?.de !== 'gerente') aprobado = null;
    aviso = t?.tipo === 'aviso' && suya && t.datos.confirmar === 'aprobado' ? t.datos : null;
  });
  return aprobado && rutaDecidida(calculoEn(vistos, aprobado)?.f.dias_avisados) || rutaConArchivos() || `obra3d.html?proyecto=t3${plazo}`;
}
/** Pone al día los dos enlaces. La frase de la simulación sale de la conversación y solo viaja en la dirección. */
export function enlacesAl3d(mensajes) {
  ultimos = mensajes;
  document.querySelector('#ver-obra').href = rutaDeLaObra(mensajes);
  const frase = mensajes.findLast(m => m.tarjeta?.tipo === 'simulacion')?.tarjeta.datos.frase, lista = document.querySelector('#simulacion');
  if (frase) lista.href = `obra3d.html?describe=${encodeURIComponent(frase)}`;
  lista.hidden = !frase;   // al aparecer, se ilumina
}
/** Anota desde dónde se fue al 3D, para poder volver ahí. */
export function alIr3d(donde) {
  document.addEventListener('click', e => { if (e.target.closest('a[href^="obra3d"]')) try { sessionStorage.setItem(DESDE, donde()); } catch { /* sin memoria, vuelve a Alba */ } });
}
/** Al revés: la dirección a la que se vuelve. Solo acepta las dos páginas propias. */
export function volverDel3d() {
  let d = null; try { d = sessionStorage.getItem(DESDE); } catch { /* vuelve a Alba */ }
  if (d === 'gerente.html') return [d, 'volver a Alba'];
  return ['agentes.html', 'agentes.html#economia'].includes(d) ? [d, 'volver a los agentes'] : ['alba-nueva.html', 'volver a Alba'];
}
