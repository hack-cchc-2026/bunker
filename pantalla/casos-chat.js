// Tres sugerencias sobre la caja de texto. Las escribe el modelo según lo último que se habló; al partir, o si falla, son los tres casos.
const caja = document.querySelector('#escribir .caja-texto'), texto = document.querySelector('#texto'), hilo = document.querySelector('#hilo');
const CASOS = ['¿Cómo va Mirador?', '¿Cómo va el Colegio?', '¿Cómo va el Edificio T3?'];
const grupo = Object.assign(document.createElement('div'), {id: 'casos-chat', ariaLabel: 'Sugerencias'});
grupo.setAttribute('role', 'group');
function poner(xs) {
  grupo.replaceChildren(...xs.map(x => {
    const b = Object.assign(document.createElement('button'), {type: 'button', textContent: x});
    b.addEventListener('click', () => {
      const borrador = texto.value;
      texto.value = x; texto.dispatchEvent(new Event('input', {bubbles: true}));
      texto.form.requestSubmit();
      if (borrador.trim() && !texto.value) { texto.value = borrador; texto.dispatchEvent(new Event('input', {bubbles: true})); }   // lo que se estaba escribiendo no se pierde
    });
    return b;
  }));
}
poner(CASOS); caja?.before(grupo);
let vista = '', espera;
async function pedir() {
  const firma = hilo.dataset.firma;
  if (!firma || 'pendiente' in hilo.dataset || firma === vista) return;
  vista = firma;
  if (!hilo.querySelector('article.yo')) return poner(CASOS);
  grupo.setAttribute('aria-busy', 'true');
  let xs = [];
  try { const r = await fetch('/v1/sugerencias', {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(20_000)}); if (r.ok) xs = (await r.json()).sugerencias; } catch { /* quedan los casos */ }
  if (vista !== firma) return;   // ya se habló de otra cosa
  grupo.removeAttribute('aria-busy'); poner(xs.length > 1 ? xs : CASOS);
}
new MutationObserver(() => { clearTimeout(espera); espera = setTimeout(pedir, 250); }).observe(hilo, {childList: true, attributes: true, attributeFilter: ['data-firma', 'data-pendiente']});
pedir();
