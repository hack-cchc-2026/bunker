// Cortes acumulados, no movimientos. Una partida sin novedades conserva su último corte.
export const clave = (s) => s.trim().normalize('NFC').toLocaleLowerCase('es-CL');
export function validar(f) {
  if (!f.partida.trim() || !/^\d{4}-(0[1-9]|1[012])$/.test(f.mes)) return 'Indica partida y mes.';
  for (
    const k of [
      'base',
      'ajuste',
      'avance',
      'precioBase',
      'precioReal',
      'cantidad',
      'gasto',
      'comprometido',
      'pagado',
      'proyeccion',
    ]
  ) {
    if (!Number.isFinite(f[k]) || Math.abs(f[k]) > 1e15 || (k !== 'ajuste' && f[k] < 0)) {
      return 'Revisa los montos y cantidades.';
    }
  }
  if (f.base + f.ajuste < 0 || f.avance > 100) return 'Revisa el reajuste y el porcentaje de avance.';
  if (f.pagado > f.gasto) return 'Lo pagado no puede superar el gasto registrado.';
  if (f.proyeccion < f.gasto + f.comprometido) {
    return 'La proyección debe cubrir el gasto y los compromisos sin facturar.';
  }
  if (f.cantidad && !f.precioBase) return 'Falta el precio presupuestado de la compra.';
  return '';
}
export function serie(filas) {
  const cortes = [], partidas = new Map();
  for (const f of [...filas].sort((a, b) => a.mes.localeCompare(b.mes))) {
    partidas.set(clave(f.partida), f);
    if (cortes.at(-1)?.mes === f.mes) cortes.pop();
    const datos = [...partidas.values()].map((p) => ({
      ...p,
      vigente: p.base + p.ajuste,
      brecha: p.proyeccion - p.base - p.ajuste,
      diferencia: (p.precioReal - p.precioBase) * p.cantidad,
    }));
    const total = (k) => datos.reduce((n, p) => n + p[k], 0);
    const vigente = total('vigente'), gasto = total('gasto');
    cortes.push({
      mes: f.mes,
      datos,
      base: total('base'),
      ajuste: total('ajuste'),
      vigente,
      gasto,
      pagado: total('pagado'),
      comprometido: total('comprometido'),
      proyeccion: total('proyeccion'),
      brecha: total('brecha'),
      gastoPct: vigente ? 100 * gasto / vigente : null,
      avance: vigente ? datos.reduce((n, p) => n + p.avance * p.vigente, 0) / vigente : null,
    });
  }
  return cortes;
}
export function consumo(m) {
  const usado = m.despachado - m.en_bodega, previsto = m.presupuesto_total * m.avance;
  return { usado, previsto, impacto: Math.round((usado - previsto) * m.precio_clp) };
}
