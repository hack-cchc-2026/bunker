// A qué hora revisa el correo el agente. La hora la guarda y la cumple el servidor: funciona aunque esta pantalla esté cerrada.
const $ = s => document.querySelector(s);
const pedir = async (ruta, method = 'GET', cuerpo) => {
  const r = await fetch(`/v1/${ruta}`, {method, signal: AbortSignal.timeout(10_000), headers: {'X-Bunker-Pantalla': '1', ...(cuerpo && {'Content-Type': 'application/json'})}, ...(cuerpo && {body: JSON.stringify(cuerpo)})});
  if (!r.ok) throw new Error(`respondió ${r.status}`);
  return r.json();
};
const hora = t => new Date(t).toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Santiago'});
let tocando = false, ocupado = false, ultimo;
function bloquear(si) {
  ocupado = si;
  $('#activo').disabled = si || !ultimo;
  $('#hora').disabled = si || !ultimo || !$('#activo').checked;
  $('#ahora').disabled = si || !ultimo || ultimo.revisando;
}
function pintar(p) {
  ultimo = p;
  if (!tocando) { $('#activo').checked = p.activo; $('#hora').value = p.hora; }
  $('#estado').textContent = p.revisando ? 'Revisando el correo…' : p.fallo ? (p.ultima ? `No se pudo revisar a las ${hora(p.ultima)}.` : 'No se pudo revisar el correo.') : p.ultima ? `Última revisión: ${hora(p.ultima)}.` : 'Hoy todavía no se revisa.';
}
const falla = () => { $('#estado').textContent = 'No pudimos guardar o leer los ajustes. Intenta de nuevo.'; };
async function guardar() {
  if (ocupado || !ultimo) return;
  const datos = {activo: $('#activo').checked, hora: $('#hora').value || ultimo.hora};
  bloquear(true);
  tocando = false;
  try { pintar(await pedir('ajustes/correo', 'PUT', datos)); }
  catch { pintar(ultimo); falla(); }
  finally { bloquear(false); }
}
$('#hora').addEventListener('focus', () => { tocando = true; }); $('#hora').addEventListener('change', guardar); $('#hora').addEventListener('blur', () => { tocando = false; });
$('#activo').addEventListener('change', guardar);
$('#correo-diario').addEventListener('submit', e => { e.preventDefault(); guardar(); });
$('#ahora').onclick = async () => {
  if (ocupado) return;
  bloquear(true); $('#estado').textContent = 'Revisando el correo…';
  try { await pedir('ajustes/correo/revisar', 'POST'); if (self !== top) parent.postMessage({bunkerIr: new URL('alba-nueva.html', location.href).href}, location.origin); else pintar(await pedir('ajustes/correo')); }
  catch { falla(); }
  finally { bloquear(false); }
};
try { $('#guiada').checked = Boolean(localStorage.getItem('bunker-guia')); } catch { /* sin memoria */ }
$('#guiada').addEventListener('change', e => { try { localStorage.setItem('bunker-guia', e.target.checked ? '1' : ''); } catch { /* sin memoria */ } });
let leyendo = false;
async function leer() {
  if (leyendo || ocupado || tocando || document.hidden || window.frameElement?.hidden) return;
  leyendo = true;
  const anterior = ultimo;
  try {
    const p = await pedir('ajustes/correo');
    if (!ocupado && !tocando && ultimo === anterior) pintar(p);
  } catch { if (!ocupado && ultimo === anterior) falla(); }
  finally { leyendo = false; if (!ocupado) bloquear(false); }
}
bloquear(false);
leer();
setInterval(leer, 4000);
document.addEventListener('visibilitychange', leer);
