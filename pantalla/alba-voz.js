// Habla un texto y dispara acciones en el momento justo.
// Las acciones van dentro del texto: "La caja [[caja]]alcanza para..."
// Orden: ElevenLabs si está configurada → voz local del servidor → voz del navegador → solo subtítulos.
export function separar(t) {
  const cues = []; let plano = '', u = 0
  for (const m of t.matchAll(/\[\[(\w+)\]\]/g)) { plano += t.slice(u, m.index); cues.push({ en: plano.length, accion: m[1] }); u = m.index + m[0].length }
  return { plano: plano + t.slice(u), cues }
}
export class Voz {
  nivel = 0; fuente = 'sin iniciar'; #corte = null; #ctx = null; sinNube = false
  constructor(alAvanzar, alCambiarFuente) { this.alAvanzar = alAvanzar; this.alCambiarFuente = alCambiarFuente }
  activar() { this.#ctx ??= new AudioContext(); this.#ctx.resume() } // debe llamarse desde un clic
  callar() { this.#corte?.() }
  #usa(f) { if (f !== this.fuente) { this.fuente = f; this.alCambiarFuente(f) } }
  // Devuelve true si terminó y false si la cortaron.
  async decir(texto, accion) {
    this.callar()
    const { plano, cues } = separar(texto); let vivo = true, i = 0, pos = 0, cerrar
    const fin = new Promise(r => cerrar = r), limpiar = []
    const terminar = ok => { if (!vivo) return; if (ok) avanzar(plano.length); vivo = false; this.nivel = 0; limpiar.forEach(f => f()); if (this.#corte === cortar) this.#corte = null; cerrar(ok) }
    const cortar = () => terminar(false); this.#corte = cortar
    const avanzar = p => { if (!vivo) return; pos = Math.max(pos, Math.min(p, plano.length)); while (i < cues.length && cues[i].en <= pos) accion(cues[i++].accion); this.alAvanzar(plano, pos) }
    const cuadro = f => { const g = () => { if (vivo) { f(); requestAnimationFrame(g) } }; g() }
    const simular = () => { const t0 = performance.now(); cuadro(() => { const s = (performance.now() - t0) / 1000; this.nivel = .35 + .3 * Math.sin(s * 17) * Math.sin(s * 5.3); avanzar(Math.floor(s * 15)); return s }); return plano.length / 15 * 1000 }
    avanzar(0)
    let d = null
    if (!this.sinNube) {
      // Una falla no deja pegada la voz del navegador: se reintenta, y la próxima frase vuelve a pedir la voz buena.
      for (let n = 0; n < 2 && vivo && !d; n++) {
        const r = await fetch('/api/voz', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ texto: plano }) }).catch(() => null);
        if (r?.status === 401) dispatchEvent(new Event('bunker:vencida'));
        if (r?.ok) d = await r.json().catch(() => null); else if ([404, 405, 501].includes(r?.status)) { this.sinNube = true; break }
      }
      if (!vivo) return fin
    }
    if (d) try {
      const buf = await this.#ctx.decodeAudioData(Uint8Array.from(atob(d.audio), c => c.charCodeAt(0)).buffer)
      if (!vivo) return fin
      const src = this.#ctx.createBufferSource(), an = this.#ctx.createAnalyser(), onda = new Uint8Array(512)
      an.fftSize = 512; src.buffer = buf; src.connect(an).connect(this.#ctx.destination)
      limpiar.push(() => { src.onended = null; try { src.stop() } catch {} })
      src.onended = () => terminar(true); const t0 = this.#ctx.currentTime; src.start(); this.#usa(d.fuente)
      cuadro(() => {
        an.getByteTimeDomainData(onda); let e = 0; for (const v of onda) e += ((v - 128) / 128) ** 2
        this.nivel = Math.min(1, Math.sqrt(e / onda.length) * 5)
        const t = this.#ctx.currentTime - t0
        if (d.tiempos?.length) { let k = pos; while (k < d.tiempos.length && d.tiempos[k] <= t) k++; avanzar(k) } else avanzar(Math.floor(t / buf.duration * plano.length))
      })
      return fin
    } catch (e) { console.warn('Audio no reproducible', e) }
    const es = window.speechSynthesis?.getVoices().filter(v => v.lang.startsWith('es')) ?? []
    if (es.length) {
      const u = new SpeechSynthesisUtterance(plano); u.voice = es.find(v => v.lang === 'es-CL') ?? es.find(v => /es-(419|MX|US)/.test(v.lang)) ?? es[0]; u.lang = u.voice.lang
      u.onstart = () => simular(); u.onend = () => terminar(true); u.onerror = () => terminar(true)
      const t = setTimeout(() => terminar(true), plano.length / 9 * 1000 + 5000)
      limpiar.push(() => { clearTimeout(t); u.onend = u.onerror = null; speechSynthesis.cancel() })
      speechSynthesis.cancel(); speechSynthesis.speak(u); this.#usa('voz del navegador'); return fin
    }
    this.#usa('solo subtítulos'); const t = setTimeout(() => terminar(true), simular() + 400); limpiar.push(() => clearTimeout(t)); return fin
  }
}
