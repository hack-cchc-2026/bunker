import * as T from './avatar/tres.js';
const lim = (v, a, b) => Math.min(b, Math.max(a, v));
// El personaje: figura de Microsoft RocketBox. El paso se calcula aquí, hueso por hueso.
const tx = new T.TextureLoader(), fig = n => `avatar/1/${n}.webp`, cargar = async (n, c) => { const t = await tx.loadAsync(fig(n)); if (c) t.colorSpace = T.SRGBColorSpace; return t; };
const [{scene: cuerpo}, cabeza, traje, pelo] = await Promise.all([new T.GLTFLoader().loadAsync('avatar/1/alba.glb'), cargar('cabeza', 1), cargar('cuerpo', 1), cargar('pelo', 1)]);
const piel = {head: {map: cabeza, roughness: .55}, body: {map: traje, roughness: .8}, opacity: {map: pelo, roughness: .6, transparent: true, alphaTest: .12, side: 2}};
cuerpo.traverse(o => { if (o.isMesh) { o.frustumCulled = false; o.castShadow = true; o.material = new T.MeshStandardMaterial({metalness: 0, ...piel[o.material.name]}); } });
export const yo = new T.Group(); yo.add(cuerpo); { const b = new T.Box3().setFromObject(cuerpo); yo.scale.setScalar(1.68 / (b.max.y - b.min.y)); } yo.updateMatrixWorld(true);
const h = n => cuerpo.getObjectByName(`Bip01_${n}`), en = o => o.getWorldPosition(new T.Vector3());
const apuntar = (a, b, x, y, z) => { const q = new T.Quaternion().setFromUnitVectors(en(b).sub(en(a)).normalize(), new T.Vector3(x, y, z).normalize()), P = a.parent.getWorldQuaternion(new T.Quaternion()), W = a.getWorldQuaternion(new T.Quaternion()); a.quaternion.copy(P.invert().multiply(q).multiply(W)); a.updateMatrixWorld(true); };
for (const l of ['L', 'R']) { const s = Math.sign(en(h(`${l}_UpperArm`)).x); apuntar(h(`${l}_UpperArm`), h(`${l}_Forearm`), s * .16, -1, 0); apuntar(h(`${l}_Forearm`), h(`${l}_Hand`), s * .04, -1, .12); }
const hue = {}; for (const n of ['L_Thigh', 'R_Thigh', 'L_Calf', 'R_Calf', 'L_Foot', 'R_Foot', 'L_UpperArm', 'R_UpperArm', 'L_Forearm', 'R_Forearm', 'Spine1']) { const o = h(n); hue[n] = {o, base: o.quaternion.clone(), P: o.parent.getWorldQuaternion(new T.Quaternion())}; }
const tobillo = en(h('L_Foot')).y, pierna = en(h('L_Thigh')).y - tobillo; 
const gq = new T.Quaternion(), ge = new T.Euler(); const girar = (n, x, y = 0) => { const k = hue[n]; gq.setFromEuler(ge.set(x, y, 0)); k.o.quaternion.copy(k.P).invert().multiply(gq).multiply(k.P).multiply(k.base); };
let fase = 0, marcha = 0;
export function caminar(dt, v, suelo = 0) {
  marcha += (lim(v / 1.5, 0, 1.25) - marcha) * (1 - Math.exp(-dt * 10)); const A = .44 * marcha; fase += dt * v * Math.PI * 2 / Math.max(.5, 4 * pierna * Math.sin(Math.max(.2, A)) );
  for (const [l, f] of [['L', 0], ['R', Math.PI]]) { const s = Math.sin(fase + f), c = Math.cos(fase + f), rod = marcha * (.12 + .85 * Math.max(0, c) ** 1.5), mus = -A * s - rod * .32;
    girar(`${l}_Thigh`, mus); girar(`${l}_Calf`, rod); girar(`${l}_Foot`, -(mus + rod) * .75); girar(`${l}_UpperArm`, A * .85 * s); girar(`${l}_Forearm`, -.15 - .45 * marcha - .2 * marcha * Math.max(0, -s)); }
  girar('Spine1', .05 * marcha, .07 * marcha * Math.sin(fase)); yo.position.y = 0; yo.updateMatrixWorld(true); yo.position.y = suelo + tobillo - Math.min(en(hue.L_Foot.o).y, en(hue.R_Foot.o).y);
}

