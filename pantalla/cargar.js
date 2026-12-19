// Cargar una obra desde Excel. La API lee y revisa la planilla; aquí solo se muestra lo que entendió.
import {API, OBRA, sesion, subir, campoNombre} from './sesion.js';
import {ofrecer} from './cobro.js';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
const plata = n => `${n < 0 ? '−' : ''}$${Math.abs(n).toLocaleString('es-CL', {maximumFractionDigits: Math.abs(n) < 10 ? 1 : 0})} millones`;
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const mes = (inicio, n = 1) => { const [a, m] = inicio.split('-').map(Number), t = a * 12 + m - 1 + n - 1; return `${MESES[t % 12]} de ${Math.floor(t / 12)}`; };
$('#plantilla').href = `${API}/planillas/plantilla`;
$('#ejemplo').hidden = !OBRA;
$('#ejemplo').href = `${API}/proyectos/${encodeURIComponent(OBRA ?? '')}/planilla`;

let archivo = null, turno = 0;   // turno: si se elige otro archivo, la respuesta anterior ya no vale
function falla(texto) { $('#error').textContent = texto; $('#error').hidden = !texto; }
async function enviar(ruta) {
  let r;
  try { r = await subir(API + ruta, archivo); }
  catch { throw new Error('No hay conexión con Bunker, o el archivo cambió después de elegirlo. Elígelo otra vez.'); }
  const d = await r.json().catch(() => ({}));
  if (r.ok) return d;
  throw new Error(Array.isArray(d.detail) ? d.detail.map(e => e.mensaje || e.msg).join(' · ') : d.detail || 'La carga no resultó. Intenta de nuevo.');
}
function mostrar(html) { const s = $('#resultado'); s.innerHTML = html; s.hidden = false; s.focus({preventScroll: true}); s.scrollIntoView({block: 'nearest'}); }

function errores(r) {
  const n = r.errores.length;
  mostrar(`<h2>Hay ${n === 1 ? 'un dato' : `${n} datos`} por corregir</h2><p>${esc(archivo.name)}: no se guardó nada. Corrige la planilla y elígela otra vez.</p>
    <table class="corregir"><thead><tr><th>Hoja</th><th>Celda</th><th>Qué hacer</th></tr></thead><tbody>${r.errores.slice(0, 50).map(e =>
      `<tr><td>${esc(e.hoja || '—')}</td><td>${esc(e.celda || '—')}</td><td>${esc(e.mensaje)}</td></tr>`).join('')}</tbody></table>
    ${n > 50 ? `<p>Y ${n - 50} más.</p>` : ''}`);
}
function entendido(r) {
  const {obra: o, caja: c} = r, peor = c.saldo_peor;
  mostrar(`<h2>Esto entendió Bunker de ${esc(archivo.name)}</h2>
    <p><b>${esc(o.nombre)}</b>, vista por la ${esc(o.rol)}. De ${mes(o.mes_inicio)} a ${mes(o.mes_final)}. ${o.mes_actual ? `Cerrada hasta ${mes(o.mes_inicio, o.mes_actual)}.` : 'Sin meses cerrados.'} Caja inicial: ${plata(o.caja_inicial)}.</p>
    ${peor == null ? '' : `<p>${peor < 0 ? 'Le falta caja. En el peor mes queda en' : 'La caja alcanza. En el peor mes queda en'}<br><span class="cifra ${peor < 0 ? 'mala' : ''}">${plata(peor)}</span><br>${mes(o.mes_inicio, c.mes_peor)}</p>`}
    ${r.avisos.map(a => `<p class="ojo">${esc(a)}</p>`).join('')}
    <details open><summary>${r.partidas.length} partidas</summary><table><thead><tr><th>Partida</th><th>Ingreso o egreso</th><th>Total</th></tr></thead><tbody>${r.partidas.map(p =>
      `<tr><td>${esc(p.nombre)}</td><td>${esc(p.sentido)}</td><td>${plata(p.total)}</td></tr>`).join('')}</tbody></table></details>
    <form>${campoNombre}<p><button class="pri">Crear la obra</button></p></form>`);
  $('#resultado form').onsubmit = crear;
}
async function crear(e) {
  e.preventDefault();
  const boton = e.target.querySelector('button'), persona = $('#persona')?.value.trim();
  if (!sesion && !persona) return falla('Escribe tu nombre.');
  boton.disabled = $('#archivo').disabled = true; falla('');   // sin otro archivo hasta saber si se creó
  try {
    const o = await enviar(sesion ? '/planillas' : `/planillas?persona=${encodeURIComponent(persona)}`);
    $('#archivo').value = '';
    mostrar(`<h2>Obra creada</h2><p><b>${esc(o.nombre)}</b> ya está en Bunker.</p>${o.rol === 'constructora'
      ? `<p><a class="boton pri" href="mando.html?obra=${encodeURIComponent(o.id)}">Abrir la obra</a></p>` : '<p>La revisión diaria ya la incluye. El centro de mando, por ahora, es solo para constructoras.</p>'}`);
    ofrecer(o, true);
  } catch (x) { falla(x.message); boton.disabled = false; }
  finally { $('#archivo').disabled = false; }
}
$('#archivo').onchange = async e => {
  archivo = e.target.files[0]; falla(''); $('#resultado').hidden = true;
  const yo = ++turno;
  if (!archivo) return;
  try { const r = await enviar('/planillas/revisar'); if (yo === turno) (r.lista ? entendido : errores)(r); }
  catch (x) { if (yo === turno) falla(x.message); }
  e.target.value = '';   // así se puede elegir el mismo archivo ya corregido
};
