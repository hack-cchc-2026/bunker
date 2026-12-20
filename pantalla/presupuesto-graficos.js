// La serie trae cierres acumulados. Una brecha positiva representa sobrecosto.
const tinta = '#192e37', verde = '#08796c', rojo = '#bd4339', gris = '#536a73';
const numero = (n) => n.toLocaleString('es-CL', { maximumFractionDigits: 1 });
const pesos = (n) => (n < 0 ? '−' : '') + '$' + numero(Math.abs(n));
const meses = 'Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic'.split(' ');
const fecha = (mes) => meses[Number(mes.slice(5)) - 1] + ' ' + Number(mes.slice(0, 4));
const texto = (x, y, valor, ancla = 'start', color = gris) =>
  `<text x="${x}" y="${y}" font-size="12" fill="${color}" text-anchor="${ancla}">${valor}</text>`;
const svg = (nombre, dibujo) =>
  `<svg role="img" aria-label="${nombre}" viewBox="0 0 350 160" style="display:block;width:100%;height:auto"><title>${nombre}</title>${dibujo}</svg>`;

function tarjeta(titulo, cifra, color, grafico, nota) {
  return `<figure style="margin:0;padding:18px;background:#fff;border:1px solid #dbe6e6;border-radius:16px;color:${tinta};min-width:0">
    <figcaption style="font-size:14px;font-weight:600">${titulo}</figcaption>
    <div style="font-size:20px;font-weight:700;margin:8px 0;color:${color};overflow-wrap:anywhere">${cifra}</div>
    ${grafico}<div style="font-size:13px;line-height:1.5;color:${gris}">${nota}</div>
  </figure>`;
}

function evolucion(serie) {
  const ultimo = serie.at(-1), n = serie.length;
  const montos = serie.map((p) => p.brecha);
  const min = Math.min(0, ...montos), max = Math.max(0, ...montos);
  const y = (v) => min === max ? 70 : 125 - 110 * (v - min) / (max - min);
  const x = (i) => n === 1 ? 175 : 42 + i * 266 / (n - 1);
  const cero = y(0);
  let dibujo = `<path d="M35 ${cero}H330" stroke="#9eb3b9" stroke-dasharray="4 3"/>` +
    texto(2, cero + 4, '$0');
  if (n > 1) {
    const puntos = serie.map((p, i) => x(i) + ',' + y(p.brecha)).join(' ');
    dibujo +=
      `<polyline points="${puntos}" stroke="${tinta}" stroke-width="2" fill="none" stroke-linejoin="round"/>`;
  }
  const marcas = new Set(
    Array.from(
      { length: Math.min(4, n) },
      (_, i) => Math.round(i * (n - 1) / Math.max(1, Math.min(3, n - 1))),
    ),
  );
  serie.forEach(({ mes, brecha }, i) => {
    dibujo += `<circle cx="${x(i)}" cy="${y(brecha)}" r="${i === n - 1 ? 5 : 3.5}" fill="${
      brecha > 0 ? rojo : verde
    }" stroke="white"><title>${fecha(mes)} · ${pesos(brecha)}</title></circle>`;
    if (marcas.has(i)) dibujo += texto(x(i), 151, fecha(mes), 'middle');
  });
  const cambio = ultimo.brecha - serie[0].brecha;
  const nota = n === 1
    ? 'Agrega otro cierre para comparar la brecha.'
    : cambio === 0
    ? 'Sin cambio desde el primer cierre.'
    : `La brecha ${cambio > 0 ? 'subió' : 'bajó'} ${pesos(Math.abs(cambio))} desde ${fecha(serie[0].mes)}.`;
  const resumen = serie.map((p) => fecha(p.mes) + ' ' + pesos(p.brecha)).join(', ');
  return tarjeta(
    'Brecha proyectada · ' + fecha(ultimo.mes),
    pesos(ultimo.brecha),
    ultimo.brecha > 0 ? rojo : verde,
    svg(resumen, dibujo),
    nota + ' Rojo indica sobrecosto.',
  );
}

function comparacion({ mes, avance, gastoPct }) {
  const escala = Math.max(100, gastoPct ?? 0);
  const ancho = (n) => n / escala * 320;
  const etiqueta = (n) => n == null ? 'Sin base' : numero(n) + ' %';
  const barra = (nombre, valor, y, color) =>
    texto(10, y, nombre, 'start', tinta) + texto(330, y, etiqueta(valor), 'end', color) +
    `<rect x="10" y="${y + 10}" width="320" height="16" rx="6" fill="#edf3f3"/>` +
    (valor == null
      ? ''
      : `<rect x="10" y="${y + 10}" width="${ancho(valor)}" height="16" rx="6" fill="${color}"/>`);
  const dibujo = barra('Avance físico', avance, 22, verde) +
    barra('Gasto acumulado', gastoPct, 91, gastoPct > 100 ? rojo : tinta) +
    texto(10, 148, '0 %') + texto(330, 148, etiqueta(escala), 'end');
  const diferencia = gastoPct == null ? null : gastoPct - avance;
  const titulo = diferencia == null
    ? 'Falta presupuesto'
    : diferencia === 0
    ? 'Avance y gasto iguales'
    : `${numero(Math.abs(diferencia))} pp ${diferencia > 0 ? 'sobre' : 'bajo'} el avance`;
  return tarjeta(
    'Gasto y avance · ' + fecha(mes),
    titulo,
    tinta,
    svg('Avance ' + etiqueta(avance) + ', gasto ' + etiqueta(gastoPct), dibujo),
    gastoPct == null
      ? 'Ingresa el presupuesto vigente para calcular el gasto porcentual.'
      : 'Diferencia en puntos porcentuales. Revisa anticipos y compras adelantadas antes de atribuirla a sobrecostos.',
  );
}

export function graficos(serie) {
  if (!serie.length) {
    return tarjeta(
      'Evolución del presupuesto',
      'Sin cierres',
      tinta,
      '',
      'Registra la primera partida para ver el avance, el gasto y la brecha.',
    );
  }
  return `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px">${
    evolucion(serie)
  }${comparacion(serie.at(-1))}</div>`;
}
