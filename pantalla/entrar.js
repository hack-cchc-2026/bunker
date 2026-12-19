// Entrada con correo y clave. La sesión queda en una cookie que esta página no puede leer.
const $ = s => document.querySelector(s), SESION = '/api/caja/sesion', p = new URLSearchParams(location.search);
// Solo páginas de Bunker y sin la obra de antes: puede entrar otra persona, de otra empresa.
const volver = ['mando.html', 'planilla.html', 'cargar.html', 'flujo.html'].includes(p.get('volver')) ? p.get('volver') : 'mando.html';
const correo = $('#correo'), clave = $('#clave'), boton = $('.pri');
if (p.get('motivo') === 'vencida') { $('#nota').textContent = 'Tu sesión terminó. Entra otra vez para seguir.'; $('#nota').hidden = false; }
history.replaceState(null, '', `entrar.html?volver=${volver}`);

function falla(texto, campo) {
  $('#error').textContent = texto; $('#error').hidden = !texto;
  for (const c of [correo, clave]) c.setAttribute('aria-invalid', String(c === campo));
  campo?.focus();
}
$('#ver').onclick = () => { const ver = clave.type === 'password'; clave.type = ver ? 'text' : 'password'; $('#ver').textContent = ver ? 'Ocultar' : 'Mostrar'; $('#ver').setAttribute('aria-pressed', String(ver)); clave.focus(); };
$('#entrar').onsubmit = async ev => {
  ev.preventDefault();
  if (boton.disabled) return;
  if (!correo.value.trim() || !correo.validity.valid) return falla('Escribe tu correo completo.', correo);
  if (!clave.value) return falla('Escribe tu clave.', clave);
  falla(''); boton.disabled = true; boton.textContent = 'Entrando…';
  try {
    const r = await fetch(SESION, {method: 'POST', credentials: 'same-origin', headers: {'content-type': 'application/json'}, body: JSON.stringify({correo: correo.value.trim(), clave: clave.value})});
    if (r.ok) { clave.value = ''; return location.replace(volver); }
    const {detail} = await r.json().catch(() => ({}));
    if (r.status === 401) { clave.value = ''; falla('El correo o la clave no coinciden.', clave); }
    else falla(r.status === 429 ? (typeof detail === 'string' ? detail : 'Demasiados intentos. Espera unos minutos.') : 'No pude entrar. Intenta otra vez en un momento.');
  } catch { falla('No hay conexión con Bunker. Intenta otra vez.'); }
  boton.disabled = false; boton.textContent = 'Entrar';
};
// Quien ya entró no tiene que volver a escribir su clave. Sin login en el servidor, se sigue directo.
const abierta = () => fetch(SESION, {cache: 'no-store', credentials: 'same-origin'}).then(r => { if (r.ok || r.status === 404) location.replace(volver); }).catch(() => {});
abierta(); addEventListener('pageshow', ev => { if (ev.persisted) location.reload(); });
