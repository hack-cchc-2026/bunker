// El edificio en 3D, o el conjunto de casas: cada bloque es un pedazo de una tarea del programa.
// Recibe cuánto va del plan y cuánto de verdad, por tarea, y lo dibuja. No sabe de fechas, plata ni botones.
import * as T from './obra3d/three.module.min.js';
import {FORMAS} from './obra3d-obras.js';
import {borde, celdas} from './obra3d-ia.js';

const ALTO = 1.16, DX = 11 / 5, DZ = 8 / 3, T3 = [{forma: 'caja', x: 0, z: 0, ancho: 22, fondo: 16, desde: 1, hasta: 1}]; // sin otra forma, el edificio es uno solo, de cinco por tres
const CLARO = document.documentElement.dataset.tema === 'claro';
const [VERDE, AMBAR, ROJO, PLAN] = CLARO ? ['#d19a35', '#e0692a', '#c22f2f', '#2f4a6d'] : ['#1fc987', '#ffb000', '#f5271b', '#cfe4ff'];
const limite = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const suave = x => x * x * (3 - 2 * x);

// El color sale del estado de la tarea, y nunca va solo: ámbar lleva rayas finas y rojo, rayas gruesas.
function material(rugoso, mezcla, brillo, tono = 1) {
  const m = new T.MeshStandardMaterial({roughness: rugoso, metalness: 0});
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, {uV: {value: new T.Color(VERDE)}, uA: {value: new T.Color(AMBAR)}, uR: {value: new T.Color(ROJO)}, uMezcla: {value: mezcla}, uBrillo: {value: brillo}, uTono: {value: tono}});
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aDato; varying vec3 vDato; varying vec3 vLugar;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvDato=aDato; vLugar=(instanceMatrix*vec4(position,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vDato; varying vec3 vLugar; uniform vec3 uV,uA,uR; uniform float uMezcla,uBrillo,uTono; vec3 tinte;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        float am=clamp(vDato.x,0.,1.), ro=clamp(vDato.x-1.,0.,1.);
        tinte=mix(mix(uV,uA,am),uR,ro);
        float d=(vLugar.x+vLugar.y-vLugar.z)*.82, w=fwidth(d)*1.2, f=abs(fract(d)-.5)*2.;
        float raya=smoothstep(mix(.74,.5,ro)-w,mix(.74,.5,ro)+w,f)*am;
        tinte=mix(tinte,tinte*mix(.42,.2,ro),raya)*uTono*mix(.72,1.08,clamp(vLugar.y/16.,0.,1.));
        diffuseColor.rgb=mix(mix(tinte,vec3(.33,.36,.36),uMezcla),vec3(.085,.11,.115),vDato.z)*(1.+min(vDato.y,0.)*.8); tinte*=1.-vDato.z;`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance+=tinte*(uBrillo*(1.+min(vDato.y,0.))+max(vDato.y,0.)*.55);');
  };
  return m;
}
// El plan: casi transparente, con los bordes dibujados.
function fantasma() {
  return new T.ShaderMaterial({transparent: true, depthWrite: false, uniforms: {uC: {value: new T.Color(PLAN)}, uPx: {value: 1}},
    vertexShader: 'attribute vec3 aDato; varying vec2 vUv,vDato; void main(){vUv=uv;vDato=aDato.xy;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}',
    fragmentShader: `varying vec2 vUv,vDato; uniform vec3 uC; uniform float uPx;
      void main(){vec2 e=min(vUv,1.-vUv)/fwidth(vUv); float l=1.-smoothstep(1.4*uPx,2.4*uPx,min(e.x,e.y)); float a=max(l*vDato.x,vDato.y); if(a<.004)discard; gl_FragColor=vec4(uC,a);}`});
}

// Un techo a dos aguas de una unidad, con la cumbrera hacia el frente.
function techoDosAguas() {
  const A = [-.5, 0, .5], B = [.5, 0, .5], C = [0, 1, .5], a = [-.5, 0, -.5], b = [.5, 0, -.5], c = [0, 1, -.5], g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute([A, B, C, b, a, c, B, b, c, B, c, C, a, A, C, a, C, c, a, b, B, a, B, A].flat(), 3));
  const tri = [0, 0, 1, 0, .5, 1], q1 = [0, 0, 1, 0, 1, 1], q2 = [0, 0, 1, 1, 0, 1]; g.setAttribute('uv', new T.Float32BufferAttribute([...tri, ...tri, ...q1, ...q2, ...q1, ...q2, ...q1, ...q2], 2)); g.computeVertexNormals(); return g;
}
// Tres etapas de izquierda a derecha, cada una con dos a cuatro columnas de casas que parten por el frente.
const CASA = {ancho: 2.15, fondo: 2.5, muro: 1.45, techo: .95, dx: 2.75, dz: 3.7, calle: 1.1};

export function crear(lienzo, datos) {
  const planta = celdas(datos.volumenes ?? T3, datos.pisos), {NX, NZ} = planta, ANCHO = NX * DX, FONDO = NZ * DZ;
  const casas = datos.tipo === 'casas', forma = Object.hasOwn(FORMAS, datos.tipo) ? FORMAS[datos.tipo]() : null; // forma: puente, hospital, colegio o galpón
  const r = new T.WebGLRenderer({canvas: lienzo, antialias: true, alpha: true, powerPreference: 'high-performance'});
  r.toneMapping = T.NeutralToneMapping; r.toneMappingExposure = 1.1; r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.shadowMap.autoUpdate = false;
  const escena = new T.Scene(), camara = new T.PerspectiveCamera(22, 1, 1, 400), n = datos.pisos, TOPE = forma ? forma.alto : casas ? CASA.muro + CASA.techo : n * ALTO;
  escena.add(new T.HemisphereLight(CLARO ? '#ffffff' : '#d8f0ff', CLARO ? '#d8cfbf' : '#0b1d19', CLARO ? 1.7 : 1.15));
  const sol = new T.DirectionalLight('#fff0dc', 3.1); sol.position.set(-17, 30, 26); sol.target.position.set(0, TOPE / 2, 0); sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048); Object.assign(sol.shadow.camera, {left: -17, right: 17, top: 17, bottom: -17, near: 5, far: 80}); sol.shadow.bias = -.0006; sol.shadow.normalBias = .03;
  const contra = new T.DirectionalLight('#7fd8ff', 1.7); contra.position.set(18, 14, -16); escena.add(sol, sol.target, contra);

  // Las piezas: a qué tarea pertenecen, en qué orden se construyen y dónde van.
  const Q = new T.Quaternion(), DE_LADO = new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), Math.PI / 2);
  const caja = new T.BoxGeometry(1, 1, 1).translate(0, .5, 0), grupos = {concreto: [], redes: [], muro: [], vidrio: [], techo: []}, sombra = [], sombraTecho = [], prisma = casas || forma ? techoDosAguas() : null;
  const pieza = (g, tarea, parte, total, x, y, z, sx, sy, sz, juntas = [tarea], q = Q) => grupos[g].push({tarea, parte, total, x, y, z, sx, sy, sz, juntas, q});
  // Las casas: dónde va cada una, según su número y la etapa a la que pertenece.
  const etapas = casas ? datos.tareas.filter(t => t.partida === 'obra_gruesa').sort((x, y) => x.pisos[0] - y.pisos[0]) : [], porEtapa = casas ? etapas[0].pisos[1] : 0, porFila = porEtapa > 16 ? 4 : porEtapa > 12 ? 3 : 2, anchoTotal = etapas.length * (porFila * CASA.dx + CASA.calle) - CASA.calle - (CASA.dx - CASA.ancho);
  const lugares = etapas.flatMap((t, e) => Array.from({length: t.pisos[1] - t.pisos[0] + 1}, (_, i) => { const filas = Math.ceil((t.pisos[1] - t.pisos[0] + 1) / porFila); return [e * (porFila * CASA.dx + CASA.calle) + i % porFila * CASA.dx + CASA.ancho / 2 - anchoTotal / 2, ((filas - 1) / 2 - Math.floor(i / porFila)) * CASA.dz]; }));
  if (forma) for (const t of datos.tareas) {
    const lista = []; for (let p = t.pisos[0]; p <= t.pisos[1]; p++) lista.push(...forma.partes[t.partida](p));
    lista.forEach(([g, x, y, z, sx, sy, sz, girada], k) => {
      const q = girada === true ? DE_LADO : girada ? new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), girada) : Q, [a, b] = girada === true ? [sz, sx] : [sx, sz]; pieza(g, t.id, k, lista.length, x, y, z, a, sy, b, [t.id], q); // girada: el ancho y el fondo se dicen como se ven
      (g === 'techo' ? sombraTecho : sombra).push({tarea: t.id, parte: k, total: lista.length, x, y, z, sx: a, sy, sz: b, q, fuerza: .7});
    });
  } else if (casas) for (const t of datos.tareas) {
    const [a, b] = t.pisos, cuantas = b - a + 1, {ancho: w, fondo: f, muro: h, techo} = CASA;
    // Cada lista es una casa: las piezas salen en el orden en que se construyen.
    const partes = {
      obra_gruesa: [['concreto', 0, 0, 0, w + .25, .14, f + .25], ['concreto', 0, .14, -f / 2 + .07, w, h - .14, .14], ['concreto', -w / 2 + .07, .14, 0, .14, h - .14, f], ['concreto', w / 2 - .07, .14, 0, .14, h - .14, f],
        ['concreto', -w / 2 + .3, .14, f / 2 - .07, .6, h - .14, .14], ['concreto', w / 2 - .3, .14, f / 2 - .07, .6, h - .14, .14], ['concreto', 0, h - .3, f / 2 - .07, w, .3, .14]],
      instalaciones: [['redes', 0, .14, 0, .5, .95, .5], ['redes', w / 2 + .11, .14, f / 2 - .5, .2, 1, .6], ['redes', -w / 2 - .06, .14, f / 2 - .4, .1, h - .14, .12]],
      terminaciones: [['vidrio', -w / 2 - .04, .16, -.15, .08, h - .2, f * .78], ['vidrio', w / 2 + .04, .16, -.35, .08, h - .2, f * .62], ['vidrio', 0, .16, -f / 2 - .04, w, h - .2, .08], ['techo', 0, h, 0, w + .5, techo, f + .5],
        ['vidrio', -w / 2 + .36, .2, f / 2 + .03, .62, h - .3, .08], ['vidrio', w / 2 - .36, .2, f / 2 + .03, .62, h - .3, .08], ['muro', 0, .16, f / 2, .5, .95, .08]]}[t.partida];
    for (let p = a; p <= b; p++) {
      const [X, Z] = lugares[p - 1], total = cuantas * partes.length;
      partes.forEach(([g, x, y, z, sx, sy, sz], k) => pieza(g, t.id, (p - a) * partes.length + k, total, X + x, y, Z + z, sx, sy, sz));
      const va = (p - a) * partes.length;
      if (t.partida === 'obra_gruesa') sombra.push({tarea: t.id, parte: va + partes.length - 1, total, x: X, y: 0, z: Z, sx: w, sy: h, sz: f, fuerza: 1});
      if (t.partida === 'terminaciones') sombraTecho.push({tarea: t.id, parte: va + 3, total, x: X, y: h, z: Z, sx: w + .5, sy: techo, sz: f + .5, fuerza: 1});
    }
  } else for (const t of datos.tareas) {
    const [a, b] = t.pisos, gruesa = t.partida === 'obra_gruesa', caras = p => borde(planta, p), cuantas = p => gruesa ? planta.pisos[p - 1].length : caras(p).length;
    let total = 0, van = 0; for (let p = a; p <= b; p++) total += cuantas(p);
    for (let p = a; p <= b; van += cuantas(p), p++) {
      const y = (p - 1) * ALTO;
      if (t.partida === 'obra_gruesa') {
        const hay = new Set(planta.pisos[p - 1].map(String));
        planta.pisos[p - 1].forEach(([i, j], k) => {
          const x = (i + .5) * DX - ANCHO / 2, z = (j + .5) * DZ - FONDO / 2, f = [van + k, total], esta = (a, b) => hay.has(`${a},${b}`);
          pieza('concreto', t.id, ...f, x, y + ALTO - .2, z, DX + .002, .2, DZ + .002);
          pieza('concreto', t.id, ...f, x + (i < NX / 2 - .5 ? -1 : i > NX / 2 ? 1 : 0) * (DX / 2 - .16), y, z + (!j ? -1 : j === NZ - 1 ? 1 : 0) * (DZ / 2 - .16), .3, ALTO - .2, .3);
          if (planta.nucleos.has(`${i},${j}`)) pieza('concreto', t.id, ...f, x, y, z, esta(i - 1, j) && esta(i + 1, j) ? DX * 1.6 : DX * .9, ALTO - .2, DZ);
          if (!esta(i, j + 1) || !esta(i + 1, j) || !esta(i - 1, j)) sombra.push({tarea: t.id, parte: f[0], total: f[1], x, y, z, sx: DX, sy: ALTO, sz: DZ, fuerza: 1});
        });
      } else if (t.partida === 'instalaciones') {
        caras(p).forEach(([x, z, largo, lado], k) => {
          const h = lado % 2 === 0; // las redes van hacia adentro de su cara
          pieza('redes', t.id, van + k, total, x + (h ? 0 : lado === 1 ? -1.21 : 1.21), y + .3, z + (h ? lado ? 1.08 : -1.08 : 0), h ? largo * .72 : .5, .5, h ? .5 : largo * .72);
        });
      } else {
        // Si dos tareas de terminaciones comparten el piso (tabiques y terminaciones), cada una ocupa su franja.
        const juntas = datos.tareas.filter(o => o.partida === t.partida && o.pisos[0] <= p && o.pisos[1] >= p), lugar = juntas.indexOf(t), alto = (ALTO - .06) / juntas.length;
        caras(p).forEach(([x, z, largo, lado], k) => {
          const h = lado % 2 === 0, f = {x: x + (h ? 0 : lado === 1 ? .09 : -.09), y: y + .03 + lugar * alto, z: z + (h ? lado ? -.09 : .09 : 0), sx: h ? largo - .1 : .14, sy: alto - .05, sz: h ? .14 : largo - .1};
          pieza(lugar || juntas.length === 1 ? 'vidrio' : 'muro', t.id, van + k, total, f.x, f.y, f.z, f.sx, f.sy, f.sz, juntas.map(o => o.id));
          sombra.push({tarea: t.id, parte: van + k, total, ...f, fuerza: .8});
        });
      }
    }
  }
  const mallas = {}, nuevo = (clave, piezas, mat, forma = caja) => {
    const geo = forma.clone(), dato = new T.InstancedBufferAttribute(new Float32Array(piezas.length * 3), 3).setUsage(T.DynamicDrawUsage); geo.setAttribute('aDato', dato);
    const m = new T.InstancedMesh(geo, mat, Math.max(1, piezas.length)); m.count = piezas.length; m.frustumCulled = false; m.instanceMatrix.setUsage(T.DynamicDrawUsage); escena.add(m);
    return mallas[clave] = {m, piezas, dato};
  };
  nuevo('concreto', grupos.concreto, material(.85, .6, .08)); nuevo('redes', grupos.redes, material(.45, .05, .3)); nuevo('muro', grupos.muro, material(.6, .1, .14, .62)); nuevo('vidrio', grupos.vidrio, material(.28, 0, .26));
  if (prisma) nuevo('techo', grupos.techo, material(.6, .08, .2, .74), prisma);
  for (const k of ['concreto', 'redes', 'muro', 'vidrio', 'techo'].filter(k => mallas[k])) mallas[k].m.castShadow = mallas[k].m.receiveShadow = true;
  const gris = fantasma(); nuevo('sombra', sombra, gris).m.renderOrder = 2; if (prisma) nuevo('sombraTecho', sombraTecho, gris, prisma).m.renderOrder = 2;
  // La silueta del edificio terminado: se ve siempre, muy tenue.
  const silueta = nuevo('silueta', Array.from({length: forma ? forma.silueta.length : casas || !datos.volumenes ? n : planta.pisos.flat().length}, (_, i) => ({i})), gris), deIA = datos.volumenes ? planta.pisos.flatMap((c, p) => c.map(([i, j]) => [(i + .5) * DX - ANCHO / 2, p * ALTO, (j + .5) * DZ - FONDO / 2])) : null, M = new T.Matrix4(), V = new T.Vector3(), E = new T.Vector3();
  silueta.piezas.forEach(({i}) => { silueta.m.setMatrixAt(i, forma ? ((x, y, z, sx, sy, sz) => M.compose(V.set(x, y, z), Q, E.set(sx, sy, sz)))(...forma.silueta[i]) : casas ? M.compose(V.set(lugares[i][0], 0, lugares[i][1]), Q, E.set(CASA.ancho + .25, .16, CASA.fondo + .25)) : deIA ? M.compose(V.set(...deIA[i]), Q, E.set(DX, ALTO, DZ)) : M.compose(V.set(0, i * ALTO, 0), Q, E.set(ANCHO, ALTO, FONDO))); silueta.dato.setXY(i, .3, .012); });

  // Suelo: un disco de luz que se apaga hacia los bordes, con la grilla del terreno.
  const c2 = Object.assign(document.createElement('canvas'), {width: 1024, height: 1024}), g2 = c2.getContext('2d');
  g2.fillStyle = CLARO ? '#e9e3d7' : '#1b3832'; g2.fillRect(0, 0, 1024, 1024); g2.strokeStyle = CLARO ? '#c9b994' : '#3d655b'; g2.lineWidth = 1.5; for (let i = 0; i <= 1024; i += 32) { g2.beginPath(); g2.moveTo(i, 0); g2.lineTo(i, 1024); g2.moveTo(0, i); g2.lineTo(1024, i); g2.stroke(); }
  g2.globalCompositeOperation = 'destination-in'; const gr = g2.createRadialGradient(512, 512, 90, 512, 512, 500); gr.addColorStop(0, '#000'); gr.addColorStop(1, 'transparent'); g2.fillStyle = gr; g2.fillRect(0, 0, 1024, 1024);
  const tx = new T.CanvasTexture(c2); tx.colorSpace = T.SRGBColorSpace; tx.anisotropy = 8;
  const suelo = new T.Mesh(new T.PlaneGeometry(62, 62), new T.MeshStandardMaterial({map: tx, transparent: true, roughness: .95})); suelo.rotation.x = -Math.PI / 2; suelo.position.y = -.04; suelo.receiveShadow = true; escena.add(suelo);
  // Lo que ya estaba en el terreno: no es parte de la obra y no cambia de color.
  const TERRENO = {tierra: {color: CLARO ? '#d9cbb0' : '#2c463c', roughness: 1}, agua: {color: '#1c6a8c', roughness: .25, transparent: true, opacity: .8}, pasto: {color: CLARO ? '#dccfae' : '#23503c', roughness: 1}, calle: {color: CLARO ? '#b9b4aa' : '#2a3537', roughness: .95}};
  const orilla = () => { const c = Object.assign(document.createElement('canvas'), {width: 4, height: 256}), p = c.getContext('2d'), gr = p.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, 'transparent'); gr.addColorStop(.35, '#fff'); gr.addColorStop(.62, '#fff'); gr.addColorStop(1, 'transparent'); p.fillStyle = gr; p.fillRect(0, 0, 4, 256); return new T.CanvasTexture(c); };
  if (forma) TERRENO.agua.map = orilla(); // el agua se pierde a lo lejos
  for (const [g, x, y, z, sx, sy, sz] of forma?.fijo ?? []) { const f = new T.Mesh(caja, new T.MeshStandardMaterial(TERRENO[g])); f.position.set(x, y, z); f.scale.set(sx, sy, sz); f.receiveShadow = true; f.castShadow = g === 'tierra'; escena.add(f); }

  // La grúa: gira mientras la obra avanza y se detiene cuando la obra se frena.
  const acero = new T.LineBasicMaterial({color: CLARO ? '#5b6475' : '#8fb3aa', transparent: true, opacity: .75}), puntos = (lista) => new T.LineSegments(new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(lista.flat(), 3)), acero);
  const reja = (largo, g, eje) => { const l = [], p = (s, a, b) => eje ? [s, a, b] : [a, s, b]; for (let s = 0; s < largo; s += g * 2) { const f = Math.min(largo, s + g * 2); for (const [a, b] of [[-g, -g], [g, -g], [g, g], [-g, g]]) l.push(p(s, a, b), p(f, a, b)); l.push(p(s, -g, g), p(f, g, g), p(f, -g, -g), p(s, g, -g), p(s, -g, -g), p(s, -g, g), p(s, g, -g), p(s, g, g), p(s, g, g), p(f, g, -g), p(s, -g, -g), p(f, -g, g)); } return puntos(l); };
  const grua = new T.Group(), pluma = new T.Group(), ALTURA = TOPE + 1.9; grua.add(reja(ALTURA, .3, false), pluma); pluma.position.y = ALTURA;
  const brazo = reja(10, .24, true), contrapeso = reja(3.4, .24, true); contrapeso.rotation.y = Math.PI; pluma.add(brazo, contrapeso, puntos([[0, 1.6, 0], [8, .2, 0], [0, 1.6, 0], [-3.2, .2, 0], [0, 0, 0], [0, 1.6, 0]]));
  const peso = new T.Mesh(caja, new T.MeshStandardMaterial({color: '#48645d', roughness: .8})); peso.scale.set(1, 1, .8); peso.position.set(-3, -1, 0); const cable = puntos([[0, 0, 0], [0, -1, 0]]), carga = new T.Mesh(caja, peso.material); carga.scale.set(1.1, .3, .7); pluma.add(peso, cable, carga); cable.position.x = carga.position.x = 6.4;
  grua.position.set(-ANCHO / 2 - 1.9, 0, -2.2); grua.visible = !casas && !forma; escena.add(grua); // solo los edificios llevan grúa torre

  const tareas = Object.fromEntries(datos.tareas.map(t => [t.id, {color: 0, foco: 0, oculta: 0, apagada: 0, estructura: forma ? !forma.tapan?.includes(t.partida) && t.partida !== 'terminaciones' : t.partida === 'obra_gruesa'}]));
  // Cuánto se corre y cuánto ancho se reserva. El T3 no cambia.
  const filas = casas ? Math.ceil(lugares.length / etapas.length / porFila) : 0, bajo = !casas && n < 14, corre = forma ? forma.vista.corre : casas ? .075 : datos.volumenes ? .06 : bajo ? .04 : 0, reserva = forma ? forma.vista.ancho : casas ? anchoTotal + 5.5 : datos.volumenes ? Math.max(22, ANCHO * 1.1 + FONDO * .8 + 6) : bajo ? 22 : 20;
  let giro = forma ? forma.vista.giro : casas ? .3 : .5, reloj = 0, vuelta = 0, marcha = 0, rect = null, antes = '', nitidez = Math.min(devicePixelRatio, 2), cuadros = 0, desde = 0, previo = 0;
  const va = (x, meta, k) => Math.abs(meta - x) < .002 ? meta : x + (meta - x) * k;

  function medir(hueco) {
    const a = lienzo.getBoundingClientRect(), b = hueco.getBoundingClientRect(); if (!a.width) return; rect = {w: a.width, h: a.height, x: b.left - a.left, y: b.top - a.top, hw: b.width, hh: b.height};
    r.setPixelRatio(nitidez); r.setSize(a.width, a.height, false); gris.uniforms.uPx.value = nitidez; camara.aspect = a.width / a.height;
    camara.setViewOffset(a.width, a.height, a.width / 2 - (rect.x + rect.hw / 2) + (a.width > 900 ? a.width * corre : 0), // los otros proyectos van más a la izquierda, para no pasar bajo las cifras
      a.height / 2 - (rect.y + rect.hh / 2), a.width, a.height); antes = '';
  }
  function mirar(g) {
    if (forma) { // lo mismo, con las medidas de cada obra
      const {ancho, fondo, mira, desde} = forma.vista, tan = Math.tan(camara.fov * Math.PI / 360), d = Math.max((forma.alto + fondo * desde) / (rect.hh / rect.h), ancho / (rect.hw / rect.h)) / 2 / tan + fondo / 2;
      camara.position.set(Math.sin(g) * d, mira + d * desde, Math.cos(g) * d); camara.lookAt(0, mira, 0); return;
    }
    // La distancia sale del espacio libre para el edificio: sirve igual en el proyector y en el teléfono.
    const tan = Math.tan(camara.fov * Math.PI / 360), alto = (casas ? 3.6 * filas + .1 : TOPE + 4.4) / (rect.hh / rect.h), ancho = reserva / (rect.hw / rect.h), d = Math.max(alto, ancho) / 2 / tan + (casas ? CASA.dz * (filas - 1) / 2 : FONDO / 2), mira = casas ? .6 : TOPE / 2 + .9; // las casas se miran desde más arriba, para ver todas las filas
    camara.position.set(Math.sin(g) * d, mira + d * (casas ? .52 : .13), Math.cos(g) * d); camara.lookAt(0, mira, 0);
  }
  /** Los bordes de la obra en la pantalla, en píxeles, mirada con el giro `g`. Sirve para probar que nada quede bajo las cifras. */
  function bordes(g = giro) {
    mirar(g); camara.updateMatrixWorld(); const w = (casas ? CASA.ancho + .5 : ANCHO + .4) / 2, f = (casas ? CASA.fondo + .5 : FONDO + .4) / 2, xs = [], ys = [], c = lienzo.getBoundingClientRect();
    if (forma) for (const [x, y0, z, sx, sy, sz] of forma.contorno) for (const a of [-sx / 2, sx / 2]) for (const y of [y0, y0 + sy]) for (const b of [-sz / 2, sz / 2]) { V.set(x + a, y, z + b).project(camara); xs.push(c.left + (V.x + 1) / 2 * rect.w); ys.push(c.top + (1 - V.y) / 2 * rect.h); }
    else for (const [x, z] of casas ? lugares : [[0, 0]]) for (const a of [-w, w]) for (const y of [0, TOPE]) for (const b of [-f, f]) { V.set(x + a, y, z + b).project(camara); xs.push(c.left + (V.x + 1) / 2 * rect.w); ys.push(c.top + (1 - V.y) / 2 * rect.h); }
    mirar(giro); return {izquierda: Math.min(...xs), derecha: Math.max(...xs), arriba: Math.min(...ys), abajo: Math.max(...ys)};
  }
  /** v: {plan, real, nivel} por tarea, foco, frente (0 a 1: la cámara deja de girar y mira de frente), trabaja. Devuelve si hace falta otro cuadro. */
  function pintar(v, dt, quieto) {
    if (!rect) return false;
    const k = quieto ? 1 : 1 - Math.exp(-dt * 5); let mueve = false;
    const elegidas = v.foco?.split(' ');
    for (const [id, t] of Object.entries(tareas)) {
      const c = v.nivel[id], f = va(t.foco, !elegidas ? 0 : elegidas.includes(id) ? 1 : -1, k), o = va(t.oculta, elegidas && !elegidas.includes(id) && !t.estructura ? 1 : 0, k),
        // La estructura ya lista se apaga cuando la obra se frena: así se ven los pisos que faltan por terminar.
        a = va(t.apagada, t.estructura && v.general && v.real[id] > .999 && !(elegidas?.includes(id)) ? 1 : 0, k);
      if (c !== t.color || f !== t.foco || o !== t.oculta || a !== t.apagada) mueve = true; Object.assign(t, {color: c, foco: f, oculta: o, apagada: a});
    }
    const firma = JSON.stringify([v.plan, v.real]);
    if (mueve || firma !== antes) {
      antes = firma; mueve = true;
      for (const clave of Object.keys(mallas).filter(k => k !== 'silueta')) {
        const {m, piezas, dato} = mallas[clave], espectro = clave.startsWith('sombra');
        piezas.forEach((p, i) => {
          const real = limite(v.real[p.tarea] * p.total - p.parte), t = tareas[p.tarea];
          if (espectro) {
            const f = limite(v.plan[p.tarea] * p.total - p.parte) * (1 - real) * p.fuerza * (t.foco < 0 ? 1 + t.foco * .85 : 1);
            const s = f > .01 ? 1 : 0; m.setMatrixAt(i, M.compose(V.set(p.x, p.y, p.z), p.q ?? Q, E.set(p.sx * s, p.sy * s, p.sz * s))); dato.setXY(i, f, f * .2);
          } else { const s = suave(real) * (1 - t.oculta); m.setMatrixAt(i, M.compose(V.set(p.x, p.y, p.z), p.q, E.set(s ? p.sx : 0, p.sy * s, s ? p.sz : 0))); dato.setXYZ(i, v.foco ? t.color : Math.max(...p.juntas.map(q => tareas[q].color)), t.foco, t.apagada); }
        });
        m.instanceMatrix.needsUpdate = dato.needsUpdate = true;
      }
      r.shadowMap.needsUpdate = true;
    }
    const libre = quieto ? 0 : 1 - v.frente; reloj += dt * libre; marcha = quieto ? 0 : va(marcha, v.trabaja ? 1 : 0, 1 - Math.exp(-dt * 2)); vuelta += dt * marcha;
    const meta = v.angulo ?? (forma ? (libre ? forma.vista.giro + Math.sin(reloj * .16) * forma.vista.vaiven : forma.vista.quieta) : libre ? (casas ? .3 + Math.sin(reloj * .16) * .08 : .42 + Math.sin(reloj * .16) * .2) : .24), g = quieto ? meta : giro + (meta - giro) * (1 - Math.exp(-dt * 1.6)); if (Math.abs(g - giro) > 1e-5 || marcha) mueve = true; giro = g;
    pluma.rotation.y = .5 + Math.sin(vuelta * .5) * .9; const baja = -1.6 - (1 + Math.sin(vuelta * .9)) * 1.1; cable.scale.y = -baja; carga.position.y = baja - .3;
    mirar(giro);
    if (mueve || quieto) r.render(escena, camara);
    // Si el equipo no alcanza 40 cuadros por segundo, baja la nitidez. Una pausa larga (otra pestaña) no cuenta.
    const ya = performance.now(); if (ya - previo > 600) { cuadros = 0; desde = ya; } previo = ya; cuadros++; if (ya - desde > 2500) { if (desde && cuadros / (ya - desde) * 1000 < 40 && nitidez > .8) { nitidez = Math.max(.75, nitidez - .25); r.setPixelRatio(nitidez); gris.uniforms.uPx.value = nitidez; } cuadros = 0; desde = ya; }
    return mueve;
  }
  return {liberar() { r.dispose(); r.forceContextLoss(); }, medir, pintar, bordes, colores: () => Object.fromEntries(Object.entries(tareas).map(([k, t]) => [k, t.color])), piezas: () => Object.fromEntries(Object.entries(mallas).map(([k, x]) => [k, x.piezas.length])), info: r.info};
}
