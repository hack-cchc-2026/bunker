// El Excel abierto encima de la página, sin salir del flujo: sus hojas, lo que cambió marcado con lo que decía antes, y la descarga.
// Los textos vienen del archivo de una persona: entran con textContent, nunca como HTML.
const nodo = (tipo, clase, texto, ...hijos) => { const n = document.createElement(tipo); if (clase) n.className = clase; if (texto) n.textContent = texto; n.append(...hijos.filter(Boolean)); return n; };
const CLARO = /^(D9D9D9|E8F3EF|FFFFFF)$/;

function tabla(h) {
  const t = nodo('table'), anchos = nodo('colgroup'), px = h.anchos.map(a => Math.round(a < 5 ? a * 6 : a * 8.6));
  for (const a of px) { const c = nodo('col'); c.style.width = `${a}px`; anchos.append(c); }
  t.style.width = `${px.reduce((a, b) => a + b, 0)}px`; t.append(anchos);
  let orden = 0;
  h.filas.forEach((fila, i) => {
    const tr = nodo('tr', i + 1 === h.cabeza ? 'cabeza' : i + 1 < h.cabeza ? 'sobre' : '');
    for (const c of fila) {
      const td = nodo(i + 1 === h.cabeza ? 'th' : 'td', c.n ? 'negrita' : '');
      if (c.a) td.colSpan = c.a;
      if (c.f) { td.style.background = `#${c.f}`; if (!CLARO.test(c.f)) td.style.color = '#fff'; }
      if (c.antes !== undefined) { td.classList.add('cambio'); td.style.setProperty('--n', Math.min(orden++, 24)); td.append(nodo('s', '', c.antes || 'Sin fecha'), nodo('b', '', c.t)); }
      else if (c.t) td.append(nodo('span', '', c.t));
      tr.append(td);
    }
    t.append(tr);
  });
  return t;
}

/** Abre la ventana. `ruta`: de dónde sale el archivo. `bajar`: lo descarga. `pasos`: quién hizo qué, si se sabe. Devuelve lo leído. */
export async function abrirExcel({ruta, bajar, nota, pasos = []}) {
  if (!document.querySelector('link[href^="ventana-excel.css"]')) document.head.append(Object.assign(nodo('link'), {rel: 'stylesheet', href: 'ventana-excel.css'}));
  const r = await fetch(ruta, {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(60_000)});
  const x = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof x.detail === 'string' ? x.detail : 'No pude abrir el archivo. Toca de nuevo');
  const desde = document.activeElement, alto = scrollY;   // al cerrar, la persona sigue donde estaba
  const d = nodo('dialog', 'excel'), hoja = nodo('div', 'x-hoja'), hojas = nodo('div', 'x-hojas'), cerrar = Object.assign(nodo('button', 'x-cerrar', 'Cerrar'), {type: 'button'}), baja = Object.assign(nodo('button', 'x-bajar', 'Descargar Excel'), {type: 'button'}), dice = nodo('p', 'x-nota', nota);
  d.setAttribute('aria-labelledby', 'x-nombre'); hojas.setAttribute('role', 'group'); hojas.setAttribute('aria-label', 'Hojas del Excel'); hoja.tabIndex = 0; dice.setAttribute('role', 'status');
  const nombre = nodo('h2', '', x.nombre); nombre.id = 'x-nombre';
  const cambios = x.cambios ? `${x.cambios === 1 ? 'Una partida cambió' : `${x.cambios} partidas cambiaron`} de fecha` : 'Sin cambios de fecha';
  d.append(nodo('header', '', '', nodo('div', '', '', nombre, nodo('p', 'x-cambios', cambios)), cerrar),
    ...(pasos.length ? [nodo('ol', 'x-pasos', '', ...pasos.map(([quien, hizo, permiso, nivel], i) => { const li = nodo('li', `p-${nivel}`, '', nodo('b', '', quien), nodo('span', '', hizo), nodo('em', '', permiso)); li.style.setProperty('--n', i); return li; }))] : []),
    hojas, hoja, nodo('footer', '', '', dice, baja));
  const mostrar = i => {
    const h = x.hojas[i];
    hoja.replaceChildren(tabla(h), ...(h.mas ? [nodo('p', 'x-mas', `Y ${h.mas} filas más en el Excel.`)] : [])); hoja.scrollTo(0, hoja.querySelector('.cabeza')?.offsetTop ?? 0); hoja.setAttribute('aria-label', `Hoja ${h.nombre}`);
    [...hojas.children].forEach((b, k) => b.setAttribute('aria-pressed', k === i));
  };
  x.hojas.forEach((h, i) => { const b = Object.assign(nodo('button', '', h.nombre), {type: 'button'}); b.onclick = () => mostrar(i); hojas.append(b); });
  cerrar.onclick = () => d.close(); d.onclick = e => { if (e.target === d) d.close(); }; d.onclose = () => { d.remove(); desde?.focus({preventScroll: true}); scrollTo({top: alto, behavior: 'instant'}); };
  baja.onclick = () => bajar(baja, dice);
  document.body.append(d); d.showModal(); mostrar(0); hoja.focus({preventScroll: true});
  return x;
}
