// Solo series devueltas por el motor. El texto libre nunca se inserta como HTML.
const columnas = [['antes_clp','Base','#386796'],['despues_clp','Escenario','#af3f38'],['solucion_clp','Propuesta','#077550']];
const monto = n => new Intl.NumberFormat('es-CL',{maximumFractionDigits:1,minimumFractionDigits:1}).format(n/1e6);
export function flujoAlba(datos) {
  const serie=datos?.meses;
  if(!Array.isArray(serie)||serie.length<2||!serie.every(f=>/^\d{4}-\d\d-\d\d$/.test(f.mes)&&
    Number.isFinite(f.antes_clp)&&Number.isFinite(f.despues_clp))) return '';
  const cols=serie.every(f=>Number.isFinite(f.solucion_clp))?columnas:columnas.slice(0,2);
  const limite=Number.isFinite(datos.linea_roja_clp)?datos.linea_roja_clp:0;
  const valores=serie.flatMap(f=>cols.map(([k])=>f[k]));
  const min=Math.min(...valores,limite), max=Math.max(...valores,limite);
  const x=i=>10+i*300/(serie.length-1), y=v=>104-92*(v-min)/(max-min||1);
  const lineas=cols.map(([k,n,c],j)=>{
    const puntos=serie.map((f,i)=>x(i)+','+y(f[k])).join(' ');
    return `<polyline points="${puntos}" fill="none" stroke="${c}" stroke-width="2.5" stroke-dasharray="${j===0?'5 3':'none'}"/>
      ${serie.map((f,i)=>`<circle cx="${x(i)}" cy="${y(f[k])}" r="3" fill="${c}"><title>${n} · ${monto(f[k])}</title></circle>`).join('')}`;
  }).join('');
  const plazo=datos.propuesta?.pago_dias;
  return `<figure class="flujo-alba">
    <figcaption>Saldo mensual · millones de pesos</figcaption>
    <svg viewBox="0 0 320 130" role="img" aria-label="Comparación de saldos por mes">
      <path d="M6 ${y(limite)}H314" stroke="#606c76" stroke-dasharray="2 3"/>${lineas}
      ${serie.map((f,i)=>`<text x="${x(i)}" y="122" font-size="9" text-anchor="middle">${f.mes.slice(5,7)}</text>`).join('')}
    </svg>
    <table><thead><tr><th>Mes</th>${cols.map(([,n,c])=>`<th style="color:${c}">${n}</th>`).join('')}</tr></thead>
      <tbody>${serie.map(f=>`<tr><td>${f.mes.slice(0,7)}</td>${cols.map(([k])=>`<td>${monto(f[k])}</td>`).join('')}</tr>`).join('')}</tbody>
    </table>
    <small>Límite ${monto(limite)} MM CLP${Number.isInteger(plazo)?' · Propuesta de cobro a '+plazo+' días':''} · Simulación</small>
  </figure>`;
}
