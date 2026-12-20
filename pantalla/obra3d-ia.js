// La forma que describe la IA, llevada a la cuadrícula del edificio. La IA solo dice volúmenes; las piezas, los colores y los plazos son los de siempre.
// Un volumen es {forma, x, z, ancho, fondo, desde, hasta}: centro y medidas en metros, y pisos contados desde 1.
import {entender, DE_GRILLA} from './obra3d-pedido.js';
export const DX = 11 / 5, DZ = 8 / 3, METROS = 2; // una celda de la cuadrícula y cuántos metros hay en una unidad del dibujo
const TOPE = {NX: 16, NZ: 11};

/** Qué celdas ocupa cada piso: {NX, NZ, pisos: [[i, j], …] por piso, nucleos}. Nada queda flotando: bajo cada celda hay edificio hasta el suelo. */
export function celdas(volumenes, n) {
  const total = Math.max(...volumenes.map(v => v.hasta)), izq = Math.min(...volumenes.map(v => v.x - v.ancho / 2)), atras = Math.min(...volumenes.map(v => v.z - v.fondo / 2));
  const largo = Math.max(...volumenes.map(v => v.x + v.ancho / 2)) - izq, hondo = Math.max(...volumenes.map(v => v.z + v.fondo / 2)) - atras, achica = Math.min(1, TOPE.NX * DX * METROS / largo, TOPE.NZ * DZ * METROS / hondo);
  const alto = new Map(), nucleos = new Set();
  for (const v of volumenes) {
    const tramo = (a, medida, celda) => { const i = Math.round(a * achica / METROS / celda); return [i, Math.max(i + 1, Math.round((a + medida) * achica / METROS / celda))]; };
    const [i0, i1] = tramo(v.x - v.ancho / 2 - izq, v.ancho, DX), [j0, j1] = tramo(v.z - v.fondo / 2 - atras, v.fondo, DZ), piso = Math.max(1, Math.round(v.hasta / total * n));
    for (let i = i0; i < i1; i++) for (let j = j0; j < j1; j++) {
      if (v.forma === 'cilindro' && ((i + .5 - (i0 + i1) / 2) / ((i1 - i0) / 2)) ** 2 + ((j + .5 - (j0 + j1) / 2) / ((j1 - j0) / 2)) ** 2 > 1.02) continue;
      const k = `${i},${j}`; alto.set(k, Math.max(alto.get(k) ?? 0, piso));
    }
    nucleos.add(`${Math.floor((i0 + i1 - 1) / 2)},${Math.floor((j0 + j1 - 1) / 2)}`);
  }
  const todas = [...alto].map(([k, h]) => [...k.split(',').map(Number), h]), NX = Math.max(...todas.map(c => c[0])) + 1, NZ = Math.max(...todas.map(c => c[1])) + 1;
  return {NX, NZ, nucleos, pisos: Array.from({length: n}, (_, p) => todas.filter(c => c[2] > p).map(([i, j]) => [i, j]).sort((a, b) => a[0] - b[0] || b[1] - a[1]))};
}
/** Las caras que dan afuera en un piso, partiendo por el frente y dando la vuelta: [x, z, largo, lado]. */
export function borde({NX, NZ, pisos}, p) {
  const hay = new Set(pisos[p - 1].map(String)), x = i => (i + .5) * DX - NX * DX / 2, z = j => (j + .5) * DZ - NZ * DZ / 2, caras = [[], [], [], []];
  for (const [i, j] of pisos[p - 1]) {
    if (!hay.has(`${i},${j + 1}`)) caras[0].push([i, x(i), z(j) + DZ / 2, DX, 0]);
    if (!hay.has(`${i + 1},${j}`)) caras[1].push([-j, x(i) + DX / 2, z(j), DZ, 1]);
    if (!hay.has(`${i},${j - 1}`)) caras[2].push([-i, x(i), z(j) - DZ / 2, DX, 2]);
    if (!hay.has(`${i - 1},${j}`)) caras[3].push([j, x(i) - DX / 2, z(j), DZ, 3]);
  }
  return caras.flatMap(c => c.sort((a, b) => a[0] - b[0]).map(y => y.slice(1)));
}
/** Lo que entendió la IA de esa frase, o null: sin modelo, si falla o si no es un edificio, queda la obra de siempre. */
export async function describir(frase, pide) {
  if (pide.avisos?.some(a => a.startsWith('No simulo')) || pide.proyecto && pide.proyecto !== 'seis-pisos' && !pide.proyecto.startsWith('edificio')) return null;
  document.querySelector('#frase').textContent = 'La IA está creando tu obra…';
  const x = await fetch(`/v1/obra3d/describir?${new URLSearchParams({frase})}`, {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(20_000)}).then(r => r.ok ? r.json() : null, () => null);
  if (!x?.volumenes?.length) return null;
  const total = Math.max(...x.volumenes.map(v => v.hasta)), igual = entender(`edificio de ${total} pisos, pago a ${pide.dias ?? 75} días`);
  return {volumenes: x.volumenes, pide: {...igual, dias: pide.dias ?? igual.dias, avisos: [`La IA entendió: ${x.resumen}.`, ...igual.avisos]}};
}
