// Lo que se ve detrás de la conversación: tus obras de noche. Las luces cuentan la caja; no calcula nada, lee lo que gerente.js ya puso en la página.
import * as T from './obra3d/three.module.min.js';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const quieto = matchMedia('(prefers-reduced-motion: reduce)'), angosta = matchMedia('(max-width:980px)');
const C = {menta: new T.Color('#7ff5d2'), tibio: new T.Color('#ffe2b0'), sodio: new T.Color('#ff7a2b'), rojo: new T.Color('#ff5136'), amarillo: new T.Color('#ffc93f'), gris: new T.Color('#7c938e'), nada: new T.Color('#0a1719')};

// --- Las seis obras para simular: un dibujo y un nombre corto. La frase completa sigue siendo la que se le dice a Alba. ---
const TIPOS = {
  edificio: ['20 pisos', 'M12 28V3h14v25M8 28h24M16 8h6M16 13h6M16 18h6M16 23h6'],
  casas: ['40 casas', 'M3 28V17l7-6 7 6v11zM21 28V17l7-6 7 6v11zM8 28v-6h4v6M26 28v-6h4v6'],
  puente: ['Puente', 'M2 20h34M10 28V5M28 28V5M10 6Q19 24 28 6M10 6L2 18M28 6l8 12'],
  hospital: ['Hospital', 'M5 28V9h28v19zM19 13v10M14 18h10M12 9V4h14v5'],
  colegio: ['Colegio', 'M3 28V15h32v13zM13 15l6-6 6 6M19 9V3h6M16 28v-7h6v7M8 20h3M27 20h3'],
  galpon: ['Galpón', 'M3 28V14L19 5l16 9v14zM11 28V18h16v10M11 23h16'],
};
const tipoDe = t => /puente/i.test(t) ? 'puente' : /hospital|cl[ií]nica/i.test(t) ? 'hospital' : /colegio|escuela/i.test(t) ? 'colegio' : /galp[oó]n/i.test(t) ? 'galpon' : /casa/i.test(t) ? 'casas' : 'edificio';
let mirado = null, elegido = null, desdeCero = 0;   // el que se toca se arma desde cero y se queda; pasar el mouse solo lo adelanta si no hay otro elegido
const botones = $$('#simular button');
function elegir(tipo) {
  elegido = tipo; desdeCero++;
  for (const b of botones) b.setAttribute('aria-pressed', String(tipoDe(b.dataset.decir) === tipo));
  volver.hidden = !tipo;
}
const volver = Object.assign(document.createElement('button'), {type: 'button', id: 'volver', textContent: 'Volver a mis obras', hidden: true, onclick: () => elegir(null)});
$('#lugar').append(volver);
for (const b of botones) {
  const tipo = tipoDe(b.dataset.decir), [nombre, dibujo] = TIPOS[tipo];
  b.setAttribute('aria-label', b.dataset.decir); b.title = b.dataset.decir;
  b.innerHTML = `<svg viewBox="0 0 38 30" aria-hidden="true"><path d="${dibujo}"/></svg><span>${nombre}</span>`;
  for (const e of ['pointerenter', 'focus']) b.addEventListener(e, () => { mirado = tipo; });
  b.disabled = false; b.setAttribute('aria-pressed', 'false'); b.addEventListener('click', () => elegir(tipo));
  for (const e of ['pointerleave', 'blur']) b.addEventListener(e, () => { mirado = null; });
}

// --- La cifra que falta sube hasta su valor. Al final queda el texto original, tal cual. ---
let yaCargo = false;
// Al volver del 3D se vuelve a esta pantalla.
document.addEventListener('click', e => { if (e.target.closest('a[href^="obra3d"]')) try { sessionStorage.setItem('bunker-desde', 'alba-nueva.html'); } catch { /* sin memoria, vuelve a la otra */ } });
function contar(el) {
  const original = el.innerHTML, m = el.textContent.match(/^(.*?\$)([\d.]+,\d)(.*)$/s);
  if (!m || quieto.matches) return;
  const fin = Number(m[2].replace(/\./g, '').replace(',', '.')), t0 = performance.now();
  (function paso(t) {
    const k = Math.min(1, Math.max(0, (t - t0) / 1300));
    if (k === 1 || !el.isConnected) { el.innerHTML = original; return; }
    el.textContent = m[1] + (fin * (1 - (1 - k) ** 4)).toLocaleString('es-CL', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + m[3];
    requestAnimationFrame(paso);
  })(t0);
}

// --- Lo que Alba contesta entra palabra por palabra. El texto es el mismo. ---
const oidas = new Set();
function llego(art, nuevo) {
  const clave = art.querySelector('time')?.dateTime + art.querySelector('.dice')?.textContent;
  if (oidas.has(clave)) return;
  oidas.add(clave);
  if (!nuevo) return;
  let n = 0;
  if (!quieto.matches) {
    for (const p of art.querySelectorAll(':scope>p, .urgente>p:not(.cifra-grande)')) {
      const textos = [], ve = document.createTreeWalker(p, NodeFilter.SHOW_TEXT); while (ve.nextNode()) textos.push(ve.currentNode);
      for (const x of textos) {
        const f = document.createDocumentFragment();
        for (const t of x.data.split(/(\s+)/)) { if (!t.trim()) { f.append(t); continue; } const s = document.createElement('span'); s.className = 'pal'; s.style.setProperty('--i', Math.min(n++, 60)); s.textContent = t; f.append(s); }
        x.replaceWith(f);
      }
    }
    art.style.setProperty('--tras', `${Math.min(n, 60) * 26 + 120}ms`); art.classList.add('entra');
  }
  if (voz.habla && !oyendo) decirEnVoz(art);   // con el micrófono abierto se oiría a sí misma
}

// --- Hablar con Alba. Escucha y lee en voz alta el navegador; lo escuchado va por la misma caja de texto. ---
const voz = {estado: null, nivel: 0, habla: false, meta: 0};
const Oido = window.SpeechRecognition ?? window.webkitSpeechRecognition, sintesis = window.speechSynthesis, grabada = new URLSearchParams(location.search).has('ejemplo');
const mic = Object.assign(document.createElement('button'), {type: 'button', id: 'mic'}), parlante = Object.assign(document.createElement('button'), {type: 'button', id: 'parlante'}), oido = Object.assign(document.createElement('p'), {id: 'oido'});
mic.setAttribute('aria-label', 'Hablarle a Alba'); mic.setAttribute('aria-pressed', 'false'); oido.setAttribute('role', 'status');
mic.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3"/></svg><span class="barras" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>';
const pintarParlante = () => { parlante.textContent = voz.habla ? 'Alba responde en voz alta' : 'Activar la voz de Alba'; parlante.setAttribute('aria-pressed', String(voz.habla)); };
$('.caja-texto .pri').before(mic); $('.caja-texto').before(oido); $('.limite').append(' ', parlante); pintarParlante();
parlante.hidden = !sintesis;
parlante.onclick = () => { voz.habla = !voz.habla; if (!voz.habla) callar(); pintarParlante(); };
const callar = () => { sintesis?.cancel(); if (voz.estado === 'habla') voz.estado = null; };
function decirEnVoz(art) {
  const texto = [...art.querySelectorAll('.cifra-grande, .dice, :scope>p:not(.dice), .urgente>p:not([class])')].map(p => p.textContent).join(' ').replace(/\u00a0/g, ' ').replace(/−?\$([\d.,]*\d)( millones)?/g, (_, n, m) => `${n}${m ? ' millones' : ''} de pesos`);
  if (!sintesis || !texto) return;
  callar();
  const u = new SpeechSynthesisUtterance(texto), es = sintesis.getVoices().filter(v => v.lang.startsWith('es'));
  u.voice = es.find(v => v.lang === 'es-CL') ?? es.find(v => /es-(419|MX|US)/.test(v.lang)) ?? es[0] ?? null; u.lang = u.voice?.lang ?? 'es-CL'; u.rate = 1.04;
  u.onstart = () => { voz.estado = 'habla'; }; u.onboundary = () => { voz.meta = .55 + Math.random() * .45; };
  u.onend = u.onerror = () => { if (voz.estado === 'habla') voz.estado = null; };
  sintesis.speak(u);
}
const FALLAS = {'not-allowed': 'El navegador tiene bloqueado el micrófono. Dale permiso y prueba de nuevo.', 'no-speech': 'No te escuché. Toca el micrófono y habla de nuevo.', 'audio-capture': 'No encuentro un micrófono conectado.', network: 'El reconocimiento de voz no tiene conexión. Escríbeme.', aborted: ''};
let oyendo = null, medidor = null;
async function medirVoz() {   // el volumen mueve las luces del edificio; si no se puede medir, se mueven igual
  try {
    const flujo = await navigator.mediaDevices.getUserMedia({audio: true}), ctx = new AudioContext(), an = ctx.createAnalyser(), xs = new Uint8Array(512);
    an.fftSize = 512; ctx.createMediaStreamSource(flujo).connect(an);
    const cerrar = () => { flujo.getTracks().forEach(t => t.stop()); ctx.close(); };
    if (!oyendo) return cerrar();
    medidor = {cerrar, leer: () => { an.getByteTimeDomainData(xs); let e = 0; for (const v of xs) e += ((v - 128) / 128) ** 2; return Math.min(1, Math.sqrt(e / xs.length) * 7); }};
  } catch { /* sin medidor */ }
}
mic.onclick = () => {
  if (oyendo) return oyendo.stop();
  callar();
  if (!isSecureContext) { oido.textContent = 'Para hablarle, abre esta página como localhost: el navegador no presta el micrófono en esta dirección. Mientras, escríbeme.'; return; }
  if (!Oido) { oido.textContent = 'Este navegador no reconoce voz. Usa Chrome o escríbeme.'; return; }
  const o = oyendo = new Oido(), caja = $('#texto'); let final = '', fallo = '';
  o.lang = 'es-CL'; o.interimResults = true;
  o.onresult = e => { const t = [...e.results].map(x => x[0].transcript).join('').trim(); oido.textContent = `«${t}»`; if (e.results[e.results.length - 1].isFinal) final = t; };
  o.onerror = e => { fallo = FALLAS[e.error] ?? 'No pude escucharte. Escríbeme.'; };
  o.onend = () => {
    oyendo = null; medidor?.cerrar(); medidor = null; voz.estado = null; mic.setAttribute('aria-pressed', 'false'); document.body.classList.remove('oyendo');
    if (!final) { oido.textContent = fallo; return; }
    if (grabada) { oido.textContent = `Te escuché: «${final}». Esta es la muestra grabada: aquí Alba no contesta.`; return; }
    voz.habla = Boolean(sintesis); pintarParlante();
    const previo = caja.value.trim(); caja.value = previo ? `${previo} ${final}` : final; caja.dispatchEvent(new Event('input'));
    // Si había algo escrito, o Alba espera un «Sí» para registrar una decisión, lo escuchado queda escrito y la persona lo envía.
    if (previo || $('#hilo .decision .botones')) { oido.textContent = 'Te escuché. Revisa lo escrito y toca Enviar.'; caja.focus(); return; }
    oido.textContent = ''; $('#escribir').requestSubmit();
  };
  mic.setAttribute('aria-pressed', 'true'); document.body.classList.add('oyendo'); oido.textContent = 'Te escucho…'; voz.estado = 'oye';
  try { o.start(); medirVoz(); } catch { fallo = 'No pude abrir el micrófono. Escríbeme.'; o.onend(); }
};
function moverVoz(t) {
  const meta = voz.estado === 'oye' ? medidor ? medidor.leer() : .35 + .25 * Math.sin(t * 7) * Math.sin(t * 2.3) : voz.estado === 'habla' ? voz.meta = Math.max(.25, voz.meta * .965) : 0;
  voz.nivel += (meta - voz.nivel) * .3;
  if (voz.estado || voz.nivel > .01) document.body.style.setProperty('--voz', voz.nivel.toFixed(2));
}

// --- La escena ---
const lienzo = $('#ciudad'), rotulos = $('#rotulos'), lugar = $('#lugar');
let dibujo = null;
try { dibujo = new T.WebGLRenderer({canvas: lienzo, antialias: true, powerPreference: 'high-performance'}); }
catch { lienzo.remove(); rotulos.remove(); document.body.classList.add('sin-3d'); }   // sin 3D, la página funciona igual
if (dibujo) ciudad();

function ciudad() {
  let semilla = 7; const azar = () => (semilla = (semilla * 16807) % 2147483647) / 2147483647;
  const escena = new T.Scene(), ojo = new T.PerspectiveCamera(30, 1, 1, 400);
  escena.background = new T.Color('#050c0f'); escena.fog = new T.Fog('#071316', 70, 190);
  escena.add(new T.HemisphereLight('#8fc8c6', '#0a1413', 1.1));
  const luna = new T.DirectionalLight('#b9e6ff', 1.5); luna.position.set(-30, 50, 25); escena.add(luna);
  const faro = new T.PointLight('#ff9a4a', 900, 70, 1.7); faro.position.set(14, 12, 20); escena.add(faro);
  const piso = new T.Mesh(new T.PlaneGeometry(500, 500), new T.MeshStandardMaterial({color: '#0b1a1b', roughness: 1})); piso.rotation.x = -Math.PI / 2; escena.add(piso);
  const reja = new T.GridHelper(260, 104, '#1c4541', '#12302e'); reja.position.y = .03; escena.add(reja);

  const halo = (() => {
    const c = Object.assign(document.createElement('canvas'), {width: 128, height: 128}), x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
    g.addColorStop(0, 'rgba(255,255,255,.55)'); g.addColorStop(.35, 'rgba(255,255,255,.16)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    return new T.CanvasTexture(c);
  })();
  const M = new T.Matrix4(), Q = new T.Quaternion(), UNO = new T.Vector3(1, 1, 1), ARRIBA = new T.Vector3(0, 1, 0), col = new T.Color();

  // La ciudad de fondo: volúmenes oscuros con pocas luces.
  {
    const n = 170, cajas = new T.InstancedMesh(new T.BoxGeometry(1, 1, 1), new T.MeshStandardMaterial({color: '#10282a', roughness: 1}), n), luces = [];
    for (let i = 0; i < n; i++) {
      const a = azar() * Math.PI * 1.25 - Math.PI * .12, r = 42 + azar() * 85, x = Math.cos(a) * r, z = -Math.sin(a) * r * .9 - 8, w = 4 + azar() * 6, h = 4 + azar() ** 2 * 30;
      cajas.setMatrixAt(i, M.compose(new T.Vector3(x, h / 2, z), Q.identity(), new T.Vector3(w, h, w)));
      for (let k = 0; k < 7; k++) luces.push([x + (azar() - .5) * w * .8, 1 + azar() * (h - 1.5), z + w / 2 + .05]);
    }
    const v = new T.InstancedMesh(new T.PlaneGeometry(.55, .4), new T.MeshBasicMaterial({color: '#d9a566', transparent: true, opacity: .5}), luces.length);
    luces.forEach((p, i) => v.setMatrixAt(i, M.makeTranslation(...p))); escena.add(cajas, v);
  }

  // Un edificio: losas, núcleo y una ventana por módulo. Cada ventana guarda su piso.
  function edificio({x, z, ancho, fondo, pisos, alto, giro = 0}) {
    const g = new T.Group(); g.position.set(x, 0, z); g.rotation.y = giro;
    const losas = new T.InstancedMesh(new T.BoxGeometry(ancho + .5, .22, fondo + .5), new T.MeshStandardMaterial({color: '#4d6866', roughness: .8}), pisos + 1);
    for (let i = 0; i <= pisos; i++) losas.setMatrixAt(i, M.makeTranslation(0, i * alto + .11, 0));
    const nucleo = new T.Mesh(new T.BoxGeometry(ancho - .3, pisos * alto, fondo - .3), new T.MeshStandardMaterial({color: '#0b1a1c', roughness: .6})); nucleo.position.y = pisos * alto / 2;
    const vs = [], paso = 1.25;
    for (let p = 0; p < pisos; p++) for (const [largo, rot, sal] of [[ancho, 0, fondo / 2], [ancho, Math.PI, fondo / 2], [fondo, Math.PI / 2, ancho / 2], [fondo, -Math.PI / 2, ancho / 2]]) {
      const n = Math.floor(largo / paso);
      for (let k = 0; k < n; k++) {
        const pos = new T.Vector3((k - (n - 1) / 2) * paso, (p + .55) * alto, sal + .02).applyAxisAngle(ARRIBA, rot);
        vs.push({m: new T.Matrix4().compose(pos, new T.Quaternion().setFromAxisAngle(ARRIBA, rot), UNO), piso: p, s: azar(), tibia: azar() < .3, c: new T.Color(C.nada)});
      }
    }
    const ventanas = new T.InstancedMesh(new T.PlaneGeometry(paso * .78, alto * .6), new T.MeshBasicMaterial({toneMapped: false}), vs.length);
    vs.forEach((v, i) => { ventanas.setMatrixAt(i, v.m); ventanas.setColorAt(i, v.c); });
    const brillo = new T.Sprite(new T.SpriteMaterial({map: halo, blending: T.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0, fog: false}));
    brillo.position.y = pisos * alto * .55; brillo.scale.set(ancho * 5, pisos * alto * 2.1, 1);
    g.add(losas, nucleo, ventanas, brillo); escena.add(g);
    return {g, vs, ventanas, brillo, pisos, alto, ancho, fondo, luz: null, tope: null, cambio: -9, foco: new T.Vector3(x, pisos * alto * .5, z)};
  }
  const E = {
    t3: edificio({x: 0, z: 0, ancho: 8.8, fondo: 7.6, pisos: 18, alto: 1.15, giro: -.5}),
    mall: edificio({x: 17, z: -9, ancho: 15, fondo: 10, pisos: 4, alto: 1.5, giro: -.35}),
    norte: edificio({x: -17, z: -12, ancho: 7.6, fondo: 7.6, pisos: 12, alto: 1.15, giro: -.65}),
  };
  // La grúa del T3: lo que todavía se está construyendo.
  const grua = new T.Group(); {
    const fierro = new T.MeshStandardMaterial({color: '#e8923a', roughness: .5, emissive: '#5a2a08'}), barra = (x, y, z, w, h, d, en = grua) => { const b = new T.Mesh(new T.BoxGeometry(w, h, d), fierro); b.position.set(x, y, z); en.add(b); };
    barra(0, 13.5, 0, .5, 27, .5); const pluma = new T.Group(); pluma.position.y = 26; barra(5.5, 0, 0, 17, .35, .35, pluma); barra(-3.2, -.6, 0, 1.6, 1.4, 1, pluma); barra(0, 1.3, 0, .35, 2.6, .35, pluma); barra(10, -3.2, 0, .07, 6.4, .07, pluma);
    grua.add(pluma); grua.pluma = pluma; grua.position.set(-7.4, 0, -4); escena.add(grua);
  }
  // La revisión de Alba: un plano de luz que recorre el edificio.
  const barrido = new T.Mesh(new T.BoxGeometry(11.5, .12, 10.5), new T.MeshBasicMaterial({color: '#7ff5d2', transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false})); barrido.rotation.y = -.5; escena.add(barrido);
  const corte = new T.LineSegments(new T.EdgesGeometry(new T.BoxGeometry(10.6, .02, 9.4)), new T.LineBasicMaterial({color: '#7ff5d2', transparent: true, opacity: 0})); corte.rotation.y = -.5; escena.add(corte);

  // Cada pregunta y cada respuesta dejan una onda en el piso.
  const ondas = Array.from({length: 4}, () => { const o = new T.Mesh(new T.RingGeometry(.94, 1, 96), new T.MeshBasicMaterial({transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide})); o.rotation.x = -Math.PI / 2; o.position.y = .08; o.desde = -9; escena.add(o); return o; });
  const onda = color => { const o = ondas.reduce((a, b) => a.desde < b.desde ? a : b); o.desde = reloj; o.material.color.set(color); };

  // Polvo de obra en el aire.
  const polvo = new T.Points(new T.BufferGeometry().setAttribute('position', new T.BufferAttribute(new Float32Array(260 * 3).map((_, i) => i % 3 === 1 ? azar() * 34 : (azar() - .5) * 70), 3)), new T.PointsMaterial({color: '#ffc58a', size: .13, transparent: true, opacity: .5, depthWrite: false})); escena.add(polvo);

  // Las obras que se pueden simular, como maqueta de luz.
  const trazo = new T.LineBasicMaterial({color: '#7ff5d2', transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false}), vidrio = new T.MeshBasicMaterial({color: '#37d6ab', transparent: true, opacity: 0, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide});
  const pieza = (g, geo, x, y, z) => { const l = new T.LineSegments(new T.EdgesGeometry(geo), trazo), m = new T.Mesh(geo, vidrio); l.position.set(x, y, z); m.position.copy(l.position); g.add(l, m); g.userData.piezas.push({y, o: y * 4 + x * .5 + z * .2, cosas: [l, m]}); return l; };
  const caja = (g, x, y, z, w, h, d) => pieza(g, new T.BoxGeometry(w, h, d), x, y + h / 2, z);
  const techo = (g, x, y, z, w, h, d) => { const s = new T.Shape([new T.Vector2(-w / 2, 0), new T.Vector2(w / 2, 0), new T.Vector2(0, h)]), geo = new T.ExtrudeGeometry(s, {depth: d, bevelEnabled: false}); geo.translate(0, 0, -d / 2); pieza(g, geo, x, y, z); };
  const hace = {
    edificio: g => { for (let i = 0; i < 20; i++) caja(g, 0, i * 1.05, 0, 8, .95, 7); },
    casas: g => { for (let i = 0; i < 8; i++) for (let k = 0; k < 5; k++) { const x = (i - 3.5) * 3, z = (k - 2) * 3.6; caja(g, x, 0, z, 2, 1.5, 2.2); techo(g, x, 1.5, z, 2.3, 1.1, 2.4); } },
    puente: g => { caja(g, 0, 5, 0, 30, .7, 4); for (const x of [-8, 8]) { for (const z of [-1.9, 1.9]) { caja(g, x, 0, z, .8, 15, .6); for (let i = 1; i <= 5; i++) for (const s of [-1, 1]) { const l = new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(x, 15, z), new T.Vector3(x + s * i * 1.55, 5.7, z)]), trazo); l.position.set(0, 0, 0); g.add(l); g.userData.piezas.push({y: 0, o: 70 + i * 2, cosas: [l]}); } } } for (const x of [-14, 14]) caja(g, x, 0, 0, 1, 5, 3.4); },
    hospital: g => { for (let i = 0; i < 6; i++) caja(g, 0, i * 1.6, -1, 13, 1.5, 6); for (let i = 0; i < 3; i++) caja(g, 4, i * 1.6, 5, 6, 1.5, 6); caja(g, 0, 10.2, -1, 1.2, 4, 1); caja(g, 0, 11.6, -1, 4, 1.2, 1); },
    colegio: g => { for (const y of [0, 1.7]) { caja(g, 0, y, -5, 18, 1.6, 4); caja(g, -7, y, 2, 4, 1.6, 10); caja(g, 7, y, 2, 4, 1.6, 10); } techo(g, 0, 3.4, -5, 18, 2, 4); caja(g, 0, 0, 2, .15, 6, .15); },
    galpon: g => { caja(g, 0, 0, 0, 14, 5, 18); techo(g, 0, 5, 0, 14, 3, 18); for (let i = -2; i <= 2; i++) caja(g, 0, 0, i * 3.6, 14, 5, .1); },
  };
  const maquetas = Object.fromEntries(Object.entries(hace).map(([k, f]) => { const g = new T.Group(); g.userData.piezas = []; f(g); g.userData.piezas.sort((a, b) => a.o - b.o); g.visible = false; g.rotation.y = -.5; escena.add(g); return [k, g]; }));
  let maqueta = null, sube = 0, armado = 0, vuelta = 0;

  // --- Lo que dice la página ---
  const etiqueta = clase => { const p = document.createElement('p'); p.className = clase; rotulos.append(p); return p; };
  const nombres = Object.fromEntries(Object.keys(E).map(k => [k, etiqueta('nombre')])), dTope = etiqueta('dia tope'), dPago = etiqueta('dia pago');
  let pensando = false, pedida = null, grave = 't3', acerca = 0, reloj = 0;
  const cual = li => { const t = li.querySelector('b').textContent; return /mall/i.test(t) ? 'mall' : /norte/i.test(t) ? 'norte' : 't3'; };
  function leer() {
    const filas = $$('#obras li'), arts = $$('#hilo article.alba:not(.pensando)'), ultimo = arts.at(-1);
    const con = arts.findLast(a => a.querySelector('.aguante')), m = con?.querySelector('.aguante').getAttribute('aria-label').match(/día (\d+)\D+día (\d+)/);
    const decidido = con && arts.slice(arts.indexOf(con) + 1).some(a => a.querySelector('.t-borradores'));
    for (const k in E) E[k].g.visible = !filas.length || filas.some(li => cual(li) === k);
    for (const li of filas) {
      const k = cual(li), e = E[k], luz = li.dataset.luz, tope = !decidido && m && luz === 'rojo' && con.textContent.includes(li.querySelector('b').textContent) ? [Number(m[1]), Number(m[2])] : null;
      if (e.luz !== luz || String(e.tope) !== String(tope)) { if (e.luz && luz === 'rojo' && e.luz !== luz) elegir(null); e.luz = luz; e.tope = tope; e.cambio = reloj; }
      nombres[k].textContent = li.querySelector('b').textContent;
    }
    const peor = filas.length ? cual(filas[0]) : 't3'; grave = peor;
    if (E.t3.tope) { dTope.innerHTML = `<b>Día ${E.t3.tope[0]}</b> se acaba la caja`; dPago.innerHTML = `<b>Día ${E.t3.tope[1]}</b> llega el pago`; }
    const antesPensaba = pensando;
    pensando = Boolean($('#hilo :is(.pensando,.archivo[aria-busy])')) || Boolean($('#correo [aria-disabled]'));
    if (pensando && !antesPensaba) { onda(0x7ff5d2); } else if (antesPensaba && !pensando) onda(E[grave].luz === 'rojo' ? 0xff7a2b : 0x7ff5d2);
    const sim = ultimo?.querySelector('.t-simulacion a:not(details a)') ?? (ultimo?.querySelector('.t-simulacion')?.tagName === 'DIV' ? ultimo.querySelector('a[href*="describe"]') : null);
    pedida = sim && !pensando ? tipoDe(decodeURIComponent(sim.getAttribute('href'))) : null;
    const cifra = ultimo?.querySelector('.cifra-grande .monto-aviso');
    if (cifra && !cifra.contada) { cifra.contada = true; if (yaCargo) contar(cifra); }
    if (ultimo) llego(ultimo, yaCargo);
    if ($('#hilo').dataset.firma !== undefined) yaCargo = true;
    if (quieto.matches) pintar(reloj += 5);
  }
  for (const s of ['#obras', '#hilo']) new MutationObserver(leer).observe($(s), {subtree: true, childList: true});   // no todo #gerente: en el celular la escena vive adentro y se vigilaría a sí misma new MutationObserver(leer).observe($('#correo'), {childList: true});

  // --- Tamaño: la obra principal queda en el centro de su hueco, no de la pantalla ---
  let W = 1, H = 1, cx = 0, cy = 0, paso = .016;
  function medir() {
    const chico = angosta.matches, caja = chico ? lugar : document.body;
    if (lienzo.parentElement !== caja) { caja.prepend(lienzo, rotulos); }
    const w = chico ? lugar.clientWidth : innerWidth, h = chico ? lugar.clientHeight : innerHeight, r = lugar.getBoundingClientRect();
    if (w !== W || h !== H) { W = w; H = h; dibujo.setPixelRatio(Math.min(devicePixelRatio, 1.6)); dibujo.setSize(w, h, false); ojo.aspect = w / h; }
    const x = chico ? w / 2 : r.left + r.width * (sube > .5 ? .56 : .5), y = chico ? h * .5 : r.top + r.height * .54, k = reloj ? .08 : 1;
    cx += (x - cx) * k; cy += (y - cy) * k;
    ojo.setViewOffset(W, H, W / 2 - cx, H / 2 - cy, W, H);
    return chico ? h : Math.max(150, r.height);
  }

  const mouse = {x: 0, y: 0}, mira = {x: 0, y: 0}; addEventListener('pointermove', e => { mouse.x = e.clientX / innerWidth - .5; mouse.y = e.clientY / innerHeight - .5; }, {passive: true});
  const base = {rojo: C.rojo, amarillo: C.amarillo, verde: C.menta, sin_revisar: C.gris}, p3 = new T.Vector3();
  let tituloAbajo = 0;
  const poner = (el, x, y, z, si, g) => {
    p3.set(x, y, z); if (g) g.localToWorld(p3); p3.project(ojo);
    const a = (p3.x + 1) / 2 * W, b = (1 - p3.y) / 2 * H, borde = angosta.matches ? W : innerWidth * .46;
    el.classList.toggle('si', si && (el.classList.contains('dia') || b > tituloAbajo) && a > 4 && a < borde && el.textContent !== ''); el.style.transform = `translate(${Math.min(a, borde - el.offsetWidth).toFixed(1)}px,${b.toFixed(1)}px) translate(0,-50%)`;
  };

  function pintar(t) {
    moverVoz(t);
    tituloAbajo = angosta.matches ? 0 : ($('#titular')?.getBoundingClientRect().bottom ?? 0) + 6;
    const hueco = medir(), tipo = elegido ?? mirado ?? pedida;
    if (tipo !== maqueta && sube < .02) { for (const k in maquetas) maquetas[k].visible = k === tipo; maqueta = tipo; armado = 0; }
    if (vuelta !== desdeCero) { vuelta = desdeCero; armado = 0; if (tipo) { for (const k in maquetas) maquetas[k].visible = k === tipo; maqueta = tipo; } onda(0x7ff5d2); }
    sube += ((tipo && tipo === maqueta ? 1 : 0) - sube) * (quieto.matches ? 1 : .11);
    if (maqueta) {   // se arma pieza por pieza, de abajo hacia arriba: cada una cae en su lugar
      const g = maquetas[maqueta], ps = g.userData.piezas; armado = quieto.matches ? 1 : Math.min(1, armado + paso / 2.6);
      ps.forEach((q, i) => { const k = Math.min(1, Math.max(0, (armado * 1.28 - i / ps.length) / .28)), s = 1 - (1 - k) ** 3; for (const c of q.cosas) { c.visible = k > 0; c.position.y = q.y + (1 - s) * 9; } });
      g.scale.y = tipo === maqueta ? 1 : Math.max(.001, sube); g.position.set(0, .05, 0); g.rotation.y = -.45 + (quieto.matches ? 0 : Math.sin(t * .22) * .45);   // se balancea: nunca queda de canto
    }
    trazo.opacity = (.75 + voz.nivel * .25) * sube; vidrio.opacity = (.05 + .1 * (1 - armado)) * sube;

    for (const k in E) {
      const e = E[k], v = k === 't3' && sube > .5 ? false : !!e.luz; e.g.visible = k !== 't3' || sube < .5;
      const desde = t - e.cambio, color = base[e.luz] ?? C.gris, corta = e.tope ? e.tope[0] / e.tope[1] * e.pisos : 99, apaga = 1 - sube * .75;
      e.vs.forEach((w, i) => {
        if (!v || w.s > .8) col.copy(C.nada);
        else {
          const arriba = w.piso >= corta;
          if (e.tope) col.copy(arriba ? C.sodio : w.tibia ? C.tibio : C.menta); else col.copy(w.tibia ? C.tibio : color);
          let f = .62 + .38 * w.s;
          if (arriba) f *= quieto.matches ? 1 : .55 + .45 * Math.sin(t * 2.6 - w.piso * .7) + (Math.sin(t * 17 + w.s * 90) > .93 ? .5 : 0);
          if (desde < w.piso / e.pisos * 1.6) f = .05;                                  // al cambiar, se enciende piso a piso
          else if (desde < w.piso / e.pisos * 1.6 + .25) f = 1.7;
          if (voz.estado && k === grave) f *= w.piso / e.pisos < voz.nivel ? 1.5 : .22;
          else if (pensando && k === grave) f *= .35 + 1.5 * Math.max(0, 1 - Math.abs(w.piso * e.alto - barrido.position.y) / 2.4);
          col.multiplyScalar(Math.max(0, f) * apaga);
        }
        w.c.lerp(col, quieto.matches ? 1 : .2); e.ventanas.setColorAt(i, w.c);
      });
      e.ventanas.instanceColor.needsUpdate = true;
      e.brillo.material.color.copy(e.tope ? C.sodio : color); e.brillo.material.opacity = (e.luz === 'rojo' ? .34 + .1 * Math.sin(t * 2.6) : .17) * apaga;
      poner(nombres[k], k === 't3' ? -2.5 : -3, e.pisos * e.alto + (k === 't3' ? 2.2 : 1.8), 0, v && !e.tope && sube < .3 && hueco > 110, e.g);
    }
    grua.visible = sube < .5; grua.pluma.rotation.y = -.4 + Math.sin(t * .16) * .5;
    const e = E.t3, ya = e.tope && t - e.cambio > 1.5 && sube < .3 && hueco > 110;
    if (e.tope) { const y = Math.round(e.tope[0] / e.tope[1] * e.pisos) * e.alto + .1; corte.position.y = y; poner(dTope, 8.2, y, 3, ya, e.g); poner(dPago, 8.2, e.pisos * e.alto + .2, 3, ya, e.g); } else { dTope.classList.remove('si'); dPago.classList.remove('si'); }
    corte.material.opacity += ((ya ? .95 : 0) - corte.material.opacity) * .1;
    const g = E[grave], alto = g.pisos * g.alto; barrido.position.set(g.g.position.x, (Math.sin(t * 2.4 - 1.5) + 1) / 2 * alto, g.g.position.z); barrido.material.opacity += ((pensando && sube < .5 ? .4 : 0) - barrido.material.opacity) * .12;
    faro.color.copy(E.t3.luz === 'rojo' ? C.sodio : C.tibio); faro.intensity = E.t3.luz === 'rojo' ? 1500 : 700;
    for (const o of ondas) { const k = (t - o.desde) / 1.8; o.material.opacity = k < 1 && k >= 0 && !quieto.matches ? (1 - k) ** 2 : 0; const r = 4 + (1 - (1 - Math.min(1, Math.max(0, k))) ** 3) * 44; o.scale.set(r, r, 1); }
    polvo.position.y = Math.sin(t * .1) * 1.2; polvo.rotation.y = t * .008;

    acerca += ((E[grave].luz === 'rojo' && !tipo ? 1 : 0) - acerca) * .03;
    mira.x += (mouse.x - mira.x) * .05; mira.y += (mouse.y - mira.y) * .05;
    const llena = Math.min(1, hueco / H), lejos = (58 - acerca * 6) / Math.max(.42, llena) * (tipo === 'casas' || tipo === 'puente' ? 1.1 : 1), a = .12 + Math.sin(t * .07) * .1 + mira.x * .35;
    ojo.position.set(Math.sin(a) * lejos, 11 + lejos * .2 - mira.y * 6, Math.cos(a) * lejos); ojo.lookAt(0, 11.5, 0); escena.fog.near = lejos + 8; escena.fog.far = lejos + 120; ojo.updateMatrixWorld();
    dibujo.render(escena, ojo);
  }
  leer();
  let antes = 0;
  if (quieto.matches) { reloj = 9; pintar(9); addEventListener('resize', () => pintar(reloj)); }
  else dibujo.setAnimationLoop(ms => { if (document.hidden) return; paso = Math.min(.05, (ms - antes) / 1000); reloj += paso; antes = ms; pintar(reloj); });
}

// La barra: lo que la demo aún no tiene se abre en el mockup, servido en la misma máquina.
for (const a of $$('#barra [data-mockup]')) a.href = `${location.protocol}//${location.hostname}:19004/mockup-ui/mockup/${a.dataset.mockup}`;
// Parte cerrada: solo los íconos. Las tres barras la abren y la cierran, y se recuerda.
const barras = $('#barras'), abrirBarra = si => { document.body.classList.toggle('abierta', si); barras.setAttribute('aria-expanded', String(si)); dispatchEvent(new Event('resize')); };
for (const a of $$('#barra a')) a.title = a.textContent;
barras.onclick = () => { const si = !document.body.classList.contains('abierta'); abrirBarra(si); try { localStorage.setItem('bunker-barra', si ? '1' : ''); } catch { /* sin memoria */ } };
try { if (!angosta.matches && localStorage.getItem('bunker-barra')) abrirBarra(true); } catch { /* sin memoria */ }
