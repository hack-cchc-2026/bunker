// Quién está usando Bunker, de qué empresa es y qué obras puede ver. Lo decide el servidor: aquí solo se muestra.
// Las pantallas hablan con un solo origen, y la cookie de la sesión no se puede leer desde JavaScript.
export const API = '/api/caja', AGENTES = '/api/agentes';
const $ = s => document.querySelector(s), params = new URLSearchParams(location.search), pagina = location.pathname.split('/').pop() || 'index.html';
const nada = () => new Promise(() => {});   // la página se está yendo: lo que sigue no debe correr

// Nada de la empresa anterior queda en este navegador.
function olvidar() { for (const x of ['localStorage', 'sessionStorage']) try { window[x].clear(); } catch {} }
const tapar = () => { document.documentElement.style.visibility = 'hidden'; };   // nada a la vista mientras cambia la página
function aEntrar(motivo) {
  olvidar(); tapar();
  location.replace(`entrar.html?volver=${encodeURIComponent(pagina)}${motivo ? `&motivo=${motivo}` : ''}`);
  return nada();
}

async function llamar(url, opciones) {
  const r = await fetch(url, {cache: 'no-store', credentials: 'same-origin', ...opciones});
  return r.status === 401 ? aEntrar(sesion && 'vencida') : r;
}
export async function pedir(url, cuerpo) {
  const r = await llamar(url, cuerpo && {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(cuerpo)});
  if (!r.ok) {
    const {detail} = await r.json().catch(() => ({}));
    throw Object.assign(new Error(typeof detail === 'string' ? detail : `el servidor respondió ${r.status}`), {codigo: r.status});
  }
  return r.json();
}
export const subir = (url, archivo) => llamar(url, {method: 'POST', body: archivo});

const leerSesion = async () => {
  const r = await fetch(`${API}/sesion`, {cache: 'no-store', credentials: 'same-origin'});
  if (r.status === 404) return null;   // servidor sin login: modo demostración
  if (r.status === 401) return false;
  if (!r.ok) throw new Error(`el servidor respondió ${r.status}`);
  return r.json();
};
const quien = s => s && `${s.empresa?.id} ${s.persona} ${s.rol}`;

export let sesion = null;
export let obras = [];
try {
  sesion = await leerSesion();
  if (sesion === false) { sesion = null; await aEntrar(); }
  obras = await pedir(`${API}/proyectos`);
} catch (e) {
  const c = $('main'); if (c) c.innerHTML = '<p class="sin-conexion">No hay conexión con Bunker. <button type="button">Volver a intentar</button></p>';
  c?.querySelector('button').addEventListener('click', () => location.reload());
  console.warn(e); await nada();
}
// Con sesión firma quien entró, y lo pone el servidor. Sin login se sigue escribiendo el nombre.
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
export const campoNombre = sesion ? `<p class="firma-de">Queda a nombre de <b>${esc(sesion.persona)}</b></p>`
  : '<label for="persona">Tu nombre</label><input id="persona" required maxlength="80" autocomplete="name">';

// La raíz del sitio es el cierre de mes, un caso inventado para una sola obra. A quien no la tiene se le abre su atraso de pago.
if (sesion && pagina === 'index.html' && !obras.some(o => o.id === 'edificio-constructora')) { tapar(); location.replace(`mando.html${location.search}`); await nada(); }

const mias = obras.filter(o => o.rol === 'constructora'), pedida = params.get('obra');
const existe = id => mias.some(o => o.id === id);
// Sin login, como siempre: la obra de la demo o la que venga en la dirección.
export const OBRA = sesion ? (existe(pedida) ? pedida : mias[0]?.id) : pedida || 'edificio-t3-constructora';
if (sesion && !OBRA && pagina !== 'cargar.html') { $('main').innerHTML = '<p class="sin-conexion">Tu empresa todavía no tiene obras en Bunker. <a href="cargar.html">Cargar una obra</a></p>'; }

// --- La empresa, la obra y la persona, siempre a la vista ---
export async function salir() {
  const b = $('#salir'); if (b) { b.disabled = true; b.textContent = 'Saliendo…'; }
  dispatchEvent(new Event('bunker:salir'));   // la voz se corta antes de cerrar la sesión
  const r = await fetch(`${API}/sesion/salir`, {method: 'POST', credentials: 'same-origin'}).catch(() => null);
  if (!r || (!r.ok && r.status !== 401)) {
    if (b) { b.disabled = false; b.textContent = 'Salir'; }
    const e = $('#error'); if (e) { e.hidden = false; e.textContent = 'No pude cerrar la sesión. Sigues dentro: inténtalo otra vez.'; } return;
  }
  canal?.postMessage('salir'); aEntrar();
}
const canal = 'BroadcastChannel' in window ? new BroadcastChannel('bunker') : null;
if (sesion) {
  const barra = document.createElement('div'); barra.className = 'cuenta';
  barra.innerHTML = `<p class="cuenta-empresa"><b>${esc(sesion.empresa.nombre)}</b>${mias.length ? `<select id="obra" aria-label="Obra">${mias.map(o => `<option value="${esc(o.id)}" ${o.id === OBRA ? 'selected' : ''}>${esc(o.nombre)}</option>`).join('')}</select>` : ''}</p>
    <p class="cuenta-persona"><b>${esc(sesion.persona)}</b><span>${esc({aprueba: 'Puede aprobar', propone: 'Puede proponer', ve: 'Solo puede ver'}[sesion.rol] ?? sesion.rol)}</span></p><button type="button" id="salir">Salir</button>`;
  $('body>header').append(barra); document.body.classList.add('con-sesion');
  $('#salir').onclick = salir;
  if ($('#obra')) $('#obra').onchange = ev => { location.href = `${pagina === 'index.html' ? 'mando.html' : pagina}?obra=${encodeURIComponent(ev.target.value)}`; };
  // El cierre de mes es un caso inventado para una sola obra: se muestra solo a quien la tiene.
  if (!obras.some(o => o.id === 'edificio-constructora')) document.querySelectorAll('nav a[href="index.html"]').forEach(a => a.remove());
  // «Cómo funciona» trae escritas las cifras del Edificio T3: a otra empresa le parecerían las suyas.
  if (!obras.some(o => o.id === 'edificio-t3-constructora')) document.querySelectorAll('nav a[href="flujo.html"]').forEach(a => a.remove());
  if (pedida && !existe(pedida) && OBRA) { const p = document.createElement('p'); p.className = 'obra-ajena'; p.setAttribute('role', 'status'); p.textContent = 'Esa obra no está entre las de tu empresa. Te muestro una de las tuyas.'; $('body>header').after(p); history.replaceState(null, '', `${pagina}?obra=${encodeURIComponent(OBRA)}`); }
  // Si en otra pestaña salen o entra otra persona, esta no sigue mostrando lo anterior.
  if (canal) canal.onmessage = () => aEntrar();
  document.addEventListener('visibilitychange', async () => {
    if (document.hidden) return;
    const s = await leerSesion().catch(() => undefined);
    if (s === false) aEntrar('vencida'); else if (s !== undefined && quien(s) !== quien(sesion)) { olvidar(); tapar(); location.replace('mando.html'); }
  });
}
addEventListener('bunker:vencida', () => { if (sesion) aEntrar('vencida'); });
addEventListener('pageshow', ev => { if (ev.persisted) location.reload(); });   // el botón Atrás no revive la pantalla de antes
// Al pasar de una pantalla a la otra se sigue en la misma obra.
if (OBRA && (sesion || pedida)) document.querySelectorAll('nav a[href$=".html"]:not([href="index.html"])').forEach(a => { a.href += `?obra=${encodeURIComponent(OBRA)}`; });
if (sesion && !OBRA && pagina !== 'cargar.html' && pagina !== 'flujo.html') await nada();
