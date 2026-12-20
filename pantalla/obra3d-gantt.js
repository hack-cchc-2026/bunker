// «Descargar carta Gantt (Excel)»: las partidas de la obra que se ve, con sus tres juegos de fechas. Aparece al abrir el programa completo.
// El Excel lo arma la puerta con el mismo archivo de datos. Sin la puerta, lo dice.
export function ofrecerGantt(datos, dias) {
  const b = document.createElement('button'), dice = 'Descargar carta Gantt (Excel)';
  b.type = 'button'; b.id = 'bajar-gantt'; b.textContent = dice; b.setAttribute('aria-live', 'polite');
  b.onclick = async () => {
    if (b.ariaDisabled === 'true') return;
    b.ariaDisabled = 'true'; b.textContent = 'Preparando el Excel…'; let fin = dice;
    try {
      const r = await fetch(`/v1/obra3d/gantt?${new URLSearchParams({datos, dias})}`, {headers: {'X-Bunker-Pantalla': '1'}, signal: AbortSignal.timeout(30_000)});
      if (!r.ok) throw new Error(r.status);
      const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob());
      a.download = decodeURIComponent(r.headers.get('Content-Disposition').split("''")[1]); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 30_000);
    } catch { fin = 'No se pudo descargar. Toca de nuevo'; }
    b.textContent = fin; b.ariaDisabled = 'false';
  };
  document.querySelector('#programa').after(b);
}
