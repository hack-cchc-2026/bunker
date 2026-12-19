// La voz de Alba como medidor de volumen. Sube solo cuando habla o escucha; en silencio queda plano.
import { cara } from './alba.js';
const caja = document.querySelector('#medidor'), alba = document.querySelector('#alba'), N = 28;
caja.innerHTML = '<i></i>'.repeat(N);
const barras = [...caja.children], alto = Array(N).fill(0);
(function mover(ms = 0) {
  const e = alba.dataset.estado, n = e === 'habla' ? Math.min(1, cara.nivel() * 1.3) : e === 'escucha' ? .25 : 0;
  barras.forEach((b, i) => { const meta = n * (.35 + .65 * Math.abs(Math.sin(i * 1.9 + ms / 130))); alto[i] += (meta - alto[i]) * .35; b.style.transform = `scaleY(${.08 + alto[i] * .92})`; });
  requestAnimationFrame(mover);
})();
