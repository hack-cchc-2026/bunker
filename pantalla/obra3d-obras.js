// La forma de cada obra que no es un edificio ni casas: solo cajas y techos a dos aguas, en el orden en que se construyen.
// `partes(partida, p)` da las piezas de una partida en la parte `p` de la obra (un tramo, un sector). No sabe de fechas ni de plata.
// Una pieza es [material, x, y, z, ancho, alto, fondo, girada]. `x` y `z` son el centro; `y`, la base. `girada`: la cumbrera va de lado a lado.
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

export const FORMAS = {puente};
