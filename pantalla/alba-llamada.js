// Conversar con Alba por voz. El agente vive en ElevenLabs; las cifras las piden sus herramientas desde aquí, con la sesión de la persona.
// La llave nunca llega al navegador: /api/voz/sesion entrega una conexión firmada que vence sola.
import {API, AGENTES, OBRA, sesion, pedir} from './sesion.js';
import * as alba from './alba.js';
import {crear} from './alba-herramientas.js';

const BIBLIOTECA = new URL('voz/elevenlabs-cliente-1.44.0.js', import.meta.url).href, REMUESTREO = new URL('voz/libsamplerate-2.1.2.js', import.meta.url).href;
const ESTADOS = {quieta: '', conectando: 'Conectando…', escuchando: 'Te escucho', hablando: 'Alba está hablando', pensando: 'Consultando la obra…', escrita: 'Conversación escrita', error: ''};
const $ = s => document.querySelector(s);

let biblioteca;
const cargar = () => biblioteca ??= new Promise((listo, mal) => {
  const s = document.createElement('script'); s.src = BIBLIOTECA;
  s.onload = () => listo(window.ElevenLabsClient); s.onerror = () => { biblioteca = null; s.remove(); mal(new Error('biblioteca')); };
  document.head.append(s);
});

export function iniciar({elemento, obra = OBRA, mostrar = alba.senalar}) {
  elemento.innerHTML = `<div class="llamada" data-estado="quieta">
    <div class="llamada-barra"><button type="button" class="pri llamada-partir">Conversar con Alba</button>
      <button type="button" class="llamada-cortar" hidden>Cortar</button><span class="llamada-luz" aria-hidden="true"></span><span class="llamada-estado" role="status"></span></div>
    <p class="llamada-error" role="alert" hidden></p>
    <ol class="llamada-texto" aria-label="Transcripción" tabindex="0" hidden></ol></div>`;
  const caja = elemento.firstElementChild, de = c => caja.querySelector(`.llamada-${c}`), lista = de('texto');
  const propio = $('#alba-form'), antes = propio?.querySelector('input')?.placeholder;
  let turno = 0, charla = null, aparato = null, consultas = 0, hablando = false, escrita = false;

  const poner = (e, texto) => {
    caja.dataset.estado = e; de('estado').textContent = texto ?? ESTADOS[e];
    const viva = !['quieta', 'error'].includes(e);
    de('partir').hidden = viva; de('cortar').hidden = !viva; document.body.classList.toggle('en-llamada', viva);
    const a = $('#alba'); if (a) a.dataset.estado = {escuchando: 'escucha', hablando: 'habla', conectando: 'piensa', pensando: 'piensa'}[e] ?? 'lista';
    const campo = propio?.querySelector('input'); if (campo) campo.placeholder = viva ? 'También puedes escribirle aquí' : antes;
    // Mientras conecta no hay quién responda: lo escrito se guarda y se manda después. En cualquier otro estado se puede escribir.
    for (const c of propio?.querySelectorAll('input, button:not([type=button])') ?? []) c.disabled = e === 'conectando';
  };
  const alDia = () => poner(consultas ? 'pensando' : escrita ? 'escrita' : hablando ? 'hablando' : 'escuchando');
  const avisar = texto => { de('error').textContent = texto; de('error').hidden = !texto; };
  function anotar(quien, texto) {
    if (!/[\p{L}\d]/u.test(texto ?? '')) return;   // a veces llega solo «...»
    const li = document.createElement('li'), b = document.createElement('b'); li.className = quien; b.textContent = quien === 'alba' ? 'Alba' : 'Tú';
    li.append(b, ` ${texto.trim()}`); lista.append(li); lista.hidden = false; lista.scrollTop = lista.scrollHeight;
  }
  const borrar = () => { lista.replaceChildren(); lista.hidden = true; avisar(''); };

  function soltar() {
    const c = charla; turno++; charla = null; consultas = 0; hablando = false;
    if (aparato) { alba.cara.nivel = aparato; aparato = null; }
    c?.endSession().catch(() => {});
  }
  function cortar() {
    if (caja.dataset.estado === 'conectando') $('#alba')?.classList.add('activa');   // no alcanzó a conectar: queda el campo para escribir
    soltar(); poner('quieta');
  }

  async function partir(porEscrito = false) {
    const n = ++turno; borrar(); escrita = porEscrito; poner('conectando');
    $('#alba-callar')?.click();   // una sola Alba a la vez
    poner('conectando');
    // Lo que llegue de una conversación ya cortada se descarta.
    const vigente = f => (...a) => { if (n === turno) return f(...a); };
    // El aviso manda a seguir por texto: el campo para escribir tiene que quedar a la vista.
    const falla = texto => { soltar(); poner('error'); avisar(texto); $('#alba')?.classList.add('activa'); };
    try {
      if (!porEscrito && !navigator.mediaDevices?.getUserMedia) {
        avisar('El micrófono necesita HTTPS o abrir la página como localhost. Mientras, conversemos por escrito.');
        escrita = porEscrito = true;
      }
      if (!porEscrito) (await navigator.mediaDevices.getUserMedia({audio: true})).getTracks().forEach(t => t.stop());   // el permiso, antes de gastar una conexión
      if (n !== turno) return;
      const [{Conversation}, {conexion}] = await Promise.all([cargar(), pedir('/api/voz/sesion', {})]);
      if (n !== turno) return;
      const herramientas = crear({pedir, API, AGENTES, obra, senalar: vigente(mostrar), actualizar: async () => { if (n === turno) await alba.actualizar(); },
        mensajeVisible: () => !!document.querySelector('#mensaje, #consejo .borrador')?.offsetParent,
        ocupada: () => ['#persona', '#motivo'].some(q => $(q)?.value.trim()) || !!$('#mensaje') && $('#mensaje').value !== $('#mensaje').defaultValue});
      const c = await Conversation.startSession({
        signedUrl: conexion, connectionType: 'websocket', libsampleratePath: REMUESTREO,
        ...(porEscrito ? {textOnly: true} : {}),
        clientTools: Object.fromEntries(Object.entries(herramientas).map(([nombre, f]) => [nombre, async p => {
          if (n !== turno) return 'La conversación terminó.';
          consultas++; alDia();
          try { return await f(p); } finally { if (n === turno) { consultas--; alDia(); } }
        }])),
        onMessage: vigente(m => anotar((m.role ?? m.source) === 'user' ? 'tu' : 'alba', m.message)),
        onAgentResponseCorrection: vigente(m => { const u = [...lista.querySelectorAll('.alba')].at(-1), t = m?.corrected_agent_response; if (u && t) u.lastChild.textContent = ` ${t}`; }),
        onModeChange: vigente(({mode}) => { hablando = mode === 'speaking'; if (charla) alDia(); }),
        onError: vigente(m => console.warn('Alba:', m)),
        onDisconnect: vigente(d => d?.reason === 'error' ? falla('La conversación se cortó. Vuelve a intentarlo o sigue con Alba por texto.') : cortar()),
      });
      if (n !== turno) { c.endSession().catch(() => {}); return; }
      charla = c; alDia();
      if (!porEscrito) { aparato = alba.cara.nivel; alba.cara.nivel = () => charla?.getOutputVolume() ?? 0; }
      else $('#alba-texto')?.focus();
    } catch (e) {
      if (n !== turno) return;
      if (['NotAllowedError', 'NotFoundError', 'NotReadableError'].includes(e?.name) && !porEscrito) {
        await partir(true);
        if (charla) avisar(e.name === 'NotAllowedError' ? 'El micrófono está bloqueado en el navegador. Conversemos por escrito.' : 'No encuentro un micrófono. Conversemos por escrito.');
        return;
      }
      falla(e?.codigo === 429 ? e.message : 'La voz no está disponible ahora. Sigue con Alba por texto, aquí abajo.');
    }
  }

  de('partir').onclick = () => partir();
  de('cortar').onclick = cortar;
  // Durante la conversación, lo que se escribe abajo va al mismo agente.
  propio?.addEventListener('submit', ev => {
    if (!charla) return;
    ev.preventDefault(); ev.stopImmediatePropagation();
    const campo = propio.querySelector('input'), t = campo.value.trim(); campo.value = ''; if (!t) return;
    charla.sendUserMessage(t); anotar('tu', t);
  }, true);
  // Al salir no queda nada de esta persona para la que sigue.
  const irse = () => { soltar(); borrar(); poner('quieta'); };
  addEventListener('bunker:salir', irse); addEventListener('pagehide', irse);
  return {partir, cortar: irse};
}

const lugar = $('#alba-llamada');
if (lugar && sesion) {   // sin cuenta no hay voz: el servidor también la niega
  const hoja = document.createElement('link'); hoja.rel = 'stylesheet'; hoja.href = new URL('alba-llamada.css', import.meta.url).href; document.head.append(hoja);
  iniciar({elemento: lugar});
}
