// De dónde salen los avisos. HOY SON INVENTADOS: esta pantalla es un diseño y no está conectada.
// Para conectarla se cambia solo este archivo, con las mismas dos funciones:
//   listar()      GET  /v1/avisos
//   decidir(d)    POST /v1/avisos/decision   {obra_id, clave, decision, cargo, motivo}
// La llave de la empresa no puede llegar al navegador: el servidor de la pantalla la agrega, según la sesión.
const variante = new URLSearchParams(location.search).get('ejemplo') || 'todos';   // todos, parcial, vacio, error, lento
let avisos = null;

export async function listar() {
  if (variante === 'lento') await new Promise(() => {});
  if (variante === 'error') throw new Error('sin conexión');
  avisos ??= (await (await fetch('avisos-ejemplo.json')).json())[variante] ?? [];
  return structuredClone(avisos);
}

// Las mismas reglas que backend/notificaciones: se decide una sola vez y nada se envía.
export async function decidir({obra_id, clave, decision}) {
  const a = avisos.find(x => x.obra_id === obra_id && x.clave === clave);
  if (a?.estado !== 'por_decidir') throw Object.assign(new Error('Ese aviso ya se decidió o no pide una decisión'), {codigo: 409});
  a.estado = decision;
  return {estado: decision, enviado: false};
}
