// De dónde sale la vista del gerente. Conectada: le pregunta a backend/puerta, que pone la llave de la empresa.
// Con ?ejemplo= usa una conversación grabada del mismo backend (todos, tranquilo, vacio, error) y no se puede escribir.
const ejemplo = new URLSearchParams(location.search).get('ejemplo');
const ESPERA = 65_000;
async function pedir(ruta, cuerpo) {
  const r = await fetch(`/v1/${ruta}`, {signal: AbortSignal.timeout(ESPERA), headers: {'X-Bunker-Pantalla': '1', ...(cuerpo && {'Content-Type': 'application/json'})}, ...(cuerpo && {method: 'POST', body: JSON.stringify(cuerpo)})});
  if (!r.ok) throw new Error(`respondió ${r.status}`);
  return r.json();
}
let grabado = null;
async function leerGrabado() {
  if (ejemplo === 'error') throw new Error('sin conexión');
  return grabado ??= await (async () => { const d = await (await fetch('gerente-ejemplo.json')).json(); return d[ejemplo] ?? d.todos; })();
}
export const enVivo = !ejemplo;
export const obras = async () => enVivo ? pedir('semaforo') : (await leerGrabado()).obras;
export const mensajes = async () => (enVivo ? await pedir('conversacion') : await leerGrabado()).mensajes;
export const decir = (texto, visto) => pedir('mensajes', {texto, visto});
