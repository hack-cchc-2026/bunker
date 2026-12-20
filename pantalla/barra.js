// La barra de secciones: la misma en Alba, en la obra en 3D y en los agentes. Parte cerrada, solo con íconos; las tres barras la abren y se recuerda.
// Las direcciones que empiezan con # todavía no existen en la demo: se abren en el mockup, servido en la misma máquina.
const SECCIONES = [
  ['alba-nueva.html', 'Inicio', 'M3 11l9-8 9 8M5 9.5V21h14V9.5M10 21v-6h4v6'],
  ['#/obras', 'Obras', 'M4 21V8l8-5 8 5v13M2 21h20M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01M8 13h.01M16 13h.01'],
  ['obra3d.html?proyecto=t3', 'Obra en 3D', 'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10'],
  ['#/general', 'General', 'M4 20h16M6 20V10M11 20V5M16 20v-8'],
  ['#/macroeconomia', 'Macroeconomía', 'M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18'],
  ['agentes.html?ver=ultima', 'Agentes', 'M6 8h12v11H6zM12 8V4M9 4h6M10 13h.01M14 13h.01M3 12v4M21 12v4'],
  ['#/integraciones', 'Integraciones', 'M9 3v5M15 3v5M6 8h12v4a6 6 0 01-12 0zM12 18v4'],
  ['#/reporte', 'Reporte', 'M6 3h9l4 4v14H6zM14 3v5h5M9 17v-3M12.5 17v-6M16 17v-2'],
];
const aqui = location.pathname.split('/').pop() || 'alba-nueva.html', cuerpo = document.body;
const dibujo = d => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
const nav = Object.assign(document.createElement('nav'), {id: 'barra', ariaLabel: 'Secciones'});
nav.innerHTML = SECCIONES.map(([a, nombre, d]) => `<a title="${nombre}" ${a[0] === '#' ? `href="${location.protocol}//${location.hostname}:19004/mockup-ui/mockup/${a}" target="bunker-mockup"` : `href="${a}"${a.split('?')[0] === aqui ? ' aria-current="page"' : ''}`}>${dibujo(d)}<span>${nombre}</span></a>`).join('');
const barras = Object.assign(document.createElement('button'), {type: 'button', id: 'barras', ariaLabel: 'Menú', innerHTML: dibujo('M4 6h16M4 12h16M4 18h16')});
barras.setAttribute('aria-controls', 'barra');
const abrir = si => { cuerpo.classList.toggle('abierta', si); barras.setAttribute('aria-expanded', String(si)); dispatchEvent(new Event('resize')); };
barras.onclick = () => { const si = !cuerpo.classList.contains('abierta'); abrir(si); try { localStorage.setItem('bunker-barra', si ? '1' : ''); } catch { /* sin memoria */ } };
const cabecera = document.querySelector('body>header');
if (cabecera) { cabecera.prepend(barras); cabecera.append(nav); } else cuerpo.prepend(barras, nav);
let abierta = false;
try { abierta = matchMedia('(min-width:981px)').matches && Boolean(localStorage.getItem('bunker-barra')); } catch { /* sin memoria */ }
cuerpo.classList.add('con-barra'); abrir(abierta);
