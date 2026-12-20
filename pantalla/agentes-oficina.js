// La oficina de los agentes, en un canvas. Solo dibuja y mueve: qué pasó lo decide agentes.js con los eventos del servidor.
// Los personajes, muebles y pisos vienen de terrarium (MIT): ver oficina/ORIGEN.md. La proyección y el orden de profundidad adaptan
// su iso.ts e isoSort.ts. Poder pasarle una sala al motor, y la sala de Economía, parten del trabajo de Benjamín Figueroa.
// Las salas, los vidrios, la ciudad, los objetos de cada oficio y el movimiento son nuestros.
const T = 16;                                                    // una baldosa es un rombo de 32 × 16
const iso = (c, f, z = 0) => [(c - f) * T, (c + f) * T / 2 - z];   // columna y fila a píxeles del dibujo
const LADO = 24;
const ABAJO = 0, ARRIBA = 1, DERECHA = 2, IZQUIERDA = 3;
const PASOS = {camina: [[0, 1, 2, 1], .15], teclea: [[3, 4], .3], lee: [[5, 6], .45], parado: [[7, 8], 1], descansa: [[9, 10], 1.4], muestra: [[17, 18], .6]};
// Quién se sienta dónde. `visita`: dónde se para quien llega a su puesto.
const PUESTOS = {
  caja: {c: 1, f: 12, cara: 1, visita: [3, 14]}, financiamiento: {c: 4, f: 8, cara: 2}, contratos: {c: 8, f: 5, cara: 6}, materiales: {c: 11, f: 1, cara: 9},
  planificacion: {c: 16, f: 7, cara: 3}, buzon: {c: 5, f: 16, cara: 8}, orquestador: {c: 12, f: 11, cara: 10, jefe: true, visita: [10, 12]},
  historico: {c: 8, f: 12, cara: 3, polera: 255},
  gerente: {c: 11, f: 21, cara: 0, jefe: true, visita: [14, 22]}, alba: {c: 14, f: 18, cara: 4, visita: [12, 19]},
  notificaciones: {c: 17, f: 14, cara: 5, visita: [14, 15]}, supervisor: {c: 21, f: 11, cara: 7, visita: [18, 12]}};
const CAJAS = {escritorio: ['DESK_FRONT', 2, 1], escritorioJefe: ['EXEC_DESK_FRONT', 3, 2], silla: ['CUSHIONED_CHAIR_FRONT', 1, 1], sillaJefe: ['EXEC_CHAIR_FRONT', 1, 1], pc: ['PC_RIGHT_OFF', 1, 1, 2],
  sofa: ['SOFA_FRONT', 2, 1], sofaLado: ['SOFA_RIGHT', 1, 2], arbol: ['LARGE_PLANT', 1, 1], planta: ['PLANT', 1, 1], planta2: ['PLANT_2', 1, 1], gantt: ['KANBAN_BOARD_FRONT', 3, 1],
  pizarra: ['WHITEBOARD_RIGHT', 1, 2, 2], libros: ['DOUBLE_BOOKSHELF_FRONT', 2, 1], librosLado: ['BOOKSHELF_RIGHT', 1, 2], tele: ['WALL_TV_FRONT_OFF', 2, 1], cuadroLado: ['LARGE_PAINTING_RIGHT', 1, 2, 2], cuadro: ['LARGE_PAINTING_FRONT', 2, 1, 2],
  reloj: ['CLOCK_FRONT', 1, 1, 2], agua: ['WATER_COOLER', 1, 1], basurero: ['BIN', 1, 1], lampara: ['FLOOR_LAMP', 1, 1], mesita: ['COFFEE_TABLE_FRONT', 2, 1]};
const MUEBLES = [
  ['pizarra', -1, 2], ['cuadroLado', -1, 17], ['cuadroLado', -1, 6], ['cuadro', 7, -1], ['reloj', 5, -1], ['cuadro', 16, -1],
  ['tele', 5, 7], ['libros', 9, 4], ['gantt', 17, 6], ['libros', 22, 10], ['librosLado', 0, 18],
  ['arbol', 8, 8], ['planta', 0, 14], ['arbol', 20, 4], ['planta2', 5, 12], ['agua', 8, 15], ['lampara', 9, 23], ['sofaLado', 1, 21], ['mesita', 3, 21], ['planta', 8, 20], ['planta2', 17, 22],
  ['arbol', 17, 18], ['sofa', 13, 23], ['basurero', 20, 13], ['planta', 23, 14], ['planta2', 13, 14], ['basurero', 2, 10]];
const OBJETOS = {cajaFuerte: [2, 11], archivador: [9, 11], monedas: [5, 9, 12], pallet: [12, 0], ladrillos: [12, 1], buzonRojo: [6, 15], casillero: [18, 13], papeles: [22, 12, 12], telefono: [15, 19, 12]};
const hueco = (c, f) => c < 0 || f < 0 || c >= LADO || f >= LADO || (c > 18 && f > 14);
const piso = (c, f) => c < 9 && f > 13 ? 'loza' : c > 8 && f > 16 ? 'gerencia' : 'madera';
// Vidrios: lado de arriba de la baldosa (fila fija) o lado izquierdo (columna fija). Los espacios son puertas.
const VIDRIOS = [];
for (let c = 0; c < 9; c++) if (c !== 7 && c !== 8) VIDRIOS.push([c, 14, 'fila']);
for (let f = 15; f < LADO; f++) if (f !== 15 && f !== 18) VIDRIOS.push([9, f, 'columna']);
for (let c = 9; c < 19; c++) if (c !== 12 && c !== 13) VIDRIOS.push([c, 17, 'fila']);

export const OBRA = {PUESTOS, MUEBLES, OBJETOS, VIDRIOS, LADO, hueco, piso, ancho: 486, alto: 288, centro: [158, 150], puerta: {x: 211, baldosa: [13, 0]}};
export const ECONOMIA = {
  LADO: 15, ancho: 505, alto: 352, centro: [84, 84], altoExtra: 46, hueco: (c, f) => c < 0 || f < 0 || c >= 15 || f >= 15, piso: (c, f) => c + f < 14 ? 'loza' : 'publico', puerta: {x: -238, baldosa: [0, 13]},
  PUESTOS: {mundo: {c: 2, f: 12, cara: 1, dePie: true, mira: ABAJO, polera: 38}, chile: {c: 3, f: 8, cara: 6, dePie: true, mira: ABAJO, polera: 205, visita: [6, 8]}, comuna: {c: 7, f: 3, cara: 3, dePie: true, mira: ABAJO, polera: 160},
    normas: {c: 12, f: 2, cara: 9, dePie: true, mira: ABAJO, polera: 285}, economia: {c: 12, f: 11, cara: 10, jefe: true, polera: 190}, visita: {c: 0, f: 13, cara: 4, dePie: true, mira: DERECHA, deVisita: true}},
  MUEBLES: [['planta2', 14, 0], ['libros', 12, 8], ['agua', 14, 7], ['lampara', 5, 14], ['sofa', 6, 14], ['arbol', 14, 11], ['planta', 2, 14]],
  VIDRIOS: [[5, 10, 'fila'], [6, 10, 'fila'], [7, 10, 'fila'], [10, 5, 'columna'], [10, 6, 'columna'], [10, 7, 'columna']], OBJETOS: {}};

const lienzo = (w, h) => Object.assign(document.createElement('canvas'), {width: w, height: h});
const azar = n => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
function pintar(w, h, dibujo) { const l = lienzo(w, h); dibujo(l.getContext('2d')); return l; }

// Un piso gris de 16 × 16, teñido y echado sobre el rombo.
function rombo(img, [h, s, brillo, contraste]) {
  const chico = pintar(T, T, g => g.drawImage(img, 0, 0)).getContext('2d').getImageData(0, 0, T, T).data;
  return pintar(T * 2, T, g => {
    for (let y = 0; y < T; y++) for (let x = 0; x < T * 2; x++) {
      const u = x + .5 - T, v = y + .5, a = Math.floor(v + u / 2), b = Math.floor(v - u / 2);
      if (a < 0 || b < 0 || a >= T || b >= T) continue;
      const luz = .5 + (chico[(b * T + a) * 4] / 255 - .5) * contraste + brillo;
      g.fillStyle = `hsl(${h} ${s}% ${Math.round(Math.max(0, Math.min(1, luz)) * 100)}%)`; g.fillRect(x, y, 1, 1);
    }
  });
}
// Un bloque con sus tres caras y borde oscuro: con esto se arman los objetos de cada oficio. Medidas en píxeles.
function bloque(g, x, y, a, b, alto, [techo, izq, der]) {
  for (let i = 0; i < a + b; i++) {
    const px = x - b + i;
    const frente = i < a ? (b + i) / 2 : (2 * a + b - i) / 2;           // borde de abajo de las caras visibles
    const atras = i < b ? (b - i) / 2 : (i - b) / 2;                    // borde de atrás del techo
    g.fillStyle = techo; g.fillRect(px, Math.floor(y + atras - alto), 1, Math.ceil(frente - atras));
    g.fillStyle = i < a ? izq : der; g.fillRect(px, Math.floor(y + frente - alto), 1, alto);
    if (i === 0 || i === a + b - 1) { g.fillStyle = '#1a1426'; g.fillRect(px, Math.floor(y + frente - alto), 1, alto); }
    g.fillStyle = '#1a1426'; g.fillRect(px, Math.floor(y + frente) - 1, 1, 1); g.fillRect(px, Math.floor(y + atras - alto), 1, 1);
  }
}
const acero = ['#8f9bb0', '#5c6780', '#465068'], rojo = ['#ff8a5c', '#d9480f', '#a93407'], palo = ['#d9a765', '#a8753c', '#7e5426'], teja = ['#d97757', '#b4532f', '#8c3c1f'], hoja = ['#fffdf2', '#d9d2bd', '#b9b19a'], oro = ['#ffe08a', '#e8b23a', '#b9821a'];
const DIBUJOS = {   // cada uno en un cuadro de 32 × 48, con el vértice de atrás de su baldosa en (16, 30)
  cajaFuerte: g => { bloque(g, 16, 32, 13, 13, 22, acero); g.fillStyle = '#2b3346'; g.fillRect(6, 24, 7, 10); g.fillStyle = '#ffd24a'; g.fillRect(8, 27, 3, 3); g.fillStyle = '#c8d2e2'; g.fillRect(12, 30, 1, 4); },
  monedas: g => { [[13, 37, 8], [20, 37, 12], [16, 41, 5]].forEach(([x, y, n]) => { bloque(g, x, y, 4, 4, n, oro); }); },
  pallet: g => { bloque(g, 16, 31, 14, 14, 3, palo); bloque(g, 16, 28, 13, 13, 7, teja); bloque(g, 16, 22, 11, 11, 7, teja); g.fillStyle = '#ffe3cf55'; for (let i = 0; i < 4; i++) g.fillRect(5 + i * 3, 30 + i, 2, 1); },
  ladrillos: g => { bloque(g, 14, 33, 8, 10, 6, teja); bloque(g, 20, 38, 7, 5, 5, teja); },
  buzonRojo: g => { bloque(g, 16, 35, 5, 5, 16, acero); bloque(g, 16, 18, 11, 9, 13, rojo); g.fillStyle = '#3b0f02'; g.fillRect(9, 16, 6, 2); g.fillStyle = '#fff'; g.fillRect(19, 20, 5, 3); },
  casillero: g => { bloque(g, 16, 31, 12, 13, 26, ['#5fe3bf', '#1f7a66', '#155a4b']); for (let y = 0; y < 3; y++) for (let x = 0; x < 3; x++) { g.fillStyle = '#0c2c25'; g.fillRect(5 + x * 4, 14 + y * 7 + x * 2, 3, 4); g.fillStyle = (x + y) % 2 ? '#fffdf2' : '#ffd24a'; g.fillRect(5 + x * 4, 16 + y * 7 + x * 2, 3, 2); } },
  archivador: g => { bloque(g, 16, 31, 13, 13, 25, ['#c9d3e6', '#8494b5', '#66759a']); for (let y = 0; y < 3; y++) { g.fillStyle = '#3a4663'; for (let i = 0; i < 11; i++) g.fillRect(4 + i, 18 + y * 8 + Math.floor(i / 2), 1, 1); g.fillStyle = '#ffd24a'; g.fillRect(8, 22 + y * 8, 4, 2); } },
  papeles: g => { bloque(g, 14, 33, 9, 8, 4, hoja); bloque(g, 15, 29, 9, 8, 3, hoja); g.fillStyle = '#008066'; g.fillRect(12, 27, 5, 2); bloque(g, 25, 36, 3, 3, 6, rojo); },
  telefono: g => { bloque(g, 16, 33, 9, 7, 3, ['#4d5a78', '#2d3650', '#222a40']); bloque(g, 15, 31, 4, 8, 3, ['#7c8cb0', '#46527a', '#333d5e']); g.fillStyle = '#5fe3bf'; g.fillRect(20, 33, 2, 1); },
};
const HOJA = pintar(11, 13, g => { g.fillStyle = '#1a1426'; g.fillRect(0, 0, 11, 13); g.fillStyle = '#fffdf2'; g.fillRect(1, 1, 9, 11); g.fillStyle = '#5c6780'; [3, 5, 7].forEach(y => g.fillRect(3, y, 5, 1)); g.fillStyle = '#ff6f1f'; g.fillRect(3, 9, 3, 1); });
const SOBRE = pintar(14, 11, g => { g.fillStyle = '#1a1426'; g.fillRect(0, 0, 14, 11); g.fillStyle = '#fffdf2'; g.fillRect(1, 1, 12, 9); g.fillStyle = '#ff6f1f'; for (let i = 0; i < 6; i++) { g.fillRect(1 + i, 1 + i, 1, 1); g.fillRect(12 - i, 1 + i, 1, 1); } });
const SUENO = pintar(11, 11, g => { g.fillStyle = '#1a1426'; g.fillRect(0, 0, 11, 11); g.fillStyle = '#8c96bd'; g.fillRect(1, 1, 9, 9); g.fillStyle = '#fff'; g.fillRect(3, 3, 5, 1); g.fillRect(3, 7, 5, 1); [[6, 4], [5, 5], [4, 6]].forEach(([x, y]) => g.fillRect(x, y, 1, 1)); });

function vidrio(alLado) {   // 16 de ancho: marco oscuro, hoja clara y dos reflejos
  return pintar(16, 40, g => {
    for (let x = 0; x < 16; x++) {
      const y = alLado ? 31 + (15 - x) / 2 : 31 + x / 2, poste = x < 1 || x > 14;
      for (let z = 0; z < 30; z++) {
        const raya = (x + z) % 15;
        g.fillStyle = poste || z < 3 || z > 27 ? (alLado ? '#3a4048' : '#4a525c') : raya < 2 ? '#ffffff80' : '#bfe3f030';
        g.fillRect(x, Math.floor(y) - z, 1, 1);
      }
    }
  });
}

// La misma persona con la ropa de otro color. No toca la piel ni el pelo: solo los verdes, azules y morados.
function conPolera(hoja, tono) {
  return pintar(hoja.width, hoja.height, g => {
    g.drawImage(hoja, 0, 0); const d = g.getImageData(0, 0, hoja.width, hoja.height), p = d.data;
    for (let i = 0; i < p.length; i += 4) {
      const [r, v, a] = [p[i], p[i + 1], p[i + 2]], mayor = Math.max(r, v, a), menor = Math.min(r, v, a);
      if (!p[i + 3] || mayor - menor < 40 || (mayor === r && a < r * .8)) continue;
      const k = n => { const q = (n + tono / 30) % 12, l = (mayor + menor) / 510, s = .62 * Math.min(l, 1 - l); return Math.round(255 * (l - s * Math.max(-1, Math.min(q - 3, 9 - q, 1)))); };
      [p[i], p[i + 1], p[i + 2]] = [k(0), k(8), k(4)];
    }
    g.putImageData(d, 0, 0);
  });
}
export const DESPIERTOS = ['gerente'];   // no es un agente: es la persona que decide
/** Dibuja una sala. `rotulo`: el botón de la puerta. `muros`: [{x, titulo, tono, lineas}] para los monitores de la pared. */
export async function oficina(canvas, etiquetas, {quieto = false, ritmo = 1, sala = OBRA, rotulo = null, muros = [], carteles = []} = {}) {
  const {PUESTOS, MUEBLES, OBJETOS, VIDRIOS, LADO, hueco, piso, puerta} = sala, extra = sala.altoExtra ?? 0;
  const g = canvas.getContext('2d'), img = {};
  const nombres = [...new Set([...Object.values(CAJAS).map(x => x[0]), 'PC_RIGHT_ON_1', 'PC_RIGHT_ON_2', 'PC_RIGHT_ON_3', 'WALL_TV_FRONT_ON_1', 'WALL_TV_FRONT_ON_2', 'WALL_TV_FRONT_ON_3', 'floor_1', 'floor_4', ...Object.values(PUESTOS).map(p => `char_${p.cara}`)])];
  await Promise.all(nombres.map(async n => { const i = new Image(); i.src = `oficina/${n}.png`; await i.decode(); img[n] = i; }));
  const objetos = Object.fromEntries(Object.entries(DIBUJOS).map(([n, d]) => [n, pintar(32, 48, d)]));
  // La tele y la carta Gantt son de muro: aquí van de pie, con dos patas.
  for (const n of Object.keys(img).filter(n => /^(WALL_TV|KANBAN)/.test(n))) {
    const original = img[n];
    img[n] = pintar(original.width, original.height, p => {
      p.fillStyle = '#2b2a33'; for (const x of [3, original.width - 16 - 5]) p.fillRect(x, 24 + x / 2, 2, 31);
      p.drawImage(original, 0, 0);
    });
  }
  const hojas = Object.fromEntries(Object.entries(PUESTOS).map(([id, p]) => [id, p.polera ? conPolera(img[`char_${p.cara}`], p.polera) : img[`char_${p.cara}`]]));
  const originales = {...hojas};
  const vidrios = {fila: vidrio(false), columna: vidrio(true)};

  // Lo que no se mueve: piso, muros del fondo y canto de la losa.
  const X0 = LADO * T + 40, Y0 = 60 + extra;
  const fondo = pintar(LADO * T * 2 + 80, LADO * T + 110 + extra, p => {
    p.translate(X0, Y0);
    for (let i = 0; i < LADO * T; i++) {                                 // dos muros de 40 de alto
      for (const s of [-1, 1]) {
        const x = s < 0 ? -i - 1 : i, y = Math.floor(i / 2);
        p.fillStyle = s < 0 ? '#b9b5ac' : '#d5d1c7'; p.fillRect(x, y - 40 - extra, 1, 41 + extra);
        p.fillStyle = s < 0 ? '#cfcbc1' : '#eae6dc'; p.fillRect(x, y - 43 - extra, 1, 3);
        p.fillStyle = '#2b2a33'; p.fillRect(x, y - 44 - extra, 1, 1); p.fillStyle = '#6d6a66'; p.fillRect(x, y - 3, 1, 4);
      }
    }
    const pisos = {madera: rombo(img.floor_4, [35, 42, .1, .45]), gerencia: rombo(img.floor_4, [20, 46, -.16, .5]), loza: rombo(img.floor_1, [40, 12, .22, .7]), publico: rombo(img.floor_1, [205, 30, -.04, .7])};
    for (let f = 0; f < LADO; f++) for (let c = 0; c < LADO; c++) {
      if (hueco(c, f)) continue;
      const [x, y] = iso(c, f);
      for (const [vacio, s] of [[hueco(c, f + 1), -1], [hueco(c + 1, f), 1]]) if (vacio) for (let i = 0; i < T; i++) {
        p.fillStyle = s < 0 ? '#23231f' : '#191916'; p.fillRect(s < 0 ? x - T + i : x + i, Math.floor(y + (s < 0 ? T / 2 + i / 2 : T - i / 2)) - 1, 1, 9);
      }
      p.drawImage(pisos[piso(c, f)], x - T, y);
    }
  });

  const cosas = [];
  const sumar = (dibujo, c, f, a, b, capa, ancla) => cosas.push({dibujo, x: iso(c, f)[0] - ancla[0], y: iso(c, f)[1] - ancla[1], caja: [c, f, c + a, f + b], capa});
  const mueble = (tipo, c, f, capa) => { const [n, a, b, capaPropia] = CAJAS[tipo]; sumar(() => img[n], c, f, a, b, capa ?? capaPropia ?? 0, [b * T, img[n].height - (a + b) * T / 2]); return cosas.at(-1); };
  const tapado = new Set(), clave = (c, f) => `${c},${f}`;
  const tapar = (c, f, a = 1, b = 1) => { for (let i = 0; i < a; i++) for (let j = 0; j < b; j++) tapado.add(clave(c + i, f + j)); };
  for (const [t, c, f] of MUEBLES) { mueble(t, c, f); tapar(c, f, CAJAS[t][1], CAJAS[t][2]); }
  for (const [n, [c, f, z = 0]] of Object.entries(OBJETOS)) { sumar(() => objetos[n], c, f, 1, 1, z ? 2 : 0, [16, 30 + z]); tapar(c, f); }
  for (const [c, f, lado] of VIDRIOS) {
    const [x, y] = iso(c, f);
    cosas.push({dibujo: () => vidrios[lado], x: lado === 'fila' ? x : x - T, y: y - 31, caja: lado === 'fila' ? [c, f - .02, c + 1, f + .02] : [c - .02, f, c + .02, f + 1], capa: 0});
  }
  const gente = {};
  let reloj = 0;
  for (const [id, p] of Object.entries(PUESTOS)) {
    const {c, f, jefe} = p;
    const yo = gente[id] = {id, c: c + .5, f: f + .5, mira: ABAJO, pose: 'descansa', sentado: true, lleva: null, luz: null, fase: azar(c * 31 + f) * 2, etiqueta: etiquetas[id]};
    if (p.dePie) { Object.assign(yo, {pose: 'parado', mira: p.mira, sentado: false, oculta: Boolean(p.deVisita)}); if (!p.deVisita) tapar(c, f); continue; }
    mueble(jefe ? 'sillaJefe' : 'silla', c, f); tapar(c, f);
    mueble(jefe ? 'escritorioJefe' : 'escritorio', c - 1, f + 1); tapar(c - 1, f + 1, jefe ? 3 : 2, jefe ? 2 : 1);
    const pc = mueble('pc', c - 1, f + 1);
    pc.dibujo = () => yo.trabaja ? img[`PC_RIGHT_ON_${1 + Math.floor(reloj / .4) % 3}`] : img.PC_RIGHT_OFF;
  }
  const tele = cosas.find(x => x.dibujo() === img.WALL_TV_FRONT_OFF);
  if (tele) tele.dibujo = () => gente.financiamiento.trabaja ? img[`WALL_TV_FRONT_ON_${1 + Math.floor(reloj / .5) % 3}`] : img.WALL_TV_FRONT_OFF;

  // Camino más corto por baldosas libres, sin atravesar vidrios.
  const corta = new Set(VIDRIOS.flatMap(([c, f, l]) => l === 'fila' ? [`${c},${f},${c},${f - 1}`, `${c},${f - 1},${c},${f}`] : [`${c},${f},${c - 1},${f}`, `${c - 1},${f},${c},${f}`]));
  function camino(de, a) {
    const antes = new Map([[clave(...de), null]]), cola = [de];
    while (cola.length) {
      const [c, f] = cola.shift();
      if (c === a[0] && f === a[1]) { const ruta = []; for (let k = clave(c, f); k; k = antes.get(k)) ruta.unshift(k.split(',').map(Number)); return ruta.slice(1); }
      for (const [i, j] of [[1, 0], [0, 1], [-1, 0], [0, -1]]) {
        const k = clave(c + i, f + j), llega = c + i === a[0] && f + j === a[1];
        if (antes.has(k) || hueco(c + i, f + j) || corta.has(`${c},${f},${c + i},${f + j}`) || (tapado.has(k) && !llega)) continue;
        antes.set(k, clave(c, f)); cola.push([c + i, f + j]);
      }
    }
    return [a];   // sin camino: llega igual, y la prueba lo acusa
  }

  const vuelos = [];
  let z = 1, ox = 0, oy = 0, dpr = 1, ancho = 0, alto = 0, ciudad = null;
  function medir() {
    dpr = window.devicePixelRatio || 1;
    ancho = canvas.parentElement.clientWidth; alto = canvas.parentElement.clientHeight;   // sin contar el acercamiento de la cámara
    canvas.width = Math.round(ancho * dpr); canvas.height = Math.round(alto * dpr);
    const cabe = Math.min(ancho / sala.ancho, alto / sala.alto);
    z = cabe >= 1.25 ? Math.floor(cabe * 4) / 4 : cabe;
    ox = ancho / 2; oy = alto / 2 - sala.centro[cabe >= 1.25 ? 0 : 1] * z;
    canvas.parentElement.style.setProperty('--z', z);
    ciudad = pintar(Math.ceil(ancho / z) + 2, Math.ceil(alto / z) + 2, p => {
      const w = p.canvas.width, h = p.canvas.height;
      p.fillStyle = '#0b0d0c'; p.fillRect(0, 0, w, h);
      for (let i = 0; i < 70; i++) { p.fillStyle = azar(i) > .6 ? '#6f7a76' : '#39423f'; p.fillRect(Math.floor(azar(i + 9) * w), Math.floor(azar(i + 77) * h * .8), 1, 1); }
      for (const [capa, color] of [[0, '#121614'], [1, '#181d1b']]) for (let x = -4, i = capa * 100; x < w; i++) {
        const a = 14 + Math.floor(azar(i) * 18), b = 26 + Math.floor(azar(i + 3) * (capa ? 46 : 84));
        p.fillStyle = color; p.fillRect(x, h - b, a, b);
        if (capa) for (let vx = x + 3; vx < x + a - 3; vx += 4) for (let vy = h - b + 4; vy < h - 3; vy += 6) if (azar(vx * 3 + vy * 7) > .72) { p.fillStyle = azar(vx + vy) > .4 ? '#d9480f' : '#e8b23a'; p.fillRect(vx, vy, 2, 3); }
        x += a + 1;
      }
    });
    ponerRotulo(); if (quieto) dibujar();
  }

  function orden(xs) {   // quién tapa a quién: por cajas que se separan en un eje, no por una sola profundidad
    const n = xs.length, despues = xs.map(() => []), faltan = new Array(n).fill(0), hondo = xs.map(x => x.caja[0] + x.caja[1] + x.caja[2] + x.caja[3]);
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const a = xs[i].caja, b = xs[j].caja;
      if (a[0] - a[3] >= b[2] - b[1] || b[0] - b[3] >= a[2] - a[1]) continue;
      const d = a[2] <= b[0] + 1e-6 || a[3] <= b[1] + 1e-6 ? -1 : b[2] <= a[0] + 1e-6 || b[3] <= a[1] + 1e-6 ? 1 : xs[i].capa - xs[j].capa || hondo[i] - hondo[j];
      if (d < 0) { despues[i].push(j); faltan[j]++; } else if (d > 0) { despues[j].push(i); faltan[i]++; }
    }
    const listo = new Set(), sale = [];
    while (sale.length < n) {
      let mejor = -1;
      for (const libres of [true, false]) { for (let i = 0; i < n; i++) if (!listo.has(i) && (!libres || !faltan[i]) && (mejor < 0 || hondo[i] < hondo[mejor])) mejor = i; if (mejor >= 0) break; }
      listo.add(mejor); sale.push(xs[mejor]); for (const j of despues[mejor]) faltan[j]--;
    }
    return sale;
  }
  const FIJO = orden(cosas);   // los muebles no cambian de orden: solo se intercala a la gente
  function enOrden(personas) {
    const xs = [...FIJO];
    for (const p of personas) {
      let donde = 0;
      xs.forEach((x, i) => {
        const a = p.caja, b = x.caja;
        if (a[0] - a[3] >= b[2] - b[1] || b[0] - b[3] >= a[2] - a[1]) return;
        const detras = a[2] <= b[0] + 1e-6 || a[3] <= b[1] + 1e-6, delante = b[2] <= a[0] + 1e-6 || b[3] <= a[1] + 1e-6;
        if (!detras && (delante || x.capa <= p.capa)) donde = i + 1;
      });
      xs.splice(donde, 0, p);
    }
    return xs;
  }

  function cuadro(p) {
    const [marcos, dura] = PASOS[p.pose], n = marcos[quieto ? 0 : Math.floor((reloj + p.fase) / dura) % marcos.length];
    const [x, y] = iso(p.c, p.f), hoja = hojas[p.id], volteado = p.mira === IZQUIERDA;
    const fila = volteado ? ARRIBA : p.mira;
    return {caja: [p.c - .01, p.f - .01, p.c + .01, p.f + .01], capa: 1, pinta() {
      const px = Math.round(x) - 12, py = Math.round(y) - 40;
      if (volteado) { g.save(); g.translate(px + 24, py); g.scale(-1, 1); g.drawImage(hoja, n * 24, fila * 40, 24, 40, 0, 0, 24, 40); g.restore(); } else g.drawImage(hoja, n * 24, fila * 40, 24, 40, px, py, 24, 40);
      if (p.lleva) { const l = p.lleva === 'sobre' ? SOBRE : HOJA; g.drawImage(l, px + (p.mira === ABAJO || p.mira === IZQUIERDA ? -3 : 14), py + 17); }
    }};
  }
  function halo(p, color) {
    const [x, y] = iso(PUESTOS[p.id].c + .5, PUESTOS[p.id].f + 1), late = quieto ? 1 : .8 + .2 * Math.sin(reloj * 5);
    g.save(); g.translate(x, y); g.scale(1, .5); g.globalAlpha = late;
    const r = g.createRadialGradient(0, 0, 8, 0, 0, 50); r.addColorStop(0, color + 'cc'); r.addColorStop(.55, color + '66'); r.addColorStop(1, color + '00');
    g.fillStyle = r; g.beginPath(); g.arc(0, 0, 50, 0, 7); g.fill(); g.restore();
  }
  const cabeza = id => { const p = gente[id], [x, y] = iso(p.c, p.f); return [x, y - 30]; };
  // La puerta, en el plano de su muro: marco, la luz de la otra sala y una hoja que gira.
  let abierta = 0, abrira = 0;
  function pintarPuerta() {
    const A = 27, H = 35, lado = puerta.x < 0 ? -1 : 1, hoja = Math.round((A - 6) * (1 - abierta * .82));
    for (let i = 0; i < A; i++) {
      const x = puerta.x + i, y = Math.floor(Math.abs(x + (lado < 0 ? 1 : 0)) / 2), borde = i < 3 || i >= A - 3, j = lado > 0 ? A - 4 - i : i - 3;
      g.fillStyle = '#1a1426'; g.fillRect(x, y - H - 1, 1, H + 2);
      g.fillStyle = '#ff6f1f'; g.fillRect(x, y - H, 1, 3);
      if (borde) { g.fillStyle = '#4a525c'; g.fillRect(x, y - H + 3, 1, H - 3); continue; }
      const alto = H - 4; g.fillStyle = '#ffe9b0'; g.fillRect(x, y - alto, 1, alto);
      if (j < hoja) { g.fillStyle = j === 0 || j === hoja - 1 ? '#5b3413' : '#a8693a'; g.fillRect(x, y - alto, 1, alto); if (j > 2 && j < hoja - 3) { g.fillStyle = '#8a5229'; g.fillRect(x, y - alto + 4, 1, 10); g.fillRect(x, y - 13, 1, 9); } if (j === hoja - 4) { g.fillStyle = '#ffd24a'; g.fillRect(x, y - 17, 2, 2); } }
    }
  }
  // Monitores y carteles de la pared. El texto va a la resolución de la pantalla, para que se lea de lejos.
  function pintarMuros() {
    for (const m of muros) {
      g.save(); g.transform(1, m.x < 0 ? -.5 : .5, 0, 1, m.x, Math.abs(m.x) / 2 - 72);
      g.fillStyle = '#1a1426'; g.fillRect(0, 0, 94, 62); g.fillStyle = m.prendido ? '#12344a' : '#0b1822'; g.fillRect(2, 2, 90, 58);
      g.strokeStyle = m.prendido ? m.tono : '#52616a'; g.lineWidth = m.prendido ? 2 : 1; g.strokeRect(1.5, 1.5, 91, 59);
      for (const [texto, y, alto, color, fuerte] of [[m.titulo, 12, 9, m.tono], ...m.lineas]) { g.fillStyle = color ?? '#b8cccf'; g.font = `${fuerte ? 700 : 600} ${alto}px ${fuerte ? 'BC' : 'B'}, sans-serif`; g.fillText(texto, 7, y, 82); }
      g.restore();
    }
    for (const c of carteles) { g.save(); g.transform(1, c.x < 0 ? -.5 : .5, 0, 1, c.x, Math.abs(c.x) / 2 - 76); g.fillStyle = '#2b2a33'; g.font = '700 9.5px BC, sans-serif'; g.fillText(c.texto, 0, 0, 196); g.restore(); }
  }
  let visible = true;
  function dibujar() {
    if (!visible) return;
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.imageSmoothingEnabled = false;
    g.drawImage(ciudad, 0, 0, ciudad.width * z, ciudad.height * z);
    g.setTransform(z * dpr, 0, 0, z * dpr, Math.round(ox * dpr), Math.round(oy * dpr));
    g.drawImage(fondo, -X0, -Y0); pintarMuros(); pintarPuerta();
    for (const p of Object.values(gente)) if (p.luz) halo(p, p.luz);
    for (const x of enOrden(Object.values(gente).filter(p => !p.oculta).map(cuadro))) x.pinta ? x.pinta() : g.drawImage(x.dibujo(), x.x, x.y);
    for (const p of Object.values(gente)) if (p.duerme) { const [x, y] = iso(p.c, p.f); g.drawImage(SUENO, Math.round(x) + 12, Math.round(y) - 37 + (quieto ? 0 : Math.round(Math.sin(reloj * 1.6 + p.fase)))); }
    for (const v of vuelos) {
      const [ax, ay] = v.de, [bx, by] = v.a, t = v.t, x = ax + (bx - ax) * t, y = ay + (by - ay) * t - Math.sin(Math.PI * t) * 46;
      for (let i = 5; i > 0; i--) { const s = Math.max(0, t - i * .03); g.fillStyle = `rgb(255 210 74/${.5 - i * .08})`; g.fillRect(Math.round(ax + (bx - ax) * s) - 1, Math.round(ay + (by - ay) * s - Math.sin(Math.PI * s) * 46) - 1, 3, 3); }
      const l = v.sobre ? SOBRE : HOJA; g.drawImage(l, Math.round(x) - 6, Math.round(y) - 6);
    }
    const andan = Object.values(gente).filter(p => p.ruta).map(p => { const [x, y] = iso(p.c, p.f); return [p, ox + x * z, oy + (y - 24) * z]; });
    for (const p of Object.values(gente)) {
      const [x, y] = iso(p.c, p.f), e = p.etiqueta;
      const medio = e.offsetWidth / 2, px = Math.max(medio + 4, Math.min(ancho - medio - 4, ox + x * z)), py = Math.max(e.offsetHeight + 4, oy + (y - 43) * z);
      // Si alguien pasa por detrás de una etiqueta, se aclara para no taparlo.
      e.classList.toggle('claro', andan.some(([q, ax, ay]) => q !== p && Math.abs(ax - px) < medio + 10 * z && ay > py - e.offsetHeight - 16 * z && ay < py + 16 * z));
      // Junto al gerente, Alba habla desde su lado derecho: así no tapa ninguna de las dos caras.
      e.classList.toggle('fuera', Boolean(p.oculta));
      if (PUESTOS[p.id].dePie && !PUESTOS[p.id].deVisita) { e.style.transform = `translate(${Math.round(px - medio)}px,${Math.round(oy + (y + 3) * z)}px)`; continue; }
      e.style.transform = p.aparte ? `translate(${Math.round(ox + (x + 15) * z)}px,${Math.round(oy + (y - 40) * z)}px)` : `translate(${Math.round(px - medio)}px,${Math.round(py - e.offsetHeight)}px)`;
    }
  }
  function ponerRotulo() {
    if (!rotulo) return;
    const x = ox + puerta.x * z, y = oy + (Math.min(Math.abs(puerta.x), Math.abs(puerta.x + 27)) / 2 - 36) * z, a = Math.max(27 * z, rotulo.offsetWidth);
    const marco = canvas.parentElement.style; marco.setProperty('--px', `${Math.round(x + 13.5 * z)}px`); marco.setProperty('--py', `${Math.round(y + 28 * z)}px`);   // hacia dónde se acerca la cámara
    rotulo.style.setProperty('--alto', `${Math.round(51 * z)}px`); rotulo.style.transform = `translate(${Math.round(Math.max(4, Math.min(ancho - a - 4, x + 13.5 * z - a / 2)))}px,${Math.round(y)}px)`;
  }
  let antes = performance.now(), rapido = false;
  function avanzar(dt) {
    reloj += dt; abierta += Math.max(-dt / .25, Math.min(dt / .2, abrira - abierta)); if (rapido || quieto) abierta = abrira;
    for (const p of Object.values(gente)) {
      if (!p.ruta) continue;
      let falta = rapido ? Infinity : dt * ritmo * p.paso;
      while (p.ruta.length && falta > 0) {
        const [c, f] = p.ruta[0], dc = c + .5 - p.c, df = f + .5 - p.f, d = Math.abs(dc) + Math.abs(df);
        if (d > 1e-6) p.mira = Math.abs(dc) > Math.abs(df) ? (dc > 0 ? DERECHA : IZQUIERDA) : df > 0 ? ABAJO : ARRIBA;
        if (d <= falta) { p.c = c + .5; p.f = f + .5; p.ruta.shift(); falta -= d; } else { p.c += dc / d * falta; p.f += df / d * falta; falta = 0; }
      }
      if (!p.ruta.length) { p.ruta = null; p.llego(); }
    }
    for (const v of [...vuelos]) if ((v.t += rapido ? 1 : dt * ritmo / v.dura) >= 1) { vuelos.splice(vuelos.indexOf(v), 1); v.llego(); }
  }
  function cuadroSiguiente(ahora) {
    const dt = Math.min(.25, (ahora - antes) / 1000); antes = ahora;
    avanzar(dt); dibujar(); requestAnimationFrame(cuadroSiguiente);
  }
  new ResizeObserver(medir).observe(canvas.parentElement);
  medir();
  requestAnimationFrame(cuadroSiguiente);

  const caminar = (p, a) => {
    if (quieto || rapido) { [p.c, p.f] = [a[0] + .5, a[1] + .5]; return Promise.resolve(); }
    const ruta = camino([Math.floor(p.c), Math.floor(p.f)], a);
    p.sentado = p.duerme = false; p.pose = 'camina'; p.paso = Math.max(6, ruta.length / 1.5);   // nadie demora más de 1,5 s
    return new Promise(ok => Object.assign(p, {ruta, llego: ok}));
  };
  return {
    /** Cómo se ve alguien: trabaja (pantalla encendida), pose, duerme y el color de su puesto. */
    poner(id, que) { Object.assign(gente[id], que); },
    async ir(id, donde, lleva = 'hoja') {
      const p = gente[id]; p.lleva = lleva; p.etiqueta.classList.add('anda'); p.etiqueta.classList.remove('visita');
      await caminar(p, PUESTOS[donde].visita);
      Object.assign(p, {pose: 'parado', mira: donde === 'gerente' ? ABAJO : donde === 'chile' ? IZQUIERDA : DERECHA, lleva: null, aparte: donde === 'gerente'});
      if (donde !== 'gerente' && donde !== 'chile') p.etiqueta.classList.add('visita');
    },
    /** Camina hasta la puerta y sale de esta sala. */
    async salir(id) {
      const p = gente[id]; p.etiqueta.classList.add('anda'); p.etiqueta.classList.remove('visita'); p.aparte = false;
      abrira = 1; await caminar(p, puerta.baldosa); p.oculta = true; p.duerme = false; setTimeout(() => { abrira = 0; }, quieto ? 0 : 400);
    },
    /** Aparece en la puerta de esta sala. */
    entrar(id, lleva = null) {
      const p = gente[id], [c, f] = puerta.baldosa;
      Object.assign(p, {c: c + .5, f: f + .5, oculta: false, duerme: false, sentado: false, pose: 'parado', lleva}); p.etiqueta.classList.add('anda'); p.etiqueta.classList.remove('visita'); abrira = 1; setTimeout(() => { abrira = 0; }, quieto ? 0 : 500);
    },
    abrir(si) { abrira = si ? 1 : 0; },
    /** La sala que no se mira sigue viviendo, pero no se dibuja. */
    mirar(si) { visible = si; if (si) { ponerRotulo(); dibujar(); } },
    prender(titulo) { for (const m of muros) m.prendido = m.titulo === titulo; },
    /** Quién está bajo el cursor, para poder hacer clic en el dibujo. */
    quien(px, py) { return Object.values(gente).filter(p => !p.oculta).find(p => { const [x, y] = iso(p.c, p.f), dx = (px - ox) / z - x, dy = (py - oy) / z - y; return Math.abs(dx) < 13 && dy < 4 && dy > -42; })?.id; },
    async volver(id) {
      const p = gente[id], {c, f} = PUESTOS[id]; p.etiqueta.classList.remove('visita'); p.aparte = false;
      await caminar(p, [c, f]);
      Object.assign(p, {pose: 'descansa', mira: ABAJO, sentado: true, lleva: null}); p.etiqueta.classList.remove('anda');
    },
    /** Un papel que va de un puesto a otro. `null` es desde afuera. */
    volar(de, a, {sobre = false, dura = .7} = {}) {
      if (quieto || rapido) return Promise.resolve();
      const fin = cabeza(a);
      return new Promise(llego => vuelos.push({de: de ? cabeza(de) : [fin[0] - 170, fin[1] - 60], a: fin, t: 0, dura, sobre, llego}));
    },
    apurar(si) { rapido = si; },
    /** Cambia el dibujo de algunos, {id: imagen}, sin tocar lo que están haciendo. Con `null`, todos vuelven al suyo. */
    disfrazar(otras) { for (const id in originales) hojas[id] = otras?.[id] ?? originales[id]; if (quieto) dibujar(); },
    reiniciar() {
      for (const p of Object.values(gente)) { p.ruta && (p.ruta = null, p.llego()); Object.assign(p, {c: PUESTOS[p.id].c + .5, f: PUESTOS[p.id].f + .5, mira: PUESTOS[p.id].mira ?? ABAJO, pose: PUESTOS[p.id].dePie ? 'parado' : 'descansa', sentado: !PUESTOS[p.id].dePie, lleva: null, trabaja: false, duerme: sala === OBRA && !DESPIERTOS.includes(p.id), luz: null, aparte: false, oculta: Boolean(PUESTOS[p.id].deVisita)}); p.etiqueta.classList.remove('anda', 'visita'); }
      for (const v of vuelos.splice(0)) v.llego();
      abrira = 0; for (const m of muros) m.prendido = false;
    },
    /** Para las pruebas: las visitas que alguien no puede alcanzar caminando. */
    sinCamino: () => [...Object.entries(PUESTOS).filter(([id, q]) => !q.deVisita && sala === OBRA && camino([q.c, q.f], puerta.baldosa).length < 2).map(([id]) => `${id} a la puerta`), ...Object.entries(PUESTOS).flatMap(([a, p]) => p.visita ? Object.entries(PUESTOS).filter(([, q]) => q !== p && camino([q.c, q.f], p.visita).length < 2).map(([b]) => `${b} a ${a}`) : [])],
  };
}
