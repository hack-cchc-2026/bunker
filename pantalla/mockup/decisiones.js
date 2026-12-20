// Sólo para el panel de ejemplo. No se escribe en los endpoints de decisiones de Alba.
const clave = 'bunker-panel-decisiones-v1';
export function leerDecisiones() {
  try {
    const filas = JSON.parse(sessionStorage.getItem(clave));
    if (Array.isArray(filas)) return filas.filter(f => typeof f?.obra==='string' && typeof f?.id==='string' &&
      typeof f?.titulo==='string' && ['Aprobado','Rechazado'].includes(f.estado));
  } catch { /* La pestaña puede bloquear el almacenamiento. */ }
  return [];
}
export function guardarDecisiones(obras, decisiones) {
  const filas = Object.values(obras).flatMap(o=>o.avisos.map(a=>({
    obra:o.id, id:a.id, titulo:o.nombre+' · '+a.titulo, estado:decisiones[o.id+a.id]
  })).filter(f=>f.estado));
  try { sessionStorage.setItem(clave,JSON.stringify(filas)); } catch { /* Sigue en memoria. */ }
  if (self!==top) parent.postMessage({registroDemo:filas},location.origin);
}
