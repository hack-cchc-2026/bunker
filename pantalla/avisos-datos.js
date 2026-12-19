// De dónde salen los avisos. HOY SON EJEMPLOS: esta pantalla es un diseño y no está conectada.
// Para conectarla se cambia solo este archivo, con las mismas funciones:
//   listar()      GET  /v1/avisos
//   historial()   GET  /v1/registro
//   decidir(d)    POST /v1/avisos/decision   {obra_id, clave, huella, decision, cargo, motivo}; el error lleva el código HTTP en «codigo»
// La llave de la empresa no puede llegar al navegador, y el cargo debe salir de la sesión: los dos los pone el servidor de la pantalla.
const variante = new URLSearchParams(location.search).get('ejemplo') || 'todos';   // todos, parcial, vacio, cambia, error, lento
let todo = null;

async function cargar() {
  if (variante === 'lento') await new Promise(() => {});
  if (variante === 'error') throw new Error('sin conexión');
  if (!todo) { const d = await (await fetch('avisos-ejemplo.json')).json(); todo = {...(d[variante] ?? d.vacio), despues: d[`${variante}_despues`]}; }
  return todo;
}
export const listar = async () => structuredClone((await cargar()).avisos);
export const historial = async () => structuredClone((await cargar()).registro);

// Las mismas reglas que backend/notificaciones, en el mismo orden: se decide una vez, lo que se leyó, y solo el cargo indicado. Nada se envía.
export async function decidir({obra_id, clave, huella, decision, cargo, motivo}) {
  const no = (codigo, texto) => { throw Object.assign(new Error(texto), {codigo}); };
  if (todo.despues) todo = {...todo.despues};   // en «cambia», el aviso cambió mientras la persona lo leía
  const a = todo.avisos.find(x => x.obra_id === obra_id && x.clave === clave) ?? no(404, 'No existe ese aviso');
  if (a.estado !== 'por_decidir') no(409, 'Ese aviso ya se decidió o no pide una decisión');
  if (a.huella !== huella) no(409, 'El aviso cambió después de que lo leíste. Revísalo de nuevo');
  if (a.para !== cargo) no(403, `Esta decisión le toca a: ${a.para}`);
  if (decision === 'rechazado' && !motivo.trim()) no(422, 'Para rechazar hay que decir por qué');
  const cuando = new Date().toISOString(), {severidad, para, titulo, texto, respaldo, requiere_decision} = a;
  Object.assign(a, {estado: decision, decision: {decidio: cargo, motivo, cuando}});
  todo.registro.push({obra_id, clave, cuando, que: decision, cargo, motivo, huella, contenido: {severidad, para, titulo, texto, motivo: a.motivo, respaldo, requiere_decision}});
  return {estado: decision, enviado: false};
}
