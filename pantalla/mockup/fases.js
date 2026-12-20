// Escenarios locales de entrenamiento. No alteran la cartera ni los contratos.
const pesos = n => '$' + n.toLocaleString('es-CL');
export const fases = ['T1 · Planificación', 'T2 · Ejecución', 'T3 · Postobra'];
export const preguntas = [
  ['Modelar presupuesto', 'Contrastar factura', 'Cemento +20%'],
  ['Avance y atrasos', 'Gasto vs. presupuesto', 'Comparar materiales'],
  ['Flujo de pagos', 'Cuotas vencidas', 'Revisar multas']
];
export function control(o) {
  return `<div class="fase">
    <span>Fase de la obra · ${fases[o.etapa].split(' · ')[1]}</span>
    <div id="fase-obra" role="group" aria-label="Fase de la obra">
      ${fases.map((f,i)=>`<button type="button" data-fase="T${i+1}" aria-label="${f}" title="${f}" aria-pressed="${o.etapa===i}">T${i+1}</button>`).join('')}
    </div>
  </div>`;
}
export function escenario(o) {
  const sacos = {'edificio-norte':800,'mall-poniente':1500}[o.id] ?? 1000;
  const deuda = o.id==='edificio' ? 12000000 : o.id==='edificio-norte' ? 6000000 : 0;
  const calendario = [
    ['04 dic 2026','Cuota 1 · $6.000.000 pagados'],
    ['10 dic 2026','Cuota 2 · $6.000.000 pagados'],
    ['14 dic 2026',deuda ? 'Cuota 3 · '+pesos(deuda)+' vencidos' : 'Cuota 3 · $6.000.000 pagados'],
    ['26 dic 2026','Pago comprometido · $8.000.000'],
    ['31 dic 2026','Cobro previsto · $10.000.000']
  ];
  const pendientes = o.etapa===0 ? sacos : sacos*0.4;
  const base = sacos*5000;
  const multa = deuda*0.001*5;
  const filas = o.etapa===2 ? calendario : [
    ['Presupuesto',sacos+' sacos a $5.000'],
    ['Por comprar',pendientes+' sacos'],
    ['Referencia','100 sacos a $5.500 netos']
  ];
  const cuotas = deuda ? '2 de 3 cuotas pagadas. Quedan '+pesos(deuda)+' vencidos hace 5 días.' : '3 de 3 cuotas pagadas a tiempo.';
  const resumen = [
    'Cemento por '+pesos(base)+' netos. Contrasta el precio unitario antes de ofertar.',
    'Cemento por '+pesos(base)+'. El 60 % ya se compró. Quedan '+pendientes+' sacos expuestos.',
    cuotas
  ][o.etapa];
  const flujo = 'El pago de $8.000.000 del 26 de diciembre antecede en 5 días al cobro de $10.000.000. Confirma la disponibilidad de caja.';
  function responder(q) {
    if (o.etapa===2) {
      if (/multa|penal/.test(q)) return deuda ? 'Multa simulada de '+pesos(multa)+' por 5 días al 0,1 % diario sobre '+pesos(deuda)+'. Verifica la cláusula antes de cobrar.' : 'Sin multa por atraso de cuotas.';
      if (/cuota|cumpl|venc|mora|atras/.test(q)) return cuotas;
      if (/flujo|pag|cobr|caja/.test(q)) return flujo;
      return 'En postobra revisamos pagos, cuotas y multas.';
    }
    if (/cemento|saco|alza|precio|sube/.test(q) && q.includes('%')) {
      const m = q.match(/([+-]?\d+(?:[.,]\d+)?)\s*%/);
      const tasa = m ? Number(m[1].replace(',','.')) : NaN;
      if (!(tasa>=0 && tasa<=1000) || /baj|cae|descuent/.test(q)) return 'Indica un alza de cemento entre 0 y 1.000 %.';
      const extra = Math.round(pendientes*5000*tasa/100);
      return (o.etapa===0?'Presupuesto inicial de cemento':'Costo proyectado de cemento')+' de '+pesos(base+extra)+'. El alza afecta a '+pendientes+' sacos y agrega '+pesos(extra)+'. '+(o.etapa===0?'Actualiza la oferta antes de firmar.':'Revisa el ajuste presupuestario antes de comprar.');
    }
    if (o.etapa===0) {
      if (/factura|cotej/.test(q)) return 'Factura de referencia por $550.000 netos. Son 100 sacos a $5.500 frente a $5.000 presupuestados. Diferencia de $50.000.';
      const m = q.match(/([\d.]+)\s*sacos?\s*(?:a|x|por)\s*\$?\s*([\d.]+)/);
      if (m) {
        const [n,p] = m.slice(1).map(x=>Number(x.replaceAll('.','')));
        if (!n || !p || !Number.isSafeInteger(n*p)) return 'Revisa la cantidad y el precio unitario.';
        return n+' sacos a '+pesos(p)+' suman '+pesos(n*p)+' netos. Base de '+pesos(base)+'.';
      }
      if (/model|cemento|presup|precio|saco/.test(q)) return resumen+' Prueba con «800 sacos a $5.200».';
    }
    if (o.etapa===1) {
      if (o.simulada && /avance|atras/.test(q)) return 'Sin avance ni atraso medidos en este escenario. Solo se simula la compra de cemento.';
      if (/presup|gast|costo/.test(q)) return 'De '+pesos(base)+' para cemento se gastaron '+pesos(base*.6)+'. Con el saldo a $5.500 se proyectan '+pesos(base+pendientes*500)+'.';
      if (/material|cemento|proveedor/.test(q)) return 'Para '+pendientes+' sacos, a $5.500 en vez de $6.000 ahorrarías '+pesos(pendientes*500)+'. Compara flete y especificaciones.';
    }
    return o.simulada ? resumen : null;
  }
  return {filas,resumen,flujo,responder};
}
