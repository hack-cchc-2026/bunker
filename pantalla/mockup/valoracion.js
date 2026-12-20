// Solo enviamos el identificador y el voto. Los ejemplos sin identificador quedan en la pestaña.
const pendientes = new Set();
const errores = new Set();
const votos = new Map();
const comentarios = new Map(), borradores = new Map();
const esc = t => String(t).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
const caja = id => !votos.get(id) ? '' : comentarios.get(id) ? `<q>${esc(comentarios.get(id))}</q> <button type="button" data-editar>Editar</button>`
  : `<input maxlength="500" aria-label="Comentario para Alba" placeholder="${votos.get(id) === 'no' ? '¿Qué estuvo mal?' : '¿Qué te sirvió?'}" value="${esc(borradores.get(id) ?? '')}"><button type="button" data-comentar>Enviar comentario</button>`;
const conectados = new WeakSet();

export function activarVotos(log) {
  if (conectados.has(log)) return;
  conectados.add(log);
  const doc = log.ownerDocument;
  if (!doc.querySelector('link[data-estilo-voto]')) {
    const css = doc.createElement('link');
    css.rel = 'stylesheet';
    css.dataset.estiloVoto = '';
    css.href = new URL('./valoracion.css', import.meta.url).href;
    doc.head.append(css);
  }
  log.addEventListener('input', e => { const g = e.target.closest('[data-respuesta]'); if (g) borradores.set(g.dataset.respuesta, e.target.value); });
  log.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('[data-comenta] input')) { e.preventDefault(); e.target.nextElementSibling.click(); } });
  log.addEventListener('click', async e => {
    const boton = e.target.closest('button[data-voto],button[data-comentar],button[data-editar]');
    if (!boton) return;
    const grupo = boton.closest('[data-respuesta]');
    const id = grupo.dataset.respuesta;
    if (pendientes.has(id)) return;
    const comenta = 'comentar' in boton.dataset, texto = comenta ? (borradores.get(id) ?? '').trim() : '';
    if ('editar' in boton.dataset) { borradores.set(id, comentarios.get(id)); comentarios.delete(id); grupo.querySelector('[data-comenta]').innerHTML = caja(id); grupo.querySelector('[data-comenta] input').focus(); return; }
    if (comenta && !texto) return grupo.querySelector('[data-comenta] input').focus();
    const voto = comenta ? votos.get(id) : votos.get(id) === boton.dataset.voto ? null : boton.dataset.voto;
    const pintar = () => {
      for (const g of doc.querySelectorAll('[data-respuesta]')) {
        if (g.dataset.respuesta !== id) continue;
        g.querySelector('[role=status]').textContent = estado(id);
        g.querySelector('[data-comenta]').innerHTML = caja(id);
        for (const b of g.querySelectorAll('[data-voto]')) {
          b.setAttribute('aria-pressed', String(votos.get(id) === b.dataset.voto));
          b.disabled = pendientes.has(id);
        }
      }
    };
    const anterior = votos.get(id);
    votos.set(id, voto);
    const antes = comentarios.get(id);
    comentarios.set(id, texto);
    if (!grupo.dataset.mensaje) return pintar();
    pendientes.add(id);
    errores.delete(id);
    pintar();
    try {
      const r = await fetch('/v1/valoraciones', {
        method:'POST', headers:{'Content-Type':'application/json','X-Bunker-Pantalla':'1'},
        body:JSON.stringify({mensaje_id:Number(grupo.dataset.mensaje), obra_id:grupo.dataset.obra || null, voto, ...(texto && {comentario:texto})}),
        signal:AbortSignal.timeout(10000)
      });
      if (!r.ok || (await r.json()).voto !== voto) throw new Error();
    } catch {
      votos.set(id, anterior);
      comentarios.set(id, antes);
      errores.add(id);
    } finally {
      pendientes.delete(id);
      pintar();
    }
  });
}

function estado(id) {
  if (errores.has(id)) return 'No se pudo confirmar el voto. Intenta de nuevo.';
  if (pendientes.has(id)) return 'Guardando…';
  return votos.get(id) && id.startsWith('local-') ? 'Solo en esta pestaña' : '';
}

export function valoracion(canal, indice, mensaje, obra, inicial, comentario) {
  const real = Number.isSafeInteger(mensaje) && mensaje > 0;
  const id = real ? 'm-' + mensaje : 'local-' + encodeURIComponent(canal + '/' + indice);
  if (!votos.has(id) && inicial) { votos.set(id, inicial); comentarios.set(id, comentario); }
  const destino = real ? `data-mensaje="${mensaje}" data-obra="${encodeURIComponent(obra || '')}"` : '';
  const boton = (v, texto) => `<button type="button" data-voto="${v}" title="${texto}" aria-label="${texto}" aria-pressed="${votos.get(id) === v}"><svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true"><path d="M3 10h4v11H3zM7 10l5-7q1-1 2 0 1 1 0 5h5q3 0 2 4l-2 7q-.5 2-3 2H7z"/></svg></button>`;
  return `<span class="voto-alba" role="group" aria-label="Valorar respuesta de Alba" data-respuesta="${id}" ${destino}>${boton('si','Me gusta')}${boton('no','No me gusta')}<small role="status">${estado(id)}</small><span data-comenta>${caja(id)}</span></span>`;
}
