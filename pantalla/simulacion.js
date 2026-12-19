// El botón «Simulación 3D», igual en la vista de Alba y en la oficina. Se ilumina cuando Alba dejó una lista.
// La frase sale de la conversación y solo viaja en la dirección. El registro de eventos no la lleva.
const DESDE = 'bunker-desde';
/** La última simulación que dejó Alba, o null si después el gerente aprobó otra cosa. */
export function ultimaSimulacion(mensajes) {
  const m = mensajes.findLast(x => x.de === 'asistente' && ['simulacion', 'borradores'].includes(x.tarjeta?.tipo));
  return m?.tarjeta.tipo === 'simulacion' && m.tarjeta.datos.frase || null;
}
export function mostrarSimulacion(boton, frase, sino = 'obra3d.html?proyecto=t3') {
  const lista = Boolean(frase);
  boton.href = lista ? `obra3d.html?describe=${encodeURIComponent(frase)}` : sino;
  if (boton.classList.contains('lista') !== lista) { boton.classList.toggle('lista', lista); boton.textContent = lista ? 'Simulación lista' : 'Simulación 3D'; }
}
/** Anota desde dónde se fue al 3D, para poder volver ahí. */
export function alIr3d(donde) {
  document.addEventListener('click', e => { if (e.target.closest('a[href^="obra3d"]')) try { sessionStorage.setItem(DESDE, donde()); } catch { /* sin memoria, vuelve a Alba */ } });
}
/** Al revés: la dirección a la que se vuelve. Solo acepta las dos páginas propias. */
export function volverDel3d() {
  let d = null; try { d = sessionStorage.getItem(DESDE); } catch { /* vuelve a Alba */ }
  return ['agentes.html', 'agentes.html#economia'].includes(d) ? [d, 'volver a los agentes'] : ['gerente.html', 'volver a Alba'];
}
