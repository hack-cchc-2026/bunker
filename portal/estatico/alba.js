// Alba en la portada: la misma del resto de Bunker. Solo conversa; no decide ni guarda datos de la persona.
const $ = s => document.querySelector(s), caja = $('#alba'), abre = $('#alba-abre'), hilo = $('#alba-hilo'), f = $('#alba-f'), t = f.elements.texto;
const decir = (quien, texto) => { const p = document.createElement('p'); p.className = quien; p.textContent = texto; hilo.append(p); hilo.scrollTop = hilo.scrollHeight; return p; };
const ver = si => { caja.hidden = !si; abre.hidden = si; abre.setAttribute('aria-expanded', String(si)); (si ? t : abre).focus(); };
abre.hidden = false;
abre.onclick = () => { if (!hilo.children.length) decir('ella', 'Hola, soy Alba, la asistente de inteligencia artificial de Bunker.\n\nReviso la caja, los contratos y los plazos de tus obras. Te aviso antes de que falte plata, comparo las salidas y te dejo lista la decisión.\n\nMírame trabajar con tres obras de ejemplo, o pregúntame lo que quieras.'); ver(true); };
$('#alba-cierra').onclick = () => ver(false);
caja.addEventListener('keydown', e => { if (e.key === 'Escape') ver(false); });
let ocupada = false;
async function preguntar(texto) {
  if (ocupada || !(texto = texto.trim())) return;
  ocupada = true; $('#alba-ideas').hidden = true; t.value = ''; decir('yo', texto);
  const p = decir('ella espera', 'Revisando…');
  try {
    const r = await fetch('/alba/v1/mensajes', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Bunker-Pantalla': '1'}, body: JSON.stringify({texto}), signal: AbortSignal.timeout(60000)});
    p.textContent = r.ok ? (await r.json()).texto : r.status === 429 ? 'Llegaste al máximo de mensajes por ahora. Puedes seguir en la demo.' : 'No pude contestar ahora. Prueba de nuevo en un momento.';
  } catch { p.textContent = 'No pude contestar ahora. Prueba de nuevo en un momento.'; }
  p.classList.remove('espera'); hilo.scrollTop = hilo.scrollHeight; ocupada = false; t.focus();
}
f.onsubmit = e => { e.preventDefault(); preguntar(t.value); };
$('#alba-ideas').onclick = e => { const b = e.target.closest('button'); if (b) preguntar(b.textContent); };
