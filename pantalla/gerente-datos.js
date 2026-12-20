// De dónde sale la vista del gerente. Conectada: le pregunta a backend/puerta, que pone la llave de la empresa.
// Con ?ejemplo= usa una conversación grabada del mismo backend y no se puede escribir:
// todos, tranquilo, vacio, error, llegada (con el botón del correo), correo, no-leido y borradores.
const ejemplo = new URLSearchParams(location.search).get('ejemplo');
const ESPERA = 65_000, ESPERA_CORREO = 95_000;   // hacer llegar el correo incluye revisar la obra
async function pedir(ruta, cuerpo, method = cuerpo ? 'POST' : 'GET') {
  const r = await fetch(`/v1/${ruta}`, {method, signal: AbortSignal.timeout(method === 'POST' && !cuerpo ? ESPERA_CORREO : ESPERA), headers: {'X-Bunker-Pantalla': '1', ...(cuerpo && {'Content-Type': 'application/json'})}, ...(cuerpo && {body: JSON.stringify(cuerpo)})});
  if (!r.ok) throw Object.assign(new Error(`respondió ${r.status}`), {estado: r.status});
  return r.json();
}
let grabado = null, cual = ejemplo;
async function leerGrabado() {
  if (ejemplo === 'error') throw new Error('sin conexión');
  grabado ??= await (await fetch('gerente-ejemplo.json')).json();
  const x = Object.hasOwn(grabado, cual) ? grabado[cual] : grabado.todos, base = grabado[x.base];   // un ejemplo puede partir de otro: las cifras se graban una sola vez
  return base ? {...base, ...x, mensajes: [...base.mensajes.slice(0, x.hasta), ...(x.mas ?? [])]} : x;
}
export const enVivo = !ejemplo;
export const obras = async () => enVivo ? pedir('semaforo') : (await leerGrabado()).obras;
export const importantes = async () => enVivo ? pedir('importantes').catch(() => null) : [];   // si fallan, quedan las obras
export const mensajes = async () => (enVivo ? await pedir('conversacion') : await leerGrabado()).mensajes;
export const decir = (texto, visto, enviar_a, pedido, aviso) => pedir('mensajes', {texto, visto, ...(enviar_a && {enviar_a}), ...(pedido && {pedido}), ...(aviso && {aviso})});
/** Los pasos que dio Alba para contestar esa pregunta, en orden: cada uno es una llamada que hizo el servidor. */
export const pasosDe = async pedido => {
  const {eventos} = await pedir('eventos'), vuelta = eventos.find(e => e.datos?.pedido === pedido)?.vuelta, pasos = new Map();
  if (vuelta) for (const e of eventos) if (e.vuelta === vuelta && e.que === 'paso') pasos.set(e.datos.clave, {quien: e.quien, estado: e.estado, ...e.datos});
  return [...pasos.values()];
};

// Sin buzón (404) no hay correos que mostrar: es distinto de no poder leerlos.
export const correos = async () => enVivo ? pedir('correos').catch(e => { if (e.estado === 404) return []; throw e; }) : (await leerGrabado()).correos ?? [];
// ¿El servidor ofrece el correo de ejemplo? Se pregunta con GET, que no hace llegar nada. Solo un 200 lo ofrece.
export const ofreceCorreo = async () => {
  if (!enVivo) return Boolean((await leerGrabado()).luego);
  return pedir('ejemplo/correo').then(() => true, () => false);
};
/** !clear, solo en la demo: parte de nuevo, y vuelve cuando la nueva ya tiene sus avisos. */
export const empezarDeNuevo = async () => {
  const {arranque} = await pedir('ejemplo/reinicio', null, 'POST');
  for (const fin = Date.now() + 90_000; Date.now() < fin;) {
    await new Promise(r => setTimeout(r, 1000));
    try { if ((await pedir('ejemplo/reinicio')).arranque !== arranque && (await pedir('semaforo')).length > 2) return; } catch { /* todavía no parte */ }
  }
  throw new Error('no volvió a partir');
};
export const hacerLlegar = async () => {
  if (enVivo) return pedir('ejemplo/correo', null, 'POST');
  cual = (await leerGrabado()).luego;
};
