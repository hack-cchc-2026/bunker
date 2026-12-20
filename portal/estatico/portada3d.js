// Portada: el edificio sube piso a piso y el galpón se arma por etapas. Los dos se frenan donde falta caja (ámbar) y se completan (azul acero).
import * as T from './three.module.min.js';
const lienzo = document.getElementById('edificio'), quieto = matchMedia('(prefers-reduced-motion:reduce)').matches, $ = id => document.getElementById(id);

// Entradas escalonadas al hacer scroll: lo que aparece junto sale en cascada. Sin movimiento, todo queda a la vista.
(function revelar() {
  if (quieto || !('IntersectionObserver' in window)) return;
  const io = new IntersectionObserver(es => {
    es.filter(e => e.isIntersecting || e.boundingClientRect.top < 0).forEach((e, i) => { e.target.style.setProperty('--d', Math.min(i, 8) * 90 + 'ms'); e.target.classList.add('rev-in'); io.unobserve(e.target); });
  }, {threshold: .12, rootMargin: '0px 0px -6% 0px'});
  for (const s of ['#demo figure', '.como h2', '.como dl > div', '.equipo h2', '.equipo li', '.equipo > p', '.espera > div', 'footer']) document.querySelectorAll(s).forEach(el => { el.classList.add('rev'); io.observe(el); });
  document.documentElement.classList.add('rev-on');
  addEventListener('beforeprint', () => document.querySelectorAll('.rev').forEach(el => el.classList.add('rev-in')));
})();

const ui = {sel: [...document.querySelectorAll('[data-vista]')], pausa: $('vistaPausa'), repetir: $('vistaRepetir'), estado: $('vistaEstado'), caja: document.querySelector('.mando')};
let r;
try { r = new T.WebGLRenderer({canvas: lienzo, antialias: true, alpha: true, powerPreference: 'high-performance'}); } catch { lienzo.hidden = true; if (ui.caja) ui.caja.hidden = true; }
if (r) {
  const movil = matchMedia('(max-width:860px)').matches || matchMedia('(pointer:coarse)').matches;
  const PISOS = 15, FRENO = 10, ALTO = 1.05, A = 7, F = 5, NC = 10, NF = 7;
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap;
  const escena = new T.Scene(), camara = new T.PerspectiveCamera(32, 1, .1, 200), mundo = new T.Group(), torre = new T.Group(), galpon = new T.Group();
  escena.fog = new T.Fog(0x0e1420, 34, 78); mundo.add(torre, galpon); escena.add(mundo);
  escena.add(new T.HemisphereLight(0xbccbe0, 0x141821, 1.5));
  const luna = new T.DirectionalLight(0xe3eaf3, 2.4); luna.position.set(-9, 18, 14); luna.castShadow = true; escena.add(luna);
  luna.shadow.mapSize.set(movil ? 1024 : 2048, movil ? 1024 : 2048); Object.assign(luna.shadow.camera, {left: -21, right: 21, top: 21, bottom: -21, near: 1, far: 70}); luna.shadow.bias = -.0005; luna.shadow.normalBias = .03;
  const lado = new T.DirectionalLight(0xc9753d, 1.1); lado.position.set(14, 6, -6); escena.add(lado);
  let semilla = 7; const azar = () => (semilla = semilla * 16807 % 2147483647) / 2147483647;
  const hormigon = new T.MeshStandardMaterial({color: 0x5b7596, roughness: .85}), oscuro = new T.MeshStandardMaterial({color: 0x1f2c40, roughness: 1});
  const caja = new T.BoxGeometry(1, 1, 1), m = new T.Matrix4(), q = new T.Quaternion(), p = new T.Vector3(), s = new T.Vector3(), color = new T.Color();
  const poner = (malla, i, x, y, z, a, b, c) => malla.setMatrixAt(i, m.compose(p.set(x, y, z), q, s.set(a, b, c)));
  const sale = t => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const alivio = new T.Color(0x9fc0ea), sodio = new T.Color(0xf0a030), calida = new T.Color(0xf6d3ac), apagada = new T.Color(0x18243a);

  // ---------- Torre y grúa ----------
  const losas = new T.InstancedMesh(caja, hormigon, PISOS + 1), pilares = new T.InstancedMesh(caja, hormigon, PISOS * 8);
  const VENT = 2 * (NC + NF), ventanas = new T.InstancedMesh(caja, new T.MeshBasicMaterial(), PISOS * VENT);
  for (const x of [losas, pilares, ventanas]) { x.frustumCulled = false; torre.add(x); }
  losas.castShadow = losas.receiveShadow = pilares.castShadow = pilares.receiveShadow = true;
  const luces = Array.from({length: PISOS * VENT}, () => azar());
  // contorno de los pisos que todavía no se pueden pagar
  const borde = new T.EdgesGeometry(caja), linea = new T.LineBasicMaterial({color: 0xf0a030, transparent: true}), fantasmas = [];
  for (let i = FRENO; i < PISOS; i++) { const f = new T.LineSegments(borde, linea); f.scale.set(A, ALTO, F); f.position.y = i * ALTO + ALTO / 2; torre.add(f); fantasmas.push(f); }
  // grúa
  const acero = new T.MeshStandardMaterial({color: 0xc9753d, roughness: .6}), grua = new T.Group(), brazo = new T.Group(), TORRE = PISOS * ALTO + 4;
  const barra = (g, x, y, z, a, b, c) => { const o = new T.Mesh(caja, acero); o.position.set(x, y, z); o.scale.set(a, b, c); o.castShadow = true; g.add(o); return o; };
  for (const [x, z] of [[-.3, -.3], [.3, -.3], [-.3, .3], [.3, .3]]) barra(grua, x, TORRE / 2, z, .09, TORRE, .09);
  for (let y = .6; y < TORRE; y += .9) { barra(grua, 0, y, .3, .6, .05, .05); barra(grua, 0, y, -.3, .6, .05, .05); barra(grua, .3, y, 0, .05, .05, .6); barra(grua, -.3, y, 0, .05, .05, .6); }
  barra(brazo, 3.6, 0, 0, 10, .12, .4); barra(brazo, 3.6, .6, 0, 9, .07, .07); barra(brazo, -2.4, -.3, 0, 1.2, .9, .8); for (let x = -.6; x < 8.4; x += .9) barra(brazo, x, .3, 0, .05, .6, .05);
  const cable = barra(brazo, 6.4, -2, 0, .03, 4, .03), carga = barra(brazo, 6.4, -4.1, 0, 1.3, .18, .7); brazo.position.y = TORRE; grua.add(brazo); grua.position.set(-A / 2 - 1.3, 0, -1.2); torre.add(grua);

  // ---------- Barrio, suelo y sombras (comunes) ----------
  const barrio = new T.InstancedMesh(caja, oscuro, 46), faroles = new T.InstancedMesh(caja, new T.MeshBasicMaterial({color: 0xffc98f}), 230); let nf = 0;
  for (let i = 0; i < 46; i++) { let g, d; do { g = azar() * 6.283; d = 13 + azar() * 30; } while (Math.cos(g) * d * .605 + (Math.sin(g) * d - 4) * .796 > -8); const a = 2.4 + azar() * 3, h = 1.5 + azar() * 7, x = Math.cos(g) * d, z = Math.sin(g) * d - 4; poner(barrio, i, x, h / 2, z, a, h, a); for (let k = 0; k < 5; k++) poner(faroles, nf++, x + (azar() - .5) * a * .8, azar() * h * .85 + .3, z + a / 2 + .02, .22, .3, .02); }
  mundo.add(barrio, faroles); const red = new T.GridHelper(90, 60, 0x2f4a6d, 0x1b2638); red.position.y = .01; mundo.add(red);
  const sombraSuelo = new T.Mesh(new T.PlaneGeometry(90, 90), new T.ShadowMaterial({color: 0x04070d, opacity: .45})); sombraSuelo.rotation.x = -Math.PI / 2; sombraSuelo.position.y = .02; sombraSuelo.receiveShadow = true; mundo.add(sombraSuelo);

  const inicio = i => i < FRENO ? .15 + i * .15 : 3.5 + (i - FRENO) * .24, FIN_T = inicio(PISOS - 1) + 1.6;
  function armarTorre(t) {
    poner(losas, 0, 0, .1, 0, A + .5, .2, F + .5);
    for (let i = 0; i < PISOS; i++) {
      const e = sale((t - inicio(i)) / .75), y = i * ALTO + (1 - e) * 7, v = e > .001 ? 1 : 0, luz = Math.max(0, Math.min(1, (t - inicio(i) - .5) / .5));
      poner(losas, i + 1, 0, y + ALTO, 0, (A + .25) * v, .16 * v, (F + .25) * v);
      let k = 0; for (const x of [-.5, -.17, .17, .5]) for (const z of [-.5, .5]) poner(pilares, i * 8 + k++, x * A * .98, y + ALTO / 2, z * F * .98, .2 * v, ALTO * v, .2 * v);
      for (let n = 0; n < VENT; n++) {
        const id = i * VENT + n, frente = n < 2 * NC, c = frente ? n % NC : (n - 2 * NC) % NF, signo = (frente ? n < NC : n - 2 * NC < NF) ? 1 : -1;
        if (frente) poner(ventanas, id, (c + .5) / NC * A * .96 - A * .48, y + ALTO * .53, signo * F * .47, A / NC * .78 * v, ALTO * .62 * v, .05 * v);
        else poner(ventanas, id, signo * A * .47, y + ALTO * .53, (c + .5) / NF * F * .94 - F * .47, .05 * v, ALTO * .62 * v, F / NF * .78 * v);
        const nueva = i >= FRENO ? Math.max(0, 1 - (t - inicio(i) - 1) / 1.6) : 0;
        color.copy(apagada); if (luces[id] < .58) color.lerp(calida, luz * (.45 + luces[id])); if (nueva) color.lerp(alivio, luz * nueva * .85); ventanas.setColorAt(id, color);
      }
    }
    for (const x of [losas, pilares, ventanas]) x.instanceMatrix.needsUpdate = true; ventanas.instanceColor.needsUpdate = true;
    const aparece = sale((t - 1.7) / .5), paso = Math.max(0, Math.min(1, (t - 3.1) / .4)); linea.color.copy(sodio).lerp(alivio, paso); linea.opacity = aparece * (t < 3.1 ? .65 + .35 * Math.sin(t * 9) : 1);
    fantasmas.forEach((f, j) => { f.visible = aparece > 0 && t < inicio(FRENO + j) + .6; });
  }

  // ---------- Galpón del demo: siete marcos de acero, techo a dos aguas, cierres y portón, por etapas ----------
  const VANO = 2.55, NV = 6, LARGO = VANO * NV, LUZ = 9.6, MURO = 3.3, SUBE = 1.5, LADOS = [-1, 1], eje = i => i * VANO - LARGO / 2, centro = p => eje(p - 1) + VANO / 2, vanos = p => p === 1 ? [0, 1] : [p];
  const falda = Math.hypot(LUZ / 2, SUBE), pendiente = Math.atan2(SUBE, LUZ / 2);
  // Pieza: [material, x, y, z, ancho, alto, fondo, girada]; x y z centro (y es la base). Inclinada: nace al medio de la falda y su ángulo va al final.
  const inclinada = (g, x, sg, sube, ancho, grueso, mas = 0) => [g, x, MURO + SUBE / 2 + sube, sg * LUZ / 4, ancho, grueso, falda + mas, sg * pendiente];
  const PARTES = {
    fundaciones: p => [...vanos(p).flatMap(i => LADOS.map(sg => ['concreto', eje(i), 0, sg * LUZ / 2, 1, .35, 1.1])), ...LADOS.map(sg => ['concreto', centro(p), 0, sg * LUZ / 2, VANO - 1, .25, .4])],
    marcos: p => [...vanos(p).flatMap(i => [...LADOS.map(sg => ['redes', eje(i), .35, sg * LUZ / 2, .26, MURO - .35, .42]), ...LADOS.map(sg => inclinada('redes', eje(i), sg, -.18, .24, .34))]), ...LADOS.map(sg => ['redes', centro(p), MURO - .25, sg * LUZ / 2, VANO, .16, .16]), ['redes', centro(p), MURO + SUBE - .25, 0, VANO, .16, .16]],
    techo: p => LADOS.flatMap(sg => [inclinada('muro', centro(p) - VANO / 4, sg, .2, VANO / 2 - .04, .1, .5), inclinada(p % 2 ? 'muro' : 'vidrio', centro(p) + VANO / 4, sg, .2, VANO / 2 - .04, .1, .5)]),
    cierres: p => [...LADOS.flatMap(sg => [['muro', centro(p), .35, sg * (LUZ / 2 + .25), VANO - .05, 1.5, .1], ['vidrio', centro(p), 1.85, sg * (LUZ / 2 + .25), VANO - .05, MURO - 1.95, .1]]),
      ...(p === 1 || p === NV ? (x => [...LADOS.map(sg => ['muro', x, .35, sg * 3.35, .1, MURO - .35, 2.9]), ['muro', x, 2.7, 0, .1, MURO - 2.7, 3.75], ['techo', x, MURO, 0, .1, SUBE, LUZ + .2, true]])(p === 1 ? eje(0) - .2 : eje(NV) + .2) : [])],
    terminaciones: p => [['concreto', centro(p), 0, 0, VANO - .03, .14, LUZ - .9], ...(p === NV ? [0, 1, 2, 3].map(k => ['concreto', eje(NV) + .26, .14 + k * .64, 0, .14, .56, 3.5]) : []), ...(p === 2 || p === 5 ? [0, 1, 2].map(k => ['concreto', centro(p), .14 + k * .62, LUZ / 2 + .36, 1.7, .54, .14]) : []), ['redes', centro(p), MURO + SUBE + .22, 0, .5, .5, .5]],
  };
  const ETAPAS = ['fundaciones', 'marcos', 'techo', 'cierres', 'terminaciones'], T0 = [.3, 1.5, 5.6, 7.3, 8.3], PASO = [.14, .3, .34, .22, .22];
  const AG = 2.6, RG = 5.4; // el galpón se frena a falta de caja para el techo (AG) y se recupera (RG)
  const DE_LADO = new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), Math.PI / 2), caja0 = new T.BoxGeometry(1, 1, 1).translate(0, .5, 0);
  // Techo a dos aguas de una unidad: cumbrera hacia el frente (eje z), de base 1 y alto 1.
  const dosAguas = (() => {
    const a1 = [-.5, 0, .5], b1 = [.5, 0, .5], c1 = [0, 1, .5], a2 = [-.5, 0, -.5], b2 = [.5, 0, -.5], c2 = [0, 1, -.5], g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute([a1, b1, c1, b2, a2, c2, b1, b2, c2, b1, c2, c1, a2, a1, c1, a2, c1, c2, a2, b2, b1, a2, b1, a1].flat(), 3)); g.computeVertexNormals(); return g;
  })();
  const BASE = {concreto: 0x536a8a, redes: 0x7f98ba, muro: 0x6b839f, vidrio: 0xa7c6ec, techo: 0x4f6988}, RUGOSO = {concreto: .9, redes: .55, muro: .7, vidrio: .3, techo: .7};
  const lotes = {concreto: [], redes: [], muro: [], vidrio: [], techo: []};
  ETAPAS.forEach((et, e) => { for (let n = 1; n <= NV; n++) PARTES[et](n).forEach(([g, x, y, z, sx, sy, sz, girada], k) => {
    const qq = girada === true ? DE_LADO : girada ? new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), girada) : q, [a, b] = girada === true ? [sz, sx] : [sx, sz];
    lotes[g].push({e, g, x, y, z, sx: a, sy, sz: b, q: qq, ini: T0[e] + (n - 1) * PASO[e] + k * .012});
  }); });
  const FIN_G = Math.max(...Object.values(lotes).flat().map(o => o.ini)) + 1.8, mallas = {};
  for (const [g, lista] of Object.entries(lotes)) {
    const x = new T.InstancedMesh(g === 'techo' ? dosAguas : caja0, new T.MeshStandardMaterial({color: 0xffffff, roughness: RUGOSO[g]}), lista.length); x.frustumCulled = false; x.castShadow = x.receiveShadow = true; galpon.add(x); mallas[g] = x;
  }
  const calle = new T.Mesh(caja0, new T.MeshStandardMaterial({color: 0x1a2536, roughness: .95})); calle.position.set(0, -.03, 1.5); calle.scale.set(LARGO + 5, .03, LUZ + 7); calle.receiveShadow = true; galpon.add(calle);
  // Silueta translúcida del galpón terminado (volumen y techo), siempre tenue, y el techo en alerta encima.
  const velo = (mat, geo, aristas, x, y, z, sx, sy, sz, rot) => { const o = [new T.Mesh(geo, mat), new T.LineSegments(new T.EdgesGeometry(geo), aristas)]; for (const h of o) { h.position.set(x, y, z); h.scale.set(sx, sy, sz); if (rot) h.quaternion.copy(rot); h.renderOrder = 3; galpon.add(h); } return o; };
  const sRel = new T.MeshBasicMaterial({color: 0x9fc0ea, transparent: true, depthWrite: false, opacity: .05}), sLin = new T.LineBasicMaterial({color: 0x9fc0ea, transparent: true, opacity: .4});
  velo(sRel, caja0, sLin, 0, 0, 0, LARGO + .5, MURO, LUZ + .5); velo(sRel, dosAguas, sLin, 0, MURO, 0, LUZ + .5, SUBE, LARGO + .5, DE_LADO);
  const aRel = new T.MeshBasicMaterial({color: 0xf0a030, transparent: true, depthWrite: false, opacity: 0}), aLin = new T.LineBasicMaterial({color: 0xf0a030, transparent: true, opacity: 0});
  // franjas diagonales de obra (ámbar intenso / oscuro) en coordenadas físicas del techo
  aRel.onBeforeCompile = sh => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vFr;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvFr = position * vec3(%L, %S, %G);'.replace('%L', (LUZ + .7).toFixed(2)).replace('%S', (SUBE + .08).toFixed(2)).replace('%G', (LARGO + .7).toFixed(2)));
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vFr;').replace('#include <color_fragment>', '#include <color_fragment>\nfloat fr = step(.5, fract((vFr.x + vFr.z) / 1.3)); diffuseColor.rgb *= mix(.35, 1.25, fr); diffuseColor.a *= mix(.55, 1., fr);');
  };
  aRel.customProgramCacheKey = () => 'franjas';
  const alerta = velo(aRel, dosAguas, aLin, 0, MURO, 0, LUZ + .7, SUBE + .08, LARGO + .7, DE_LADO);
  function armarGalpon(t) {
    for (const [g, lista] of Object.entries(lotes)) {
      const x = mallas[g];
      lista.forEach((o, i) => {
        const e = sale((t - o.ini) / .6), v = e > .001 ? 1 : 0, crece = o.e === 0 ? e : v, nueva = o.e >= 2 ? Math.max(0, 1 - (t - o.ini - .4) / 1.8) : 0;
        x.setMatrixAt(i, m.compose(p.set(o.x, o.y + (o.e === 0 ? 0 : (1 - e) * 5), o.z), o.q, s.set(o.sx * v, o.sy * crece, o.sz * v)));
        color.set(BASE[g]); if (nueva) color.lerp(alivio, nueva * .8); x.setColorAt(i, color);
      });
      x.instanceMatrix.needsUpdate = true; x.instanceColor.needsUpdate = true;
    }
    const aparece = sale((t - AG) / .5), paso = clamp((t - RG) / .4), sigue = 1 - sale((t - RG - .4) / 2), fuerza = aparece * sigue * (t < RG ? .65 + .35 * Math.sin(t * 9) : 1);
    aLin.color.copy(sodio).lerp(alivio, paso); aRel.color.copy(aLin.color); aLin.opacity = fuerza; aRel.opacity = fuerza * .6; for (const h of alerta) h.visible = fuerza > .004;
    const residuo = 1 - .75 * sale((t - FIN_G + 2) / 1.8); sLin.opacity = .4 * residuo; sRel.opacity = .05 * residuo;
  }

  // ---------- Modo, tiempo y cámara ----------
  const FASES = {edificio: [1.7, 3.1, ['Construyendo piso a piso', 'Alerta: falta caja desde el piso 10', 'Recuperado: la obra sigue']], galpon: [AG, RG, ['Construyendo por etapas', 'Alerta: falta caja para el techo', 'Recuperado: la obra sigue']]};
  let modo = 'edificio', t = 0, listo = false, pausa = false, fase = -1, ancho = 1, px = 0, mx = 0, cam = null;
  const fin = () => modo === 'edificio' ? FIN_T : FIN_G;
  addEventListener('pointermove', e => { if (!quieto) px = e.clientX / innerWidth - .5; }, {passive: true});
  function medir() { const w = lienzo.clientWidth, h = lienzo.clientHeight; if (!w || !h) return; r.setPixelRatio(Math.min(devicePixelRatio, movil ? 1.5 : 1.75)); r.setSize(w, h, false); ancho = w / h; camara.aspect = ancho; camara.fov = ancho > 1 ? 30 : 36; camara.updateProjectionMatrix(); }
  const DERECHA = () => ancho > 1.15 ? -7.2 * Math.min(1.5, ancho / 1.7) : 0;
  const distGalpon = () => ancho > 1.15 ? 41 : 22 / (2 * Math.tan(camara.fov * Math.PI / 360) * Math.max(.5, ancho)) + 6;
  function objetivo(t) {
    if (modo === 'edificio') { const e = sale(t / 4.6); return {g: .62 + (1 - e) * 1.1 + Math.sin(t * .12) * .16 + mx * .3, d: 49 - e * 5, y: 11 - e * 2, ly: 9.9, sh: DERECHA()}; }
    const e = sale(t / 5), d = distGalpon() * (1.14 - e * .14);
    return {g: .64 + (1 - e) * .9 + Math.sin(t * .14) * .12 + mx * .3, d, y: 17 - e * 3, ly: 1.7, sh: DERECHA() * d / 49};
  }
  function dibujar(ahora, dt, snap) {
    mx += (px - mx) * (snap ? 1 : .05);
    const o = objetivo(ahora), k = snap || !cam ? 1 : 1 - Math.exp(-dt * 2.6); cam = cam ?? {...o}; for (const c in o) cam[c] += (o[c] - cam[c]) * k;
    mundo.rotation.y = -cam.g; camara.position.set(cam.sh, cam.y, cam.d); camara.lookAt(cam.sh, cam.ly, 0);
    if (modo === 'edificio') { brazo.rotation.y = .5 + Math.sin(ahora * .28) * .8; const baja = 3 + Math.sin(ahora * .7) * 1.2; cable.scale.y = baja; cable.position.y = -baja / 2; carga.position.y = -baja; }
    const [a, b, textos] = FASES[modo], f = ahora < a ? 0 : ahora < b ? 1 : 2; if (f !== fase) { fase = f; if (ui.estado) ui.estado.textContent = textos[f]; }
    r.render(escena, camara);
  }
  const armar = x => modo === 'edificio' ? armarTorre(x) : armarGalpon(x);
  function cambiar(nuevo) {
    modo = nuevo; torre.visible = modo === 'edificio'; galpon.visible = modo === 'galpon'; t = 0; listo = false; fase = -1; antes = 0; pausa = false; if (ui.pausa) ui.pausa.textContent = 'Pausar';
    ui.sel.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.vista === modo)));
    if (quieto) mostrar(); else { armar(0); listo = false; seguir(); }
  }
  function mostrar() { const f = fin() + 2; t = f; armar(f); listo = true; dibujar(f, 0, true); }
  let antes = 0, visible = true, pedido = 0;
  const cuadro = ahora => {
    pedido = 0; if (!visible || document.hidden) return;
    const dt = Math.min(.1, (ahora - (antes || ahora)) / 1000); antes = ahora; if (!pausa) t += Math.min(1, dt);
    if (!listo) { armar(t); listo = t > fin() + 2; } dibujar(t, dt, false); if (!pausa) pedido = requestAnimationFrame(cuadro);
  };
  const seguir = () => { antes = 0; if (!pedido && !pausa) pedido = requestAnimationFrame(cuadro); };
  ui.sel.forEach(b => b.addEventListener('click', () => { if (b.dataset.vista !== modo) cambiar(b.dataset.vista); }));
  if (ui.pausa) ui.pausa.addEventListener('click', () => { pausa = !pausa; ui.pausa.textContent = pausa ? 'Reanudar' : 'Pausar'; if (pausa) { cancelAnimationFrame(pedido); pedido = 0; } else seguir(); });
  if (ui.repetir) ui.repetir.addEventListener('click', () => { t = 0; listo = false; fase = -1; pausa = false; if (ui.pausa) ui.pausa.textContent = 'Pausar'; armar(0); listo = false; seguir(); });
  if (quieto) { if (ui.pausa) ui.pausa.hidden = true; if (ui.repetir) ui.repetir.hidden = true; }
  galpon.visible = false;
  medir(); new ResizeObserver(() => { medir(); if (quieto) mostrar(); else if (pausa || !pedido) dibujar(t, 0, true); }).observe(lienzo);
  if (quieto) mostrar(); else {
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) seguir(); }).observe(lienzo); document.addEventListener('visibilitychange', seguir); seguir();
  }
  lienzo.classList.add('dibujado');
}
