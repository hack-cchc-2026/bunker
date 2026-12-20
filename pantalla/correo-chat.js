// El correo que Alba deja listo: se edita aquí y, al aprobarlo, se abre en el Gmail de la persona. Bunker no envía nada por su cuenta.
const hilo = document.querySelector('#hilo'), LISTO = 'Te dejé el correo listo';
const PARA = 'pagos@inmobiliaria.example';   // destinatario de ejemplo, se cambia al usarlo; «.example» no existe, así que nadie ajeno recibe nada
const d = document.createElement('dialog'); d.id = 'correo-alba'; d.setAttribute('aria-labelledby', 't-correo');
d.innerHTML = `<form method="dialog"><h2 id="t-correo">Borrador de correo</h2>
  <label>Para<input name="para" type="email" multiple required placeholder="nombre@empresa.cl" autocomplete="email"></label>
  <label>Asunto<input name="asunto" required></label>
  <label>Mensaje<textarea name="cuerpo" rows="9" required></textarea></label>
  <p class="nota">Se abre en tu Gmail con todo escrito. Ahí aprietas Enviar.</p>
  <div class="fila"><button type="submit" class="pri">Aprobar y abrir en Gmail</button><button type="button" data-cerrar>Cerrar</button></div></form>`;
document.body.append(d);
const f = d.querySelector('form'), {para, asunto, cuerpo} = f.elements;
const dicho = a => [...a.querySelectorAll(':scope > .dice, :scope > p, :scope > .urgente p')].map(p => p.innerText.trim()).filter(Boolean);
function abrir(datos) {
  if (datos?.cuerpo) { para.value = datos.para || PARA; asunto.value = datos.asunto; cuerpo.value = datos.cuerpo; if (!d.open) d.showModal(); para.focus(); para.select(); return; }
  const base = [...hilo.querySelectorAll('article.alba:not(.pensando)')].map(dicho).findLast(ps => ps.length && !ps[0].startsWith(LISTO) && !/^No puedo/.test(ps[0])) ?? [];
  const todo = base.join(' '), obra = ['Edificio T3', 'Colegio', 'Mirador'].find(o => todo.includes(o));
  asunto.value = obra ? `${obra}: necesito que revises esto` : 'Necesito que revises esto';
  cuerpo.value = `Hola:\n\n${base.join('\n\n')}\n\n¿Me confirmas hoy qué encontraste y qué propones?\n\nGracias.`;
  if (!d.open) d.showModal();
  para.value = datos?.para || PARA; para.focus(); para.select();
}
hilo.addEventListener('click', e => { const b = e.target.closest('[data-correo]'); if (b) abrir(JSON.parse(b.dataset.correo)); });
d.querySelector('[data-cerrar]').onclick = () => d.close();
f.onsubmit = () => {   // el navegador ya revisó que el destinatario sea un correo
  const q = new URLSearchParams({view: 'cm', fs: '1', to: para.value, su: asunto.value, body: cuerpo.value});
  window.open(`https://mail.google.com/mail/?${q}`, '_blank', 'noopener');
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
    b.onclick = () => abrir(); ultima.append(b);
  }
  if (pedido && hilo.dataset.pendiente === undefined) { pedido = false; if (listo) ultima.querySelector('.abrir-correo')?.click(); }
}
new MutationObserver(mirar).observe(hilo, {childList: true, subtree: true}); mirar();
