// «Descargar carta Gantt (Excel)»: las partidas de la obra que se ve, con sus tres juegos de fechas. Aparece al abrir el programa completo.
// El Excel lo arma la puerta con el mismo archivo de datos. Sin la puerta, lo dice.
import {abrirExcel} from './ventana-excel.js';
export function ofrecerGantt(datos, dias) {
  const b = document.createElement('button'), dice = 'Descargar carta Gantt (Excel)';
  b.type = 'button'; b.id = 'bajar-gantt'; b.textContent = dice; b.setAttribute('aria-live', 'polite');
  const bajar = async (b, aviso) => {
    if (b.ariaDisabled === 'true') return;
    const dice = b.textContent; b.ariaDisabled = 'true'; b.textContent = 'Preparando el Excel…'; let fin = dice;
    try {
      const r = await fetch(`/v1/obra3d/gantt?${new URLSearchParams({datos, dias})}`, {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(30_000)});
      if (!r.ok) throw new Error(r.status);
      const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob());
      a.download = decodeURIComponent(r.headers.get('Content-Disposition').split("''")[1]); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 30_000);
    } catch { if (aviso) aviso.textContent = 'No se pudo descargar. Toca de nuevo'; else fin = 'No se pudo descargar. Toca de nuevo'; }
    b.textContent = fin; b.ariaDisabled = 'false';
  };
  b.onclick = () => bajar(b);
  const abre = document.createElement('button'), pide = 'Abrir carta Gantt';
  abre.type = 'button'; abre.id = 'abrir-gantt'; abre.textContent = pide; abre.setAttribute('aria-live', 'polite');
  abre.onclick = async () => {
    if (abre.ariaDisabled === 'true') return;
    abre.ariaDisabled = 'true'; abre.textContent = 'Abriendo…'; let fin = pide;
    try { await abrirExcel({ruta: `/v1/obra3d/gantt?${new URLSearchParams({datos, dias, ver: 1})}`, bajar, nota: 'Datos inventados: es una simulación. Marcado, lo que cambia si decides a tiempo.'}); }
    catch { fin = 'No se pudo abrir. Toca de nuevo'; }
    abre.textContent = fin; abre.ariaDisabled = 'false';
  };
  document.querySelector('#programa').after(abre, b);
}
