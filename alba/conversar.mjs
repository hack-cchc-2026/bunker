// Conversa por escrito con el agente de verdad y muestra qué herramienta usó y qué contestó. Gasta cuota de ElevenLabs: pocas frases.
//   BUNKER_SESION=<cookie> node alba/conversar.mjs http://127.0.0.1:19009 edificio-t3-constructora "¿Cómo está mi obra?" "¿Y si me pagan a 75 días?"
import {crear} from '../pantalla/alba-herramientas.js';

const [origen, obra, ...frases] = process.argv.slice(2), cookie = `bunker_sesion=${process.env.BUNKER_SESION ?? ''}`;
async function pedir(url, cuerpo) {
  const r = await fetch(origen + url, {headers: {cookie, 'content-type': 'application/json'}, ...(cuerpo && {method: 'POST', body: JSON.stringify(cuerpo)})});
  if (!r.ok) throw Object.assign(new Error(`el servidor respondió ${r.status} en ${url}`), {codigo: r.status});
  return r.json();
}
const herramientas = crear({pedir, API: '/api/caja', AGENTES: '/api/agentes', obra, senalar: m => console.log(`   [pantalla: ${m}]`)});
const {conexion} = await pedir('/api/voz/sesion', {});
const ws = new WebSocket(conexion, 'convai'), manda = x => ws.send(JSON.stringify(x));
let reloj, desde;
const seguir = (ms = 4000) => { clearTimeout(reloj); reloj = setTimeout(() => {
  const f = frases.shift(); if (!f) return ws.close();
  console.log(`\nTÚ:   ${f}`); desde = Date.now(); manda({type: 'user_message', text: f}); seguir(45000);
}, ms); };
ws.onopen = () => { manda({type: 'conversation_initiation_client_data', conversation_config_override: {conversation: {text_only: true}}}); seguir(); };
ws.onclose = e => { clearTimeout(reloj); console.log(`\nCerrada: ${e.code} ${e.reason}`); };
ws.onmessage = async ({data}) => {
  const m = JSON.parse(data);
  if (m.type === 'ping') return manda({type: 'pong', event_id: m.ping_event.event_id});
  if (m.type === 'agent_response') { console.log(`ALBA: ${m.agent_response_event.agent_response}${desde ? `   (${((Date.now() - desde) / 1000).toFixed(1)} s)` : ''}`); seguir(); }
  if (m.type === 'client_tool_call') {
    clearTimeout(reloj);
    const {tool_name, tool_call_id, parameters} = m.client_tool_call, f = herramientas[tool_name], result = f ? await f(parameters) : 'Esa herramienta no existe.';
    console.log(`   → ${tool_name}(${JSON.stringify(parameters)}) = ${result}`);
    manda({type: 'client_tool_result', tool_call_id, result, is_error: !f}); seguir(45000);
  }
  if (m.type === 'client_error') console.log('   error del agente:', JSON.stringify(m));
};
