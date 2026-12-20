import {leerDecisiones} from './mockup/decisiones.js';
// La aplicación: un solo menú y el contenido al lado. La portada (Alba) nunca se descarga, así que la conversación sigue donde estaba;
// las demás secciones se abren en un marco, una vez, y quedan listas. Dentro de un marco no se dibuja otro menú.
// Las secciones que empiezan con # todavía no existen en la demo: muestran el mockup, que va en pantalla/mockup.
const SECCIONES = [
  ['alba-nueva.html', 'Chat Alba', 'M4 4h16v13H9l-5 4zM8 9h8M8 13h5'],
  ['#/inicio', 'Inicio', 'M3 11l9-8 9 8M5 9.5V21h14V9.5M10 21v-6h4v6'],
  ['#/obras', 'Obras', 'M4 21V8l8-5 8 5v13M2 21h20M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01M8 13h.01M16 13h.01'],
  ['presupuesto.html', 'Presupuesto', 'M3 3v18h18M7 16v-4M12 16V6M17 16V9'],
  ['crear-obra.html', 'Crear obra', 'M4 4h11l5 5v11H4zM12 9v7M8.5 12.5h7'],
  ['obra3d.html?proyecto=t3', 'Obra en 3D', 'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10'],
  ['obras-estado.html', 'Obras del Estado', 'M3 21h18M5 21V10M19 21V10M9 21V10M15 21V10M2 10h20L12 3z'],
  ['#/general', 'General', 'M4 20h16M6 20V10M11 20V5M16 20v-8'],
  ['#/macroeconomia', 'Macroeconomía', 'M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18'],
  ['agentes.html?ver=ultima', 'Agentes', 'M6 8h12v11H6zM12 8V4M9 4h6M10 13h.01M14 13h.01M3 12v4M21 12v4'],
  ['#/integraciones', 'Integraciones', 'M9 3v5M15 3v5M6 8h12v4a6 6 0 01-12 0zM12 18v4'],
  ['#/reporte', 'Reporte', 'M6 3h9l4 4v14H6zM14 3v5h5M9 17v-3M12.5 17v-6M16 17v-2'],
  ['ajustes.html', 'Ajustes', 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5zM9 14.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5z'],
];
const cuerpo = document.body, PORTADA = 'alba-nueva.html', pagina = a => { const p = new URL(a, location.href).pathname.split('/').pop(); return !p || p === 'home' ? PORTADA : p; }, aqui = pagina(location.href);
const inicio = location.pathname === '/home' && !new URLSearchParams(location.search).has('ejemplo');
if (location.pathname === `/${PORTADA}` && self === top) history.replaceState(null, '', `/home${location.search}${location.hash || '#/alba'}`);   // la portada se llama /home
const dentro = self !== top, MAQUETA = new URL('mockup/index.html', location.href).href;
const PROPIAS = ['presupuesto.html', 'crear-obra.html', 'obra3d.html', 'agentes.html', 'ajustes.html', 'obras-estado.html'];
const simple = e => !(e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey);

if (dentro) {
  cuerpo.classList.add('en-marco');
  // Un enlace a otra sección lo abre la aplicación: así el menú marca dónde está la persona.
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href]');
    if (!a || a.target || !simple(e) || a.origin !== location.origin || ![PORTADA, ...PROPIAS].includes(pagina(a.href)) || pagina(a.href) === aqui) return;
    e.preventDefault(); parent.postMessage({bunkerIr: a.href}, location.origin);
  });
} else {
  const dibujo = d => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`, clave = a => a[0] === '#' ? a.slice(2) : a === PORTADA ? '' : pagina(a).replace('.html', '');
  const nav = Object.assign(document.createElement('nav'), {id: 'barra', ariaLabel: 'Secciones'});
  nav.innerHTML = SECCIONES.filter(([a]) => clave(a) !== "obra3d").map(([a, nombre, d]) => `<a title="${nombre}" data-seccion="${clave(a)}" href="${PORTADA}${clave(a) && `#/${clave(a)}`}">${dibujo(d)}<span>${nombre}</span></a>`).join('');
  if (aqui === PORTADA) {
    const chat = nav.querySelector('[data-seccion=""]');
    chat.href = '#/alba';
    nav.prepend(nav.querySelector('[data-seccion="inicio"]'));
  }
  const barras = Object.assign(document.createElement('button'), {type: 'button', id: 'barras', ariaLabel: 'Menú', innerHTML: dibujo('M4 6h16M4 12h16M4 18h16')});
  barras.setAttribute('aria-controls', 'barra');
  const abrir = si => { cuerpo.classList.toggle('abierta', si); barras.setAttribute('aria-expanded', String(si)); dispatchEvent(new Event('resize')); };
  const ancha = matchMedia('(min-width:981px)');
  barras.onclick = () => { const si = !cuerpo.classList.contains('abierta'); abrir(si); try { if (ancha.matches) localStorage.setItem('bunker-barra', si ? '1' : ''); } catch { /* sin memoria */ } };
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || !cuerpo.classList.contains('abierta') || document.querySelector('dialog[open]')) return;
    if (ancha.matches && !nav.contains(e.target) && e.target !== barras) return;
    abrir(false);
    barras.focus();
  });
  const cabecera = document.querySelector('body>header');
  if (cabecera) { cabecera.prepend(barras); cabecera.append(nav); } else cuerpo.prepend(barras, nav);
  const marcar = k => { for (const a of nav.querySelectorAll('a')) a.dataset.seccion === k ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); };
  let abierta = false;
  try { abierta = ancha.matches && (localStorage.getItem('bunker-barra') ?? (inicio ? '1' : '')) === '1'; } catch { /* sin memoria */ }
  cuerpo.classList.add('con-barra'); abrir(abierta); marcar(clave(aqui));

  if (aqui === PORTADA) {
    const marcos = {}, portada = [...cuerpo.children].filter(x => x.tagName !== 'SCRIPT' && x !== cabecera);
    const registro = document.createElement('details');
    registro.className = 'registro-demo';
    document.querySelector('#escribir')?.prepend(registro);
    function mostrarRegistro(filas) {
      registro.hidden = !filas.length;
      const resumen = document.createElement('summary');
      resumen.textContent = 'Panel de ejemplo · '+filas.length+' decisiones en esta pestaña';
      registro.replaceChildren(resumen);
      for (const f of filas) {
        const enlace = document.createElement('a');
        enlace.href = '#/obras/'+encodeURIComponent(f.obra)+'/riesgos/'+encodeURIComponent(f.id);
        enlace.textContent = f.estado+' · '+f.titulo;
        registro.append(enlace);
      }
    }
    mostrarRegistro(leerDecisiones());
    // Las fichas viven en la cartera. La oficina usa su propio marco en vivo.
    const rutaCartera = (sec, ruta) => SECCIONES.some(([a]) => a === '#/' + sec)
      || (sec === 'agentes' && ruta.startsWith('#/agentes/'));
    const titulo = document.title;
    // k: la sección. direccion: una página precisa de esa sección, por ejemplo el 3D de lo que se acaba de conversar.
    const ir = (k, direccion) => {
      const s = SECCIONES.find(([a]) => clave(a) === k) ?? SECCIONES[0]; k = clave(s[0]);
      const enPanel = s[0][0] === '#' || (k === 'agentes' && direccion?.startsWith(MAQUETA + '#/agentes/'));
      const de = !k ? null : enPanel ? 'maqueta' : k, url = de && (direccion ?? (de === 'maqueta' ? MAQUETA + s[0] : new URL(s[0], location.href).href));
      if (de) {
        const nuevo = !marcos[de], m = marcos[de] ??= Object.assign(document.createElement('iframe'), {className: 'seccion'});
        if (nuevo) cuerpo.append(m);
        m.title = s[1];
        if (m.dataset.url !== url || (de === 'maqueta' && m.contentWindow?.location.href !== url)) { m.dataset.url = url; nuevo ? m.src = url : m.contentWindow.location.replace(url); }
      }
      for (const [n, m] of Object.entries(marcos)) m.hidden = n !== de;
      cuerpo.classList.toggle('en-seccion', Boolean(de)); cuerpo.classList.toggle('en-inicio', k === 'inicio');
      // sobre el inicio, los avisos de Alba se pueden tocar; lo demás de la portada queda quieto detrás
      const avisos = k === 'inicio' && document.querySelector('#gerente>.lado');
      for (const x of portada) x.inert = Boolean(de) && !(avisos && x.contains(avisos));
      for (const x of document.querySelectorAll('#gerente>:not(.lado)')) x.inert = Boolean(avisos);
      marcar(k === "obra3d" ? "obras" : k); document.title = k ? `Bunker: ${s[1]}` : titulo;
      if (!ancha.matches) abrir(false);
    };
    const anotar = k => {
      const hash = k === 'inicio' && inicio ? '' : '#/' + (k || 'alba');
      if (location.hash !== hash) history.pushState(null, '', location.pathname + location.search + hash);
    };
    nav.addEventListener('click', e => { const a = e.target.closest('a'); if (!a || !simple(e)) return; e.preventDefault(); anotar(a.dataset.seccion); ir(a.dataset.seccion); });
    const abrirPagina = u => { const p = pagina(u), k = p === PORTADA ? '' : p.replace('.html', ''); anotar(k); ir(k, k ? u : undefined); };
    document.addEventListener('click', e => { const a = e.target.closest('a[href]'); if (a && !nav.contains(a) && !a.target && simple(e) && a.origin === location.origin && PROPIAS.includes(pagina(a.href))) { e.preventDefault(); abrirPagina(a.href); } });
    addEventListener('message', e => { if (e.origin !== location.origin || typeof e.data?.bunkerIr !== 'string') return; const u = new URL(e.data.bunkerIr, location.href); if (u.origin === location.origin && [PORTADA, ...PROPIAS].includes(pagina(u))) abrirPagina(u.href); });
    addEventListener('message', e => {
      const origen = marcos.presupuesto;
      if (origen && !origen.hidden && e.origin === location.origin && e.source === origen.contentWindow &&
          typeof e.data?.consultaPresupuesto === 'string') {
        const campo = document.querySelector('#texto');
        const texto = [campo?.value, e.data.consultaPresupuesto].filter(Boolean).join('\n');
        if (!campo || texto.length > campo.maxLength) {
          origen.contentWindow.postMessage({presupuestoError:true},location.origin);
          return;
        }
        anotar(''); ir('');
        campo.value = texto;
        campo.dispatchEvent(new Event('input',{bubbles:true}));
        campo.focus();
        return;
      }
      const m = marcos.maqueta;
      if (!m || m.hidden || e.source !== m.contentWindow || e.origin !== location.origin) return;
      if (Array.isArray(e.data?.registroDemo)) mostrarRegistro(e.data.registroDemo);
      if (typeof e.data?.seccionCartera === 'string') {
        const ruta = e.data.seccionCartera;
        const sec = ruta.split('/')[1];
        if (ruta !== m.contentWindow.location.hash) return;
        if (ruta === '#/agentes') {
          history.replaceState(null, '', ruta);
          ir('agentes');
          return;
        }
        if (rutaCartera(sec, ruta)) {
          const hash = inicio && ruta === '#/inicio' ? '' : ruta;
          if (location.hash !== hash) history.replaceState(null,'',location.pathname+location.search+hash);
          m.dataset.url = m.contentWindow.location.href;
          ir(sec,m.dataset.url);
        }
      }
      if (typeof e.data?.preguntaHome !== 'string' || m.contentWindow.location.hash !== '#/inicio') return;
      const campo = document.querySelector('#texto');
      anotar(''); ir('');
      const texto = e.data.preguntaHome.trim();
      if (campo && texto.length <= campo.maxLength) {
        const borrador = campo.value;
        const unido = borrador ? borrador + '\n' + texto : texto;
        if (unido.length > campo.maxLength) {
          campo.focus();
          return;
        }
        campo.value = unido;
        campo.dispatchEvent(new Event('input', {bubbles:true}));
        if (e.data.enviar && !borrador) campo.form?.requestSubmit();
      }
      campo?.focus();
    });
    document.querySelector('#gerente>.lado')?.addEventListener('click', e => { if (e.target.closest('[data-caso]') && cuerpo.classList.contains('en-inicio')) { anotar(''); ir(''); } });   // el caso se abre en Alba
    const leer = () => {
      const k = location.hash.replace(/^#\/?/, '') || (inicio ? 'inicio' : '');
      const sec = k.split('/')[0];
      if (k.includes('/') && rutaCartera(sec, '#/'+k)) ir(sec, MAQUETA+'#/'+k);
      else ir(k === 'alba' ? '' : k);
    };
    const marca = cabecera?.querySelector(':scope>b');   // el nombre también lleva al inicio
    if (marca && inicio) {
      marca.innerHTML = `<a href="/home" style="color:inherit;text-decoration:none">${marca.innerHTML}</a>`;
      marca.firstChild.addEventListener('click', e => { if (!simple(e)) return; e.preventDefault(); anotar('inicio'); ir('inicio'); });
    }
    addEventListener('popstate', leer); if (location.hash || inicio) leer();
  }
}
