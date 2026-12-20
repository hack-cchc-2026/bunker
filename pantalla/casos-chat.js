// Los tres casos de la presentación: cada botón le hace a Alba la misma pregunta que se escribiría a mano.
const caja = document.querySelector('#escribir .caja-texto'), texto = document.querySelector('#texto');
const grupo = Object.assign(document.createElement('div'), {id: 'casos-chat', ariaLabel: 'Casos'});
grupo.setAttribute('role', 'group');
for (const caso of ['Mirador', 'Colegio', 'Edificio T3']) {
  const b = Object.assign(document.createElement('button'), {type: 'button', textContent: caso, title: `¿Cómo va ${caso} y qué me recomiendas hacer?`});
  b.addEventListener('click', () => {
    const borrador = texto.value;
    texto.value = b.title; texto.dispatchEvent(new Event('input', {bubbles: true}));
    texto.form.requestSubmit();
    if (borrador.trim() && !texto.value) { texto.value = borrador; texto.dispatchEvent(new Event('input', {bubbles: true})); }   // lo que se estaba escribiendo no se pierde
  });
  grupo.append(b);
}
caja?.before(grupo);
