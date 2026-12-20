// Une la carta Gantt con los pisos: qué partida levanta cada piso, cuál lo termina y cuánto va en una fecha.
// Solo usa las fechas escritas en la carta. Si una partida no dice su piso, se reparte pareja entre todos y `supone` queda en true.
const DIA = 864e5, dia = f => Date.parse(`${f}T00:00:00Z`) / DIA, limite = x => Math.min(1, Math.max(0, x));
const llano = t => String(t).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const ANTES = /\b(fundaci|excavaci|movimiento de tierra|instalacion de faena|trazado|socalzado|permiso|demolici|subterraneo)/, GRUESA = /\b(obra gruesa|hormig|losas?\b|muros?\b|estructura|enfierra|moldaje|albanileria|marcos\b|pilares|vigas?\b)/;

/** [primero, último] según el nombre, o null. «pisos 2 al 5», «piso 3», «3er piso». */
export function pisosDe(nombre, total) {
  const t = llano(nombre), r = t.match(/\b(?:pisos?|niveles|nivel)\s*(\d{1,2})\s*(?:al?|-|–|y|hasta(?: el)?)\s*(?:piso\s*)?(\d{1,2})\b/), u = t.match(/\b(?:piso|nivel)\s*(\d{1,2})\b/) ?? t.match(/\b(\d{1,2})\s*(?:°|º|er|do|to)?\s*piso\b/);
  const [a, b] = r ? [Number(r[1]), Number(r[2])] : u ? [Number(u[1]), Number(u[1])] : [];
  return a >= 1 && b >= a && a <= total ? [a, Math.min(b, total)] : null;
}
export const etapaDe = nombre => ANTES.test(llano(nombre)) ? 'antes' : GRUESA.test(llano(nombre)) ? 'gruesa' : 'termina';

/** Deja listo el programa para `total` pisos: {inicio, fin, partidas, supone, en(fecha)}. Días contados desde 1970. */
export function unir(partidas, total) {
  const ps = partidas.map(p => ({...p, a: dia(p.fechas[0]), b: dia(p.fechas[1]) + 1, etapa: etapaDe(p.nombre), pisos: pisosDe(p.nombre, total)})).filter(p => p.b > p.a).sort((x, y) => x.a - y.a || x.b - y.b);
  if (!ps.length) return null;
  const inicio = Math.min(...ps.map(p => p.a)), fin = Math.max(...ps.map(p => p.b)), hay = e => ps.some(p => p.etapa === e);
  let supone = !hay('gruesa');
  // Cada tramo lleva un piso de a a b. Una partida de varios pisos los hace uno tras otro.
  const tramos = {gruesa: Array.from({length: total}, () => []), termina: Array.from({length: total}, () => [])};
  for (const p of ps) {
    if (p.etapa === 'antes') continue;
    const [x, y] = p.pisos ?? [1, total], n = y - x + 1, paso = (p.b - p.a) / n; if (!p.pisos && total > 1) supone = true;
    for (let i = 0; i < n; i++) tramos[p.etapa][x - 1 + i].push([p.a + i * paso, p.a + (i + 1) * paso]);
  }
  const falta = Array.from({length: total}, (_, i) => i).filter(i => !tramos.gruesa[i].length);
  if (falta.length) {   // pisos sin obra gruesa en la carta: en la primera mitad del programa, o después del último que sí la tiene
    supone = true; const ya = tramos.gruesa.flat().map(t => t[1]), a = ya.length ? Math.max(...ya) : inicio, b = ya.length ? Math.max(a + 1, fin) : inicio + (fin - inicio) / 2;
    falta.forEach((i, k) => tramos.gruesa[i].push([a + (b - a) * k / falta.length, a + (b - a) * (k + 1) / falta.length]));
  }
  const va = (ts, t) => { const largo = ts.reduce((s, [a, b]) => s + b - a, 0); return largo ? ts.reduce((s, [a, b]) => s + (b - a) * limite((t - a) / (b - a)), 0) / largo : null; };
  /** Cuánto va cada piso en la fecha t. Un piso no pasa al de abajo: espera que ya esté. */
  const en = t => { let abajo = 1; return tramos.gruesa.map((g, i) => { const gruesa = Math.min(va(g, t), abajo >= 1 ? 1 : 0); abajo = gruesa; return {gruesa, termina: gruesa < 1 ? 0 : va(tramos.termina[i], t) ?? (t >= fin ? 1 : 0)}; }); };
  return {inicio, fin, partidas: ps, supone, en};
}
export const fecha = t => new Date(Math.min(t, 8e6) * DIA).toLocaleDateString('es-CL', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});
