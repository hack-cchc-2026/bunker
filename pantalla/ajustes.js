// A qué hora revisa el correo el agente. La hora la guarda y la cumple el servidor: funciona aunque esta pantalla esté cerrada.
const $ = s => document.querySelector(s);
const pedir = async (ruta, method = 'GET', cuerpo) => {
  const r = await fetch(`/v1/${ruta}`, {method, signal: AbortSignal.timeout(10_000), headers: {'X-Bunker-Pantalla': '1', ...(cuerpo && {'Content-Type': 'application/json'})}, ...(cuerpo && {body: JSON.stringify(cuerpo)})});
  if (!r.ok) throw new Error(`respondió ${r.status}`);
  return r.json();
};
const hora = t => new Date(t).toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Santiago'});
let tocando = false;
function pintar(p) {
  if (!tocando) { $('#activo').checked = p.activo; $('#hora').value = p.hora; }
  $('#hora').disabled = !$('#activo').checked; $('#ahora').disabled = p.revisando;
  $('#estado').textContent = p.revisando ? 'Revisando el correo…' : p.fallo ? `No se pudo revisar a las ${hora(p.ultima)}.` : p.ultima ? `Última revisión: ${hora(p.ultima)}.` : 'Hoy todavía no se revisa.';
}
const falla = () => { $('#estado').textContent = 'No pudimos guardar o leer los ajustes. Intenta de nuevo.'; };
async function guardar() {
  if (!$('#hora').value) return;
  try { const p = await pedir('ajustes/correo', 'PUT', {activo: $('#activo').checked, hora: $('#hora').value}); tocando = false; pintar(p); } catch { falla(); }
}
$('#hora').addEventListener('focus', () => { tocando = true; }); $('#hora').addEventListener('change', guardar); $('#hora').addEventListener('blur', () => { tocando = false; });
$('#activo').addEventListener('change', guardar);
$('#correo-diario').addEventListener('submit', e => { e.preventDefault(); guardar(); });
$('#ahora').onclick = async () => {
  $('#ahora').disabled = true; $('#estado').textContent = 'Revisando el correo…';
  try { await pedir('ajustes/correo/revisar', 'POST'); if (self !== top) parent.postMessage({bunkerIr: new URL('alba-nueva.html', location.href).href}, location.origin); } catch { falla(); $('#ahora').disabled = false; }
};
try { $('#guiada').checked = Boolean(localStorage.getItem('bunker-guia')); } catch { /* sin memoria */ }
$('#guiada').addEventListener('change', e => { try { localStorage.setItem('bunker-guia', e.target.checked ? '1' : ''); } catch { /* sin memoria */ } });
const leer = () => pedir('ajustes/correo').then(pintar, falla);
leer(); setInterval(() => { if (!document.hidden) leer(); }, 4000);
