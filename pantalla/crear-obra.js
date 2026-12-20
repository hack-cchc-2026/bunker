// Crear una obra con sus planos: el servidor saca los muros y lee los textos; la persona corrige y la obra se levanta en 3D.
// Nada queda en el servidor: la obra se guarda en este navegador. Lo que viene del plano entra siempre con textContent.
import {crearEscena} from './crear-obra-escena.js';
import {fecha, unir} from './crear-obra-programa.js';
const $ = s => document.querySelector(s), GUARDA = 'bunker-mis-obras', TOPE = 10 * 1024 * 1024, MAX_PLANOS = 8, MAX_PISOS = 60, SUPUESTO = 20;
const nodo = (tag, texto, mas = {}) => Object.assign(document.createElement(tag), texto === undefined ? {} : {textContent: texto}, mas);
const num = (x, d = 0) => x.toLocaleString('es-CL', {maximumFractionDigits: d, useGrouping: 'always'});
const QUIETO = matchMedia('(prefers-reduced-motion: reduce)');
let escena = null, plantas = [], programa = null, leyendo = false, actual = null, unido = null, anda = 0;
try { escena = crearEscena($('#lienzo')); } catch { $('#dice-maquina').textContent = 'Este navegador no puede mostrar 3D'; }

const error = t => { $('#error').hidden = !t; $('#error').textContent = t; }, estado = t => { $('#estado').textContent = t; };
const pisosDe = ps => ps.reduce((s, p) => s + p.pisos, 0), positivo = (x, a, b) => Number.isFinite(x) && x >= a && x <= b;

// La máquina: gira lento mientras espera y se acelera cuando de verdad está leyendo. El texto dice qué archivo va.
const maquina = t => { document.body.classList.toggle('procesando', Boolean(t)); $('#dice-maquina').textContent = t || 'Aquí aparece tu obra'; };
const espera = ms => new Promise(ok => setTimeout(ok, QUIETO.matches ? 0 : ms));

function pintar(o, anima) {
  const pisos = pisosDe(o.plantas), porPiso = o.plantas.map(p => p.planta.area * o.ancho ** 2), total = o.plantas.reduce((s, p, i) => s + porPiso[i] * p.pisos, 0);
  document.body.classList.add('hay-obra'); $('#vacio').hidden = true; escena?.mostrar(o.plantas, o.ancho, o.alto, anima);
  $('#medidas').hidden = false; $('#medidas').replaceChildren(...[['Pisos', num(pisos)], ['Superficie aproximada', `${num(total)} m²`], ['Altura', `${num(pisos * o.alto, 1)} m`]].map(([a, b]) => { const d = nodo('div'); d.append(nodo('dt', a), nodo('dd', b)); return d; }));
  $('#lienzo').setAttribute('aria-label', `${o.nombre || 'Tu obra'} en 3D: ${pisos} ${pisos === 1 ? 'piso' : 'pisos'}. Gira con las flechas y acerca con + y -`);
  Object.assign($('#hasta'), {max: pisos, value: pisos}); $('#corte output').textContent = pisos; mostrarPrograma(o, anima);
}
// ---- La obra en el tiempo, según la carta Gantt ----
function irA(t) {
  $('#cuando').value = t; $('#dia').textContent = fecha(Math.min(t, unido.fin - 1)); const pisos = unido.en(t); escena?.avanzar(pisos);
  $('#raya').style.left = `${(t - unido.inicio) / (unido.fin - unido.inicio) * 100}%`; $('#listos').textContent = t >= unido.fin ? 'Obra terminada' : `${pisos.filter(p => p.gruesa >= 1).length} de ${pisos.length} pisos con obra gruesa lista`;
}
function parar() { cancelAnimationFrame(anda); anda = 0; $('#andar').textContent = 'Reproducir'; }
function andar() {
  if (anda) return parar();
  const {inicio, fin} = unido, desde = Number($('#cuando').value) >= fin ? inicio : Number($('#cuando').value), dura = 11000 * (fin - desde) / (fin - inicio); let t0;
  $('#andar').textContent = 'Pausar';
  const paso = t => { t0 ??= t; const p = Math.min(1, (t - t0) / dura); irA(desde + (fin - desde) * p); if (p < 1) anda = requestAnimationFrame(paso); else parar(); };
  anda = requestAnimationFrame(paso);
}
function mostrarPrograma(o, anima) {
  parar(); unido = o.programa ? unir(o.programa.partidas, pisosDe(o.plantas)) : null; $('#tiempo').hidden = !unido; $('#corte').hidden = Boolean(unido) || pisosDe(o.plantas) < 2 || !escena;
  if (!unido) return;
  const {inicio, fin, partidas} = unido, pct = t => `${(t - inicio) / (fin - inicio) * 100}%`;
  Object.assign($('#cuando'), {min: inicio, max: fin}); $('#termino').textContent = `Termina el ${fecha(fin - 1)}`; $('#supone').hidden = !unido.supone;
  $('#barras-gantt').replaceChildren(...partidas.map(p => { const f = nodo('li'), c = nodo('i'), b = nodo('b', undefined, {className: p.etapa}); b.style.left = pct(p.a); b.style.width = `${(p.b - p.a) / (fin - inicio) * 100}%`; c.append(b); f.title = `${p.nombre}: del ${fecha(p.a)} al ${fecha(p.b - 1)}`; f.append(nodo('span', p.nombre), c); return f; }));
  if (anima && !QUIETO.matches) { irA(inicio); andar(); } else irA(fin);
}
$('#andar').onclick = andar; $('#cuando').oninput = e => { parar(); irA(Number(e.target.value)); };
$('#hasta').oninput = e => { $('#corte output').textContent = e.target.value; escena.cortar(Number(e.target.value)); };

const delFormulario = () => ({nombre: $('#nombre').value.trim(), ancho: $('#ancho').valueAsNumber, alto: $('#alto').valueAsNumber, plantas, programa});
function alCambiar(anima = false) {
  const o = delFormulario(), n = pisosDe(plantas), bien = plantas.every(p => Number.isInteger(p.pisos) && p.pisos > 0) && n <= MAX_PISOS && positivo(o.ancho, 2, 400) && positivo(o.alto, 2, 8);
  error(n > MAX_PISOS ? `Bunker muestra hasta ${MAX_PISOS} pisos.` : ''); if (bien) pintar(o, anima); return bien;
}
function filas() {
  $('#laminas').replaceChildren($('#laminas legend'), ...plantas.map((p, i) => {
    const f = nodo('label', undefined, {className: 'lamina'}), n = nodo('input', undefined, {type: 'number', min: 1, max: MAX_PISOS, step: 1, value: p.pisos, required: true});
    n.oninput = () => { p.pisos = n.valueAsNumber; alCambiar(); }; f.append(nodo('span', plantas.length > 1 ? `${i + 1}. ${p.archivo}` : p.archivo), n); return f;
  }));
}

async function leer(f) {
  const r = await fetch('/v1/planos', {method: 'POST', body: f, signal: AbortSignal.timeout(100_000), headers: {'X-Bunker-Pantalla': '1', 'Content-Type': 'application/octet-stream', 'X-Bunker-Nombre': encodeURIComponent([...f.name].slice(-80).join(''))}});
  const x = await r.json().catch(() => ({})); if (!r.ok) throw new Error(typeof x.detail === 'string' ? x.detail : r.status === 401 ? 'Tu sesión terminó. Vuelve a ingresar' : 'No pude leer el plano. Intenta de nuevo'); return x;
}
async function subir(archivos) {
  if (leyendo || !archivos.length) return;
  leyendo = true; error(''); $('#creada').hidden = true; $('#planos').disabled = $('#ejemplo').disabled = true; const nuevas = [], fallas = [];
  if (archivos.length > MAX_PLANOS) fallas.push(`Leí los primeros ${MAX_PLANOS} planos.`);
  let carta = null;
  for (const [i, f] of archivos.slice(0, MAX_PLANOS).entries()) {
    estado(`Leyendo ${archivos.length > 1 ? `${i + 1} de ${Math.min(archivos.length, MAX_PLANOS)}: ` : ''}${f.name}…`);
    maquina(`Procesando ${f.name}`); const visible = espera(1400);   // que alcance a verse trabajar
    try {
      if (f.size > TOPE) throw new Error('pasa de 10 MB');
      const {nombre, laminas, programa: g} = await leer(f);
      if (g) { carta = g; continue; }
      for (const l of laminas) { const a = laminas.length > 1 ? `${nombre}, página ${l.pagina}` : nombre; l.planta ? nuevas.push({...l, archivo: a, pisos: l.pisos ?? 1}) : fallas.push(`${a}: ${l.motivo}.`); }
    } catch (e) { fallas.push(`${f.name}: ${(e.name === 'TimeoutError' ? 'tardó mucho. Intenta de nuevo' : e instanceof TypeError ? 'no pude leerlo. Revisa la conexión' : e.message).replace(/\.$/, '')}.`); }
    await visible;
  }
  leyendo = false; maquina(''); $('#planos').disabled = $('#ejemplo').disabled = false; estado('');
  const primera = !plantas.length; plantas = [...plantas, ...nuevas].slice(0, MAX_PLANOS); programa = carta ?? programa;
  if (!plantas.length) { if (programa) fallas.push('Leí la carta Gantt. Ahora sube un plano de planta para levantar la obra.'); return error(fallas.join(' ')); }
  if (!nuevas.length && !carta) return error(fallas.join(' '));
  if (primera) {
    const de = k => plantas.find(x => x[k])?.[k], ancho = de('ancho_m'), recintos = [...new Set(plantas.flatMap(x => x.recintos))];
    actual = null; $('#nombre').value = de('nombre') ?? (programa?.obra || 'Mi obra'); $('#ancho').value = ancho ?? SUPUESTO; $('#alto').value = 2.5;
    $('#origen').textContent = [ancho ? `El ancho de ${num(ancho, 2)} m sale del plano.` : `No encontré el ancho en el plano: supuse ${SUPUESTO} m. Corrígelo.`, de('frase_pisos') ? `Los pisos salen de «${de('frase_pisos')}».` : 'El plano no dice cuántos pisos son: ponlos tú.', recintos.length && `Leí: ${recintos.slice(0, 8).join(', ').toLowerCase()}.`].filter(Boolean).join(' ');
    $('#subir').hidden = $('#intro').hidden = true; $('#datos').hidden = false;
  }
  $('#carta').textContent = programa ? `Fechas: ${programa.archivo}, ${programa.partidas.length} partidas.` : 'Sin carta Gantt. Agrégala para ver la obra en el tiempo.';
  filas(); if (alCambiar(true)) estado('Listo. Revisa los datos antes de crear la obra.'); if (fallas.length) error(fallas.join(' '));
}

const mias = () => { try { const x = JSON.parse(localStorage.getItem(GUARDA)); return Array.isArray(x) ? x : []; } catch { return []; } };
const guardar = xs => { try { localStorage.setItem(GUARDA, JSON.stringify(xs)); return true; } catch { return false; } };
function listar() {
  const xs = mias(); $('#mias').hidden = !xs.length;
  $('#mias ul').replaceChildren(...xs.map(o => {
    const li = nodo('li'), ver = nodo('button', `${o.nombre}, ${pisosDe(o.plantas)} ${pisosDe(o.plantas) === 1 ? 'piso' : 'pisos'}`, {type: 'button'}), fuera = nodo('button', 'Quitar', {type: 'button', ariaLabel: `Quitar ${o.nombre}`});
    ver.onclick = () => { reiniciar(); pintar(o, true); creada(o); }; fuera.onclick = () => { guardar(mias().filter(x => x.id !== o.id)); if (actual === o.id) reiniciar(); listar(); }; li.append(ver, fuera); return li;
  }));
}
function creada(o) { const n = pisosDe(o.plantas); actual = o.id; $('#creada').hidden = false; $('#creada h2').textContent = o.nombre; $('#simula').href = `obra3d.html?describe=${encodeURIComponent(n < 3 ? 'casas' : `edificio de ${n} pisos`)}`; }
function reiniciar() {
  parar(); plantas = []; programa = unido = null; $('#tiempo').hidden = true; actual = null; error(''); estado(''); $('#datos').hidden = $('#creada').hidden = $('#medidas').hidden = $('#corte').hidden = true; $('#subir').hidden = $('#intro').hidden = $('#vacio').hidden = false;
  document.body.classList.remove('hay-obra'); escena?.limpiar(); $('#lienzo').setAttribute('aria-label', 'Todavía no hay una obra');
}
$('#datos').oninput = e => { if (['ancho', 'alto'].includes(e.target.id)) alCambiar(); };
$('#datos').onsubmit = e => {
  e.preventDefault(); if (!alCambiar()) return;
  const o = {...delFormulario(), id: Date.now(), plantas: plantas.map(({planta, pisos, archivo}) => ({planta, pisos, archivo}))};
  if (!guardar([o, ...mias()].slice(0, 12))) return error('No pude guardarla: este navegador no tiene espacio. Quita una obra anterior.');
  $('#datos').hidden = true; $('#subir').hidden = false; estado(''); creada(o); listar(); $('#creada').focus();
};
// La IA dice la forma y la obra se abre en el 3D, con las cifras de ejemplo de un edificio de ese alto. Va como enlace: dentro de la aplicación, el menú la sigue.
$('#contar').onsubmit = async e => { e.preventDefault(); const frase = $('#cuenta').value.trim(); if (!frase || document.body.classList.contains('procesando')) return; if (!document.body.classList.contains('hay-obra')) { maquina('Tu idea entra a la máquina'); await espera(1600); maquina(''); } const a = nodo('a', undefined, {href: `obra3d.html?describe=${encodeURIComponent(frase)}`, hidden: true}); document.body.append(a); a.click(); a.remove(); };
$('#otra').onclick = reiniciar; $('#mas').onclick = () => $('#planos').click();
$('#planos').onchange = e => { const fs = [...e.target.files]; e.target.value = ''; subir(fs); };
$('#ejemplo').onclick = async () => {
  try { subir(await Promise.all([['plano-ejemplo.png', 'Plano de ejemplo.png'], ['gantt-ejemplo.xlsx', 'Carta Gantt de ejemplo.xlsx']].map(async ([u, n]) => { const r = await fetch(u); if (!r.ok) throw new Error(); return new File([await r.blob()], n); }))); }
  catch { error('No pude abrir el ejemplo. Intenta de nuevo.'); }
};
let adentro = 0; const trae = e => e.dataTransfer?.types.includes('Files'), soltando = si => { if (!si) adentro = 0; document.body.classList.toggle('soltando', si); };
addEventListener('dragenter', e => { if (trae(e)) { e.preventDefault(); adentro++; soltando(true); } }); addEventListener('dragover', e => { if (trae(e)) e.preventDefault(); });
addEventListener('dragleave', e => { if (trae(e) && --adentro <= 0) soltando(false); });
addEventListener('drop', e => { if (!trae(e)) return; e.preventDefault(); soltando(false); subir([...e.dataTransfer.files]); });
listar();
