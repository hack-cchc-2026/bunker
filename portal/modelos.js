// Modelos 3D ilustrativos por tipo de obra (Three.js, render a demanda).
// Uso desde obras.html:  import {modeloPara, abrirModelo} from '/modelos.js'
import * as THREE from '/estatico/three.module.min.js';

export const ROTULO = 'Modelo ilustrativo por tipo de obra · sin planos ni escala real';

const norm = (s) => String(s == null ? '' : s).toLowerCase()
  .normalize('NFD').replace(/[\u0300-\u036f]/g, '');

// Reglas en orden de prioridad; solo palabras que aparecen en el título.
export const REGLAS = [
  ['Sede comunitaria', /\bsedes? (social|comunitaria|vecinal)\b|\bsede\b.*\bpuentes?\b/],
  ['Puente', /\b(puentes?|pasarelas?|viaductos?)\b/],
  ['Agua y alcantarillado', /\b(alcantarillado|agua potable|apr|saneamiento|sanitari[oa]s?|colectores?|aguas lluvias|red de agua)\b/],
  ['Salud', /\b(cesfam|cecosf|posta|hospital|consultorios?|sapu|clinica|cesfam|salud)\b/],
  ['Escuela', /\b(escuelas?|liceos?|colegios?|jardin(es)? infantil(es)?|sala cuna|salas cuna|establecimientos? educacional(es)?|educacional(es)?|slep)\b/],
  ['Cancha o recinto deportivo', /\b(multicanchas?|canchas?|estadios?|gimnasios?|camarines|graderias?|polideportivo|skate|piscina)\b/],
  ['Puerto o caleta', /\b(caleta|muelle|embarcadero|borde costero)\b/],
  ['Plaza o parque', /\b(plazas?|plazoletas?|parques?|areas? verdes?|juegos infantiles|paseo|costanera|mirador)\b/],
  ['Alumbrado', /\b(iluminacion|alumbrado|luminarias?|electrico)\b/],
  ['Camino o pavimento', /\b(pavimentos?|pavimentacion|calzadas?|calles?|caminos?|veredas?|aceras?|pasajes?|ciclovias?|vial|ruta)\b/],
  ['Sede comunitaria', /\b(sedes?|centros? (comunitari[oa]|cultural|social)|club|casa de la cultura|salon|multiuso)\b/],
  ['Cierre perimetral', /\b(cierres? perimetral(es)?|muros? (de )?cierre|cercos?)\b/],
];

export const TIPOLOGIAS = REGLAS.map((r) => r[0]);

export function modeloPara(titulo) {
  const t = norm(titulo);
  if (!t) return null;
  for (const [nombre, re] of REGLAS) if (re.test(t)) return nombre;
  return null;
}

/* ---------------- constructores de geometría ---------------- */
const C = {
  suelo: 0x8a9a7b, asfalto: 0x3b3f45, vereda: 0xb9b4a8, hormigon: 0xc9c6bd, agua: 0x3e7fa6,
  muro: 0xefe6d2, techo: 0xa4452c, verde: 0x4e8a3e, cancha: 0x3f9a4b, blanco: 0xf4f4f0,
  madera: 0x8b5a2b, acero: 0x7b8794, rojo: 0xc23a32, amarillo: 0xe6b422, azul: 0x2f5d9e,
};

function mk(g, geo, color, x, y, z, opts) {
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0.05 }));
  m.position.set(x || 0, y || 0, z || 0);
  if (opts && opts.rx) m.rotation.x = opts.rx;
  if (opts && opts.ry) m.rotation.y = opts.ry;
  if (opts && opts.rz) m.rotation.z = opts.rz;
  g.add(m);
  return m;
}
const box = (g, w, h, d, c, x, y, z, o) => mk(g, new THREE.BoxGeometry(w, h, d), c, x, y, z, o);
const cyl = (g, rt, rb, h, c, x, y, z, seg, o) => mk(g, new THREE.CylinderGeometry(rt, rb, h, seg || 20), c, x, y, z, o);
const sph = (g, r, c, x, y, z) => mk(g, new THREE.SphereGeometry(r, 16, 12), c, x, y, z);
const base = (g, w, d, c) => box(g, w, 0.2, d, c || C.suelo, 0, -0.1, 0);
// techo a dos aguas: prisma triangular
function techo(g, w, d, h, c, x, y, z) {
  const s = new THREE.Shape();
  s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(0, h); s.lineTo(-w / 2, 0);
  const geo = new THREE.ExtrudeGeometry(s, { depth: d, bevelEnabled: false });
  const m = mk(g, geo, c, x, y, z - d / 2);
  return m;
}
function arbol(g, x, z, k) {
  k = k || 1;
  cyl(g, 0.08 * k, 0.1 * k, 0.8 * k, C.madera, x, 0.4 * k, z, 8);
  sph(g, 0.45 * k, C.verde, x, 1.05 * k, z);
}
function ventanas(g, n, ancho, y, zf, sep) {
  for (let i = 0; i < n; i++) box(g, ancho, 0.5, 0.05, 0x9ec9e2, (i - (n - 1) / 2) * sep, y, zf);
}

const CONSTRUCTORES = {
  'Puente'(g) {
    base(g, 12, 5, C.suelo);
    box(g, 12, 0.1, 2.4, C.agua, 0, 0.01, 0);
    box(g, 10, 0.3, 1.6, C.hormigon, 0, 1.3, 0);
    box(g, 9.6, 0.04, 1.2, C.asfalto, 0, 1.47, 0);
    for (const x of [-3.2, 0, 3.2]) box(g, 0.5, 1.3, 1.2, C.hormigon, x, 0.65, 0);
    for (const z of [-0.75, 0.75]) {
      box(g, 10, 0.08, 0.08, C.acero, 0, 2.0, z);
      for (let i = -4; i <= 4; i++) box(g, 0.06, 0.5, 0.06, C.acero, i * 1.1, 1.7, z);
    }
    box(g, 1.6, 0.3, 1.6, C.hormigon, -5.6, 1.15, 0); box(g, 1.6, 0.3, 1.6, C.hormigon, 5.6, 1.15, 0);
  },
  'Camino o pavimento'(g) {
    base(g, 12, 7);
    box(g, 12, 0.08, 3, C.asfalto, 0, 0.04, 0);
    for (let i = -5; i <= 5; i += 2) box(g, 0.9, 0.02, 0.1, C.blanco, i, 0.1, 0);
    for (const z of [-2.1, 2.1]) {
      box(g, 12, 0.18, 1.1, C.vereda, 0, 0.09, z);
      box(g, 12, 0.22, 0.12, C.hormigon, 0, 0.11, z > 0 ? 1.45 : -1.45);
    }
    for (const x of [-4, 0, 4]) { cyl(g, 0.04, 0.05, 1.6, C.acero, x, 0.9, -2.3, 8); box(g, 0.4, 0.06, 0.12, C.amarillo, x, 1.7, -2.3); }
    arbol(g, -2, 2.6, 0.9); arbol(g, 2.2, 2.6, 0.9);
  },
  'Escuela'(g) {
    base(g, 12, 8, 0xb7ad8f);
    box(g, 7, 1.6, 2.6, C.muro, -1, 0.8, -0.8);
    techo(g, 7.4, 2.9, 0.9, C.techo, -1, 1.6, -0.8);
    box(g, 2.6, 1.3, 2, C.muro, 3.6, 0.65, 0.4); box(g, 2.7, 0.1, 2.1, C.techo, 3.6, 1.35, 0.4);
    ventanas(g, 4, 0.6, 0.95, 0.52, 1.5);
    box(g, 0.7, 1.0, 0.05, C.azul, -1, 0.5, 0.52);
    cyl(g, 0.03, 0.03, 3, C.acero, -4.6, 1.5, 2.2, 8); box(g, 0.6, 0.4, 0.02, C.azul, -4.3, 2.7, 2.2);
    box(g, 4, 0.02, 2, 0xd6c26a, -1, 0.01, 2.6);
    arbol(g, 4.8, -2.8, 1); arbol(g, -4.8, -2.6, 1);
  },
  'Cancha o recinto deportivo'(g) {
    base(g, 12, 8, 0x9aa38c);
    box(g, 9, 0.1, 5.4, C.cancha, 0, 0.05, 0);
    const l = (w, d, x, z) => box(g, w, 0.02, d, C.blanco, x, 0.11, z);
    l(8.6, 0.06, 0, -2.5); l(8.6, 0.06, 0, 2.5); l(0.06, 5, -4.3, 0); l(0.06, 5, 4.3, 0); l(0.06, 5, 0, 0);
    cyl(g, 0.7, 0.7, 0.02, C.blanco, 0, 0.11, 0, 24);
    cyl(g, 0.62, 0.62, 0.03, C.cancha, 0, 0.115, 0, 24);
    for (const s of [-1, 1]) {
      const x = s * 4.5;
      box(g, 0.08, 1.2, 0.08, C.blanco, x, 0.7, -0.8); box(g, 0.08, 1.2, 0.08, C.blanco, x, 0.7, 0.8);
      box(g, 0.08, 0.08, 1.7, C.blanco, x, 1.3, 0);
    }
    for (let i = 0; i < 3; i++) box(g, 8, 0.25, 0.4, C.hormigon, 0, 0.12 + i * 0.25, 3.6 + i * 0.4);
  },
  'Plaza o parque'(g) {
    base(g, 12, 9, C.verde);
    box(g, 12, 0.04, 1, C.vereda, 0, 0.02, 0); box(g, 1, 0.04, 9, C.vereda, 0, 0.03, 0);
    cyl(g, 1.4, 1.5, 0.35, C.hormigon, 0, 0.18, 0, 28);
    cyl(g, 1.15, 1.15, 0.2, C.agua, 0, 0.3, 0, 28);
    cyl(g, 0.15, 0.2, 1.1, C.hormigon, 0, 0.85, 0, 12); cyl(g, 0.5, 0.15, 0.2, C.hormigon, 0, 1.4, 0, 16);
    for (const [x, z] of [[-4, -3], [4, -3], [-4, 3], [4, 3], [-2.5, 0.2], [2.7, 0.2]]) arbol(g, x, z, 1.1);
    for (const [x, z, r] of [[-2, -1.6, 0], [2, 1.6, Math.PI]]) {
      box(g, 1.2, 0.08, 0.35, C.madera, x, 0.45, z, { ry: r }); box(g, 1.2, 0.3, 0.06, C.madera, x, 0.65, z - 0.15);
      box(g, 0.08, 0.45, 0.3, C.acero, x - 0.5, 0.22, z); box(g, 0.08, 0.45, 0.3, C.acero, x + 0.5, 0.22, z);
    }
  },
  'Agua y alcantarillado'(g) {
    base(g, 12, 7, 0x8b6f4e);
    box(g, 12, 0.02, 1.2, 0x5b4630, 0, 0.01, 0);
    cyl(g, 0.3, 0.3, 11, C.azul, 0, 0.35, 0.0, 20, { rz: Math.PI / 2 });
    for (const x of [-3.5, 0.5, 3.8]) {
      cyl(g, 0.5, 0.5, 0.9, C.hormigon, x, 0.45, 0, 20);
      cyl(g, 0.45, 0.45, 0.06, C.acero, x, 0.93, 0, 20);
    }
    for (const x of [-1.5, 2.2]) cyl(g, 0.22, 0.22, 4.5, C.rojo, x, 0.3, 1.9 * (x < 0 ? 1 : -1), 16, { rx: Math.PI / 2 });
    cyl(g, 1.0, 1.0, 1.3, C.hormigon, 4.5, 2.1, -2.5, 24);
    cyl(g, 1.05, 0.2, 0.3, C.hormigon, 4.5, 2.9, -2.5, 24);
    for (const [x, z] of [[-0.6, -0.6], [0.6, -0.6], [-0.6, 0.6], [0.6, 0.6]]) cyl(g, 0.07, 0.07, 1.5, C.acero, 4.5 + x, 0.75, -2.5 + z, 8);
  },
  'Salud'(g) {
    base(g, 12, 8, 0xaab3a0);
    box(g, 6, 1.7, 3, C.blanco, -0.5, 0.85, 0); box(g, 6.3, 0.15, 3.3, C.acero, -0.5, 1.77, 0);
    box(g, 3, 1.3, 2.2, C.blanco, 4, 0.65, 0.3); box(g, 3.2, 0.12, 2.4, C.acero, 4, 1.36, 0.3);
    ventanas(g, 4, 0.7, 1.0, 1.52, 1.35);
    box(g, 1.1, 1.1, 0.06, 0x9ec9e2, -0.5, 0.55, 1.52);
    box(g, 0.9, 0.3, 0.08, C.rojo, 3.2, 1.2, 1.4); box(g, 0.3, 0.9, 0.08, C.rojo, 3.2, 1.2, 1.4);
    box(g, 1.8, 0.1, 1.2, C.azul, -0.5, 1.4, 2.0);
    for (const x of [-1.3, 0.3]) cyl(g, 0.05, 0.05, 1.3, C.acero, x, 0.65, 2.5, 8);
    arbol(g, -4.6, 2.5, 0.9);
  },
  'Puerto o caleta'(g) {
    base(g, 12, 8, 0xc6b890);
    box(g, 12, 0.02, 5, C.agua, 0, 0.0, 2.2);
    box(g, 8, 0.2, 1.8, C.madera, 0, 0.65, 1.4);
    for (let i = -3; i <= 3; i++) for (const z of [0.7, 2.1]) cyl(g, 0.1, 0.1, 1.2, 0x5a3c1e, i * 1.1, 0.4, z, 8);
    box(g, 2.2, 0.1, 4, C.madera, 3.6, 0.6, 3.6);
    for (const x of [-3, 0, 3]) cyl(g, 0.12, 0.14, 0.35, C.acero, x, 0.9, 0.7, 10);
    box(g, 2, 0.4, 0.8, C.rojo, -2.5, 0.25, 3.8); box(g, 0.6, 0.5, 0.5, C.blanco, -2.7, 0.65, 3.8);
    box(g, 2.5, 1.2, 1.6, C.muro, -4, 0.6, -2.2); box(g, 2.7, 0.1, 1.8, C.azul, -4, 1.25, -2.2);
  },
  'Alumbrado'(g) {
    base(g, 12, 6, C.suelo);
    box(g, 12, 0.05, 2.6, C.asfalto, 0, 0.025, 0);
    for (let i = 0; i < 4; i++) {
      const x = -4.5 + i * 3, z = i % 2 ? 1.8 : -1.8;
      cyl(g, 0.05, 0.08, 3, C.acero, x, 1.5, z, 10);
      box(g, 0.1, 0.06, 0.9, C.acero, x, 3.0, z + (z > 0 ? -0.4 : 0.4));
      box(g, 0.5, 0.1, 0.22, 0xfff3b0, x, 2.94, z + (z > 0 ? -0.8 : 0.8));
      cyl(g, 0.08, 0.7, 0.01, 0xfff3b0, x, 0.08, z + (z > 0 ? -0.8 : 0.8), 16);
    }
  },
  'Sede comunitaria'(g) {
    base(g, 12, 8, 0xa5ad94);
    box(g, 5.5, 1.5, 3.2, C.muro, -0.5, 0.75, -0.5); techo(g, 5.9, 3.6, 1.1, C.techo, -0.5, 1.5, -0.5);
    box(g, 3.2, 0.12, 1.8, C.techo, -0.5, 1.6, 2.2);
    for (const x of [-1.9, 0.9]) cyl(g, 0.07, 0.07, 1.6, C.madera, x, 0.8, 2.9, 8);
    ventanas(g, 3, 0.7, 0.95, 1.12, 1.6);
    box(g, 1.0, 1.1, 0.06, C.madera, -0.5, 0.55, 1.12);
    box(g, 4, 0.04, 1.4, C.vereda, -0.5, 0.02, 2.2);
    arbol(g, 3.8, 2.4, 1); arbol(g, -4.2, -2.6, 0.9);
  },
  'Cierre perimetral'(g) {
    base(g, 12, 8);
    const lado = (w, x, z, r) => {
      box(g, w, 1.6, 0.12, C.hormigon, x, 0.8, z, { ry: r });
      const n = Math.round(w / 1.5);
      for (let i = 0; i <= n; i++) {
        const p = -w / 2 + (w / n) * i;
        box(g, 0.25, 1.9, 0.25, C.hormigon, x + (r ? 0 : p), 0.95, z + (r ? p : 0));
      }
      box(g, w, 0.06, 0.08, C.acero, x, 1.55, z, { ry: r });
    };
    lado(8, 0, -3, 0); lado(8, 0, 3, 0); lado(6, -4, 0, Math.PI / 2);
    box(g, 0.1, 1.5, 0.9, C.acero, 4, 0.75, -0.5); box(g, 0.1, 1.5, 0.9, C.acero, 4, 0.75, 0.5);
    box(g, 2.5, 0.8, 1.5, C.muro, -1, 0.4, 0);
  },
};

/* ---------------- utilidades de visualización ---------------- */
function clp(n) {
  const v = Number(n);
  if (!Number.isFinite(v)) return null;
  const s = String(Math.round(Math.abs(v))).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return (v < 0 ? '-$' : '$') + s;
}

function disponer(obj) {
  obj.traverse((o) => {
    if (o.geometry && o.geometry.dispose) o.geometry.dispose();
    const m = o.material;
    if (m) (Array.isArray(m) ? m : [m]).forEach((x) => x.dispose && x.dispose());
  });
}

function el(doc, tag, props, texto) {
  const e = doc.createElement(tag);
  if (props) for (const k of Object.keys(props)) e.setAttribute(k, props[k]);
  if (texto != null) e.textContent = texto;
  return e;
}

function webglDisponible(doc) {
  try {
    const c = doc.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch (_) { return false; }
}

let abierto = null;

export function abrirModelo(obra) {
  if (typeof document === 'undefined') return null;
  if (abierto) abierto.cerrar();
  const doc = document;
  const o = obra || {};
  const tipo = modeloPara(o.titulo);
  const previo = doc.activeElement;
  const id = 'modelo-' + Math.random().toString(36).slice(2, 8);

  const fondo = el(doc, 'div', { class: 'modelo-fondo', style: 'position:fixed;inset:0;z-index:9999;background:rgba(10,14,20,.72);display:flex;align-items:center;justify-content:center;padding:12px' });
  const dlg = el(doc, 'div', { role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': id + '-t', 'aria-describedby': id + '-r', tabindex: '-1',
    style: 'background:#111820;color:#f2f4f7;border-radius:12px;width:min(920px,100%);max-height:100%;display:flex;flex-direction:column;overflow:hidden;font-family:B,Arial,sans-serif;box-shadow:0 20px 60px rgba(0,0,0,.5)' });
  const cab = el(doc, 'div', { style: 'display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border-bottom:1px solid #2a3542' });
  const tit = el(doc, 'div', { style: 'flex:1;min-width:0' });
  tit.appendChild(el(doc, 'h2', { id: id + '-t', style: 'margin:0;font-size:1.05rem;line-height:1.3;overflow-wrap:anywhere' }, o.titulo ? String(o.titulo) : 'Obra'));
  const meta = [o.codigo, o.region, clp(o.monto)].filter(Boolean).join(' · ');
  if (meta) tit.appendChild(el(doc, 'p', { style: 'margin:4px 0 0;font-size:.85rem;color:#aeb9c6' }, meta));
  const cerrarBtn = el(doc, 'button', { type: 'button', 'aria-label': 'Cerrar modelo', style: 'min-width:44px;min-height:44px;border:1px solid #3a4756;background:#1b2531;color:#fff;border-radius:8px;font-size:1.2rem;cursor:pointer' }, '×');
  cab.appendChild(tit); cab.appendChild(cerrarBtn);
  const cuerpo = el(doc, 'div', { style: 'position:relative;flex:1;min-height:260px;height:min(60vh,520px);background:linear-gradient(#cfe3f2,#eef3f7)' });
  const pie = el(doc, 'p', { id: id + '-r', style: 'margin:0;padding:10px 16px;font-size:.82rem;color:#c5cfdb;border-top:1px solid #2a3542' },
    (tipo ? tipo + ' — ' : '') + ROTULO);
  dlg.appendChild(cab); dlg.appendChild(cuerpo); dlg.appendChild(pie);
  fondo.appendChild(dlg);
  doc.body.appendChild(fondo);

  const limpieza = [];
  let cerrado = false;
  function cerrar() {
    if (cerrado) return;
    cerrado = true;
    while (limpieza.length) { try { limpieza.pop()(); } catch (_) { /* seguir limpiando */ } }
    if (fondo.parentNode) fondo.parentNode.removeChild(fondo);
    if (abierto === handle) abierto = null;
    if (previo && previo.focus) { try { previo.focus(); } catch (_) { /* ignorar */ } }
  }
  const handle = { cerrar, tipologia: tipo };
  abierto = handle;

  const fallback = (msg) => {
    cuerpo.style.background = '#1b2531';
    cuerpo.appendChild(el(doc, 'p', { role: 'status', style: 'margin:0;padding:24px;color:#e8edf3;line-height:1.5' }, msg));
  };

  cerrarBtn.addEventListener('click', cerrar);
  fondo.addEventListener('click', (e) => { if (e.target === fondo) cerrar(); });
  const onKey = (e) => {
    if (e.key === 'Escape') { e.preventDefault(); cerrar(); return; }
    if (e.key === 'Tab') {
      const f = [cerrarBtn, ...dlg.querySelectorAll('canvas[tabindex]')].filter(Boolean);
      if (!f.length) return;
      const i = f.indexOf(doc.activeElement);
      const n = e.shiftKey ? (i <= 0 ? f.length - 1 : i - 1) : (i + 1) % f.length;
      e.preventDefault(); f[n].focus();
    }
  };
  doc.addEventListener('keydown', onKey);
  limpieza.push(() => doc.removeEventListener('keydown', onKey));
  try { cerrarBtn.focus(); } catch (_) { /* ignorar */ }

  if (!tipo) { fallback('No hay un modelo para este tipo de obra: el título no indica una tipología reconocible.'); return handle; }
  if (!webglDisponible(doc)) { fallback('Tu navegador no permite WebGL, así que no se puede mostrar el modelo 3D. Tipología: ' + tipo + '.'); return handle; }

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
  } catch (_) {
    fallback('No se pudo iniciar el visor 3D en este dispositivo. Tipología: ' + tipo + '.');
    return handle;
  }
  const canvas = renderer.domElement;
  canvas.setAttribute('tabindex', '0');
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', 'Modelo 3D ilustrativo: ' + tipo + '. Flechas para girar, más y menos para acercar.');
  canvas.style.cssText = 'display:block;width:100%;height:100%;touch-action:none;cursor:grab';
  cuerpo.appendChild(canvas);
  renderer.setPixelRatio(Math.min(2, (typeof devicePixelRatio === 'number' && devicePixelRatio) || 1));

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xdde8f0);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x778899, 0.9));
  const sol = new THREE.DirectionalLight(0xffffff, 1.0);
  sol.position.set(6, 10, 7);
  scene.add(sol);
  const grupo = new THREE.Group();
  CONSTRUCTORES[tipo](grupo);
  scene.add(grupo);
  const cam = new THREE.PerspectiveCamera(40, 1, 0.1, 100);

  const est = { th: 0.6, ph: 1.0, d: 17 };
  const MIN_D = 7, MAX_D = 32;
  let pendiente = false;
  const dibujar = () => {
    pendiente = false;
    if (cerrado) return;
    cam.position.set(
      est.d * Math.sin(est.ph) * Math.sin(est.th),
      est.d * Math.cos(est.ph),
      est.d * Math.sin(est.ph) * Math.cos(est.th));
    cam.lookAt(0, 0.8, 0);
    renderer.render(scene, cam);
  };
  const pedir = () => {
    if (pendiente || cerrado) return;
    pendiente = true;
    const raf = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (f) => setTimeout(f, 16);
    raf(dibujar);
  };
  const ajustar = () => {
    const w = Math.max(1, cuerpo.clientWidth), h = Math.max(1, cuerpo.clientHeight);
    renderer.setSize(w, h, false);
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
    pedir();
  };
  const mover = (dth, dph, dd) => {
    est.th += dth;
    est.ph = Math.min(1.5, Math.max(0.15, est.ph + dph));
    est.d = Math.min(MAX_D, Math.max(MIN_D, est.d + dd));
    pedir();
  };

  // arrastre y pellizco (punteros)
  const punt = new Map();
  let distPrev = 0;
  const dist = () => { const p = [...punt.values()]; return Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y); };
  const onDown = (e) => {
    punt.set(e.pointerId, { x: e.clientX, y: e.clientY });
    try { canvas.setPointerCapture(e.pointerId); } catch (_) { /* ignorar */ }
    if (punt.size === 2) distPrev = dist();
    canvas.style.cursor = 'grabbing';
  };
  const onMove = (e) => {
    const p = punt.get(e.pointerId);
    if (!p) return;
    if (punt.size === 1) {
      mover(-(e.clientX - p.x) * 0.01, -(e.clientY - p.y) * 0.01, 0);
      p.x = e.clientX; p.y = e.clientY;
    } else {
      p.x = e.clientX; p.y = e.clientY;
      const d = dist();
      if (distPrev) mover(0, 0, (distPrev - d) * 0.05);
      distPrev = d;
    }
  };
  const onUp = (e) => { punt.delete(e.pointerId); distPrev = 0; canvas.style.cursor = 'grab'; };
  const onWheel = (e) => { e.preventDefault(); mover(0, 0, Math.sign(e.deltaY) * 1.2); };
  const onCanvasKey = (e) => {
    const k = e.key;
    if (k === 'ArrowLeft') mover(-0.15, 0, 0);
    else if (k === 'ArrowRight') mover(0.15, 0, 0);
    else if (k === 'ArrowUp') mover(0, -0.1, 0);
    else if (k === 'ArrowDown') mover(0, 0.1, 0);
    else if (k === '+' || k === '=') mover(0, 0, -1.5);
    else if (k === '-' || k === '_') mover(0, 0, 1.5);
    else return;
    e.preventDefault();
  };
  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointermove', onMove);
  canvas.addEventListener('pointerup', onUp);
  canvas.addEventListener('pointercancel', onUp);
  canvas.addEventListener('wheel', onWheel, { passive: false });
  canvas.addEventListener('keydown', onCanvasKey);
  window.addEventListener('resize', ajustar);
  let ro = null;
  if (typeof ResizeObserver === 'function') { ro = new ResizeObserver(ajustar); ro.observe(cuerpo); }
  const onLost = (e) => { e.preventDefault(); canvas.remove(); fallback('Se perdió el contexto gráfico. Cierra y vuelve a abrir el modelo.'); };
  canvas.addEventListener('webglcontextlost', onLost);

  limpieza.push(() => {
    canvas.removeEventListener('pointerdown', onDown);
    canvas.removeEventListener('pointermove', onMove);
    canvas.removeEventListener('pointerup', onUp);
    canvas.removeEventListener('pointercancel', onUp);
    canvas.removeEventListener('wheel', onWheel);
    canvas.removeEventListener('keydown', onCanvasKey);
    canvas.removeEventListener('webglcontextlost', onLost);
    window.removeEventListener('resize', ajustar);
    if (ro) ro.disconnect();
    disponer(scene);
    renderer.dispose();
    if (renderer.forceContextLoss) renderer.forceContextLoss();
  });

  ajustar();
  return handle;
}
