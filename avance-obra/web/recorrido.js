// Recorrido de la obra con un personaje. La línea de tiempo construye o desarma la obra a su alrededor.
// En el plano: x a la derecha, y hacia el pasillo, z arriba. En pantalla: (x, z, -y).
import * as T from './avatar/tres.js';
const $ = s => document.querySelector(s), D = await (await fetch('api/obra')).json(), lim = (v, a, b) => Math.min(b, Math.max(a, v));
const lienzo = $('#vista'), r = new T.WebGLRenderer({canvas: lienzo, antialias: true, powerPreference: 'high-performance'});
r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.05; r.shadowMap.enabled = true;
const escena = new T.Scene(), cam = new T.PerspectiveCamera(62, 1, .05, 80); escena.background = new T.Color('#cfd9e6');
escena.environment = new T.PMREMGenerator(r).fromScene(new T.RoomEnvironment(), .04).texture; escena.environmentIntensity = .55;
const sol = new T.DirectionalLight('#fff3e0', 2.6); sol.position.set(-1, 9, 3.5); sol.target.position.set(2.4, 0, -2.5); sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048); sol.shadow.bias = -.0004; sol.shadow.normalBias = .02;
Object.assign(sol.shadow.camera, {left: -7, right: 7, top: 7, bottom: -7, near: .5, far: 25}); escena.add(sol, sol.target);

// Un cubo de 1 m, sacado del modelo de Blender, sirve para todas las piezas.
const {scene: glb} = await new T.GLTFLoader().loadAsync('obra.glb'); let molde; glb.traverse(o => { if (o.isMesh && !molde) molde = o; });
{ const g = molde.geometry; g.computeBoundingBox(); const b = g.boundingBox, t = b.max.clone().sub(b.min); g.translate(-b.min.x, -b.min.y, -b.min.z); g.scale(1 / t.x, 1 / t.y, 1 / t.z); }
const M = (color, rug = .8, mas = {}) => new T.MeshStandardMaterial({color, roughness: rug, metalness: 0, ...mas});
const mat = {muro: M('#cfc8ba', .9), pilar: M('#b3aea4', .9), radier: M('#8d8b87', .95), suelo: M('#a59d90', 1), metal: M('#aeb4bc', .35, {metalness: .85}), placa: M('#a3adb2', .9), junta: M('#dedbd0', .9), pintura: M('#f4f3ee', .6), madera: M('#7a4a26', .5), manilla: M('#c8ccd2', .25, {metalness: .9}),
  vin: [M('#a8733f', .45), M('#9c6938', .45), M('#b27d48', .45)], pvc: M('#fafafa', .4), vidrio: M('#a9d4df', .05, {transparent: true, opacity: .28, depthWrite: false}), cielo: M('#f7f7f5', .9), falta: M('#ff6a1f', .8, {transparent: true, opacity: .3, depthWrite: false}), duda: M('#1b74e4', .8, {transparent: true, opacity: .28, depthWrite: false})};
const caja = (c, m, padre = escena) => { const o = molde.clone(); o.material = m; poner(o, c); const s = !m.transparent; o.castShadow = s; o.receiveShadow = true; padre.add(o); return o; };
const poner = (o, [x0, y0, z0, x1, y1, z1]) => { o.position.set(x0, z0, -y1); o.scale.set(Math.max(1e-4, x1 - x0), Math.max(1e-4, z1 - z0), Math.max(1e-4, y1 - y0)); };
caja([-30, -30, -.2, 30, 30, -.02], mat.suelo).castShadow = false; caja([-.15, -.15, -.1, D.ancho + .15, D.fondo + 1.9, -.002], mat.radier).castShadow = false;
D.existente.forEach((c, i) => caja(c, i === 3 ? mat.pilar : mat.muro));

// Cada elemento sabe dibujarse con cualquier avance de 0 a 1.
const piezas = D.elementos.map(e => {
  const g = new T.Group(), falta = new T.Group(); escena.add(g, falta); const p = {e, g, falta, hoja: [], avance: -1, ver: 0}, partes = []; let pinta;
  for (const c of e.cajas) caja(c.map((v, i) => v + (i < 3 ? .006 : -.006)), mat.falta, falta);
  if (e.tipo === 'tabique') {
    const c = e.cajas[0], enX = c[3] - c[0] > c[4] - c[1], a = enX ? c[0] : c[1], b = enX ? c[3] : c[4], [, , z0, , , z1] = c, h = z1 - z0;
    const tramo = (p0, p1, q0, q1, m) => enX ? [p0, c[1] + m, q0, p1, c[4] - m, q1] : [c[0] + m, p0, q0, c[3] - m, p1, q1];
    const perf = []; for (let x = a; x < b - .06; x += .4) perf.push([x, x + .04]); perf.push([b - .04, b]);
    const est = perf.map(v => [v, caja(c, mat.metal, g)]), base = caja(tramo(a, b, z0, z0 + .04, .018), mat.metal, g), tapa = caja(tramo(a, b, z1 - .04, z1, .018), mat.metal, g), placa = caja(c, mat.placa, g), pint = caja(c, mat.pintura, g);
    const jun = []; for (let x = a + 1.2; x < b - .1; x += 1.2) jun.push([x, caja(c, mat.junta, g)]);
    pinta = v => { const s = lim(v / .4, 0, 1), k = lim((v - .4) / .4, 0, 1), t = lim((v - .8) / .2, 0, 1);
      est.forEach(([[x0, x1], o], i) => { const u = lim(s * est.length - i, 0, 1); o.visible = u > 0 && k < 1; poner(o, tramo(x0, x1, z0, z0 + h * u, .02)); });
      base.visible = s > 0 && k < 1; tapa.visible = s >= 1 && k < 1; placa.visible = k > 0 && t < 1; poner(placa, tramo(a, b, z0, z0 + h * k, 0));
      jun.forEach(([x, o]) => { o.visible = k > 0 && t < 1; poner(o, tramo(x - .035, x + .035, z0, z0 + h * k, -.002)); });
      pint.visible = t > 0; poner(pint, tramo(a, b, z0, z0 + h * t, t < 1 ? -.004 : 0)); };
  } else if (e.tipo === 'puerta') {
    const [x0, y0, z0, x1, y1, z1] = e.cajas[0], eje = new T.Group(); eje.position.set(x0, 0, -(y0 + y1) / 2); g.add(eje); p.eje = eje;
    caja([0, -.022, z0 + .01, x1 - x0, .022, z1], mat.madera, eje); caja([x1 - x0 - .13, -.06, 1, x1 - x0 - .04, .06, 1.025], mat.manilla, eje); pinta = v => { g.visible = v >= .99; };
  } else if (e.tipo === 'ventana') {
    const [x0, y0, z0, x1, y1, z1] = e.cajas[0], m = [x0, 1.38, 2.95, x1 - .07].map(x => caja([x, y0, z0, x + .07, y1, z1], mat.pvc, g)); caja([x0, y0 - .003, z0, x1, y1 + .003, z0 + .07], mat.pvc, g); const al = caja([x0, y0 - .003, z1 - .07, x1, y1 + .003, z1], mat.pvc, g);
    const v3 = [[x0, 1.38], [1.45, 2.95], [3.02, x1]].map(([a, b]) => caja([a, y0 + .02, z0, b, y1 - .02, z1], mat.vidrio, g)); pinta = v => { g.visible = v > .02; m.forEach(o => { o.visible = v > .02; }); al.visible = v > .3; v3.forEach((o, i) => { o.visible = v >= .4 + i * .28; }); };
  } else if (e.tipo === 'piso') {
    let i = 0; for (const c of e.cajas) for (let x = c[0]; x < c[3] - .01; x += .18) partes.push(caja([x + .002, c[1], c[2], Math.min(x + .178, c[3]), c[4], c[5]], mat.vin[i++ * 7 % 3], g)); pinta = v => partes.forEach((o, i) => { o.visible = v * partes.length > i; o.castShadow = false; });
  } else if (e.id === 'ci') {
    for (let x = 0; x < D.ancho; x += .6) for (let y = 0; y < D.fondo; y += .6) { if (x > 4.1 && y > 2.5) continue; partes.push(caja([x + .006, y + .006, D.alto, Math.min(x + .594, D.ancho), Math.min(y + .594, D.fondo), D.alto + .02], mat.cielo, g)); } pinta = v => partes.forEach((o, i) => { o.visible = v * partes.length > i; o.castShadow = false; }); p.cielo = true;
  } else pinta = () => {};
  p.pintar = v => { if (Math.abs(v - p.avance) > 1e-4) { p.avance = v; pinta(v); } }; return p;
});

// El personaje: figura de Microsoft RocketBox. El paso se calcula aquí, hueso por hueso.
const tx = new T.TextureLoader(), fig = n => `avatar/1/${n}.webp`, cargar = async (n, c) => { const t = await tx.loadAsync(fig(n)); if (c) t.colorSpace = T.SRGBColorSpace; return t; };
const [{scene: cuerpo}, cabeza, traje, pelo] = await Promise.all([new T.GLTFLoader().loadAsync('avatar/1/alba.glb'), cargar('cabeza', 1), cargar('cuerpo', 1), cargar('pelo', 1)]);
const piel = {head: {map: cabeza, roughness: .55}, body: {map: traje, roughness: .8}, opacity: {map: pelo, roughness: .6, transparent: true, alphaTest: .12, side: 2}};
cuerpo.traverse(o => { if (o.isMesh) { o.frustumCulled = false; o.castShadow = true; o.material = new T.MeshStandardMaterial({metalness: 0, ...piel[o.material.name]}); } });
const yo = new T.Group(); yo.add(cuerpo); { const b = new T.Box3().setFromObject(cuerpo); yo.scale.setScalar(1.68 / (b.max.y - b.min.y)); } yo.updateMatrixWorld(true);
const h = n => cuerpo.getObjectByName(`Bip01_${n}`), en = o => o.getWorldPosition(new T.Vector3());
const apuntar = (a, b, x, y, z) => { const q = new T.Quaternion().setFromUnitVectors(en(b).sub(en(a)).normalize(), new T.Vector3(x, y, z).normalize()), P = a.parent.getWorldQuaternion(new T.Quaternion()), W = a.getWorldQuaternion(new T.Quaternion()); a.quaternion.copy(P.invert().multiply(q).multiply(W)); a.updateMatrixWorld(true); };
for (const l of ['L', 'R']) { const s = Math.sign(en(h(`${l}_UpperArm`)).x); apuntar(h(`${l}_UpperArm`), h(`${l}_Forearm`), s * .16, -1, 0); apuntar(h(`${l}_Forearm`), h(`${l}_Hand`), s * .04, -1, .12); }
const hue = {}; for (const n of ['L_Thigh', 'R_Thigh', 'L_Calf', 'R_Calf', 'L_Foot', 'R_Foot', 'L_UpperArm', 'R_UpperArm', 'L_Forearm', 'R_Forearm', 'Spine1']) { const o = h(n); hue[n] = {o, base: o.quaternion.clone(), P: o.parent.getWorldQuaternion(new T.Quaternion())}; }
const tobillo = en(h('L_Foot')).y, pierna = en(h('L_Thigh')).y - tobillo; escena.add(yo);
const gq = new T.Quaternion(), ge = new T.Euler(); const girar = (n, x, y = 0) => { const k = hue[n]; gq.setFromEuler(ge.set(x, y, 0)); k.o.quaternion.copy(k.P).invert().multiply(gq).multiply(k.P).multiply(k.base); };
let fase = 0, marcha = 0;
function caminar(dt, v) {
  marcha += (lim(v / 1.5, 0, 1.25) - marcha) * (1 - Math.exp(-dt * 10)); const A = .44 * marcha; fase += dt * v * Math.PI * 2 / Math.max(.5, 4 * pierna * Math.sin(Math.max(.2, A)) );
  for (const [l, f] of [['L', 0], ['R', Math.PI]]) { const s = Math.sin(fase + f), c = Math.cos(fase + f), rod = marcha * (.12 + .85 * Math.max(0, c) ** 1.5), mus = -A * s - rod * .32;
    girar(`${l}_Thigh`, mus); girar(`${l}_Calf`, rod); girar(`${l}_Foot`, -(mus + rod) * .75); girar(`${l}_UpperArm`, A * .85 * s); girar(`${l}_Forearm`, -.15 - .45 * marcha - .2 * marcha * Math.max(0, -s)); }
  girar('Spine1', .05 * marcha, .07 * marcha * Math.sin(fase)); yo.position.y = 0; yo.updateMatrixWorld(true); yo.position.y = tobillo - Math.min(en(hue.L_Foot.o).y, en(hue.R_Foot.o).y);
}

// Choques: un círculo contra las cajas que están a la altura del cuerpo.
const j = {x: .5, y: D.fondo + 1.35, giro: Math.PI, v: 0}, RADIO = .2; let mira = Math.PI, sube = .16;   // mira: hacia dónde apunta la cámara (0 = hacia el pasillo)
const solidas = () => { const s = D.existente.filter(c => c[2] < 1.5 && c[5] > .3); for (const p of piezas) if (p.avance > .08 && (p.e.tipo === 'tabique' || p.e.tipo === 'ventana')) s.push(...p.e.cajas); return s; };
let muros = solidas();
function chocar() { for (let n = 0; n < 4; n++) for (const [x0, y0, , x1, y1] of muros) { const cx = lim(j.x, x0, x1), cy = lim(j.y, y0, y1); let dx = j.x - cx, dy = j.y - cy, d = Math.hypot(dx, dy); if (d >= RADIO) continue;
  if (d > 1e-6) { j.x = cx + dx / d * RADIO; j.y = cy + dy / d * RADIO; } else { const o = [[j.x - x0, -1, 0], [x1 - j.x, 1, 0], [j.y - y0, 0, -1], [y1 - j.y, 0, 1]].sort((a, b) => a[0] - b[0])[0]; j.x += o[1] * (o[0] + RADIO); j.y += o[2] * (o[0] + RADIO); } }
  j.x = lim(j.x, -5, D.ancho + 5); j.y = lim(j.y, -5, D.fondo + 5); }
function libre(p, d, max) { let t = max; for (const [x0, y0, z0, x1, y1, z1] of muros) { let a = 0, b = max, ok = true; for (const [o, v, m, M2] of [[p.x, d.x, x0, x1], [p.z, d.z, -y1, -y0], [p.y, d.y, z0, z1]]) { if (Math.abs(v) < 1e-6) { if (o < m || o > M2) ok = false; continue; } let u = (m - o) / v, w = (M2 - o) / v; if (u > w) [u, w] = [w, u]; a = Math.max(a, u); b = Math.min(b, w); } if (ok && a < b) t = Math.min(t, a); } return t; }

// Tiempo, plan y foto.
const dias = Object.keys(D.fotos).map(Number), plan = (e, t) => lim((t - e.plan[0] + 1) / (e.plan[1] - e.plan[0] + 1), 0, 1), nom = {falta: 'no está', estructura: 'solo la estructura', placa: 'con planchas, sin pintar', terminado: 'terminado'}, pesos = n => '$' + Math.round(n).toLocaleString('es-CL');
let t = 0, que = 'plan', modo = 'caminar', anda = false, ultima = null;
const fotoDe = d => D.fotos[dias.filter(x => x <= d + 1e-6).at(-1)];
function actualizar() {
  const f = fotoDe(t);
  for (const p of piezas) { const fi = f?.filas.find(x => x.id === p.e.id), pl = plan(p.e, f ? f.dia : t); p.fila = fi; p.plan = plan(p.e, t); p.meta = que === 'plan' ? p.plan : fi?.foto ?? 0; p.atraso = que === 'real' && fi && fi.foto !== null && pl - fi.foto > .05; const duda = que === 'real' && !!fi?.duda; p.falta.visible = duda || p.atraso && fi.foto < .8; p.falta.children.forEach(o => { o.material = duda ? mat.duda : mat.falta; }); }
  $('#dia').textContent = 'Día ' + (t < 10 ? Math.floor(t + 1e-6) : 10); $('#tiempo').value = t;
  $('#leyenda').textContent = que === 'plan' ? 'Lo que debería estar construido.' : f ? `Lo que se ve en la foto del día ${f.dia}. Naranjo: falta según el plan. Azul: por confirmar.` : 'Todavía no hay fotos.';
  const ver = !!f && que === 'real'; $('#lado').hidden = !ver;
  if (ver && ultima !== f) { ultima = f; $('#foto').src = f.url ?? `fotos/dia${f.dia}.jpg`; $('#marcas').setAttribute('viewBox', `0 0 ${f.ancho} ${f.alto}`);
    $('#marcas').innerHTML = f.filas.filter(x => x.etapa !== null).flatMap(x => x.contorno.map(c => `<polygon points="${c.map(p => p.join()).join(' ')}" fill="${x.plan - x.foto > .05 ? '#ff6a1f44' : 'none'}" stroke="${x.plan - x.foto > .05 ? '#ff6a1f' : '#0a84ff'}" stroke-width="5"/>`)).join('');
    $('#foto-pie').textContent = f.propia ? 'Foto tuya' : `Foto simulada, día ${f.dia}`; $('#cifras').innerHTML = `<div><span>Debería estar hecho</span><b>${pesos(f.plan_visto)}</b></div><div><span>Se ve hecho</span><b>${pesos(f.foto)}</b></div><div class="${f.brecha > 0 ? 'mal' : ''}"><span>${f.brecha > 0 ? 'Falta para cobrar según el plan' : 'Va adelantado en'}</span><b>${pesos(Math.abs(f.brecha))}</b></div><div><span>No se ve o falta confirmar</span><b>${pesos(f.sin_ver)}</b></div>`; }
}
function cerca() {
  let m = null, d0 = 1.25; if (modo === 'caminar') for (const p of piezas) { if (p.e.tipo === 'piso') continue; for (const c of p.e.cajas) { if (p.cielo) continue; const d = Math.hypot(j.x - lim(j.x, c[0], c[3]), j.y - lim(j.y, c[1], c[4])); if (d < d0) { d0 = d; m = p; } } }
  const k = $('#cerca'); k.hidden = !m; if (!m) return; const f = m.fila;
  const html = `<b>${m.e.nombre}</b><small>Plan: día ${m.e.plan[0]} al ${m.e.plan[1]} · ${pesos(m.e.valor)}</small>` + (que === 'plan' ? `<small>Hoy debería ir en ${Math.round(m.plan * 100)} %</small>` : f ? `<small class="${m.atraso ? 'mal' : ''}">${f.etapa ? 'En la foto: ' + nom[f.etapa] + (m.atraso ? '. Va atrasado.' : '.') : f.veo}</small>` : ''); if (k.innerHTML !== html) k.innerHTML = html;
}
$('#hitos').innerHTML = [0, ...dias, ...(dias.includes(10) ? [] : [10])].map(d => `<span class="${dias.includes(d) ? 'f' : ''}" style="left:calc(8px + (100% - 16px)*${d / 10})">${dias.includes(d) ? 'Foto día ' + d : d ? 'Fin' : 'Inicio'}</span>`).join('');
$('#tiempo').oninput = e => { anda = false; $('#play').textContent = '▶'; t = +e.target.value; actualizar(); };
$('#play').onclick = () => { anda = !anda; if (anda && t >= 10) t = 0; $('#play').textContent = anda ? '❚❚' : '▶'; };
for (const [id, f] of [['#modo', v => { modo = v; }], ['#que', v => { que = v; actualizar(); }]]) $(id).onclick = e => { const b = e.target.closest('button'); if (!b) return; for (const x of $(id).children) x.setAttribute('aria-pressed', x === b); f(b.dataset.v); b.blur(); };

// Controles
const tec = new Set(), T_ = {KeyW: 'a', ArrowUp: 'a', KeyS: 'r', ArrowDown: 'r', KeyA: 'i', ArrowLeft: 'i', KeyD: 'd', ArrowRight: 'd', ShiftLeft: 'c', ShiftRight: 'c'};
addEventListener('keydown', e => { if (T_[e.code]) { tec.add(T_[e.code]); e.preventDefault(); document.activeElement?.blur(); $('#ayuda').style.opacity = 0; } }); addEventListener('keyup', e => tec.delete(T_[e.code])); addEventListener('blur', () => tec.clear());
let arr = null; lienzo.onpointerdown = e => { arr = [e.pointerId, e.clientX, e.clientY]; lienzo.setPointerCapture(e.pointerId); }; lienzo.onpointermove = e => { if (arr?.[0] !== e.pointerId) return; mira += (e.clientX - arr[1]) * .005; sube = lim(sube + (e.clientY - arr[2]) * .004, -.5, 1.2); arr = [e.pointerId, e.clientX, e.clientY]; }; lienzo.onpointerup = lienzo.onpointercancel = () => { arr = null; };
const pal = $('#palanca'), pun = pal.firstElementChild, ej = [0, 0]; const mover = e => { const b = pal.getBoundingClientRect(); let x = (e.clientX - b.left - b.width / 2) / 45, y = (e.clientY - b.top - b.height / 2) / 45; const l = Math.max(1, Math.hypot(x, y)); ej[0] = x / l; ej[1] = -y / l; pun.style.transform = `translate(${ej[0] * 34}px,${-ej[1] * 34}px)`; };
pal.onpointerdown = e => { pal.setPointerCapture(e.pointerId); mover(e); }; pal.onpointermove = e => { if (pal.hasPointerCapture(e.pointerId)) mover(e); }; pal.onpointerup = pal.onpointercancel = () => { ej[0] = ej[1] = 0; pun.style.transform = ''; };

const ojo = new T.Vector3(), dir = new T.Vector3(), pos = new T.Vector3(), foco = new T.Vector3(); let antes = 0, dist = 2.1, an = 0, al = 0;
function paso(dt) {
  if (anda) { t = Math.min(10, t + dt * .9); if (t >= 10) { anda = false; $('#play').textContent = '▶'; } actualizar(); }
  for (const p of piezas) { const d = p.meta - Math.max(0, p.avance); p.pintar(Math.abs(d) < .004 ? p.meta : Math.max(0, p.avance) + d * (1 - Math.exp(-dt * 9))); p.g.visible = p.cielo ? modo === 'caminar' && p.avance > 0 : p.e.tipo === 'puerta' ? p.avance >= .99 : p.avance > .001;
    if (p.eje) { const [x0, y0, , x1, y1] = p.e.cajas[0], c = Math.hypot(j.x - (x0 + x1) / 2, j.y - (y0 + y1) / 2) < 1.15 && modo === 'caminar'; if (c && !p.abre) p.lado = j.y > y0 ? 1 : -1; p.abre = c; const m = c ? p.lado * 1.5 : 0; p.eje.rotation.y += (m - p.eje.rotation.y) * (1 - Math.exp(-dt * 7)); } }
  muros = solidas();
  let ax = (tec.has('d') ? 1 : 0) - (tec.has('i') ? 1 : 0) + ej[0], ay = (tec.has('a') ? 1 : 0) - (tec.has('r') ? 1 : 0) + ej[1], l = Math.hypot(ax, ay); if (modo !== 'caminar') l = 0; const k = Math.min(1, l);
  const quiero = l > .08 ? (tec.has('c') ? 2.6 : 1.5) * k : 0; j.v += (quiero - j.v) * (1 - Math.exp(-dt * 12)); if (j.v < .01) j.v = 0;
  if (l > .08) { const a = mira + Math.atan2(ax, ay); let d = a - j.giro; d = Math.atan2(Math.sin(d), Math.cos(d)); j.giro += d * (1 - Math.exp(-dt * 12)); }
  const x = j.x, y = j.y; j.x += Math.sin(j.giro) * j.v * dt; j.y += Math.cos(j.giro) * j.v * dt; chocar(); const real = dt ? Math.hypot(j.x - x, j.y - y) / dt : 0;
  yo.position.x = j.x; yo.position.z = -j.y; yo.rotation.y = Math.PI - j.giro; caminar(dt, Math.min(real, 3));
}
function cuadro(ms) {
  requestAnimationFrame(cuadro); const dt = Math.min(.05, (ms - antes) / 1000 || 0); antes = ms; const w = innerWidth, hh = innerHeight; if (w !== an || hh !== al) { an = w; al = hh; r.setPixelRatio(Math.min(devicePixelRatio, 1.75)); r.setSize(w, hh, false); cam.aspect = w / hh; }
  paso(dt);
  if (modo === 'caminar') { ojo.set(j.x, 1.48, -j.y); dir.set(-Math.sin(mira) * Math.cos(sube), Math.sin(sube), Math.cos(mira) * Math.cos(sube)); const lib = Math.max(.12, libre(ojo, dir, 2.3) - .12); dist += (lib - dist) * (lib < dist ? 1 : 1 - Math.exp(-dt * 4));
    cam.position.copy(ojo).addScaledVector(dir, dist); yo.visible = dist > .55; cam.lookAt(foco.copy(ojo).addScaledVector(dir, -2)); cam.fov = 66; }
  else { const c = D.camara; yo.visible = true; cam.position.set(c.pos[0], c.pos[2], -c.pos[1]); cam.lookAt(c.mira[0], c.mira[2], -c.mira[1]); cam.fov = cam.aspect > 1.2 ? D.fov_y : 60; }
  cam.updateProjectionMatrix(); cerca(); r.render(escena, cam);
}
actualizar(); requestAnimationFrame(cuadro); window.__obra = {j, set mira(v) { mira = v; }, set sube(v) { sube = v; }, ir(d, q) { t = d; que = q; actualizar(); }, piezas, yo};
