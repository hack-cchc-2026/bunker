// La obra en 3D: una fecha, dos futuros (sin decidir y con la decisión) y el mismo dato en el edificio, la Gantt, la caja y las multas.
// Todas las cifras salen de obra3d-datos.json, que calcula scripts/simular_obra.py. Aquí solo se muestran.
// Con ?proyecto= aparece el selector y se abre otro proyecto inventado, de scripts/proyectos_3d.py.
// Con ?describe= se abre la obra de una frase, con las reglas de obra3d-pedido.js. Es lo mismo que escribirla en «Describe tu obra».
// Con ?dias= se abre la simulación de otro plazo de pago, ya calculada por el mismo programa.
import {conArchivos, entender, DE_GRILLA, LARGO, OTRAS, PLAZOS} from './obra3d-pedido.js';
import {describir} from './obra3d-ia.js';
import {volverDel3d} from './simulacion.js';
import {ofrecerGantt} from './obra3d-gantt.js';
const $ = s => document.querySelector(s), nodo = (tag, clase, texto) => { const n = document.createElement(tag); if (clase) n.className = clase; if (texto !== undefined) n.textContent = texto; return n; };
const limite = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mezcla = (a, b, p) => a + (b - a) * p, suave = x => { x = limite(x); return x * x * (3 - 2 * x); }, tramo = (s, a, b) => suave((s - a) / (b - a));
{ const [a, texto] = volverDel3d(); $('#volver').href = a; $('#volver').ariaLabel = $('#volver').title = `Bunker: ${texto}`; }   // a la página desde donde se vino
const DIA = 864e5, dia = f => Math.round(Date.parse(`${f}T00:00:00Z`) / DIA), num = new Intl.NumberFormat('es-CL', {maximumFractionDigits: 0, useGrouping: 'always'});
const MESES = 'ene feb mar abr may jun jul ago sep oct nov dic'.split(' '), DE_EDIFICIO = {obra_gruesa: 'Obra gruesa', instalaciones: 'Instalaciones', terminaciones: 'Terminaciones'};
const TOLERANCIA = .07; // hasta 7 puntos bajo el plan se muestra verde; se dice en los supuestos
const LENTO = matchMedia('(prefers-reduced-motion: reduce)'), ANGOSTO = matchMedia('(max-width:900px)');

const OTROS_PLAZOS = ['60', '90']; // cada uno es un archivo aparte
const PROYECTOS = {t3: 'Edificio T3', 'seis-pisos': 'Edificio de 6 pisos', casas: 'Conjunto de 24 casas', ...Object.fromEntries(Object.entries(OTRAS).map(([k, x]) => [k, x.nombre]))};

const INCRUSTADA = new URLSearchParams(location.search).has('incrustada');   // dentro de la conversación con Alba
document.body.classList.toggle('incrustada', INCRUSTADA); document.body.classList.toggle('fondo', new URLSearchParams(location.search).has('fondo'));
async function iniciar() {
  const p = new URLSearchParams(location.search), frase = p.get('describe'), reglas = frase === null ? null : entender(frase), deIA = reglas && await describir(frase, reglas), pide3d = deIA?.pide ?? reglas, elige = pide3d ? pide3d.proyecto ?? 't3' : p.get('proyecto'), pedido = pide3d ? pide3d.dias ?? null : p.get('dias'), decidido = p.get('momento') === 'rescate' && p.get('decidido') === '1',
    deGrilla = elige !== null && Object.hasOwn(DE_GRILLA, elige), cual = deGrilla || (elige !== null && Object.hasOwn(PROYECTOS, elige)) ? elige : 't3', dias3 = PLAZOS.includes(pedido) ? pedido : PLAZOS[1],
    plazo = cual === 't3' ? (OTROS_PLAZOS.includes(pedido) ? `-${pedido}` : '') : `-${cual}-${dias3}`,
    propios = p.get('archivos') && cual === 't3' ? await fetch(`/v1/obra3d/archivos?${new URLSearchParams({dias: p.get('dias') ?? 30, ...(p.get('gantt') && {gantt: p.get('gantt')})})}`, {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(60_000)}).then(async r => r.ok ? r.json() : {falla: await r.json().then(x => typeof x.detail === 'string' ? `${x.detail}.` : '', () => '')}, () => ({falla: ''})) : null,
    caso = p.get('caso') === 'colegio', // el caso de Alba, con su propia historia: scripts/caso_colegio_3d.py
    D = caso ? await (await fetch('obra3d-datos-caso-colegio.json')).json() : propios?.dias ? propios : deGrilla ? (await (await fetch(`obra3d-datos-grilla-${cual}.json`)).json())[dias3] : await (await fetch(`obra3d-datos${plazo}.json`)).json(), R = D.rescate, PARTIDAS = D.partidas ?? DE_EDIFICIO, propia = !!D.partidas; if (deIA && !propia) D.volumenes = deIA.volumenes; // propia: puente, hospital, colegio o galpón
  const F = Object.fromEntries(Object.entries(D.fechas).map(([k, f]) => [k, dia(f)])), dias = D.dias.map(x => ({...x, t: dia(x.fecha)}));
  const t0 = dias[0].t, t1 = dias.at(-1).t, lleno = Math.max(...dias.flatMap(x => [x.sin_actuar.caja_clp, x.rescate.caja_clp])), cuantosPisos = t => t.pisos[1] - t.pisos[0] + 1, pisosTotal = D.tareas.reduce((s, t) => s + cuantosPisos(t), 0);

  // ---- Los datos de un día cualquiera ---------------------------------------------------------------------------------------
  function entre(t) { let a = 0, b = dias.length - 1; if (t >= dias[b].t) return [dias[b], dias[b], 0]; while (b - a > 1) { const m = (a + b) >> 1; if (dias[m].t <= t) a = m; else b = m; } const x = dias[a], y = dias[b]; return [x, y, limite((t - x.t) / (y.t - x.t))]; }
  function futuro(cual, [x, y, p]) {
    const a = x[cual], b = y[cual], o = {avance: {}, pago: a.pago, flujo: a.flujo}; // el pago no se promedia: cambia por escalón
    for (const k of ['atraso_dias', 'multa_uf', 'caja_clp', 'linea_disponible_clp']) o[k] = mezcla(a[k] ?? 0, b[k] ?? 0, p);
    for (const {id} of D.tareas) o.avance[id] = mezcla(a.avance[id], b.avance[id], p); return o;
  }
  const total = av => D.tareas.reduce((s, t) => s + av[t.id] * cuantosPisos(t), 0) / pisosTotal;
  /** Todo lo que se ve en un momento. t: fecha. r: de 0 (sin decidir) a 1 (con la decisión). */
  function vista({t, r}) {
    const e = entre(t), sin = futuro('sin_actuar', e), con = r ? futuro('rescate', e) : sin, m = (x, y) => mezcla(x, y, r), v = {plan: {}, real: {}, nivel: {}};
    for (const {id} of D.tareas) { v.plan[id] = m(mezcla(e[0].plan[id], e[1].plan[id], e[2]), con.avance[id]); v.real[id] = m(sin.avance[id], con.avance[id]); }
    const multa = m(sin.multa_uf, con.multa_uf), corre = r < .6 && multa >= 1; // sin el rescate, lo que no está listo después de la entrega ya genera multa
    for (const {id} of D.tareas) v.nivel[id] = v.real[id] >= .999 ? 0 : corre ? 2 : v.plan[id] - v.real[id] > TOLERANCIA ? 1 : 0;
    return {...v, multa, tp: total(v.plan), tr: total(v.real), general: Math.max(...Object.values(v.nivel)), atraso: Math.round(m(sin.atraso_dias, con.atraso_dias)), caja: m(sin.caja_clp, con.caja_clp), linea: r * con.linea_disponible_clp, flujo: m(sin.flujo, con.flujo), tarde: sin.pago !== 'al_dia', banco: D.cierre && !R.costo_clp ? 0 : r};
  }
  // Dónde se detiene la apertura: el día en que más se separan el plan y lo real.
  const parada = (() => { let mejor = F.aviso, gana = -1; for (let t = F.aviso; t <= F.entrega_sin_actuar; t++) { const v = vista({t, r: 0}); if (v.tp - v.tr > gana) { gana = v.tp - v.tr; mejor = t; } } return mejor; })();
  // El total de cada camino, en millones de pesos: siempre hasta la entrega, nunca a una fecha intermedia.
  const enPesos = uf => Math.round(uf * D.uf_clp / 1e6), multaSin = Math.max(...dias.map(x => x.sin_actuar.multa_uf)), cuesta = Math.round(R.costo_clp / 1e6), multaCon = enPesos(R.multa_sin_uf), pide = D.multa.uf_dia ? Math.round((R.multa_sin_uf - R.multa_con_uf) / D.multa.uf_dia) : 0;

  // ---- Lo fijo ----------------------------------------------------------------------------------------------------------------
  const libres = dias.map(x => x.rescate.linea_disponible_clp).filter(x => x > 0), usaLinea = libres.length > 0 && Math.min(...libres) < Math.max(...libres); // si nunca se usa, no se nombra
  const peorMes = Math.max(...dias.map(x => x.sin_actuar.caja_falta_clp)), millones = x => (x / 1e6).toLocaleString('es-CL', {maximumFractionDigits: 1});
  if (propia) { $('#quien').firstChild.data = `${D.mandante} `; $('#edificio').setAttribute('aria-label', 'Obra: plan y avance real'); $('#plano').setAttribute('aria-label', 'Avance de cada partida'); document.body.classList.add('propia'); }
  if (caso) document.body.classList.add('sin-caja'); else if (!propios?.dias) ofrecerGantt(deGrilla ? `obra3d-datos-grilla-${cual}.json` : `obra3d-datos${plazo}.json`, dias3);
  $('#obra').textContent = D.obra; $('#rotulo').textContent = D.rotulo;
  if (elige !== null) {
    document.body.classList.add('eligiendo'); $('#elegir').hidden = false; document.body.classList.toggle('nombre-largo', D.obra.length > 24);
    for (const [k, x] of Object.entries(deGrilla ? {...PROYECTOS, [cual]: DE_GRILLA[cual]} : PROYECTOS)) $('#proyecto').append(new Option(x, k, k === cual, k === cual));
    for (const x of PLAZOS.includes(String(D.pago.avisado_dias)) ? PLAZOS : [String(D.pago.avisado_dias), ...PLAZOS]) { const si = x === String(D.pago.avisado_dias); $('#plazo').append(new Option(`${x} días`, x, si, si)); }
    $('#elegir').onchange = () => { location.search = new URLSearchParams({proyecto: $('#proyecto').value, dias: $('#plazo').value, ...(propios?.dias && $('#proyecto').value === 't3' && p.get('gantt') && {archivos: 1, gantt: p.get('gantt'), programa: p.get('programa') ?? ''})}); };
    const avisar = avisos => { $('#respuesta').textContent = avisos.join(' '); dispatchEvent(new Event('resize')); };
    $('#describir').hidden = false; $('#sin-alba').hidden = cual === 't3'; // el T3 sí es una obra de Alba
    if (pide3d) { $('#frase-obra').value = frase.slice(0, LARGO); avisar(pide3d.avisos); }
    else if (propios) avisar(propios.dias ? conArchivos(p, D.pago.avisado_dias) : [propios.falla || 'No pude simular tus archivos.', 'Esta es la obra de ejemplo.']);
    else if (elige !== cual || (pedido !== null && pedido !== String(D.pago.avisado_dias))) avisar(['Eso no está. Elige un proyecto o describe tu obra.']);
    for (const b of document.querySelectorAll('#ejemplos button')) { if (frase === b.textContent) b.setAttribute('aria-current', 'true'); b.onclick = () => { $('#frase-obra').value = b.textContent; $('#describir').requestSubmit(); }; }
    $('#ejemplos').ontoggle = () => dispatchEvent(new Event('resize')); $('#ejemplos').onkeydown = e => { if (e.key === 'Escape') { e.stopPropagation(); $('#ejemplos').open = false; $('#ejemplos summary').focus(); } };
    $('#describir').onsubmit = e => { e.preventDefault(); location.search = new URLSearchParams({describe: $('#frase-obra').value}); };
  } else if (pedido !== null) { const hay = pedido === String(D.pago.avisado_dias); $('#pregunta').hidden = false; $('#pregunta').textContent = hay ? `Simulación: ¿y si pagan a ${D.pago.avisado_dias} días?` : `No hay simulación para ese plazo. Esta es a ${D.pago.avisado_dias} días`; }
  for (const s of [...D.supuestos, `En ${propia ? 'la obra' : 'el edificio'}, verde es hasta ${Math.round(TOLERANCIA * 100)} puntos bajo el plan. Ámbar es más atraso que eso. Rojo es atraso con multas corriendo.`, `El porcentaje total es el promedio de las tareas, según cuántos ${D.parte ?? 'pisos'} toma cada una.`]) $('#supuestos ul').append(nodo('li', '', s.replaceAll('`', '')));
  // Lo que entró al cálculo, a la vista. Viene escrito en los datos: aquí no se arma ninguna cifra.
  const {datos, reparto} = D.ficha, dato = n => datos.find(([x]) => x === n)[1];
  for (const [n, x] of datos) { const d = nodo('div'); d.append(nodo('dt', '', n), nodo('dd', '', x)); $('#ficha').append(d); }
  for (const [n, x] of reparto) { const d = nodo('div'), barra = nodo('i'); barra.style.width = `${x / Math.max(...reparto.map(r => r[1])) * 100}%`; d.append(nodo('dt', '', n), nodo('dd', '', `${num.format(x)} %`), barra); $('#reparto').append(d); }
  if (cual !== 't3') { $('#resumen').hidden = false; $('#resumen').textContent = `Supuestos: ${dato('Presupuesto').replace(' sin IVA', '')} en ${dato('Plazo de obra').split(',')[0]}. Caja inicial: ${dato('Caja inicial')}`.replace(/(\d) (UF|meses)/g, '$1\u00a0$2'); }
  const quien = R.titulo.split(':')[0]; $('#banco').textContent = R.costo_clp || !D.cierre ? quien : ''; $('#mensaje').textContent = R.dice ?? `${quien}: cuesta $${millones(R.costo_clp)} millones`;
  if (D.carta) { $('#t-carta').textContent = D.carta.asunto; $('#para').textContent = `Para: ${D.carta.para}`; $('#texto-carta').textContent = D.carta.texto; $('#si-aceptan').textContent = R.condicion; }
  
  $('.sin b').textContent = `$${num.format(enPesos(multaSin))}`; if (multaSin >= D.multa.tope_uf) $('.sin span').textContent = 'millones en multas: llega al tope'; $('.con b').textContent = `$${num.format(cuesta + multaCon)}`; $('.con em').textContent = `${cuesta || !R.costo_clp ? num.format(cuesta) : 'menos de 1'} de financiamiento y ${num.format(multaCon)} de multas`;
  $('#letra').textContent = `Multas: ${num.format(multaSin)} UF contra ${num.format(R.multa_sin_uf)} UF. Proyectado, por confirmar.`; const baja = enPesos(R.multa_con_uf) < multaCon ? `$${num.format(enPesos(R.multa_con_uf))} millones` : `${num.format(R.multa_con_uf)} UF`;
  $('#condicion').textContent = D.carta ? `Si aceptan ${pide} ${pide === 1 ? 'día' : 'días'} más, ${R.multa_con_uf ? `la multa baja a ${baja}` : 'no hay multa'}` : D.textos.condicion ?? 'No hace falta pedir más plazo';
  if (D.cierre) {   // con tu Gantt se comparan fechas de término, no multas
    for (const k of ['sin', 'con']) { const [que, cuando, cuanto, plata] = D.cierre[k], e = $(`.${k}`); e.querySelector('small').textContent = `${que} termina el`; e.querySelector('b').textContent = cuando; e.querySelector('span').textContent = cuanto; if (plata) e.querySelector('em').textContent = plata; }
    $('#letra').textContent = D.cierre.letra; $('#rescatar').textContent = D.textos.boton; document.body.classList.add('con-gantt');
  }
  const escribir = (t, largo) => { const f = new Date(t * DIA); if (largo) return f.toLocaleDateString('es-CL', {day: 'numeric', month: 'long', timeZone: 'UTC'}); return `${f.getUTCDate()} ${MESES[f.getUTCMonth()]} ${f.getUTCFullYear()}`; };
  const BIEN = 'La obra avanza', CAMBIO = D.textos.cambio ?? `Pagará a ${D.pago.avisado_dias} días, no a ${D.pago.pactado_dias}`, FRENO = D.alcanza ? 'La caja alcanza: la obra no se frena' : D.textos.freno ?? 'Sin decidir, la obra se frena', HOY = D.alcanza ? BIEN : D.textos.atraso, DECIDE = `Decides hoy, ${escribir(F.aviso, true)}`, RITMO = 'La obra retoma su ritmo', VUELTA = `Volvamos al ${escribir(F.aviso, true)}: ${decidido ? 'así sigue la obra con tu decisión' : 'esto pasa si decides ese día'}`, EVITAR = 'Esto es lo que puedes evitar', SIGUE = 'Decidió a tiempo: la obra sigue', FIN = 'Decidió a tiempo: la obra se terminó';

  // ---- Carta Gantt --------------------------------------------------------------------------------------------------------------
  // Cerrada: una barra por partida y la ruta crítica en una línea. Abierta: una barra por tarea del programa.
  const G0 = Math.min(t0, ...D.tareas.map(t => dia(t.plan[0]))), G1 = t1, pct = t => (t - G0) / (G1 - G0) * 100, nombres = $('#nombres'), filas = $('#filas'); let barras = [], completo = false;
  // La fecha de hoy, quieta: la línea blanca se mueve con la simulación y esta dice dónde estamos.
  if (D.fechas?.hoy) { const h = dia(D.fechas.hoy), n = nodo('div', '', ''), s = nodo('span', '', `Hoy, ${escribir(h).replace(/ \d{4}$/, '')}`); n.id = 'hoy'; n.style.left = `${pct(limite(h, G0, G1))}%`; n.append(s); $('#fecha').before(n); }
  const junta = ts => { const u = k => [Math.min(...ts.map(t => dia(t[k][0]))), Math.max(...ts.map(t => dia(t[k][1])))]; return {plan: u('plan'), sin: u('sin_actuar'), con: u('rescate')}; };
  function armar() {
    const de = p => D.tareas.filter(t => t.partida === p).sort((a, b) => dia(a.plan[0]) - dia(b.plan[0])), criticas = D.tareas.filter(t => t.critica);
    const lista = completo ? Object.keys(PARTIDAS).flatMap(p => de(p).map(t => ({nombre: t.nombre, tareas: [t], critica: t.critica}))) : [...Object.entries(PARTIDAS).map(([p, nombre]) => ({nombre, tareas: de(p)})).filter(x => x.tareas.length), {nombre: 'Ruta crítica', tareas: criticas, ruta: true}];
    barras = lista.map(x => {
      const b = {...x, ids: x.tareas.map(t => t.id), g: junta(x.tareas), fila: nodo('div', `fila${x.ruta ? ' ruta' : ''}`), plan: nodo('div', `b-plan${x.critica ? ' critica' : ''}`), nuevo: nodo('div', 'b-nuevo'), real: nodo('div', 'b-real'), cola: nodo('div', 'b-cola'), toque: nodo('button', 'b-toque')}; b.id = b.ids.join(' ');
      b.toque.type = 'button'; for (const e of [b.toque, b.real, b.cola]) e.dataset.id = b.id; b.toque.setAttribute('aria-label', `${x.nombre}${x.critica ? ', ruta crítica' : ''}. Mostrar en ${propia ? 'la obra' : 'el edificio'}`); b.fila.append(b.plan, b.toque, b.cola, b.real, b.nuevo); return b;
    });
    nombres.replaceChildren(...barras.map(b => nodo('span', '', b.nombre))); filas.replaceChildren(...barras.map(b => b.fila)); nombres.style.gridTemplateRows = filas.style.gridTemplateRows = `repeat(${barras.length}, 1fr)`;
    document.body.classList.toggle('completo', completo); $('#programa').setAttribute('aria-expanded', completo); $('#programa').textContent = completo ? 'Cerrar programa' : 'Ver programa completo';
  }
  armar();
  function ponerMeses() { const paso = ANGOSTO.matches ? 6 : 3, m = new Date(G0 * DIA); m.setUTCDate(1); $('#meses').replaceChildren(); for (; m / DIA < G1 - (ANGOSTO.matches ? (G1 - G0) * .2 : 20); m.setUTCMonth(m.getUTCMonth() + 1)) if (m / DIA >= G0 && !(m.getUTCMonth() % paso)) { const s = nodo('span', '', `${MESES[m.getUTCMonth()]}${m.getUTCMonth() && $('#meses').childElementCount ? '' : ` ${m.getUTCFullYear()}`}`); s.style.left = `${pct(m / DIA)}%`; $('#meses').append(s); } }
  ponerMeses(); ANGOSTO.addEventListener('change', ponerMeses);
  const ancho = (el, a, b) => { const l = `${pct(a).toFixed(2)}%`, w = `${Math.max(0, pct(b) - pct(a)).toFixed(2)}%`; if (el.dataset.l !== l + w) { el.dataset.l = l + w; el.style.left = l; el.style.width = w; } };

  // ---- El estado y su dibujo --------------------------------------------------------------------------------------------------------
  // frente: la cámara mira de frente. trabaja: la grúa se mueve. foco: tarea elegida en la Gantt.
  const S = {t: t0, r: 0, cuentas: 0, cond: false, frente: 0, frase: '', mensaje: false, vuelve: false, carta: false, trabaja: true, foco: null};
  let V, pausa = true, seq = null, seg = 0, escena = null, ultimo = 0, sucio = true;
  const pon = (el, x) => { if (el.textContent !== x) el.textContent = x; };
  function pintar() {
    const t = Math.round(S.t * 8) / 8; V = vista({...S, t}); const listo = V.tr > .9995, nivel = V.general, senal = listo ? 'Terminada' : nivel ? ['', 'Atrasada', 'Con multas'][nivel] : V.atraso < 1 ? 'Al día' : 'En marcha';
    document.body.dataset.nivel = nivel; const cuerpo = document.body.classList; cuerpo.toggle('espera', !seq && !S.r); cuerpo.toggle('corriendo', !pausa); cuerpo.toggle('cerrado', S.cuentas > 0); pon($('#senal'), senal);
    pon($('.del-plan b'), `${Math.round(V.tp * 100)} %`); pon($('.del-real b'), `${Math.round(V.tr * 100)} %`);
    const vacia = V.caja < 5e5, linea = usaLinea && V.linea >= 5e5; $('#caja').classList.toggle('falta', vacia && !linea); pon($('#caja b'), `$${num.format(Math.max(0, V.caja) / 1e6)}`); // si ni frenando la obra alcanza, en caja hay $0 y los supuestos dicen cuánto falta
   
    const pide = !linea && V.tarde && S.r < .5 && peorMes > 0; $('#linea').hidden = !linea && !pide; $('#linea').classList.toggle('pide', pide); pon($('#linea'), linea ? `Quedan $${num.format(V.linea / 1e6)} millones de línea sin usar` : pide ? `En el peor mes faltan $${millones(peorMes)} millones` : '');
    const llega = D.textos.entrega; $('#pago').classList.toggle('no', V.tarde && !(llega && S.r >= .5)); pon($('#pago'), llega ? llega[S.r >= .5 ? 2 : V.tarde ? 1 : 0] : V.tarde ? `Pagará a ${D.pago.avisado_dias} días` : `Paga a ${D.pago.pactado_dias} días`); $('#banco').style.opacity = S.r;
    $('#atraso').hidden = S.cuentas > 0; pon($('#atraso b'), num.format(V.atraso)); pon($('#atraso span'), `${V.atraso === 1 ? 'día de atraso' : 'días de atraso'}${D.cierre ? ' en la entrega' : ''}`);
    $('#cuentas').hidden = !S.cuentas; $('.con').classList.toggle('ya', S.cuentas > 1); $('#letra').hidden = S.cuentas < 2; $('#condicion').hidden = !S.cond;
    $('#rescatar').hidden = S.mensaje || S.cuentas > 0; $('#rescatar').style.visibility = S.vuelve || S.t < F.aviso || D.alcanza ? 'hidden' : '';   // antes del aviso no hay nada que rescatar
    $('#ver-carta').hidden = !S.carta || !D.carta; $('#mensaje').hidden = !S.mensaje; $('#frase').classList.toggle('doble', !S.foco && S.frase === VUELTA); $('#frase').classList.toggle('larga', !S.foco && S.frase.length > 40 && S.frase !== VUELTA); $('#frase').classList.toggle('media', !S.foco && S.frase.length > 31 && S.frase.length <= 40); pon($('#frase'), S.foco ? barras.find(x => x.id === S.foco)?.nombre ?? S.foco_nombre : S.frase);
    for (const b of barras) {
      const p = [0, 1].map(i => mezcla(b.g.plan[i], b.g.con[i], S.r)), o = b.g.plan, q = [0, 1].map(i => mezcla(b.g.sin[i], b.g.con[i], S.r)), va = limite(t, ...q), e = Math.max(...b.ids.map(id => V.nivel[id]));
      ancho(b.plan, ...o); ancho(b.toque, ...o); ancho(b.nuevo, ...p); b.nuevo.hidden = !S.r; ancho(b.real, q[0], va); ancho(b.cola, va, q[1]); b.cola.style.opacity = t > F.aviso ? .8 : 0; b.real.dataset.e = e; b.cola.dataset.e = Math.max(e, S.r < .6 && q[1] - o[1] > 7 ? 1 : 0); // lo que viene: ámbar si va a terminar tarde
     
      b.toque.setAttribute('aria-pressed', S.foco === b.id); for (const x of [b.plan, b.nuevo, b.real, b.cola]) x.classList.toggle('apagada', !!S.foco && S.foco !== b.id);
    }
    const f = $('#fecha'), o = $('#fecha output'), lugar = pct(limite(t, G0, G1)); f.style.left = `${lugar}%`; pon(o, escribir(t)); const media = o.offsetWidth / 2 + 4, campo = $('#cancha').clientWidth, px = lugar / 100 * campo; o.style.setProperty('--corre', `${Math.max(0, media - px) - Math.max(0, px + media - campo)}px`);
    for (const [k, x] of Object.entries({valuemin: t0, valuemax: t1, valuenow: Math.round(t), valuetext: `${escribir(t)}. Real ${Math.round(V.tr * 100)} %, plan ${Math.round(V.tp * 100)} %. ${senal}`})) f.setAttribute(`aria-${k}`, x);
    $('.k-nuevo').hidden = !S.r; pon($('#tocar'), !pausa ? 'Pausar' : !seq && !S.r && !D.alcanza && S.t === F.aviso ? 'Ver si nadie decide' : 'Reproducir'); $('#final').hidden = !seq; if (!escena) plano();
  }

  // ---- Las dos secuencias: cada una es una función del segundo en que va. Saltar al final es pedir el último -----------------------------
  const ABRIR = {dura: 15, en(s) {
    S.r = S.cuentas = 0; S.carta = S.mensaje = S.vuelve = S.cond = false; const avanza = (s - 7.2) / 5.4;
    S.t = s < 4.4 ? mezcla(t0, F.aviso, limite((s - .3) / 4.1)) : s < 7.2 ? mezcla(F.aviso, F.aviso + 12, (s - 4.4) / 2.8) : mezcla(F.aviso + 12, parada, mezcla(limite(avanza), suave(avanza), .5));
    S.frase = s < .5 ? '' : s < 4.4 ? BIEN : s < 9 ? CAMBIO : s < 12.2 ? D.textos.atraso : FRENO; S.trabaja = s < 12.2; S.frente = s < 10 ? 0 : 1;
  }};
  // La que se ve al entrar: avanza hasta hoy y se detiene. De ahí la persona rescata, deja correr lo que pasa si nadie decide o mueve la fecha a mano.
  const HASTA_HOY = {dura: 6.5, en(s) {
    S.r = S.cuentas = 0; S.carta = S.mensaje = S.vuelve = S.cond = false;
    S.t = mezcla(t0, F.aviso, limite((s - .3) / 4.1)); S.frase = s < .5 ? '' : s < 4.4 ? BIEN : s < 6.5 ? CAMBIO : HOY; S.trabaja = s < 4.4; S.frente = s < 4.4 ? 0 : 1;
  }}, ENTRADA = D.alcanza ? ABRIR : HASTA_HOY;
  // El rescate no borra el atraso en el lugar: vuelve al día del aviso, decide ahí y la obra avanza de nuevo.
  const rescatar = desde => ({dura: 10, en(s) {
    S.t = s < 2 ? mezcla(desde, F.aviso, tramo(s, .3, 1.4)) : mezcla(F.aviso, F.entrega_rescate, tramo(s, 2.8, 7)); S.r = tramo(s, 1.5, 2.2); S.cuentas = s < 7.2 ? 0 : s < 7.8 ? 1 : 2; S.cond = s > 8.4;
    S.vuelve = true; S.mensaje = s >= 1.5 && s < 7.2; S.frase = s < 2.8 ? (desde > F.aviso ? VUELTA : DECIDE) : s < 7 ? RITMO : FIN; S.carta = s > 8.9; S.trabaja = s > 2.8 && s < 7; S.frente = 1;
  }});
  // Cuando ya se aprobó en la demo: primero lo que habría pasado, y sigue solo con el rescate.
  const ANTES = 2.5, evitado = {dura: ANTES + 10, en(s) { rescatar(parada).en(Math.max(0, s - ANTES)); if (s < ANTES) S.frase = EVITAR; }};
  function correr(x) { seq = x; seg = 0; pausa = false; S.foco = null; x.en(0); if (LENTO.matches) saltar(); sucio = true; }
  function saltar() { if (seq) { seq.en(seq.dura); seq = null; pausa = true; S.trabaja = false; } sucio = true; }
  // Si alguien toma el control en medio de una secuencia, queda en uno de los dos futuros, no a medio camino.
  function soltar() { if (seq && seq !== ABRIR && seq !== HASTA_HOY) { S.r = 1; S.cuentas = 2; S.carta = S.cond = true; } seq = null; pausa = true; S.mensaje = S.vuelve = S.trabaja = false; S.frente = 1; }
  const decir = () => { S.frase = S.r ? (S.t >= F.entrega_rescate ? FIN : SIGUE) : S.t > F.aviso ? FRENO : S.t === F.aviso ? HOY : BIEN; };
  function mover(t) { soltar(); S.foco = null; S.t = limite(Math.round(t), t0, t1); decir(); sucio = true; }

  // ---- Edificio sin 3D: la misma información, vista de frente ---------------------------------------------------------------------------------
  function plano() {
    const s = $('#plano'), NS = 'http://www.w3.org/2000/svg', orden = Object.keys(PARTIDAS), alto = 100 / D.pisos, c = ['#2fd694', '#ffbf2e', '#ff4433'], partes = [], defs = document.createElementNS(NS, 'defs');
    const caja = (x, y, w, h, o) => { const e = document.createElementNS(NS, 'rect'); for (const [k, v] of Object.entries({x, y, width: w, height: h, ...o})) e.setAttribute(k, v); return e; };
    for (const i of [0, 1, 2]) { const p = document.createElementNS(NS, 'pattern'); for (const [k, v] of Object.entries({id: `trama${i}`, width: 3, height: 3, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)'})) p.setAttribute(k, v); p.append(caja(0, 0, 3, 3, {fill: c[i]})); if (i) p.append(caja(0, 0, i === 1 ? .7 : 1.5, 3, {opacity: .45})); defs.append(p); }
    const elegida = id => !S.foco || S.foco.split(' ').includes(id);
    for (const t of D.tareas) {
      const [a, b] = t.pisos, n = b - a + 1, juntas = D.tareas.filter(o => o.partida === t.partida && o.pisos[0] <= b && o.pisos[1] >= a), h = (alto - .7) / juntas.length, fila = juntas.length - 1 - juntas.indexOf(t), peor = S.foco ? V.nivel[t.id] : Math.max(...juntas.map(o => V.nivel[o.id])), paso = 99 / orden.length, w = paso - 1, x = 1 + orden.indexOf(t.partida) * paso, op = elegida(t.id) ? 1 : .15;
      for (let p = a; p <= b; p++) {
        const y = 102 - p * alto + fila * h, plan = limite(V.plan[t.id] * n - (p - a)), real = limite(V.real[t.id] * n - (p - a)), o = {fill: 'none', stroke: '#cfe4ff'};
        partes.push(caja(x, y, w, h - .25, {...o, 'stroke-width': .15, opacity: .4 * op})); if (plan > .01) partes.push(caja(x, y, w * plan, h - .25, {...o, fill: '#cfe4ff', 'fill-opacity': .13, 'stroke-width': .4, opacity: op})); if (real > .01) partes.push(caja(x, y, w * real, h - .25, {fill: `url(#trama${peor})`, opacity: op}));
      }
    }
    s.style.display = ''; s.removeAttribute('hidden'); s.setAttribute('viewBox', '0 0 100 103'); s.setAttribute('preserveAspectRatio', 'none'); s.replaceChildren(defs, ...partes);
  }

  // ---- Caja y plata que llega: se dibuja en una lámina de 640 x 720 --------------------------------------------------------------------------------
  const agua = {nivel: 1, pago: 1, sale: 1, banco: 0, linea: 0, fase: 0}, N = 30, lf = $('#flujo'), g = lf.getContext('2d');
  function flujo(dt, quieto) {
    const an = lf.clientWidth, px = Math.min(devicePixelRatio, 2); if (!an) return; if (lf.width !== Math.round(an * px)) { lf.width = Math.round(an * px); lf.height = Math.round(lf.clientHeight * px); }
    const chico = ANGOSTO.matches, va = (x, meta, v) => quieto ? meta : x + (meta - x) * (1 - Math.exp(-dt * v)), e = chico ? .44 : an / 640, corta = V.flujo < .05, rojo = V.linea < 5e5 && V.caja < 5e5;
    agua.nivel = V.caja < 5e5 ? 0 : limite(V.caja / lleno); // sin demora: el estanque y la cifra dicen lo mismo en el mismo cuadro
    agua.pago = va(agua.pago, V.flujo, 4); agua.sale = V.caja + V.linea >= 5e5 && V.tr < .999 ? 1 : 0; agua.linea = V.linea / lleno; agua.banco = va(agua.banco, V.banco, 4); if (!quieto) agua.fase += dt;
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
  const repetir = () => correr(ENTRADA), rescate = () => { if (D.alcanza) return; if (S.r) S.t = parada; if (S.t >= F.aviso) correr(rescatar(S.t)); };
  function alternar() { if (pausa && !seq) { const fin = S.r ? F.entrega_rescate : F.entrega_sin_actuar; if (S.t >= fin - 1) S.t = t0; S.frente = 1; S.foco = null; } pausa = !pausa; sucio = true; }
  function elegir(id) { const otra = S.foco !== id; soltar(); S.foco = otra ? id : null; S.foco_nombre = barras.find(b => b.id === id)?.nombre; if (!otra) decir(); if (completo && otra) { completo = false; armar(); } // se cierra para dejar ver el edificio
    sucio = true; }
  $('#rescatar').onclick = rescate; $('#inicio').onclick = repetir; $('#final').onclick = saltar; $('#tocar').onclick = alternar; $('#programa').onclick = () => { if (seq) { soltar(); decir(); } completo = !completo; S.foco = null; armar(); sucio = true; };
  // Un solo control del tiempo: se arrastra en cualquier parte de la Gantt. Un toque sin arrastrar, sobre una barra, la elige.
  const cancha = $('#cancha'), fechaEn = x => { const c = cancha.getBoundingClientRect(); return G0 + limite((x - c.left) / c.width) * (G1 - G0); }; let toque = null;
  cancha.addEventListener('pointerdown', e => { if (e.button) return; toque = {x: e.clientX, id: e.target.closest('[data-id]')?.dataset.id, mueve: false}; cancha.setPointerCapture(e.pointerId); if (!toque.id) { e.preventDefault(); $('#fecha').focus({preventScroll: true}); toque.mueve = true; if (!e.target.closest('#fecha')) mover(fechaEn(e.clientX)); } });
  cancha.addEventListener('pointermove', e => { if (!toque) return; if (Math.abs(e.clientX - toque.x) > 7) toque.mueve = true; if (toque.mueve) mover(fechaEn(e.clientX)); });
  cancha.addEventListener('pointerup', () => { if (toque && !toque.mueve && toque.id) elegir(toque.id); toque = null; }); cancha.addEventListener('pointercancel', () => { toque = null; });
  cancha.addEventListener('click', e => { if (!e.detail) { const id = e.target.closest('.b-toque')?.dataset.id; if (id) elegir(id); } }); // con el teclado
  $('#fecha').addEventListener('keydown', e => { const p = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 30, PageDown: -30}[e.key], a = e.key === 'Home' ? t0 : e.key === 'End' ? t1 : p && Math.round(S.t) + p; if (a === undefined) return; e.preventDefault(); mover(a); });
  addEventListener('keydown', e => { if (e.ctrlKey || e.metaKey || e.altKey || $('dialog[open]') || e.target.closest('select,input,#ejemplos')) return; const k = e.key.toLowerCase(); if (k === 'r') repetir(); else if (k === 'f') saltar(); else if (k === 'd') rescate(); else if (k === 'escape' && S.foco) elegir(S.foco); else if (k === ' ' && !e.target.closest('button')) { e.preventDefault(); alternar(); } });
  $('#ver-supuestos').onclick = () => { $('#supuestos').showModal(); $('#supuestos').scrollTop = 0; }; $('#ver-carta').onclick = () => { pon($('#copiado'), ''); $('#carta').showModal(); $('#carta').scrollTop = 0; };
  for (const d of document.querySelectorAll('dialog')) { for (const b of d.querySelectorAll('.cerrar')) b.onclick = () => d.close(); d.onclick = e => { if (e.target === d) d.close(); }; }
  if (document.body.classList.contains('fondo') && parent !== self) {   // de fondo del chat: con la carta o los supuestos abiertos, la obra pasa adelante para que el chat no los tape
    const avisar = () => parent.document.body.classList.toggle('obra-adelante', Boolean($('dialog[open]')));
    for (const d of document.querySelectorAll('dialog')) new MutationObserver(avisar).observe(d, {attributes: true, attributeFilter: ['open']});
    $('#rescatar').addEventListener('click', () => parent.postMessage({bunker: 'rescate', obra: caso ? 'el Colegio' : 'el Edificio T3', dias: caso || Number(p.get('dias') ?? 75) === 75 ? null : Number(p.get('dias'))}, location.origin), {once: true});   // Alba cuenta el rescate mientras se ve
    $('#enviar-carta').hidden = false; $('#enviar-carta').onclick = () => { $('#carta').close(); parent.postMessage({bunker: 'carta', asunto: D.carta.asunto, cuerpo: D.carta.texto}, location.origin); };   // se edita, se elige a quién y se envía en el chat
    avisar(); addEventListener('pagehide', () => parent.document.body.classList.remove('obra-adelante'));
  }
  $('#copiar').onclick = async () => {
    const texto = `${D.carta.asunto}\n\n${D.carta.texto}`; let ok = false;
    try { await navigator.clipboard.writeText(texto); ok = true; } catch { const a = nodo('textarea', 'oculto'); a.value = texto; $('#carta').append(a); a.select(); ok = document.execCommand('copy'); a.remove(); } // sin https, el navegador no da la otra forma
    pon($('#copiado'), ok ? 'Copiada' : 'No se pudo copiar. Selecciona el texto.');
  };

  // ---- Partida: sin nada, se detiene hoy; ?momento=inicio sigue sola hasta que la obra se frena; sin-actuar y rescate llegan directo a la imagen final.
  // Con &segundo=7 queda detenida en ese segundo de la secuencia: sirve para ensayar y para las fotos. ----------------------------------------------
  const momento = p.get('momento');
  correr(momento === 'inicio' || momento === 'sin-actuar' || momento === 'rescate' ? ABRIR : ENTRADA); if ((momento === 'sin-actuar' && !INCRUSTADA) || momento === 'rescate') saltar();   // en la conversación se ve andar
  if (decidido && !D.alcanza) correr(evitado); else if (momento === 'rescate') { rescate(); saltar(); }
  if (p.has('segundo')) { correr(D.alcanza ? ABRIR : decidido ? evitado : momento === 'rescate' ? rescatar(parada) : ABRIR); if (seq) { seg = limite(Number(p.get('segundo')) || 0, 0, seq.dura); seq.en(seg); pausa = true; } } pintar();
  if (p.get('3d') !== 'no') try {
    const {crear} = await import('./obra3d-escena.js'), E = crear($('#lienzo'), D), medir = () => { const alto = elige !== null && ANGOSTO.matches; $('#lienzo').style.height = alto ? `${Math.round($('#hueco').getBoundingClientRect().bottom + scrollY)}px` : ''; E.medir($('#hueco')); // en el teléfono, con el selector, la obra parte más abajo
      sucio = true; }; medir(); new ResizeObserver(medir).observe($('#hueco')); addEventListener('resize', medir); escena = E; $('#plano').style.display = 'none';
    $('#lienzo').addEventListener('webglcontextlost', () => { escena = null; $('#lienzo').hidden = true; sucio = true; });
  } catch { escena = null; $('#lienzo').hidden = true; console.info('Sin 3D: queda el edificio de frente.'); }
  await document.fonts.ready; sucio = true; document.body.dataset.listo = escena ? '3d' : 'plano'; window.obra3d = {estado: () => ({...S, parada, seq: !!seq, pausa}), vista: () => V, agua: () => ({...agua}), escena: () => escena}; requestAnimationFrame(ms => { ultimo = ms; cuadro(ms); });
}
iniciar().catch(e => { console.error(e); $('#falla').hidden = false; });
