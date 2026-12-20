// La forma de cada obra que no es un edificio ni casas: solo cajas y techos a dos aguas, en el orden en que se construyen.
// `partes(partida, p)` da las piezas de una partida en la parte `p` de la obra (un tramo, un sector). No sabe de fechas ni de plata.
// Una pieza es [material, x, y, z, ancho, alto, fondo, girada]. `x` y `z` son el centro; `y`, la base. `girada`: true si la cumbrera va de lado a lado, o un ángulo si va inclinada.
// `vista`: giro de la cámara al moverse y al quedar quieta, altura desde donde mira, espacio que ocupa y cuánto se corre a la izquierda.

/** Un puente de cuatro tramos sobre un estero: estribos, pilas con cabezal, vigas, tablero y barandas. */
function puente() {
  const TRAMO = 5.6, W = 5, LARGO = TRAMO * 4, ALTURA = 4.1, VIGA = .85, LOSA = .34, apoyo = i => i * TRAMO - LARGO / 2, centro = p => apoyo(p - 1) + TRAMO / 2, LADOS = [-1, 1];
  const apoyos = p => p === 1 ? [0, 1] : p < 4 ? [p] : [4], estribo = i => i === 0 || i === 4, hacia = i => i ? 1 : -1; // los tramos 1 y 4 cargan también su estribo
  const partes = {
    fundaciones: p => apoyos(p).flatMap(i => estribo(i) ? [['concreto', apoyo(i) + hacia(i) * .55, 0, 0, 1.9, .7, W + .9]] : LADOS.map(s => ['concreto', apoyo(i), 0, s * W / 4, 2.1, .7, W / 2 - .04])),
    pilas: p => apoyos(p).flatMap(i => estribo(i) ? [['concreto', apoyo(i) + hacia(i) * .55, .7, 0, 1.3, ALTURA - .7, W + .5], ['concreto', apoyo(i) + hacia(i) * 1, ALTURA, 0, .4, VIGA + LOSA, W + .5]]
      : [...LADOS.map(s => ['concreto', apoyo(i), .7, s * 1.45, .95, ALTURA - 1.4, .95]), ['concreto', apoyo(i), ALTURA - .7, 0, 1.35, .7, W]]),
    vigas: p => [1.95, .65, -.65, -1.95].flatMap(z => [['redes', centro(p), ALTURA, z, TRAMO - .1, VIGA, .46]]),
    tablero: p => [0, 1, 2, 3].map(k => ['muro', apoyo(p - 1) + (k + .5) * TRAMO / 4, ALTURA + VIGA, 0, TRAMO / 4 - .03, LOSA, W + .9]),
    terminaciones: p => [['vidrio', centro(p), ALTURA + VIGA + LOSA, 0, TRAMO, .05, W - .5], ...LADOS.flatMap(s => [...[0, 1, 2, 3].map(k => ['vidrio', apoyo(p - 1) + (k + .5) * TRAMO / 4, ALTURA + VIGA + LOSA, s * (W / 2 + .3), .13, .95, .13]),
      ...[.48, .9].map(y => ['vidrio', centro(p), ALTURA + VIGA + LOSA + y, s * (W / 2 + .3), TRAMO, .12, .12])]), ['vidrio', centro(p), ALTURA + VIGA + LOSA, -W / 2 - .3, .16, 3, .16], ['vidrio', centro(p), ALTURA + VIGA + LOSA + 2.9, -W / 2 + .3, .16, .14, 1.3]],
  };
  const techo = ALTURA + VIGA + LOSA, acceso = s => [['tierra', s * (LARGO / 2 + 2.7), 0, 0, 3.2, techo - .05, W + .4], ['tierra', s * (LARGO / 2 + 2.3), 0, 0, 4, techo * .6, W + 2.2], ['tierra', s * (LARGO / 2 + 1.9), 0, 0, 4.8, techo * .25, W + 4]];
  return {partes, fijo: [['agua', 0, -.03, 0, TRAMO * 2.6, .02, 34], ...acceso(-1), ...acceso(1)], silueta: [1, 2, 3, 4].map(p => [centro(p), ALTURA, 0, TRAMO, VIGA + LOSA, W + .9]).concat([1, 2, 3].map(i => [apoyo(i), 0, 0, 1.35, ALTURA, W])),
    contorno: [[0, 0, 0, LARGO + 7, techo + 1, W + 2]], alto: techo + 3, vista: {giro: .62, vaiven: .1, quieta: .6, desde: .36, ancho: 31, fondo: 12, mira: 2, corre: .1}};
}

/** Un hospital bajo y ancho: cuerpo central con la entrada y dos alas que salen hacia el frente. */
function hospital() {
  const PISO = 1.25, NP = 3, ALTO = PISO * NP, ALA = {w: 4, d: 9.4}, CENTRO = {w: 7.6, d: 4.6}, X = (CENTRO.w + ALA.w) / 2, pisos = [0, 1, 2], LADOS = [-1, 1];
  // Cada sector es un bloque: centro en x y en z, ancho y fondo.
  const bloque = p => p === 2 ? {x: 0, z: -2.4, ...CENTRO} : {x: p === 1 ? -X : X, z: 0, ...ALA}, FRENTE = -2.4 + CENTRO.d / 2;
  const partes = {
    fundaciones: p => { const {x, z, w, d} = bloque(p), n = 4; return Array.from({length: n}, (_, k) => p === 2 ? ['concreto', x + ((k + .5) / n - .5) * w, 0, z, w / n - .04, .22, d + .3] : ['concreto', x, 0, z + (.5 - (k + .5) / n) * d, w + .3, .22, d / n - .04]); },
    estructura: p => { const {x, z, w, d} = bloque(p), largo = p === 2 ? w : d, n = 3; return pisos.flatMap(f => Array.from({length: n}, (_, k) => {
      const s = ((k + .5) / n - .5) * largo, y = .22 + f * PISO, en = (u, v) => p === 2 ? [x + s + u, z + v] : [x + v, z - s + u], corto = p === 2 ? d : w;
      return [...LADOS.map(v => { const [a, b] = en(0, v * (corto / 2 - .2)); return ['concreto', a, y, b, .3, PISO - .18, .3]; }), ((a, b) => ['concreto', a, y + PISO - .18, b, p === 2 ? largo / n : w, .18, p === 2 ? d : largo / n])(...en(0, 0))];
    }).flat()); },
    redes: p => { const {x, z, w, d} = bloque(p); return pisos.flatMap(f => { const y = .22 + f * PISO; return p === 2 ? [['redes', x, y + .62, z, w - .6, .3, .5], ['redes', x - 2, y, z, .5, PISO - .2, .9], ['redes', x + 2, y, z, .5, PISO - .2, .9]]
      : [['redes', x, y + .62, z, .5, .3, d - .6], ['redes', x, y, z - 2.4, .9, PISO - .2, .5], ['redes', x, y, z + 2.4, .9, PISO - .2, .5]]; }); },
    terminaciones: p => { const {x, z, w, d} = bloque(p); return pisos.flatMap(f => {
      const y = .22 + f * PISO, muro = (a, b, sx, sz) => [['muro', a, y, b, sx, .42, sz], ['vidrio', a, y + .42, b, sx, PISO - .62, sz]]; // antepecho y ventana corrida
      const frente = [0, 1].flatMap(k => muro(x + (k - .5) * w / 2, z + d / 2 + .05, w / 2 - .06, .1)), atras = [0, 1].flatMap(k => muro(x + (k - .5) * w / 2, z - d / 2 - .05, w / 2 - .06, .1));
      return p === 2 ? [...frente, ...atras] : [...frente, ...LADOS.flatMap(s => [0, 1, 2].flatMap(k => muro(x + s * (w / 2 + .05), z + (1 - k) * d / 3, .1, d / 3 - .06))), ...atras];
    }).concat([['muro', x, .22 + ALTO, z, w + .25, .22, d + .25]]); },
    equipamiento: p => { const {x, z} = bloque(p), y = .44 + ALTO; return p === 2 ? [ // la cruz sobre la entrada, el techo de urgencias y los equipos de clima
      ['vidrio', 0, y, z + 1.6, .95, 2.9, .45], ['vidrio', 0, y + .98, z + 1.6, 2.9, .95, .45], ...LADOS.flatMap(s => [['redes', s * 1.5, 0, FRENTE + 2.3, .18, 1.5, .18]]), ['muro', 0, 1.5, FRENTE + 1.3, 3.8, .2, 2.5], ['redes', -2.5, y, z - .9, 1.4, .6, 1], ['redes', 2.5, y, z - .9, 1.4, .6, 1]]
      : [['redes', x, y, z - 2.6, 1.5, .65, 1.5], ['redes', x, y, z - .2, 1.5, .45, 1.1], ...(p === 3 ? [['muro', x, y, z + 2.7, 2.9, .12, 2.9], ['vidrio', x - .55, y + .12, z + 2.7, .22, .04, 1.6], ['vidrio', x + .55, y + .12, z + 2.7, .22, .04, 1.6], ['vidrio', x, y + .12, z + 2.7, .9, .04, .22]] : [['redes', x, y, z + 2.2, 1.5, .45, 1.1]])]; },
  };
  return {partes, tapan: ['equipamiento'], fijo: [['pasto', 0, -.03, .4, 21, .03, 14.5], ['calle', 0, -.01, 3.7, 4.4, .03, 7.6], ['calle', 0, -.01, 7.2, 21, .03, 1.6]], silueta: [1, 2, 3].flatMap(p => pisos.map(f => { const {x, z, w, d} = bloque(p); return [x, .22 + f * PISO, z, w, PISO, d]; })),
    contorno: [[0, 0, 0, CENTRO.w + ALA.w * 2 + .3, ALTO + 2.2, ALA.d + .3]], alto: ALTO + 3.6, vista: {giro: .46, vaiven: .12, quieta: .42, desde: .42, ancho: 25, fondo: 13, mira: 1.6, corre: .09}};
}

/** Un colegio: dos pabellones de dos pisos con corredor, en L, y el patio con su cancha al medio. */
function colegio() {
  const PISO = 1.25, ALTO = PISO * 2, pisos = [0, 1], LADOS = [-1, 1], A = {x: 0, z: -4.4, largo: 15, fondo: 3.3}, B = {x: -5.85, z: 2.1, largo: 9, fondo: 3.3};
  // El pabellón 1 va de lado a lado, al fondo. El 2 sale hacia el frente. `en(u, v)`: u a lo largo y v hacia el patio.
  const pab = p => p === 1 ? {...A, n: 5, en: (u, v) => [A.x + u, A.z + v], mide: (a, b) => [a, b]} : {...B, n: 3, en: (u, v) => [B.x + v, B.z - u], mide: (a, b) => [b, a]};
  const pon = (q, g, u, v, y, a, h, b) => { const [x, z] = q.en(u, v), [sx, sz] = q.mide(a, b); return [g, x, y, z, sx, h, sz]; };
  const partes = {
    fundaciones: p => { const q = pab(p); return Array.from({length: q.n}, (_, k) => pon(q, 'concreto', ((k + .5) / q.n - .5) * q.largo, .35, 0, q.largo / q.n - .04, .2, q.fondo + 1)); },
    estructura: p => { const q = pab(p), paso = q.largo / q.n; return pisos.flatMap(f => Array.from({length: q.n}, (_, k) => { const u = ((k + .5) / q.n - .5) * q.largo, y = .2 + f * PISO; return [
      pon(q, 'concreto', u - paso / 2 + .1, 0, y, .16, PISO - .16, q.fondo), ...(k === q.n - 1 ? [pon(q, 'concreto', u + paso / 2 - .1, 0, y, .16, PISO - .16, q.fondo)] : []), pon(q, 'concreto', u, q.fondo / 2 + .8, y, .16, PISO - .16, .16), pon(q, 'concreto', u, .4, y + PISO - .16, paso, .16, q.fondo + .95)]; }).flat()); },
    techumbre: p => { const q = pab(p), n = q.n; return Array.from({length: n}, (_, k) => { const u = ((k + .5) / n - .5) * q.largo, [x, z] = q.en(u, .4); return p === 1 ? ['techo', x, .2 + ALTO, z, q.largo / n, 1.25, q.fondo + 1.5, true] : ['techo', x, .2 + ALTO, z, q.fondo + 1.5, 1.25, q.largo / n]; }); },
    terminaciones: p => { const q = pab(p), paso = q.largo / q.n; return pisos.flatMap(f => Array.from({length: q.n}, (_, k) => { const u = ((k + .5) / q.n - .5) * q.largo, y = .2 + f * PISO; return [ // sala: antepecho, ventana y puerta; afuera, la baranda del corredor
      pon(q, 'muro', u + .3, q.fondo / 2, y, paso - .9, .45, .1), pon(q, 'vidrio', u + .3, q.fondo / 2, y + .45, paso - .9, PISO - .66, .1), pon(q, 'muro', u - paso / 2 + .45, q.fondo / 2, y, .5, PISO - .25, .12), pon(q, 'vidrio', u, -q.fondo / 2, y + .1, paso - .25, PISO - .3, .1),
      ...(f ? [pon(q, 'vidrio', u, q.fondo / 2 + .82, y + .42, paso, .07, .07), pon(q, 'vidrio', u, q.fondo / 2 + .82, y + .2, paso, .07, .07)] : [])]; }).flat()); },
    // Las del caso Colegio, que trae otro programa. Las carpetas y la revisión final son trabajo de oficina: no se dibujan.
    redes: p => { const q = pab(p); return pisos.flatMap(f => Array.from({length: q.n}, (_, k) => pon(q, 'redes', ((k + .5) / q.n - .5) * q.largo, -.5, .2 + f * PISO + .78, q.largo / q.n, .16, .3))); }, carpetas: () => [], revision: () => [],
    patio: p => p === 1 ? [['muro', 2.2, 0, 2.6, 9.4, .08, 6.2], ...LADOS.flatMap(s => [['vidrio', 2.2 + s * 4.3, .08, 2.6, .1, .03, 5.4], ['vidrio', 2.2, .08, 2.6 + s * 2.7, 8.6, .03, .1]]), ['vidrio', 2.2, .08, 2.6, .1, .03, 5.4]]
      : [...LADOS.flatMap(s => [['redes', 2.2 + s * 4.1, .08, 2.6, .14, 1.7, .14], ['vidrio', 2.2 + s * 3.95, 1.2, 2.6, .08, .75, 1.2]]), ['redes', -2.7, 0, 6.4, .12, 3.4, .12], ['vidrio', -2.1, 2.65, 6.4, 1.15, .7, .06], // aros y bandera
        ...Array.from({length: 8}, (_, k) => ['redes', -2 + k * 1.28, 0, 7.1, .1, .8, .1]), ['vidrio', 2.5, .72, 7.1, 9.2, .08, .08], ['vidrio', 2.5, .35, 7.1, 9.2, .08, .08]],
  };
  return {partes, tapan: ['techumbre', 'patio'], fijo: [['pasto', 0, -.03, .6, 18.5, .03, 14.8]], silueta: [1, 2].flatMap(p => pisos.map(f => { const q = pab(p), [x, z] = q.en(0, 0), [sx, sz] = q.mide(q.largo, q.fondo); return [x, .2 + f * PISO, z, sx, PISO, sz]; })).concat([[2.2, 0, 2.6, 9.4, .06, 6.2]]),
    contorno: [[0, 0, .6, 15.6, ALTO + 1.2, 13.4]], alto: ALTO + 3.2, vista: {giro: .42, vaiven: .12, quieta: .4, desde: .46, ancho: 24.5, fondo: 13, mira: 1.2, corre: .085}};
}

/** Un galpón: siete marcos de acero a la vista, el techo en dos aguas, los cierres y el portón. */
function galpon() {
  const VANO = 2.55, NV = 6, LARGO = VANO * NV, LUZ = 9.6, MURO = 3.3, SUBE = 1.5, LADOS = [-1, 1], eje = i => i * VANO - LARGO / 2, centro = p => eje(p - 1) + VANO / 2, marcos = p => p === 1 ? [0, 1] : [p];
  const falda = Math.hypot(LUZ / 2, SUBE), pendiente = Math.atan2(SUBE, LUZ / 2);
  // Una pieza inclinada: nace al medio de la falda, y su ángulo va al final.
  const inclinada = (g, x, s, sube, ancho, grueso, mas = 0) => [g, x, MURO + SUBE / 2 + sube, s * LUZ / 4, ancho, grueso, falda + mas, s * pendiente];
  const partes = {
    fundaciones: p => [...marcos(p).flatMap(i => LADOS.map(s => ['concreto', eje(i), 0, s * LUZ / 2, 1, .35, 1.1])), ...LADOS.map(s => ['concreto', centro(p), 0, s * LUZ / 2, VANO - 1, .25, .4])],
    marcos: p => [...marcos(p).flatMap(i => [...LADOS.map(s => ['redes', eje(i), .35, s * LUZ / 2, .26, MURO - .35, .42]), ...LADOS.map(s => inclinada('redes', eje(i), s, -.18, .24, .34))]), ...LADOS.map(s => ['redes', centro(p), MURO - .25, s * LUZ / 2, VANO, .16, .16]), ['redes', centro(p), MURO + SUBE - .25, 0, VANO, .16, .16]],
    techo: p => LADOS.flatMap(s => [inclinada('muro', centro(p) - VANO / 4, s, .2, VANO / 2 - .04, .1, .5), inclinada(p % 2 ? 'muro' : 'vidrio', centro(p) + VANO / 4, s, .2, VANO / 2 - .04, .1, .5)]),
    cierres: p => [...LADOS.flatMap(s => [['muro', centro(p), .35, s * (LUZ / 2 + .25), VANO - .05, 1.5, .1], ['vidrio', centro(p), 1.85, s * (LUZ / 2 + .25), VANO - .05, MURO - 1.95, .1]]),
      ...(p === 1 || p === NV ? (x => [...LADOS.map(s => ['muro', x, .35, s * 3.35, .1, MURO - .35, 2.9]), ['muro', x, 2.7, 0, .1, MURO - 2.7, 3.75], ['techo', x, MURO, 0, .1, SUBE, LUZ + .2, true]])(p === 1 ? eje(0) - .2 : eje(NV) + .2) : [])],
    terminaciones: p => [['concreto', centro(p), 0, 0, VANO - .03, .14, LUZ - .9], ...(p === NV ? [0, 1, 2, 3].map(k => ['concreto', eje(NV) + .26, .14 + k * .64, 0, .14, .56, 3.5]) : []), ...(p === 2 || p === 5 ? [0, 1, 2].map(k => ['concreto', centro(p), .14 + k * .62, LUZ / 2 + .36, 1.7, .54, .14]) : []), ['redes', centro(p), MURO + SUBE + .22, 0, .5, .5, .5]],
  };
  return {partes, tapan: ['techo', 'cierres'], fijo: [['calle', 0, -.03, 1.5, LARGO + 5, .03, LUZ + 7]], silueta: Array.from({length: NV}, (_, k) => [centro(k + 1), 0, 0, VANO, MURO, LUZ]),
    contorno: [[0, 0, 0, LARGO + .8, MURO + SUBE + .7, LUZ + .8]], alto: MURO + SUBE + 2.6, vista: {giro: .64, vaiven: .1, quieta: .6, desde: .34, ancho: 25.5, fondo: 12, mira: 1.9, corre: .09}};
}

export const FORMAS = {puente, hospital, colegio, galpon};
