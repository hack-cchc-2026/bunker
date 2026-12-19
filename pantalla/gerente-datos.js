// De dónde sale la vista del gerente. HOY ES UN EJEMPLO INVENTADO: es un diseño y no está conectada.
// Para conectarla se cambia solo este archivo. Todo en pesos:
//   ahora           la hora del servidor
//   obras           [{obra_id, nombre, tipo: vivienda|mall|vacío, luz: rojo|amarillo|verde|sin_revisar, razon, datos_al}]
//   escalados       los avisos de GET /v1/avisos que traen «escalado»: nadie los decidió a tiempo
//   financiamiento  {obra_id, documento, monto_clp, dias_espera, opciones: [{id, nombre, costo_clp, recibe_hoy_clp, caja_minima_clp, alcanza}],
//                    equilibrio_dias, recomendada, por_que, supuestos}, o null si no hay un pago que financiar
const variante = new URLSearchParams(location.search).get('ejemplo') || 'todos';   // todos, propia, ninguna, tranquilo, vacio, error
export async function leer() {
  if (variante === 'error') throw new Error('sin conexión');
  const d = await (await fetch('gerente-ejemplo.json')).json();
  return d[variante] ?? d.todos;
}
