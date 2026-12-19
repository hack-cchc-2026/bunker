// Anotar un estado de pago en una obra cargada. Sin él, Bunker no puede leer el correo de la inmobiliaria ni notar solo que un pago se atrasa.
import {AGENTES, OBRA, obras, pedir, sesion} from './sesion.js';
const caja = document.querySelector('#cobro'), $ = s => caja.querySelector(s);
const hoy = () => new Date().toLocaleDateString('sv');   // AAAA-MM-DD en la hora de la persona
let obra = null;

export function ofrecer(o, abrir = false) {
  if (o?.rol !== 'constructora' || sesion?.rol === 've') return;
  obra = o; caja.hidden = false; caja.open = abrir;
  $('h2').textContent = `Anota un estado de pago de ${o.nombre}`;
  $('form').reset(); $('#presentado').max = hoy(); $('#anotado').textContent = '';
}
function dicho(r) {
  if (r.aviso) return 'Ese pago va atrasado y ya hay un caso abierto.';
  if (r.resultado === 'sin_problema') return 'Ese pago va atrasado, pero la caja alcanza.';
  return 'Si la inmobiliaria escribe, pega su correo en la obra. Si el pago se atrasa y por eso falta caja, la revisión diaria avisa.';
}
$('form').onsubmit = async ev => {
  ev.preventDefault();
  const boton = $('button');
  if (boton.disabled) return;   // ya se está anotando
  const o = obra, id = $('#estado-pago').value.trim(), ruta = `${AGENTES}/proyectos/${encodeURIComponent(o.id)}/cobros`;
  const otra = o.id.replace(/constructora$/, 'contratista'), contratista = obras.some(x => x.id === otra) ? otra : null;
  boton.disabled = true; $('#anotado').textContent = 'Anotando…';
  try {
    // Volver a anotar el mismo borraría la fecha que se leyó en un correo.
    if ((await pedir(ruta)).some(c => c.id.toLowerCase() === id.toLowerCase())) throw new Error(`${id} ya está anotado en esta obra.`);
    const r = await pedir(ruta, {id, monto: $('#monto').valueAsNumber, presentado: $('#presentado').value, contratista});
    $('form').reset();
    $('#anotado').innerHTML = `<b></b> quedó anotado. ${dicho(r)} <a href="mando.html?obra=${encodeURIComponent(o.id)}">Abrir la obra</a>`;
    $('#anotado b').textContent = id;
  } catch (e) { $('#anotado').textContent = e.message === 'Failed to fetch' ? 'No hay conexión con Bunker. Intenta de nuevo.' : e.message; }
  finally { boton.disabled = false; }
};
ofrecer(obras.find(o => o.id === OBRA));
