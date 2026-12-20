// Levanta en 3D los muros de un plano. Recibe cada planta medida en anchos (de 0 a 1) y cuántos pisos la usan. No sabe de archivos ni de formularios.
import * as T from './obra3d/three.module.min.js';

const LOSA = .18, MURO = '#F8F5EF', CORTE = '#B8622E', PISO = '#AEB9C8', HORMIGON = new T.Color('#8D949E'), TERMINADO = new T.Color(MURO), quieto = matchMedia('(prefers-reduced-motion: reduce)');
const limite = (x, a, b) => Math.min(b, Math.max(a, x));
const camino = (ps, C = T.Path) => new C(ps.map(([x, y]) => new T.Vector2(x, y)));
// El plano se mira desde arriba: su vertical pasa a ser el fondo de la obra.
const levantar = (formas, alto) => new T.ExtrudeGeometry(formas, {depth: alto, bevelEnabled: false}).rotateX(Math.PI / 2).translate(0, alto, 0);

export function crearEscena(lienzo) {
  const r = new T.WebGLRenderer({canvas: lienzo, antialias: true, alpha: true}), escena = new T.Scene(), camara = new T.PerspectiveCamera(34, 1, .1, 4000), obra = new T.Group();
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; escena.add(obra, new T.HemisphereLight('#ffffff', '#b9b2a6', 1.7));
  const sol = new T.DirectionalLight('#fff3e2', 2.6); sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048); sol.shadow.bias = -.0006; sol.shadow.normalBias = .04; escena.add(sol, sol.target);
  const suelo = new T.Mesh(new T.CircleGeometry(1, 72).rotateX(-Math.PI / 2), new T.MeshStandardMaterial({color: '#DDD8CE', roughness: 1})); suelo.receiveShadow = true; suelo.position.y = -.05; suelo.visible = false; escena.add(suelo);
  const losa = new T.MeshStandardMaterial({color: PISO, roughness: .95}), tapa = new T.MeshStandardMaterial({color: CORTE, roughness: .8});
  const ver = {giro: .7, alza: .62, lejos: 3.5}; let pisos = [], radio = 10, centro = 0, hasta = 1, sube = 1, avance = null, pedido = 0, antes = 0;

  function cuadro(t) {
    pedido = 0; const w = lienzo.clientWidth, h = lienzo.clientHeight; if (!w || !h) return;
    if (sube < 1) { sube = Math.min(1, sube + Math.min(.05, (t - antes) / 1000) / 1.3); ponerPisos(); } antes = t;
    const p = Math.min(2, devicePixelRatio); if (lienzo.width !== Math.floor(w * p) || lienzo.height !== Math.floor(h * p)) r.setPixelRatio(p), r.setSize(w, h, false);
    camara.aspect = w / h; const d = radio * ver.lejos * Math.max(1, 1 / camara.aspect);
    camara.position.set(Math.sin(ver.giro) * Math.cos(ver.alza) * d, centro + Math.sin(ver.alza) * d, Math.cos(ver.giro) * Math.cos(ver.alza) * d); camara.lookAt(0, centro, 0); camara.updateProjectionMatrix();
    r.render(escena, camara); if (sube < 1) pintar();
  }
  const pintar = () => { pedido ||= requestAnimationFrame(cuadro); };
  // Cada piso aparece y crece en su turno. El último que se ve queda abierto, con los muros cortados en cobre.
  // Con carta Gantt, cada piso muestra su avance: crece con la obra gruesa y pasa de hormigón a terminado.
  function ponerPisos() {
    if (avance) return pisos.forEach((p, i) => { const {gruesa, termina} = avance[i]; p.grupo.visible = gruesa > 0; p.grupo.scale.y = Math.max(.01, gruesa); p.muro.color.lerpColors(HORMIGON, TERMINADO, termina); p.tapa.visible = !(avance[i + 1]?.gruesa > 0); });
    pisos.forEach((p, i) => { p.muro.color.copy(TERMINADO); const a = limite(sube * (hasta + 1) - i, 0, 1); p.grupo.visible = i < hasta && a > 0; p.grupo.scale.y = Math.max(.01, a); p.tapa.visible = i === hasta - 1; });
  }
  function limpiar() { const g = new Set(); obra.traverse(x => x.geometry && g.add(x.geometry)); for (const x of g) x.dispose(); for (const p of pisos) p.muro.dispose(); obra.clear(); pisos = []; avance = null; }

  /** plantas: [{planta, pisos}], de abajo hacia arriba. ancho y alto, en metros. */
  function mostrar(plantas, ancho, alto, anima) {
    limpiar(); const hMuro = alto - LOSA; let y = 0;
    const fondo = Math.max(...plantas.map(x => x.planta.fondo));
    for (const {planta, pisos: n} of plantas) {
      const m = ([x, z]) => [(x - .5) * ancho, (z - planta.fondo / 2) * ancho];
      const formas = planta.muros.map(p => { const f = camino(p.borde.map(m), T.Shape); f.holes = p.hoyos.map(h => camino(h.map(m))); return f; });
      const gMuro = levantar(formas, hMuro).translate(0, LOSA, 0), gTapa = levantar(formas, .04).translate(0, alto, 0), gLosa = levantar(planta.losa.map(l => camino(l.map(m), T.Shape)), LOSA);
      for (let i = 0; i < n; i++) {
        const muro = new T.MeshStandardMaterial({color: MURO, roughness: .9}), grupo = new T.Group(), a = new T.Mesh(gMuro, muro), b = new T.Mesh(gLosa, losa), c = new T.Mesh(gTapa, tapa); a.castShadow = a.receiveShadow = b.castShadow = b.receiveShadow = true;
        grupo.add(a, b, c); grupo.position.y = y; y += alto; obra.add(grupo); pisos.push({grupo, muro, tapa: c});
      }
    }
    radio = Math.hypot(ancho, fondo * ancho, y) / 2; centro = y * .45; hasta = pisos.length; sube = anima && !quieto.matches ? 0 : 1; antes = performance.now();
    suelo.visible = true; suelo.scale.setScalar(radio * 2.4); camara.near = radio / 50; camara.far = radio * 40; sol.position.set(radio * 1.2, centro + radio * 2.2, radio * .9); sol.target.position.set(0, centro, 0);
    Object.assign(sol.shadow.camera, {left: -radio * 1.3, right: radio * 1.3, top: radio * 1.3, bottom: -radio * 1.3, near: radio * .1, far: radio * 6}); sol.shadow.camera.updateProjectionMatrix(); ponerPisos(); pintar();
  }
  const dedos = new Map(); let junta = 0;
  const separa = () => { const [a, b] = [...dedos.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const acercar = k => { ver.lejos = limite(ver.lejos * k, 1, 8); pintar(); }, girar = (x, y) => { ver.giro -= x; ver.alza = limite(ver.alza + y, .08, 1.5); pintar(); };
  lienzo.onpointerdown = e => { lienzo.setPointerCapture(e.pointerId); dedos.set(e.pointerId, {x: e.clientX, y: e.clientY}); if (dedos.size === 2) junta = separa(); };
  lienzo.onpointermove = e => { const d = dedos.get(e.pointerId); if (!d) return; const x = e.clientX - d.x, y = e.clientY - d.y; Object.assign(d, {x: e.clientX, y: e.clientY}); if (dedos.size === 1) girar(x * .008, y * .006); else if (dedos.size === 2) { const s = separa(); if (s > 0) acercar(junta / s); junta = s || junta; } };
  lienzo.onpointerup = lienzo.onpointercancel = e => dedos.delete(e.pointerId);
  lienzo.addEventListener('wheel', e => { e.preventDefault(); acercar(Math.exp(limite(e.deltaY, -120, 120) * .0015)); }, {passive: false});
  lienzo.onkeydown = e => { const k = {ArrowLeft: () => girar(.12, 0), ArrowRight: () => girar(-.12, 0), ArrowUp: () => girar(0, .1), ArrowDown: () => girar(0, -.1), '+': () => acercar(.88), '-': () => acercar(1.14)}[e.key]; if (k) { e.preventDefault(); k(); } };
  new ResizeObserver(pintar).observe(lienzo);
  return {mostrar, limpiar() { limpiar(); suelo.visible = false; pintar(); }, avanzar(porPiso) { avance = porPiso; sube = 1; ponerPisos(); pintar(); }, cortar(n) { avance = null; hasta = limite(n, 1, pisos.length); sube = 1; ponerPisos(); pintar(); }};
}
