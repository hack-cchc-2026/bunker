// La obra en 3D: una fecha, dos futuros (sin decidir y con la decisión) y el mismo dato en el edificio, la Gantt, la caja y las multas.
// Todas las cifras salen de obra3d-datos.json, que calcula scripts/simular_obra.py. Aquí solo se muestran.
const $ = s => document.querySelector(s), nodo = (tag, clase, texto) => { const n = document.createElement(tag); if (clase) n.className = clase; if (texto !== undefined) n.textContent = texto; return n; };
const limite = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mezcla = (a, b, p) => a + (b - a) * p, suave = x => { x = limite(x); return x * x * (3 - 2 * x); }, tramo = (s, a, b) => suave((s - a) / (b - a));
const DIA = 864e5, dia = f => Math.round(Date.parse(`${f}T00:00:00Z`) / DIA), num = new Intl.NumberFormat('es-CL', {maximumFractionDigits: 0, useGrouping: 'always'});
const MESES = 'ene feb mar abr may jun jul ago sep oct nov dic'.split(' '), PARTIDAS = {obra_gruesa: 'Obra gruesa', instalaciones: 'Instalaciones', terminaciones: 'Terminaciones'};
const TOLERANCIA = .07; // hasta 7 puntos bajo el plan se muestra verde; se dice en los supuestos
const LENTO = matchMedia('(prefers-reduced-motion: reduce)'), ANGOSTO = matchMedia('(max-width:900px)');

async function iniciar() {
  const D = await (await fetch('obra3d-datos.json')).json(), R = D.rescate;
  const F = Object.fromEntries(Object.entries(D.fechas).map(([k, f]) => [k, dia(f)])), dias = D.dias.map(x => ({...x, t: dia(x.fecha)}));
  const t0 = dias[0].t, t1 = dias.at(-1).t, lleno = Math.max(...dias.flatMap(x => [x.sin_actuar.caja_clp, x.rescate.caja_clp])), cuantosPisos = t => t.pisos[1] - t.pisos[0] + 1, pisosTotal = D.tareas.reduce((s, t) => s + cuantosPisos(t), 0);

  // ---- Los datos de un día cualquiera ---------------------------------------------------------------------------------------
  function entre(t) { let a = 0, b = dias.length - 1; if (t >= dias[b].t) return [dias[b], dias[b], 0]; while (b - a > 1) { const m = (a + b) >> 1; if (dias[m].t <= t) a = m; else b = m; } const x = dias[a], y = dias[b]; return [x, y, limite((t - x.t) / (y.t - x.t))]; }
  function futuro(cual, [x, y, p]) {
    const a = x[cual], b = y[cual], o = {avance: {}, pago: a.pago, flujo: a.flujo}; // el pago no se promedia: cambia por escalón
    for (const k of ['atraso_dias', 'multa_uf', 'caja_clp', 'caja_falta_clp', 'linea_disponible_clp']) o[k] = mezcla(a[k] ?? 0, b[k] ?? 0, p);
    for (const {id} of D.tareas) o.avance[id] = mezcla(a.avance[id], b.avance[id], p); return o;
  }
  const total = av => D.tareas.reduce((s, t) => s + av[t.id] * cuantosPisos(t), 0) / pisosTotal;
  /** Todo lo que se ve en un momento. t: fecha. r: de 0 (sin decidir) a 1 (con la decisión). a: de 0 a 1, si aceptan el aumento de plazo. */
  function vista({t, r, a}) {
    const e = entre(t), sin = futuro('sin_actuar', e), con = r ? futuro('rescate', e) : sin, m = (x, y) => mezcla(x, y, r), v = {plan: {}, real: {}, nivel: {}};
    for (const {id} of D.tareas) { v.plan[id] = m(mezcla(e[0].plan[id], e[1].plan[id], e[2]), con.avance[id]); v.real[id] = m(sin.avance[id], con.avance[id]); }
    const multa = mezcla(m(sin.multa_uf, con.multa_uf), Math.max(0, con.multa_uf - (R.multa_sin_uf - R.multa_con_uf)), a), corre = r < .6 && multa >= 1;
    for (const {id} of D.tareas) v.nivel[id] = v.real[id] < .999 && v.plan[id] - v.real[id] > TOLERANCIA ? (corre ? 2 : 1) : 0;
    return {...v, multa, corre, tp: total(v.plan), tr: total(v.real), general: Math.max(...Object.values(v.nivel)), atraso: Math.round(m(sin.atraso_dias, con.atraso_dias)), caja: m(sin.caja_clp, con.caja_clp), falta: m(sin.caja_falta_clp, con.caja_falta_clp), linea: r * con.linea_disponible_clp, flujo: m(sin.flujo, con.flujo), tarde: sin.pago !== 'al_dia', banco: r};
  }
  // Dónde se detiene la apertura: con las multas ya corriendo y todavía distancia entre el plan y lo real.
  const parada = (() => { const largo = F.entrega_sin_actuar - F.entrega_plan; let mejor = F.entrega_plan, gana = -1; for (let t = F.entrega_plan; t <= F.entrega_sin_actuar; t++) { const v = vista({t, r: 0, a: 0}), g = (v.tp - v.tr) * (.35 + limite((t - F.entrega_plan) / (largo * .4))); if (v.multa >= 1 && g > gana) { gana = g; mejor = t; } } return mejor; })();

  // ---- Lo fijo ----------------------------------------------------------------------------------------------------------------
  const millones = x => (x / 1e6).toLocaleString('es-CL', {maximumFractionDigits: 1});
  $('#obra').textContent = D.obra; $('#rotulo').textContent = D.rotulo;
  for (const s of [...D.supuestos, `En el edificio, verde es hasta ${Math.round(TOLERANCIA * 100)} puntos bajo el plan. Ámbar es más atraso que eso. Rojo es atraso con multas corriendo.`, 'El porcentaje total es el promedio de las tareas, según cuántos pisos toma cada una.']) $('#supuestos ul').append(nodo('li', '', s.replaceAll('`', '')));
  $('#mensaje h2').textContent = R.titulo; $('#mensaje p').textContent = R.mensaje; $('#mensaje b').textContent = `Cuesta $${millones(R.costo_clp)} millones`;
  $('#t-carta').textContent = D.carta.asunto; $('#para').textContent = `Para: ${D.carta.para}`; $('#texto-carta').textContent = D.carta.texto; $('#si-aceptan').textContent = R.condicion;
  $('#tarifa').textContent = D.textos.multa; $('#sin-plazo').textContent = `Si no: ${num.format(R.multa_sin_uf)} UF`;
  const BIEN = 'La obra va al día', CAMBIO = `Pagarán a ${D.pago.avisado_dias} días, no a ${D.pago.pactado_dias}`, FRENO = 'Sin decidir, la obra se frena', MISMO = 'El mismo día, si decide a tiempo', SIGUE = 'Decidió a tiempo: la obra sigue';

  // ---- Carta Gantt --------------------------------------------------------------------------------------------------------------
  const G0 = Math.min(t0, ...D.tareas.map(t => dia(t.plan[0]))), G1 = t1, pct = t => (t - G0) / (G1 - G0) * 100, barras = [], nombres = $('#nombres'), filas = $('#filas'); let cuantas = 0;
  for (const [partida, nombre] of Object.entries(PARTIDAS)) {
    const pistas = []; // comparten pista las tareas que no se topan en ninguno de los tres programas
    for (const t of D.tareas.filter(x => x.partida === partida).sort((a, b) => dia(a.plan[0]) - dia(b.plan[0]))) {
      const g = {plan: t.plan.map(dia), sin: t.sin_actuar.map(dia), con: t.rescate.map(dia)};
      let p = pistas.find(x => x.todas.every(o => ['plan', 'sin', 'con'].every(k => o[k][1] <= g[k][0] || g[k][1] <= o[k][0]))); if (!p) pistas.push(p = {el: nodo('div', 'fila'), todas: []}); p.todas.push(g);
      const b = {t, g, plan: nodo('div', `b-plan${t.critica ? ' critica' : ''}`), real: nodo('div', 'b-real'), cola: nodo('div', 'b-cola'), toque: nodo('button', 'b-toque')};
      b.toque.type = 'button'; b.toque.dataset.id = b.real.dataset.id = b.cola.dataset.id = t.id; b.toque.setAttribute('aria-label', `${t.nombre}${t.critica ? ', ruta crítica' : ''}. Mostrar en el edificio`);
      p.el.append(b.plan, b.toque, b.cola, b.real); barras.push(b);
    }
    if (!pistas.length) continue; const n = nodo('span', '', nombre); n.style.gridRow = `${cuantas + 1} / span ${pistas.length}`; nombres.append(n); cuantas += pistas.length; pistas[0].el.classList.add('primera'); filas.append(...pistas.map(p => p.el));
  }
  nombres.style.gridTemplateRows = filas.style.gridTemplateRows = `repeat(${cuantas}, 1fr)`;
  function ponerMeses() { const paso = ANGOSTO.matches ? 6 : 3, m = new Date(G0 * DIA); m.setUTCDate(1); $('#meses').replaceChildren(); for (; m / DIA < G1 - 20; m.setUTCMonth(m.getUTCMonth() + 1)) if (m / DIA >= G0 && !(m.getUTCMonth() % paso)) { const s = nodo('span', '', `${MESES[m.getUTCMonth()]}${m.getUTCMonth() && $('#meses').childElementCount ? '' : ` ${m.getUTCFullYear()}`}`); s.style.left = `${pct(m / DIA)}%`; $('#meses').append(s); } }
  ponerMeses(); ANGOSTO.addEventListener('change', ponerMeses);
  const ancho = (el, a, b) => { const l = `${pct(a).toFixed(2)}%`, w = `${Math.max(0, pct(b) - pct(a)).toFixed(2)}%`; if (el.dataset.l !== l + w) { el.dataset.l = l + w; el.style.left = l; el.style.width = w; } };

  // ---- El estado y su dibujo --------------------------------------------------------------------------------------------------------
  // frente: la cámara mira de frente. trabaja: la grúa se mueve. foco: tarea elegida en la Gantt.
  const S = {t: t0, r: 0, a: 0, frente: 0, frase: '', mensaje: false, carta: false, trabaja: true, foco: null};
  let V, pausa = true, seq = null, seg = 0, escena = null, ultimo = 0, sucio = true;
  const pon = (el, x) => { if (el.textContent !== x) el.textContent = x; }, escribir = t => { const f = new Date(t * DIA); return `${f.getUTCDate()} ${MESES[f.getUTCMonth()]} ${f.getUTCFullYear()}`; };
  function pintar() {
    const t = Math.round(S.t * 8) / 8; V = vista({...S, t}); const listo = V.tr > .9995, hecho = S.r >= .999, nivel = V.corre ? 2 : V.general, senal = listo ? 'Obra terminada' : ['Al día', 'Atrasada', 'Con multas'][nivel];
    document.body.dataset.nivel = nivel; document.body.classList.toggle('espera', !seq && !S.r); pon($('#senal'), senal);
    pon($('.del-plan b'), `${Math.round(V.tp * 100)} %`); pon($('.del-real b'), `${Math.round(V.tr * 100)} %`);
    const caben = ANGOSTO.matches ? .2 : .16, medio = limite((V.tp + V.tr) / 2, caben, 1 - caben), arriba = Math.max(Math.min(V.tp, .94), medio + caben / 2), abajo = Math.max(.06, Math.min(V.tr, arriba - caben)); // las dos cifras no se tapan
    $('.del-plan').style.top = `${(1 - arriba) * 100}%`; $('.del-real').style.top = `${(1 - abajo) * 100}%`; Object.assign($('#regla .hueco').style, {top: `${(1 - V.tp) * 100}%`, height: `${Math.max(0, V.tp - V.tr) * 100}%`});
    const falta = V.falta >= 5e5; $('#caja').classList.toggle('falta', falta || V.caja + V.linea < 5e5); pon($('#caja small'), falta ? 'Falta para seguir al ritmo' : 'En caja'); pon($('#caja b'), `$${num.format((falta ? V.falta : V.caja) / 1e6)}`);
    const corta = V.flujo < .05; $('#linea').hidden = V.linea < 5e5; pon($('#linea b'), `$${num.format(V.linea / 1e6)} millones`); $('#pago').classList.toggle('no', corta); $('#pago').classList.toggle('lento', V.tarde && !corta); pon($('#pago'), corta ? 'No está pagando' : `Paga a ${V.tarde ? D.pago.avisado_dias : D.pago.pactado_dias} días`); $('#banco').style.opacity = S.r;
    const multas = $('#multas').classList; multas.toggle('corre', V.corre); multas.toggle('baja', S.r >= .6); multas.toggle('hecho', hecho && !seq); pon($('#multa b'), num.format(V.multa));
    $('#condicion').hidden = !S.a || V.multa < 1; $('#tarifa').hidden = !!S.r; pon($('#atraso b'), num.format(V.atraso)); pon($('#atraso span'), V.atraso === 1 ? 'día de atraso' : 'días de atraso');
    pon($('#rescatar'), hecho && !seq ? 'Repetir el rescate' : 'Rescatar la obra'); $('#ver-carta').hidden = !S.carta; $('#mensaje').hidden = !S.mensaje; $('#frase').classList.toggle('larga', !S.foco && S.frase.length > 38); pon($('#frase'), S.foco ? D.tareas.find(x => x.id === S.foco).nombre : S.frase);
    for (const b of barras) {
      const p = [0, 1].map(i => mezcla(b.g.plan[i], b.g.con[i], S.r)), q = [0, 1].map(i => mezcla(b.g.sin[i], b.g.con[i], S.r)), va = limite(t, ...q), e = V.nivel[b.t.id];
      ancho(b.plan, ...p); ancho(b.toque, ...p); ancho(b.real, q[0], va); ancho(b.cola, va, q[1]); b.cola.style.opacity = t > F.aviso ? .8 : 0; if (b.real.dataset.e !== `${e}`) b.real.dataset.e = b.cola.dataset.e = e;
      b.toque.setAttribute('aria-pressed', S.foco === b.t.id); for (const x of [b.plan, b.real, b.cola]) x.classList.toggle('apagada', !!S.foco && S.foco !== b.t.id);
    }
    const f = $('#fecha'), o = $('#fecha output'), lugar = pct(limite(t, G0, G1)); f.style.left = `${lugar}%`; pon(o, escribir(t)); const media = o.offsetWidth / 2 + 4, campo = $('#cancha').clientWidth, px = lugar / 100 * campo; o.style.setProperty('--corre', `${Math.max(0, media - px) - Math.max(0, px + media - campo)}px`);
    for (const [k, x] of Object.entries({valuemin: t0, valuemax: t1, valuenow: Math.round(t), valuetext: `${escribir(t)}. Real ${Math.round(V.tr * 100)} %, plan ${Math.round(V.tp * 100)} %. ${senal}`})) f.setAttribute(`aria-${k}`, x);
    pon($('#tocar'), pausa ? 'Reproducir' : 'Pausar'); $('#final').disabled = !seq; if (!escena) plano();
  }

  // ---- Las dos secuencias: cada una es una función del segundo en que va. Saltar al final es pedir el último -----------------------------
  const ABRIR = {dura: 19.5, en(s) {
    S.r = S.a = 0; S.carta = S.mensaje = false; const avanza = (s - 8) / 9;
    S.t = s < 5 ? mezcla(t0, F.aviso, limite((s - .3) / 4.7)) : s < 8 ? mezcla(F.aviso, F.aviso + 10, (s - 5) / 3) : mezcla(F.aviso + 10, parada, mezcla(limite(avanza), suave(avanza), .5));
    S.frase = s < .6 ? '' : s < 5 ? BIEN : s < 11 ? CAMBIO : s < 16 ? D.textos.atraso : FRENO; S.trabaja = s < 16; S.frente = s < 13 ? 0 : 1;
  }};
  const rescatar = desde => ({dura: 14, en(s) {
    S.t = mezcla(desde, parada, tramo(s, 0, 1)); S.r = tramo(s, 4, 8.4); S.a = tramo(s, 9, 12);
    S.mensaje = s > .2 && s < 4.4; S.frase = s < 4.4 ? '' : s < 11.6 ? MISMO : SIGUE; S.carta = s > 12; S.trabaja = s > 4 && s < 12; S.frente = 1;
  }});
  function correr(x) { seq = x; seg = 0; pausa = false; S.foco = null; x.en(0); if (LENTO.matches) saltar(); sucio = true; }
  function saltar() { if (seq) { seq.en(seq.dura); seq = null; pausa = true; S.trabaja = false; } sucio = true; }
  // Si alguien toma el control en medio de una secuencia, queda en uno de los dos futuros, no a medio camino.
  function soltar() { if (seq && seq !== ABRIR) { S.r = S.a = 1; S.carta = true; } seq = null; pausa = true; S.mensaje = S.trabaja = false; S.frente = 1; }
  const decir = () => { S.frase = S.r ? SIGUE : S.t > F.aviso ? FRENO : BIEN; };
  function mover(t) { soltar(); S.foco = null; S.t = limite(Math.round(t), t0, t1); decir(); sucio = true; }

  // ---- Edificio sin 3D: la misma información, vista de frente ---------------------------------------------------------------------------------
  function plano() {
    const s = $('#plano'), NS = 'http://www.w3.org/2000/svg', orden = Object.keys(PARTIDAS), alto = 100 / D.pisos, c = ['#2fd694', '#ffbf2e', '#ff4433'], partes = [], defs = document.createElementNS(NS, 'defs');
    const caja = (x, y, w, h, o) => { const e = document.createElementNS(NS, 'rect'); for (const [k, v] of Object.entries({x, y, width: w, height: h, ...o})) e.setAttribute(k, v); return e; };
    for (const i of [0, 1, 2]) { const p = document.createElementNS(NS, 'pattern'); for (const [k, v] of Object.entries({id: `trama${i}`, width: 3, height: 3, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)'})) p.setAttribute(k, v); p.append(caja(0, 0, 3, 3, {fill: c[i]})); if (i) p.append(caja(0, 0, i === 1 ? .7 : 1.5, 3, {opacity: .45})); defs.append(p); }
    for (const t of D.tareas) {
      const [a, b] = t.pisos, n = b - a + 1, juntas = D.tareas.filter(o => o.partida === t.partida && o.pisos[0] <= b && o.pisos[1] >= a), h = (alto - .7) / juntas.length, fila = juntas.length - 1 - juntas.indexOf(t), peor = S.foco ? V.nivel[t.id] : Math.max(...juntas.map(o => V.nivel[o.id])), x = 1 + orden.indexOf(t.partida) * 33, op = S.foco && S.foco !== t.id ? .15 : 1;
      for (let p = a; p <= b; p++) {
        const y = 102 - p * alto + fila * h, plan = limite(V.plan[t.id] * n - (p - a)), real = limite(V.real[t.id] * n - (p - a)), o = {fill: 'none', stroke: '#cfe4ff'};
        partes.push(caja(x, y, 32, h - .25, {...o, 'stroke-width': .15, opacity: .4 * op})); if (plan > .01) partes.push(caja(x, y, 32 * plan, h - .25, {...o, fill: '#cfe4ff', 'fill-opacity': .13, 'stroke-width': .4, opacity: op})); if (real > .01) partes.push(caja(x, y, 32 * real, h - .25, {fill: `url(#trama${peor})`, opacity: op}));
      }
    }
    s.style.display = ''; s.removeAttribute('hidden'); s.setAttribute('viewBox', '0 0 100 103'); s.setAttribute('preserveAspectRatio', 'none'); s.replaceChildren(defs, ...partes);
  }

  // ---- Caja y plata que llega: se dibuja en una lámina de 640 x 720 --------------------------------------------------------------------------------
  const agua = {nivel: 1, pago: 1, sale: 1, banco: 0, linea: 0, fase: 0}, N = 30, lf = $('#flujo'), g = lf.getContext('2d');
  function flujo(dt, quieto) {
    const an = lf.clientWidth, px = Math.min(devicePixelRatio, 2); if (!an) return; if (lf.width !== Math.round(an * px)) { lf.width = Math.round(an * px); lf.height = Math.round(lf.clientHeight * px); }
    const chico = ANGOSTO.matches, va = (x, meta, v) => quieto ? meta : x + (meta - x) * (1 - Math.exp(-dt * v)), e = chico ? .44 : an / 640, corta = V.flujo < .05, rojo = V.linea < 5e5 && (V.falta >= 5e5 || V.caja < 5e5);
    agua.nivel = va(agua.nivel, limite(V.caja / lleno), 7); agua.pago = va(agua.pago, V.flujo, 4); agua.sale = va(agua.sale, V.caja + V.linea > lleno * .01 && V.tr < .999 ? 1 : 0, 4); agua.linea = va(agua.linea, V.linea / lleno, 7); agua.banco = va(agua.banco, V.banco, 4); if (!quieto) agua.fase += dt;
    g.setTransform(px * e, 0, 0, px * e, chico ? -22 * px : 0, chico ? -6 * px : 0); g.clearRect(0, 0, 900, 900); g.lineCap = 'round';
    const trazo = (color, grueso, ...l) => { g.strokeStyle = color; g.lineWidth = grueso; g.beginPath(); for (let i = 0; i < l.length; i += 2) g[i ? 'lineTo' : 'moveTo'](l[i], l[i + 1]); g.stroke(); }, rect = (color, ...l) => { g.fillStyle = color; for (const q of l) g.fillRect(...q); }, TUBO = 'rgba(150,200,188,.17)';
    // Quienes ponen la plata: la inmobiliaria y, con la decisión, el banco y el factoring.
    rect('#dbe8e3', [78, 28, 54, 92], [136, 62, 36, 58]); rect('#0a1c18', ...[40, 60, 80, 100].flatMap(y => [[88, y, 12, 10], [108, y, 12, 10]]), ...[74, 92].map(y => [148, y, 12, 9]));
    const X0 = 70, X1 = 350, Y0 = 238, Y1 = 520, cx = 125, bx = 278, piso = Y1 - 8, hondo = Y1 - Y0 - 22, junta = piso - hondo * agua.nivel, sup = junta - Math.min(hondo * agua.linea, junta - Y0 - 14); trazo(TUBO, 26, cx, 138, cx, 220);
    if (agua.banco > .01) { g.globalAlpha = agua.banco; trazo(TUBO, 22, bx, 198, bx, 220); rect('#9fd2ff', [bx - 27, 176, 54, 7], [bx - 20, 152, 8, 24], [bx - 4, 152, 8, 24], [bx + 12, 152, 8, 24]); g.beginPath(); g.moveTo(bx - 30, 148); g.lineTo(bx, 130); g.lineTo(bx + 30, 148); g.fill(); g.globalAlpha = 1; }
    if (!chico) trazo(TUBO, 26, X1 + 12, 490, 440, 490, 440, 640, 600, 640);
    const punto = (x, y, f) => { g.globalAlpha = limite(f); g.beginPath(); g.arc(x, y, 5.5, 0, 7); g.fill(); };
    for (let i = 0; i < N; i++) {
      const orden = (i * 17 % N) / N, q = i / N, lado = Math.sin(i * i * 3.7 + i * 91.7) * 8, p = (q + agua.fase * .42) % 1; g.fillStyle = '#7dffd0';
      if (orden < agua.pago - .02) punto(cx + lado, mezcla(134, sup, p), p * 9); if (!chico && agua.sale > .02) { const d = (q + agua.fase * .28) % 1 * 400, v = d >= 90 && d < 240; punto(...(d < 90 ? [X1 + d, 490] : v ? [440, 400 + d] : [200 + d, 640]).map((z, k) => z + (v === !k ? lado * .7 : 0)), agua.sale * (400 - d) / 60); }
      if (agua.banco > .02 && i % 2) { g.fillStyle = '#b5dcff'; punto(bx + lado * .8, mezcla(196, sup, p), agua.banco * p * 9); }
    }
    g.globalAlpha = 1; g.save(); g.beginPath(); g.roundRect(X0 + 7, Y0 + 7, X1 - X0 - 14, Y1 - Y0 - 14, 18); g.clip();
    // Abajo la caja propia; encima, en celeste, la línea del banco que queda por usar.
    const capa = (tapa, fondo, c1, c2) => { if (fondo - tapa < 1) return; const gr = g.createLinearGradient(0, tapa, 0, fondo); gr.addColorStop(0, c1); gr.addColorStop(1, c2); g.fillStyle = gr; for (const [des, al] of [[2.2, .4], [0, .95]]) { g.globalAlpha = al; g.beginPath(); g.moveTo(X0, fondo); for (let x = X0; x <= X1; x += 10) g.lineTo(x, tapa + Math.sin(x * .03 + agua.fase * 2.1 + des) * 5); g.lineTo(X1, fondo); g.fill(); } g.globalAlpha = 1; };
    if (agua.linea > .004) capa(sup, Math.min(junta + 6, Y1), '#b5dcff', '#4c8fca'); if (agua.nivel > .004) capa(junta, Y1, '#4fe6b0', '#0b7f5c');
    if (rojo) for (let x = X0 - 300; x < X1; x += 34) trazo('rgba(255,90,70,.36)', 9, x, Y1, x + 300, Y0 - 18); g.restore();
    g.strokeStyle = rojo ? '#ff6a57' : '#dff3ec'; g.lineWidth = 6; g.beginPath(); g.roundRect(X0, Y0, X1 - X0, Y1 - Y0, 24); g.stroke(); for (let i = 1; i < 4; i++) trazo('rgba(255,255,255,.5)', 3, X1 - 34, Y0 + (Y1 - Y0) * i / 4, X1 - 12, Y0 + (Y1 - Y0) * i / 4);
    if (corta) { trazo('#ff5a46', 12, cx - 24, 156, cx + 24, 204); trazo('#ff5a46', 12, cx + 24, 156, cx - 24, 204); }
  }

  // ---- Reloj ---------------------------------------------------------------------------------------------------------------------------------------
  function cuadro(ms) {
    requestAnimationFrame(cuadro); const dt = Math.min(.1, (ms - ultimo) / 1000 || 0), quieto = LENTO.matches; ultimo = ms;
    if (!pausa) {
      if (seq) { seg += dt; if (seg >= seq.dura) saltar(); else seq.en(seg); }
      else { const fin = S.r ? F.entrega_rescate : F.entrega_sin_actuar; S.t = Math.min(fin, S.t + dt * 28); S.trabaja = true; decir(); if (S.t >= fin) { pausa = true; S.trabaja = false; } }
      sucio = true;
    }
    const cambia = sucio; if (sucio) { sucio = false; pintar(); }
    if (cambia || !quieto) { flujo(dt, quieto); escena?.pintar({...V, foco: S.foco, frente: S.frente, trabaja: S.trabaja}, dt, quieto); }
  }

  // ---- Controles -------------------------------------------------------------------------------------------------------------------------------------
  const repetir = () => correr(ABRIR), rescate = () => { if (S.r) S.t = parada; correr(rescatar(S.t)); };
  function alternar() { if (pausa && !seq) { const fin = S.r ? F.entrega_rescate : F.entrega_sin_actuar; if (S.t >= fin - 1) S.t = t0; S.frente = 1; S.foco = null; } pausa = !pausa; sucio = true; }
  function elegir(id) { const otra = S.foco !== id; soltar(); S.foco = otra ? id : null; if (!otra) decir(); sucio = true; }
  $('#rescatar').onclick = rescate; $('#inicio').onclick = repetir; $('#final').onclick = saltar; $('#tocar').onclick = alternar;
  // Un solo control del tiempo: se arrastra en cualquier parte de la Gantt. Un toque sin arrastrar, sobre una barra, la elige.
  const cancha = $('#cancha'), fechaEn = x => { const c = cancha.getBoundingClientRect(); return G0 + limite((x - c.left) / c.width) * (G1 - G0); }; let toque = null;
  cancha.addEventListener('pointerdown', e => { if (e.button) return; toque = {x: e.clientX, id: e.target.closest('[data-id]')?.dataset.id, mueve: false}; cancha.setPointerCapture(e.pointerId); if (!toque.id) { e.preventDefault(); $('#fecha').focus({preventScroll: true}); toque.mueve = true; if (!e.target.closest('#fecha')) mover(fechaEn(e.clientX)); } });
  cancha.addEventListener('pointermove', e => { if (!toque) return; if (Math.abs(e.clientX - toque.x) > 7) toque.mueve = true; if (toque.mueve) mover(fechaEn(e.clientX)); });
  cancha.addEventListener('pointerup', () => { if (toque && !toque.mueve && toque.id) elegir(toque.id); toque = null; }); cancha.addEventListener('pointercancel', () => { toque = null; });
  cancha.addEventListener('click', e => { if (!e.detail) { const id = e.target.closest('.b-toque')?.dataset.id; if (id) elegir(id); } }); // con el teclado
  $('#fecha').addEventListener('keydown', e => { const p = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 30, PageDown: -30}[e.key], a = e.key === 'Home' ? t0 : e.key === 'End' ? t1 : p && Math.round(S.t) + p; if (a === undefined) return; e.preventDefault(); mover(a); });
  addEventListener('keydown', e => { if (e.ctrlKey || e.metaKey || e.altKey || $('dialog[open]')) return; const k = e.key.toLowerCase(); if (k === 'r') repetir(); else if (k === 'f') saltar(); else if (k === 'escape' && S.foco) elegir(S.foco); else if (k === ' ' && !e.target.closest('button')) { e.preventDefault(); alternar(); } });
  $('#ver-supuestos').onclick = () => { $('#supuestos').showModal(); $('#supuestos').scrollTop = 0; }; $('#ver-carta').onclick = () => { pon($('#copiado'), ''); $('#carta').showModal(); $('#carta').scrollTop = 0; };
  for (const d of document.querySelectorAll('dialog')) { for (const b of d.querySelectorAll('.cerrar')) b.onclick = () => d.close(); d.onclick = e => { if (e.target === d) d.close(); }; }
  $('#copiar').onclick = async () => {
    const texto = `${D.carta.asunto}\n\n${D.carta.texto}`; let ok = false;
    try { await navigator.clipboard.writeText(texto); ok = true; } catch { const a = nodo('textarea', 'oculto'); a.value = texto; $('#carta').append(a); a.select(); ok = document.execCommand('copy'); a.remove(); } // sin https, el navegador no da la otra forma
    pon($('#copiado'), ok ? 'Copiada' : 'No se pudo copiar. Selecciona el texto.');
  };

  // ---- Partida: ?momento=inicio (o nada) reproduce; sin-actuar y rescate llegan directo a la imagen final.
  // Con &segundo=7 queda detenida en ese segundo de la secuencia: sirve para ensayar y para las fotos. ----------------------------------------------
  const p = new URLSearchParams(location.search), momento = p.get('momento');
  correr(ABRIR); if (momento === 'sin-actuar' || momento === 'rescate') saltar(); if (momento === 'rescate') { rescate(); saltar(); }
  if (p.has('segundo')) { correr(momento === 'rescate' ? rescatar(parada) : ABRIR); if (seq) { seg = limite(Number(p.get('segundo')) || 0, 0, seq.dura); seq.en(seg); pausa = true; } } pintar();
  if (p.get('3d') !== 'no') try {
    const {crear} = await import('./obra3d-escena.js'), E = crear($('#lienzo'), D), medir = () => { E.medir($('#edificio')); sucio = true; }; medir(); new ResizeObserver(medir).observe($('#edificio')); addEventListener('resize', medir); escena = E; $('#plano').style.display = 'none';
    $('#lienzo').addEventListener('webglcontextlost', () => { escena = null; $('#lienzo').hidden = true; sucio = true; });
  } catch { escena = null; $('#lienzo').hidden = true; console.info('Sin 3D: queda el edificio de frente.'); }
  await document.fonts.ready; sucio = true; document.body.dataset.listo = escena ? '3d' : 'plano'; window.obra3d = {estado: () => ({...S, parada, seq: !!seq, pausa}), vista: () => V, escena: () => escena}; requestAnimationFrame(ms => { ultimo = ms; cuadro(ms); });
}
iniciar().catch(e => { console.error(e); $('#falla').hidden = false; });
