// Centro de mando: dibuja a Alba y cuenta lo que hizo. Cada paso sale de lo que guardaron las API; no hay pasos de adorno.
const BASE = `http://${location.hostname}`, OBRA = encodeURIComponent(new URLSearchParams(location.search).get('obra') || 'edificio-t3-constructora');
const $ = s => document.querySelector(s), quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const plata = n => `$${Math.abs(Math.round(n)).toLocaleString('es-CL')} millones`;
const leer = u => fetch(u).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
const DESTINO = {calendario: 'la inmobiliaria', traspaso: 'los contratistas', compra: 'el proveedor', linea: 'el banco'};

// --- Lo que hizo ---
function pasos(a, caja, cobro) {
  const p = a?.propuesta, l = [];
  if (!p || ['cerrado', 'reemplazado'].includes(p.seguimiento)) {
    l.push(['', caja.mes_sin_caja ? `Proyecté la caja: en el peor mes faltan <b>${plata(caja.saldo_peor)}</b>` : `Proyecté la caja: en el peor mes quedan <b>${plata(caja.saldo_peor)}</b>`]);
    if (p) l.push(p.seguimiento === 'cerrado' ? ['persona', `<b>${esc(a.decidido_por)}</b> rechazó mi última propuesta`] : ['', 'Volví a calcular: ya no hay nada que decidir']);
    if (p?.seguimiento === 'cerrado' && a.vigente === false && p.sin_actuar?.sin_caja) l.push(['espera', 'La caja cambió: falta que pidas calcular de nuevo']);
    if (cobro) l.push(['espera', cobro.pago_anunciado ? `${esc(cobro.id)}: sigo el pago anunciado` : `${esc(cobro.id)}: espero saber cuándo lo pagan`]);
    return l;
  }
  const o = p.opciones.find(x => x.id === p.opcion), malas = p.opciones.filter(x => x.por_que_no.length).length;
  if (p.origen?.cita) l.push(['', `Leí el correo: «${esc(p.origen.cita)}»`]);
  else if (p.origen?.texto) l.push(['', 'Detecté que un pago se atrasa']);
  if (p.ronda) l.push(['persona', 'No aceptaron la propuesta anterior']);
  l.push(['', `Calculé el plazo: <b>${p.evento.dias_pago} días</b> en vez de ${p.evento.dias_pactados}`]);
  l.push(['', p.sin_actuar.sin_caja ? `Proyecté la caja: en ${esc(p.sin_actuar.mes_peor)} faltan <b>${plata(p.sin_actuar.saldo_peor)}</b>` : 'Proyecté la caja: alcanza']);
  l.push(['', `Comparé <b>${p.opciones.length} opciones</b>${malas ? ` y descarté ${malas}: dejan a alguien sin caja o no alcanzan` : ''}`]);
  if (o && p.mensaje) l.push(['', `Redacté el mensaje para ${DESTINO[o.id] ?? 'la contraparte'}`]);
  if (p.seguimiento === 'espera_decision') l.push(['espera', 'Espero tu decisión']);
  else {
    l.push(['persona', `<b>${esc(a.decidido_por)}</b> aprobó: ${esc(o?.nombre ?? '')}`]);
    if (p.seguimiento === 'aplicado') l.push(['persona', `<b>${esc(p.respuesta?.persona)}</b> anotó que aceptaron`], ['', 'Actualicé la proyección de la caja']);
    else if (p.seguimiento === 'no_aceptado') l.push(['persona', 'No aceptaron'], ['espera', 'Falta que pidas la propuesta que sigue']);
    else l.push(['espera', 'Espero que anotes la respuesta']);
  }
  return l;
}
new ResizeObserver(() => { const h = $('#hizo'); h.scrollTop = h.scrollHeight; }).observe($('#hizo'));   // si Alba habla y queda menos espacio, se ve lo último
let visto = '', turno = 0;
async function contar() {
  const n = ++turno;
  const [avisos, caja, cobros] = await Promise.all([leer(`${BASE}:19007/avisos?proyecto=${OBRA}`), leer(`${BASE}:19005/proyectos/${OBRA}/caja`), leer(`${BASE}:19007/proyectos/${OBRA}/cobros`).catch(() => [])]);
  if (n !== turno) return;
  const a = avisos.find(x => x.propuesta?.agente === 'consejero'), l = pasos(a, caja, cobros.find(x => !x.pagado)), clave = JSON.stringify(l);
  if (clave === visto) return quitarAhora();
  visto = clave;
  $('#hizo ol').innerHTML = l.map(([c, t], i) => `<li class="${c}" style="animation-delay:${i * 260}ms">${t}</li>`).join('');
  setTimeout(() => { const h = $('#hizo'); h.scrollTo({top: h.scrollHeight, behavior: quieto ? 'auto' : 'smooth'}); }, l.length * 260);
}
const quitarAhora = () => $('#hizo .ahora')?.remove();
const trabajando = () => $('#consejo').inert;
const ESTADOS = {habla: 'Te explico', escucha: 'Te escucho', piensa: 'Pensando…'};
function estado() {
  const e = $('#alba').dataset.estado, fallo = !$('#error').hidden;
  const t = trabajando() ? 'Trabajando…' : ESTADOS[e] ?? (fallo && !/nada que decidir/i.test($('#error').textContent) ? 'Necesito que revises esto' : $('.alerta') ? 'Encontré un problema' : $('.espera') && $('.portada.espera') ? 'Esperando una respuesta' : $('.portada') ? 'Todo en orden' : 'Conectando…');
  const s = $('#estado span'); if (s.textContent !== t) s.textContent = t;
}
// Mientras la pantalla espera a la API, se muestra el mismo texto que el botón que se apretó.
new MutationObserver(() => {
  if (trabajando()) { const b = [...document.querySelectorAll('#consejo button')].find(x => x.textContent.endsWith('…')); if (b && !$('#hizo .ahora')) { $('#hizo ol').insertAdjacentHTML('beforeend', `<li class="ahora">${esc(b.textContent)}</li>`); $('#hizo').scrollTop = 1e6; } }
  else quitarAhora();
  estado();
}).observe($('#consejo'), {attributes: true, attributeFilter: ['inert']});
new MutationObserver(() => { contar().catch(() => {}); estado(); }).observe($('#consejo'), {childList: true});
for (const s of ['#alba', '#error']) new MutationObserver(estado).observe($(s), {attributes: true, attributeFilter: ['data-estado', 'hidden']});

// --- Esfera: puntos sobre una esfera. El pulso sigue el volumen de la voz, que alba.js deja en el radio de #alba-onda. ---
const lienzo = $('#esfera'), g = lienzo.getContext('2d'), N = 1150, ORO = Math.PI * (3 - Math.sqrt(5));
const puntos = Array.from({length: N}, (_, i) => { const y = 1 - 2 * (i + .5) / N, r = Math.sqrt(1 - y * y); const d = .95 + Math.random() * .1, q = i * ORO + Math.random() * .12; return [Math.cos(q) * r * d, y * d, Math.sin(q) * r * d, Math.random() * 6.3]; });
const CALMA = [95, 227, 191], ALERTA = [255, 128, 66], MIRA = [143, 208, 255];
let color = [...CALMA], giro = 0, prisa = .25, pulso = 0, antes = 0;
function dibujar(ms) {
  const dt = Math.min(.05, (ms - antes) / 1000); antes = ms;
  const k = Math.min(devicePixelRatio, 2), w = lienzo.clientWidth, h = lienzo.clientHeight;
  if (lienzo.width !== Math.round(w * k) || lienzo.height !== Math.round(h * k)) { lienzo.width = Math.round(w * k); lienzo.height = Math.round(h * k); }
  const e = $('#alba').dataset.estado, piensa = trabajando() || e === 'piensa', t = ms / 1000;
  const meta = e === 'escucha' ? MIRA : $('.portada.alerta') ? ALERTA : CALMA;
  color = color.map((c, i) => c + (meta[i] - c) * Math.min(1, dt * 3));
  prisa += ((piensa ? 2.6 : e === 'habla' ? .6 : .22) - prisa) * Math.min(1, dt * 3); giro += prisa * dt;
  const voz = e === 'habla' ? (Number($('#alba-onda').getAttribute('r')) - 92) / 7 : 0; pulso += (Math.max(0, voz) - pulso) * .3;
  g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, w, h);
  const R = Math.min(w, h) * .33, cx = w / 2, cy = h / 2, rgb = color.map(Math.round).join(','), cg = Math.cos(giro), sg = Math.sin(giro);
  const halo = g.createRadialGradient(cx, cy, 0, cx, cy, R * 1.5); halo.addColorStop(0, `rgba(${rgb},${.26 + pulso * .3})`); halo.addColorStop(1, `rgba(${rgb},0)`); g.fillStyle = halo; g.fillRect(0, 0, w, h);
  for (const [x, y, z, f] of puntos) {
    const onda = 1 + Math.sin(t * 1.7 + f + y * 4) * (.025 + (piensa ? .05 : 0)) + pulso * .22 * Math.sin(f * 3 + t * 9);
    const X = (x * cg - z * sg) * onda, Z = (x * sg + z * cg) * onda, Y = y * onda, p = 1 / (1.9 - Z * .55) * 1.9, luz = (Z + 1) / 2;
    g.fillStyle = `rgba(${rgb},${.1 + luz * luz * .85})`; const s = (.5 + luz * 1.35) * p; g.fillRect(cx + X * R * p - s / 2, cy + Y * R * p - s / 2, s, s);
  }
  g.lineWidth = 1.2;
  for (const [r, v, largo, a] of [[1.28, .5, 1.5, .75], [1.28, .5, .5, .3], [1.4, -.32, 2.2, .35]]) { const d = giro * v + (largo === .5 ? 2.6 : 0); g.strokeStyle = `rgba(${rgb},${a})`; g.beginPath(); g.arc(cx, cy, R * r, d, d + largo); g.stroke(); }
  if (!quieto) requestAnimationFrame(dibujar);
}
if (quieto) { dibujar(0); for (const s of ['#alba', '#consejo']) new MutationObserver(() => dibujar(performance.now())).observe($(s), {childList: true, attributes: true}); addEventListener('resize', () => dibujar(performance.now())); }
else requestAnimationFrame(dibujar);
contar().catch(() => {}); estado();
// Al pasar de una pantalla a la otra se sigue en la misma obra
document.querySelectorAll('nav a[href="planilla.html"]').forEach(a => { a.href += location.search; });
