// Con qué prompts piensa Alba y qué APIs tiene conectadas. Todo viene del servidor; una llave guardada nunca vuelve aquí.
const $ = (s, en = document) => en.querySelector(s);
const pedir = async (ruta, method = 'GET', cuerpo) => {
  let r;
  try { r = await fetch(`/v1/${ruta}`, {method, signal: AbortSignal.timeout(50_000), headers: {'X-Bunker-Pantalla': '1', ...(cuerpo && {'Content-Type': 'application/json'})}, ...(cuerpo && {body: JSON.stringify(cuerpo)})}); }
  catch { throw new Error('No hay conexión. Intenta de nuevo.'); }
  const j = await r.json().catch(() => null);
  if (!r.ok) throw Object.assign(new Error(typeof j?.detail === 'string' ? j.detail : 'No pudimos hacerlo. Intenta de nuevo.'), {codigo: r.status});
  return j;
};
const crear = (tipo, texto, clase = '') => Object.assign(document.createElement(tipo), {textContent: texto, className: clase});

async function cerebro() {
  try {
    const c = await pedir('cerebro');
    $('#modelo').textContent = c.modelo ? `${c.modelo}${c.propio ? ', con tu cuenta' : ''}` : 'Sin modelo: solo reglas';
    $('#prompts').replaceChildren(...c.prompts.map(p => {
      const d = crear('details', '');
      const s = crear('summary', p.titulo);
      s.append(crear('small', p.activo ? p.cuando : `${p.cuando}. Apagado`));
      d.append(s, crear('pre', p.texto));
      return d;
    }));
  } catch (e) { $('#modelo').textContent = e.message; }
}

const DICE = {
  openai: c => `Llave terminada en ${c.llave_termina_en}, modelo ${c.modelo}`,
  resend: c => `Llave terminada en ${c.llave_termina_en}, escribe desde ${c.remitente}`,
};
function pintar(r) {
  $('#apis-dice').textContent = 'Conecta las cuentas de tu empresa para que Alba las use.';
  $('#apis-lista').hidden = false;
  for (const s of Object.keys(DICE)) {
    const f = $(`#${s}`), c = r[s];
    $('.como', f).textContent = c.conectado ? DICE[s](c) : 'Sin conectar';
    $('.datos', f).hidden = c.conectado;
    $('.quitar', f).hidden = !c.conectado;
  }
}
const sirve = m => /^gpt-/.test(m) && !/(audio|realtime|image|transcribe|tts|search|codex|instruct|-pro|healthcare)/.test(m) && !/\d{4}-\d\d-\d\d$/.test(m);
const soloLlave = f => { $('.cual', f).hidden = true; $('.datos button', f).textContent = 'Revisar llave'; };
const ENVIAR = {
  async openai(f, dice) {
    const llave = f.llave.value.trim();
    if (!$('.cual', f).hidden) { const r = await pedir('conexiones/openai', 'PUT', {llave, modelo: f.modelo.value}); soloLlave(f); return r; }
    const modelos = (await pedir('conexiones/openai/modelos', 'POST', {llave})).modelos.filter(sirve);
    if (!modelos.length) throw new Error('Esa cuenta no tiene modelos para conversar.');
    f.modelo.replaceChildren(...modelos.map(m => new Option(m, m)));
    f.modelo.value = modelos.find(m => /luna|mini/.test(m)) ?? modelos[0];
    $('.cual', f).hidden = false; $('.datos button', f).textContent = 'Conectar';
    dice.textContent = 'Llave aceptada. Elige el modelo.';
  },
  resend: f => pedir('conexiones/resend', 'PUT', {llave: f.llave.value.trim(), remitente: f.remitente.value.trim(), recibe_en: f.recibe_en.value.trim() || null, autorizados: f.autorizados.value.split(/[,;\s]+/).filter(Boolean)}),
};
for (const s of Object.keys(DICE)) {
  const f = $(`#${s}`), dice = $('.dice', f);
  const hacer = async (boton, accion, listo) => {
    boton.disabled = true; dice.textContent = 'Revisando…';
    try { const r = await accion(); if (r) { pintar(r); f.reset(); dice.textContent = listo; cerebro(); } }
    catch (e) { dice.textContent = e.message; }
    finally { boton.disabled = false; }
  };
  f.addEventListener('submit', e => { e.preventDefault(); hacer($('.datos button', f), () => ENVIAR[s](f, dice), 'Listo, quedó conectada.'); });
  $('.quitar', f).onclick = e => hacer(e.currentTarget, () => pedir(`conexiones/${s}`, 'DELETE'), 'Quitamos la llave de Bunker.');
}
$('#openai').llave.addEventListener('input', () => soloLlave($('#openai')));

cerebro();
pedir('conexiones').then(pintar).catch(e => { $('#apis-dice').textContent = e.codigo === 404 ? 'En esta instalación no se pueden conectar cuentas.' : e.message; });
