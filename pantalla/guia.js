// La demo guiada: una línea con el paso que toca. Aprieta lo mismo que escribiría la persona; las respuestas las da Alba, aquí no hay ninguna escrita.
const $ = s => document.querySelector(s), LLAVE = 'bunker-guia';
const plazo = n => [`${n} días`, `En el Edificio T3, ¿qué pasa si me pagan a ${n} días?`];
const PASOS = [
  ['Llega un correo de pago', [['Revisar el correo']]],
  ['¿Y si pagan en otro plazo?', [plazo(45), plazo(60), plazo(90), plazo(120)]],
  ['¿Qué salida conviene?', [['¿Factoring o caja propia?', 'En el Edificio T3 a 75 días, ¿factoring o caja propia?']]],
  ['El gerente aprueba', [['Apruébalo', 'apruébalo']]],
  ['El gerente confirma: toca «Sí, registrar»', []],
  ['Casos inesperados', [['Sube el cemento', 'Subió el cemento 20 %'], ['Terremoto', '¿Qué pasa si hay un terremoto y la obra se detiene 60 días?'], ['Banco corta la línea', '¿Y si el banco me corta la línea de crédito?']]],
];
const guia = Object.assign(document.createElement('div'), {id: 'guia', hidden: true}); guia.setAttribute('role', 'group'); guia.setAttribute('aria-label', 'Demo guiada');
let paso = 0;
const ESTATAL = 'Edificio Vive UBB';   // la empresa de las obras del Estado sigue los mismos pasos con esta obra
function pintar() {
  const suya = $('#obras')?.textContent.includes(ESTATAL), [titulo, pasos] = PASOS[paso], opciones = pasos.map(([t, frase]) => [t, suya ? frase?.replace('Edificio T3', ESTATAL) : frase]);
  guia.innerHTML = `<button type="button" data-paso="-1" aria-label="Paso anterior" ${paso ? '' : 'disabled'}>‹</button><p><small>${paso + 1} de ${PASOS.length}</small>${titulo}</p><span>${opciones.map(([t, frase]) => `<button type="button" class="opcion" ${frase ? `data-decir="${frase}"` : 'data-revisar'}>${t}</button>`).join('')}</span><button type="button" data-paso="1" aria-label="Paso siguiente" ${paso < PASOS.length - 1 ? '' : 'disabled'}>›</button>`;
}
const mover = n => { paso = Math.max(0, Math.min(PASOS.length - 1, paso + n)); pintar(); };
const encendida = () => { try { return Boolean(localStorage.getItem(LLAVE)); } catch { return false; } };
const mostrar = () => { guia.hidden = !encendida(); };
document.addEventListener('click', e => {   // antes que la conversación: si Alba está ocupada, el paso no avanza
  const b = e.target.closest('button'); if (!b || guia.hidden) return;
  if (b.dataset.paso) return mover(Number(b.dataset.paso));
  if ('revisar' in b.dataset) {
    b.disabled = true; document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'}));
    fetch('/v1/ajustes/correo/revisar', {method: 'POST', headers: {'X-Bunker-Pantalla': '1'}}).then(r => { if (!r.ok) throw r; mover(1); }).catch(() => { b.disabled = false; $('#aviso').textContent = 'No se pudo revisar el correo. Intenta de nuevo.'; });
    return;
  }
  if ($('#escribir .pri').hasAttribute('aria-disabled')) return;
  if ((guia.contains(b) && b.dataset.decir && paso !== 1 && paso < PASOS.length - 1) || (paso === 4 && b.dataset.decir === 'Sí')) setTimeout(() => mover(1));
}, true);
addEventListener('storage', e => { if (e.key === LLAVE) { paso = 0; pintar(); mostrar(); } });
pintar(); mostrar(); $('.caja-texto').before(guia);
