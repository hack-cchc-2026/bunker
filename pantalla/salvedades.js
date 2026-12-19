// Lo que hay que saber antes de elegir una opción. Lo muestran mando.html y planilla.html con las mismas palabras, y Alba lo tiene al conversar.
export const AVISO_MENSUAL = 'Son saldos de fin de mes: hay que fijar la fecha de cada pago.';
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const monto = n => { const r = Math.round(Math.abs(n)); return `<span class="junto">$${String(r).replace(/\B(?=(\d{3})+$)/g, '.')} ${r === 1 ? 'millón' : 'millones'}</span>`; };

/** La cuenta reparte un pago a 45 días entre dos meses; uno real llega entero (docs/cifras.md, «El límite de los 45 días»). La cifra la calcula el agente. */
function siLlegaEntero(e) {
  if (!e) return '';
  const cuando = ' La cuenta reparte cada pago entre dos meses. Si llega entero en el segundo, ';
  if (!e.sin_caja) return `${cuando}la caja alcanza igual.`;
  return cuando + (Math.round(e.saldo_peor) < 0 ? `podrían faltar ${monto(e.saldo_peor)} en ${esc(e.mes_peor)}.` : `podría faltar caja en ${esc(e.mes_peor)}.`);
}

/** El límite de la cuenta mensual y la nota legal que manda la API con la opción elegida. */
export function salvedades(o) {
  const fechas = o?.id === 'calendario' && !o.constructora.sin_caja ? AVISO_MENSUAL + siLlegaEntero(o.entero) : '';
  const cupo = o?.id === 'linea' ? 'Supone que el banco presta todo el monto. Con un cupo menor no alcanza.' : '';
  return (fechas ? `<p class="salvedad"><b>Ojo con las fechas.</b> ${fechas}</p>` : '')
    + (cupo ? `<p class="salvedad"><b>Ojo con el cupo.</b> ${cupo}</p>` : '')
    + (o?.nota ? `<p class="salvedad"><b>Qué dice la ley.</b> ${esc(o.nota)} <span class="junto">No es asesoría legal.</span></p>` : '');
}
