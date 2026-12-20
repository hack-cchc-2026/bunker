// El correo que Alba deja listo: se edita aquí y, al aprobarlo, sale por Resend. Sin ese clic no sale nada.
const hilo = document.querySelector('#hilo'), LISTO = 'Te dejé el correo listo';
const PARA = 'pagos@inmobiliaria.example';   // destinatario de ejemplo, se cambia al usarlo; «.example» no existe, así que nadie ajeno recibe nada
const d = document.createElement('dialog'); d.id = 'correo-alba'; d.setAttribute('aria-labelledby', 't-correo');
d.innerHTML = `<form method="dialog"><h2 id="t-correo">Borrador de correo</h2>
  <label>Para<input name="para" type="email" multiple required placeholder="nombre@empresa.cl" autocomplete="email"></label>
  <label>Asunto<input name="asunto" required></label>
  <label>Mensaje<textarea name="cuerpo" rows="9" required></textarea></label>
  <p class="nota">Léelo y cambia lo que quieras. Sale recién cuando aprietas Enviar.</p><p class="resultado" role="status"></p>
  <div class="fila"><button type="submit" class="pri">Enviar</button><button type="button" data-cerrar>Cerrar</button></div></form>`;
document.body.append(d);
const f = d.querySelector('form'), {para, asunto, cuerpo} = f.elements;
const dicho = a => [...a.querySelectorAll(':scope > .dice, :scope > p, :scope > .urgente p')].map(p => p.innerText.trim()).filter(Boolean);
const dice = d.querySelector('.resultado'), boton = f.querySelector('.pri');
let cual = '';   // uno por borrador abierto: apretar dos veces no lo manda dos veces
function abrir(datos) {
  para.value = datos?.para || PARA; asunto.value = datos?.asunto || ''; cuerpo.value = datos?.cuerpo || '';
  cual = [...crypto.getRandomValues(new Uint8Array(8))].map(n => n.toString(16).padStart(2, '0')).join('');
  dice.textContent = datos?.cuerpo ? '' : 'Alba no alcanzó a escribirlo. Escríbelo tú o pídeselo de nuevo.'; delete dice.dataset.ok; boton.disabled = false; boton.textContent = 'Enviar';
  if (!d.open) d.showModal(); para.focus(); para.select();
}
hilo.addEventListener('click', e => { const b = e.target.closest('[data-correo]'); if (b) abrir(JSON.parse(b.dataset.correo)); });
addEventListener('message', e => { if (e.origin === location.origin && e.data?.bunker === 'carta' && e.source === document.querySelector('#demo iframe')?.contentWindow) abrir({asunto: String(e.data.asunto), cuerpo: String(e.data.cuerpo)}); });   // la carta de la obra en 3D
d.querySelector('[data-cerrar]').onclick = () => d.close();
f.onsubmit = async e => {   // el navegador ya revisó que el destinatario sea un correo
  e.preventDefault(); if (boton.disabled) return;
  boton.disabled = true; boton.textContent = 'Enviando…'; dice.textContent = ''; delete dice.dataset.ok;
  let r;
  try {
    const x = await fetch('/v1/borrador', {method: 'POST', signal: AbortSignal.timeout(20000), headers: {'X-Bunker-Pantalla': '1', 'Content-Type': 'application/json'}, body: JSON.stringify({para: para.value.trim(), asunto: asunto.value, cuerpo: cuerpo.value, pedido: cual})});
    r = x.ok ? await x.json() : {motivo: x.status === 422 ? 'revisa la dirección, el asunto y el mensaje' : 'no pudimos comunicarnos con Bunker'};
  } catch { r = {motivo: 'no sabemos si salió, porque no hubo respuesta'}; }
  if (r.enviado) { dice.dataset.ok = 1; dice.textContent = `Enviado a ${para.value.trim()}.`; boton.textContent = 'Enviado'; }
  else { dice.textContent = `No se envió: ${r.motivo}.`.replace('No se envió: no sabemos', 'No sabemos'); boton.disabled = false; boton.textContent = 'Reintentar'; }
};
// Se abre solo cuando llega la respuesta a un pedido hecho en esta pantalla; después queda el botón.
let pedido = false;
document.querySelector('#escribir').addEventListener('submit', () => { pedido = true; }, true);
function mirar() {
  const ultima = [...hilo.querySelectorAll('article.alba')].at(-1);
  if (!ultima || ultima.matches('.pensando')) return;
  const listo = dicho(ultima)[0]?.startsWith(LISTO);
  if (!ultima.querySelector('.abrir-correo')) {
    hilo.querySelectorAll('.abrir-correo:not([data-correo])').forEach(b => b.remove());
    const b = Object.assign(document.createElement('button'), {type: 'button', className: 'abrir-correo boton', textContent: 'Preparar un correo'});
    b.onclick = () => { document.querySelector('#texto').value = 'Prepárame un correo con esto'; document.querySelector('#escribir .pri').click(); }; ultima.append(b);
  }
  if (pedido && hilo.dataset.pendiente === undefined) { pedido = false; if (listo) ultima.querySelector('.abrir-correo')?.click(); }
}
new MutationObserver(mirar).observe(hilo, {childList: true, subtree: true}); mirar();
