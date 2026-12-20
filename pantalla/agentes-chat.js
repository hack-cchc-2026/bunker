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

// Lo que Alba va haciendo mientras contesta: qué herramienta usa y a qué agente llama. Igual en vivo y cuando termina.
const QUIEN = {...AGENTES, alba: 'Alba', orquestador: 'Orquestador', notificaciones: 'Notificaciones', buzon: 'Buzón', biblioteca: 'Biblioteca'};
const HERRAMIENTA = {avisos: 'lee los avisos', semaforo: 'revisa tus obras', plazo: 'mira el plazo de pago', correos: 'lee los correos', lectura: 'abre los documentos', financiamiento: 'compara las salidas',
  adverso: 'simula el caso', alza: 'calcula el alza', revisar: 'revisa la obra', decision: 'registra tu decisión', redactar: 'redacta la respuesta', correo: 'prepara el correo'};
const LLAVE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.5 6.5a4 4 0 0 0-5 5L4 17l3 3 5.5-5.5a4 4 0 0 0 5-5L15 12l-3-3z"/></svg>';
const esAgente = p => p.herramienta === 'agente' || p.quien === 'orquestador';
const dice = p => p.herramienta === 'agente' ? (HACE[p.quien] ?? 'Revisó la obra').replace(/^./, c => c.toLowerCase()) : HERRAMIENTA[p.herramienta] ?? p.herramienta;
function juntar(pasos) {   // la misma llamada repetida va en una sola línea
  const xs = new Map();
  for (const p of pasos) if (QUIEN[p.quien] && /^[a-z_-]+$/.test(p.herramienta)) {
    const k = `${p.quien}/${p.herramienta}`, y = xs.get(k);
    xs.set(k, y ? {...y, veces: y.veces + 1, listo: y.listo && p.listo, tardo: (y.tardo ?? 0) + (p.tardo ?? 0)} : {...p, veces: 1});
  }
  return [...xs.values()];
}
/** `pasos`: [{quien, herramienta, listo, tardo, estado}] */
export function pasosHtml(pasos) {
  const xs = juntar(pasos ?? []); if (!xs.length) return '';
  const agentes = xs.filter(esAgente).length, usos = xs.length - agentes, cuenta = [agentes && `${agentes} ${agentes === 1 ? 'agente' : 'agentes'}`, usos && `${usos} ${usos === 1 ? 'herramienta' : 'herramientas'}`].filter(Boolean).join(' y ');
  return `<div class="pasos"><p>Alba usó ${cuenta}</p><ol>${xs.map(p => `<li class="${esAgente(p) ? 'de-agente' : 'de-herramienta'}" data-listo="${p.listo ? 1 : 0}" data-estado="${p.estado === 'ok' ? 'ok' : 'duda'}">${esAgente(p) ? ROBOT : LLAVE}<b>${QUIEN[p.quien]}</b><span>${dice(p)}${p.veces > 1 ? ` ×${p.veces}` : ''}</span>${!p.listo ? '<i aria-hidden="true"></i>' : p.tardo >= 100 ? `<small>${segundos(Number(p.tardo))}</small>` : ''}</li>`).join('')}</ol></div>`;
}
export const ultimoPaso = pasos => { const p = juntar(pasos ?? []).at(-1); return p ? `${QUIEN[p.quien]} ${p.listo ? 'terminó' : dice(p)}…` : ''; };
