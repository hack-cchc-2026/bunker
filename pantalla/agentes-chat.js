// Dentro del chat: a qué agentes llamó Alba para contestar, en el orden en que los llamó, y con qué permiso trabaja cada uno.
// Los nombres y los tiempos son los de las llamadas que hizo el servidor. Aquí solo se dibujan.
export const ROBOT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v3M6 7h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zM2 12v3M22 12v3M9 16h6"/><circle cx="9" cy="12" r="1.2"/><circle cx="15" cy="12" r="1.2"/></svg>';
const AGENTES = {caja: 'Caja', planificacion: 'Planificación', financiamiento: 'Financiamiento', materiales: 'Materiales', contratos: 'Contratos'};
const HACE = {caja: 'Calculó tu caja', planificacion: 'Corrió el programa', financiamiento: 'Comparó las salidas'};
const segundos = ms => ms < 100 ? 'menos de 0,1 s' : `${(ms / 1000).toFixed(1).replace('.', ',')} s`;
const paso = (nombre, hace, nivel, permiso) => `<li class="p-${nivel}">${ROBOT}<div><b>${nombre}</b><span>${hace}</span></div><em>${permiso}</em></li>`;

/** `agentes`: [{agente, veces, ms}] en orden. Vacío si la respuesta no llamó a ninguno. */
export function cadena(agentes) {
  const suyos = (agentes ?? []).filter(a => AGENTES[a.agente]);
  if (!suyos.length) return '';
  return `<ol class="cadena" aria-label="Agentes que trabajaron en esta respuesta">${paso('Alba', 'Entendió tu pregunta', 'pide', 'Pide tu sí')}${paso('Orquestador', `Llamó a ${suyos.length === 1 ? 'un agente' : `${suyos.length} agentes`}`, 'coordina', 'Coordina')}${
    suyos.map(a => paso(AGENTES[a.agente], HACE[a.agente] ?? 'Revisó la obra', 'lee', `Solo lee<small>${segundos(Number(a.ms) || 0)}</small>`)).join('')}</ol>`;
}
