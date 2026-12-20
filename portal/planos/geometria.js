// Geometría de planos: lectura de DXF (polilíneas cerradas), unidades, alturas por capa,
// validaciones y trazabilidad. Módulo puro (sin Three.js, sin DOM): corre en el navegador y en Node.
// Convención: el plano DXF es (x, y) en la unidad declarada; el modelo queda en METROS.

export const UNIDADES = { // código $INSUNITS de AutoCAD -> [nombre, factor a metros]
  1: ['pulgadas', 0.0254], 2: ['pies', 0.3048], 3: ['millas', 1609.344], 4: ['milímetros', 0.001],
  5: ['centímetros', 0.01], 6: ['metros', 1], 7: ['kilómetros', 1000], 10: ['yardas', 0.9144],
  14: ['decímetros', 0.1], 15: ['decámetros', 10], 16: ['hectómetros', 100],
};
export const UNIDADES_UI = { mm: 4, cm: 5, m: 6, in: 1, ft: 2 }; // sobrescritura manual

export const LIM = { areaMin: 0.01, alturaMax: 500, dimSospechosaMax: 5000, dimSospechosaMin: 0.5 };

const num = (v) => Number.parseFloat(v);
const fin = (v) => typeof v === 'number' && Number.isFinite(v);

/* ---------------- lectura DXF ---------------- */
export function parseDXF(texto) {
  const lineas = String(texto).replace(/\r/g, '').split('\n');
  const pares = [];
  for (let i = 0; i + 1 < lineas.length; i += 2) {
    const c = parseInt(lineas[i].trim(), 10);
    if (Number.isNaN(c)) { pares.push({ c: NaN, v: lineas[i], linea: i + 1 }); i -= 1; continue; }
    pares.push({ c, v: lineas[i + 1].trim(), linea: i + 1 });
  }
  const out = { insunits: null, entidades: [], ignoradas: {}, comentarios: [], errores: [] };
  let seccion = null; let actual = null; let ordinal = 0; let polyAbierta = null;
  const cerrarActual = () => {
    if (!actual) return;
    const e = actual; actual = null;
    if (e.tipo === 'POLYLINE') { polyAbierta = e; return; }
    if (e.tipo === 'VERTEX') { if (polyAbierta) polyAbierta.vertices.push({ x: e.x, y: e.y, bulge: e.bulge || 0 }); return; }
    if (e.tipo === 'SEQEND') { if (polyAbierta) { out.entidades.push(polyAbierta); polyAbierta = null; } return; }
    if (e.tipo === 'LWPOLYLINE') { out.entidades.push(e); return; }
    out.ignoradas[e.tipo] = (out.ignoradas[e.tipo] || 0) + 1;
  };
  for (let i = 0; i < pares.length; i++) {
    const { c, v } = pares[i];
    if (Number.isNaN(c)) { out.errores.push(`línea ${pares[i].linea}: código de grupo no numérico`); continue; }
    if (c === 999) { out.comentarios.push(v); continue; }
    if (c === 0) {
      cerrarActual();
      if (v === 'SECTION') { seccion = pares[i + 1] && pares[i + 1].c === 2 ? pares[i + 1].v : null; continue; }
      if (v === 'ENDSEC') { seccion = null; continue; }
      if (v === 'EOF') break;
      if (seccion === 'ENTITIES') {
        ordinal += 1;
        actual = { tipo: v, ordinal, linea: pares[i].linea, capa: '0', handle: null, cerrada: false, vertices: [],
          elevacion: 0, grosor: 0, flags: 0, x: 0, y: 0, bulge: 0 };
      }
      continue;
    }
    if (seccion === 'HEADER') {
      if (c === 9 && v === '$INSUNITS' && pares[i + 1] && pares[i + 1].c === 70) out.insunits = parseInt(pares[i + 1].v, 10);
      continue;
    }
    if (seccion !== 'ENTITIES' || !actual) continue;
    const e = actual;
    if (c === 8) e.capa = v;
    else if (c === 5) e.handle = v;
    else if (c === 70) { e.flags = parseInt(v, 10) || 0; e.cerrada = (e.flags & 1) === 1; }
    else if (c === 38) e.elevacion = num(v);
    else if (c === 39) e.grosor = num(v);
    else if (e.tipo === 'LWPOLYLINE') {
      if (c === 10) e.vertices.push({ x: num(v), y: NaN, bulge: 0 });
      else if (c === 20 && e.vertices.length) e.vertices[e.vertices.length - 1].y = num(v);
      else if (c === 42 && e.vertices.length) e.vertices[e.vertices.length - 1].bulge = num(v);
    } else if (e.tipo === 'VERTEX') {
      if (c === 10) e.x = num(v); else if (c === 20) e.y = num(v); else if (c === 42) e.bulge = num(v);
    }
  }
  cerrarActual();
  if (polyAbierta) { out.errores.push('POLYLINE sin SEQEND'); out.entidades.push(polyAbierta); }
  return out;
}

/* ---------------- geometría 2D ---------------- */
export function areaFirmada(p) { // m² si p está en metros; >0 antihorario
  let s = 0;
  for (let i = 0; i < p.length; i++) { const a = p[i]; const b = p[(i + 1) % p.length]; s += a[0] * b[1] - b[0] * a[1]; }
  return s / 2;
}
export const area = (p) => Math.abs(areaFirmada(p));
export function perimetro(p) {
  let s = 0;
  for (let i = 0; i < p.length; i++) { const a = p[i]; const b = p[(i + 1) % p.length]; s += Math.hypot(b[0] - a[0], b[1] - a[1]); }
  return s;
}
const cruz = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
function segCruzan(p1, p2, p3, p4) {
  const d1 = cruz(p3, p4, p1); const d2 = cruz(p3, p4, p2); const d3 = cruz(p1, p2, p3); const d4 = cruz(p1, p2, p4);
  return ((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0));
}
export function autoIntersecta(p) {
  const n = p.length;
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      if (j === i + 1 || (i === 0 && j === n - 1)) continue;
      if (segCruzan(p[i], p[(i + 1) % n], p[j], p[(j + 1) % n])) return [i, j];
    }
  }
  return null;
}
export function limpiar(p, tol = 1e-9) { // quita vértices repetidos y el de cierre duplicado
  const o = [];
  for (const v of p) { const u = o[o.length - 1]; if (!u || Math.hypot(v[0] - u[0], v[1] - u[1]) > tol) o.push(v); }
  while (o.length > 1 && Math.hypot(o[0][0] - o[o.length - 1][0], o[0][1] - o[o.length - 1][1]) <= tol) o.pop();
  return o;
}
// Triangulación por orejas de un polígono simple (sin huecos). Devuelve índices de triángulos antihorarios.
export function triangular(p) {
  const n = p.length; if (n < 3) return [];
  const idx = [...Array(n).keys()];
  if (areaFirmada(p) < 0) idx.reverse();
  const tri = []; let guardia = 0;
  const dentro = (a, b, c, q) => cruz(a, b, q) >= -1e-12 && cruz(b, c, q) >= -1e-12 && cruz(c, a, q) >= -1e-12;
  while (idx.length > 3 && guardia++ < n * n) {
    let corto = false;
    for (let k = 0; k < idx.length; k++) {
      const ia = idx[(k + idx.length - 1) % idx.length]; const ib = idx[k]; const ic = idx[(k + 1) % idx.length];
      const a = p[ia]; const b = p[ib]; const c = p[ic];
      if (cruz(a, b, c) <= 1e-12) continue;
      let ok = true;
      for (const j of idx) { if (j === ia || j === ib || j === ic) continue; if (dentro(a, b, c, p[j])) { ok = false; break; } }
      if (!ok) continue;
      tri.push([ia, ib, ic]); idx.splice(k, 1); corto = true; break;
    }
    if (!corto) break;
  }
  if (idx.length === 3) tri.push([idx[0], idx[1], idx[2]]);
  return tri;
}

/* ---------------- modelo 3D desde DXF ---------------- */
// opciones: {unidad:'m'|'cm'|..., alturas:{CAPA:{altura,base?,fuente}|numero}, archivo, fuente}
export function construirModelo(dxf, opciones = {}) {
  const val = []; const piezas = [];
  const add = (nivel, codigo, mensaje, ref) => val.push({ nivel, codigo, mensaje, ref: ref || null });
  const archivo = opciones.archivo || 'sin nombre';
  let codUni = dxf.insunits;
  let origenUnidad = codUni ? 'DXF $INSUNITS' : null;
  if (opciones.unidad) {
    const cu = UNIDADES_UI[opciones.unidad];
    if (!cu) add('error', 'UNIDAD_INVALIDA', `Unidad «${opciones.unidad}» no reconocida.`);
    else {
      if (codUni && codUni !== cu) add('warn', 'UNIDAD_DISCREPA', `El DXF declara ${UNIDADES[codUni] ? UNIDADES[codUni][0] : 'código ' + codUni} y se usó ${opciones.unidad} por indicación del usuario.`);
      codUni = cu; origenUnidad = 'indicada por el usuario';
    }
  }
  if (!codUni || !UNIDADES[codUni]) {
    add('error', 'SIN_UNIDAD', 'El DXF no declara unidades ($INSUNITS ausente o 0): indique la unidad. No se asume ninguna.');
    return resultado(archivo, null, null, piezas, val, dxf, opciones);
  }
  const [nombreUni, factor] = UNIDADES[codUni];
  const alturas = opciones.alturas || {};
  const polis = dxf.entidades;
  if (!polis.length) add('error', 'SIN_POLILINEAS', 'No se encontraron LWPOLYLINE/POLYLINE en ENTITIES.');
  for (const [tipo, n] of Object.entries(dxf.ignoradas)) add('info', 'ENTIDAD_IGNORADA', `${n} entidad(es) ${tipo} ignorada(s): solo se leen polilíneas.`);
  for (const e of dxf.errores) add('warn', 'DXF_FORMATO', e);

  let maxDim = 0;
  polis.forEach((e) => {
    const ref = { capa: e.capa, handle: e.handle, ordinal: e.ordinal, linea: e.linea };
    const nombre = `${e.capa}#${e.handle || e.ordinal}`;
    const falla = (cod, msg) => add('error', cod, `${nombre}: ${msg}`, ref);
    if (e.tipo === 'POLYLINE' && (e.flags & (8 | 16 | 64))) return falla('POLILINEA_3D', 'polilínea 3D o malla, no soportada.');
    if (e.vertices.some((v) => !fin(v.x) || !fin(v.y))) return falla('VERTICE_INVALIDO', 'vértice con coordenadas no numéricas.');
    if (e.vertices.some((v) => v.bulge)) return falla('ARCOS', 'contiene arcos (bulge); aproximarlos alteraría la medida. Explote los arcos en el CAD.');
    if (!e.cerrada) return falla('NO_CERRADA', 'la polilínea no está cerrada (flag 70 bit 1).');
    const orig = e.vertices.map((v) => [v.x, v.y]);
    const p = limpiar(orig.map(([x, y]) => [x * factor, y * factor]));
    if (p.length < 3) return falla('POCOS_VERTICES', 'menos de 3 vértices distintos.');
    const inter = autoIntersecta(p);
    if (inter) return falla('AUTOINTERSECCION', `los lados ${inter[0]} y ${inter[1]} se cruzan.`);
    const a = area(p);
    if (a < LIM.areaMin) return falla('AREA_NULA', `área ${a.toExponential(2)} m² por debajo del mínimo ${LIM.areaMin} m².`);
    let h = alturas[e.capa]; let fuenteAltura = null; let base = 0; let sinFuente = false;
    if (h && typeof h === 'object') { fuenteAltura = h.fuente || null; base = h.base || 0; h = h.altura; }
    else if (fin(h)) { fuenteAltura = 'indicada por el usuario (sin fuente documental)'; sinFuente = true; }
    if (!fin(h) && e.grosor) { h = e.grosor * factor; fuenteAltura = 'thickness (grupo 39) del DXF'; }
    if (!fin(h)) return falla('SIN_ALTURA', `la capa «${e.capa}» no tiene altura documentada; la pieza no se construye (no se inventan alturas).`);
    if (!(h > 0) || h > LIM.alturaMax) return falla('ALTURA_INVALIDA', `altura ${h} m fuera de (0, ${LIM.alturaMax}].`);
    if (!fin(base) || base < 0) return falla('BASE_INVALIDA', `base ${base} inválida.`);
    if (sinFuente || !fuenteAltura) add('warn', 'ALTURA_SIN_FUENTE', `${nombre}: altura sin fuente documentada.`, ref);
    const xs = p.map((v) => v[0]); const ys = p.map((v) => v[1]);
    maxDim = Math.max(maxDim, Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
    piezas.push({
      id: nombre, capa: e.capa, vertices: areaFirmada(p) < 0 ? p.slice().reverse() : p, alturaM: h, baseM: base,
      areaM2: a, perimetroM: perimetro(p), volumenM3: a * h,
      traza: { archivo, tipo: e.tipo, handle: e.handle, ordinal: e.ordinal, linea: e.linea, capa: e.capa,
        unidadOriginal: nombreUni, origenUnidad, factorAMetros: factor, verticesOriginales: orig,
        fuenteAltura, elevacionDXF: e.elevacion || 0 },
    });
  });
  if (piezas.length && (maxDim > LIM.dimSospechosaMax || maxDim < LIM.dimSospechosaMin)) {
    add('warn', 'UNIDAD_SOSPECHOSA', `Dimensión máxima ${maxDim.toFixed(3)} m con unidad «${nombreUni}»: verifique la unidad.`);
  }
  return resultado(archivo, nombreUni, factor, piezas, val, dxf, opciones);
}
function resultado(archivo, unidad, factor, piezas, validaciones, dxf, opciones) {
  const errores = validaciones.filter((v) => v.nivel === 'error').length;
  return {
    archivo, unidad, factorAMetros: factor, fuente: opciones.fuente || null, sintetico: !!opciones.sintetico,
    comentariosDXF: dxf.comentarios, piezas, validaciones,
    resumen: { piezas: piezas.length, errores, avisos: validaciones.filter((v) => v.nivel === 'warn').length,
      areaTotalM2: piezas.reduce((s, p) => s + p.areaM2, 0), volumenTotalM3: piezas.reduce((s, p) => s + p.volumenM3, 0) },
  };
}

// Malla de un prisma extruido: posiciones en Three (x, y=vertical, z=-planoY), triángulos antihorarios hacia fuera.
export function mallaPieza(pieza) {
  const p = pieza.vertices; const n = p.length; const y0 = pieza.baseM; const y1 = pieza.baseM + pieza.alturaM;
  const pos = []; const ind = []; const tris = triangular(p);
  const V = (i, y) => [p[i][0], y, -p[i][1]];
  for (let i = 0; i < n; i++) pos.push(...V(i, y1));        // tapa superior 0..n-1
  for (let i = 0; i < n; i++) pos.push(...V(i, y0));        // tapa inferior n..2n-1
  // Vista desde +Y, el plano (x,y)->(x,-z) conserva el sentido antihorario: tapa superior (a,b,c), inferior invertida.
  for (const [a, b, c] of tris) { ind.push(a, b, c); ind.push(n + a, n + c, n + b); }
  for (let i = 0; i < n; i++) { const j = (i + 1) % n; ind.push(i, n + j, j); ind.push(i, n + i, n + j); }
  return { posiciones: pos, indices: ind };
}

/* ---------------- modelo documentado: datos.json ---------------- */
// Formato: {titulo, fuente, alcance, piezas:[{nombre,x,y,z,ancho,alto,fondo}]} metros, centro del prisma, y vertical.
export function validarDatos(d) {
  const val = []; const piezas = [];
  const add = (nivel, codigo, mensaje) => val.push({ nivel, codigo, mensaje });
  if (!d || typeof d !== 'object' || Array.isArray(d)) { add('error', 'FORMATO', 'datos.json debe ser un objeto.'); return { ok: false, validaciones: val, piezas }; }
  for (const k of ['titulo', 'fuente', 'alcance']) if (typeof d[k] !== 'string' || !d[k].trim()) add('error', 'FALTA_' + k.toUpperCase(), `Falta «${k}» (texto): sin fuente y alcance no se muestra como modelo documentado.`);
  if (!Array.isArray(d.piezas) || !d.piezas.length) add('error', 'SIN_PIEZAS', '«piezas» debe ser una lista no vacía.');
  else {
    d.piezas.forEach((q, i) => {
      const nombre = q && typeof q.nombre === 'string' && q.nombre.trim() ? q.nombre : `pieza ${i + 1}`;
      let bien = q && typeof q === 'object';
      for (const k of ['x', 'y', 'z']) if (!bien || !fin(q[k])) { add('error', 'CENTRO_INVALIDO', `${nombre}: «${k}» debe ser un número.`); bien = false; }
      for (const k of ['ancho', 'alto', 'fondo']) if (!bien || !fin(q[k]) || !(q[k] > 0)) { add('error', 'DIMENSION_INVALIDA', `${nombre}: «${k}» debe ser un número > 0 (m).`); bien = false; }
      if (bien && (q.ancho > 5000 || q.alto > 1000 || q.fondo > 5000)) add('warn', 'DIMENSION_SOSPECHOSA', `${nombre}: dimensión muy grande; verifique que esté en metros.`);
      if (bien) piezas.push({ nombre, x: q.x, y: q.y, z: q.z, ancho: q.ancho, alto: q.alto, fondo: q.fondo, volumenM3: q.ancho * q.alto * q.fondo });
    });
  }
  const errores = val.filter((v) => v.nivel === 'error').length;
  return { ok: errores === 0, titulo: d.titulo, fuente: d.fuente, alcance: d.alcance, validaciones: val, piezas: errores ? [] : piezas };
}
