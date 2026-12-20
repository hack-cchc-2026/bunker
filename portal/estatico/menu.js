// Marca en el menú la sección que se está viendo.
const enlaces = [...document.querySelectorAll('#menu a')], partes = enlaces.map(a => document.querySelector(a.hash));
const marcar = () => {
  const linea = innerHeight * .4, fin = scrollY + innerHeight >= document.documentElement.scrollHeight - 4;
  let n = 0; partes.forEach((x, i) => { if (x.getBoundingClientRect().top <= linea) n = i; }); if (fin) n = partes.length - 1;
  enlaces.forEach((a, i) => i === n ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
};
addEventListener('scroll', marcar, {passive: true}); addEventListener('resize', marcar); marcar();
// Enlace directo: /#ver-demo entra a la cuenta demo, cuyo usuario y clave están a la vista en esta página.
const directo = () => { if (location.hash === "#ver-demo") { history.replaceState(null, "", "/"); document.querySelector(".probar form")?.submit(); } };
addEventListener("hashchange", directo); directo();
