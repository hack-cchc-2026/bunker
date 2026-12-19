// Alba en 3D: mueve los labios según la letra que está diciendo, parpadea y mira lo que muestra.
// Si el equipo no puede dibujar en 3D, no hace nada y queda la imagen que ya había.
// Modelo: Microsoft RocketBox (MIT), en avatar/.
import {cara} from './alba.js';
import {bocaDe} from './alba-guion.js';
import * as T from './avatar/tres.js';

const $ = s => document.querySelector(s), quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;

const RUTA = new URL('./avatar/', import.meta.url).href, FIGURAS = ['Blazer negro', 'Rubia con lentes', 'Traje café', 'Traje a rayas'];
/** Figura de 1 a 4: la de la dirección (?figura=2), la última elegida o la de traje café. */
function elegida() {
  let g; try { g = localStorage.getItem('alba-figura'); } catch {}
  const n = Number(new URLSearchParams(location.search).get('figura') ?? g); return FIGURAS[n - 1] ? n : 3;
}
// Carga una de las figuras y la deja con los brazos abajo, lista para moverse.
async function persona(cual) {
  const tx = new T.TextureLoader();
  const foto = async (n, color) => { const t = await tx.loadAsync(`${RUTA}${cual}/${n}.webp`); if (color) t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; };
  const [{scene: cuerpo}, cabeza, cabezaR, traje, trajeR, pelo] = await Promise.all([new T.GLTFLoader().loadAsync(`${RUTA}${cual}/alba.glb`), foto('cabeza', 1), foto('cabeza-relieve'), foto('cuerpo', 1), foto('cuerpo-relieve'), foto('pelo', 1)]), lentes = cual === 2 ? await foto('lentes', 1) : null;
  const piel = {head: {map: cabeza, normalMap: cabezaR, roughness: .52}, body: {map: traje, normalMap: trajeR, roughness: .78}, opacity: {map: pelo, roughness: .6, transparent: true, alphaTest: .12, side: 2}, glasses: {map: lentes, roughness: .2, transparent: true, side: 2}};
  const mallas = []; cuerpo.traverse(x => { if (x.isMesh) { x.frustumCulled = false; mallas.push(x); x.material = new T.MeshStandardMaterial({metalness: 0, ...piel[x.material.name]}); } });
  const caja = new T.Box3().setFromObject(cuerpo), grupo = new T.Group(); grupo.add(cuerpo); grupo.scale.setScalar(1.7 / (caja.max.y - caja.min.y)); grupo.updateMatrixWorld(true);
  const h = n => cuerpo.getObjectByName(`Bip01_${n}`) ?? cuerpo.getObjectByName(`Bip01${n}`), donde = o => o.getWorldPosition(new T.Vector3());

  // Viene con los brazos abiertos: se bajan apuntando cada hueso hacia donde corresponde.
  const apuntar = (hueso, hijo, x, y, z) => {
    const q = new T.Quaternion().setFromUnitVectors(donde(hijo).sub(donde(hueso)).normalize(), new T.Vector3(x, y, z).normalize());
    const padre = hueso.parent.getWorldQuaternion(new T.Quaternion()), mundo = hueso.getWorldQuaternion(new T.Quaternion());
    hueso.quaternion.copy(padre.invert().multiply(q).multiply(mundo)); hueso.updateMatrixWorld(true);
  };
  for (const [l, s] of [['L', 1], ['R', -1]]) { const lado = Math.sign(donde(h(`${l}_UpperArm`)).x) || s; apuntar(h(`${l}_UpperArm`), h(`${l}_Forearm`), lado * .2, -1, -.02); apuntar(h(`${l}_Forearm`), h(`${l}_Hand`), lado * .06, -1, .22); }
  const partes = ['Spine2', 'Neck', 'Head', 'LEye', 'REye'].map(h).map(o => ({o, base: o.quaternion.clone(), padre: new T.Quaternion()}));
  return {grupo, mallas, partes, ojos: donde(partes[3].o).add(donde(partes[4].o)).multiplyScalar(.5)};
}

async function montar(lienzo) {
  const r = new T.WebGLRenderer({canvas: lienzo, antialias: true, alpha: true, powerPreference: 'high-performance'});
  r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.12;
  const escena = new T.Scene(), camara = new T.PerspectiveCamera(20, 1, .1, 20);
  escena.environment = new T.PMREMGenerator(r).fromScene(new T.RoomEnvironment(), .04).texture; escena.environmentIntensity = .55;
  const luz = (color, fuerza, x, y, z) => { const l = new T.DirectionalLight(color, fuerza); l.position.set(x, y, z); l.target.position.set(0, 1.5, 0); escena.add(l, l.target); return l; };
  luz('#fff1e2', 2.1, 1.1, 2.3, 2.4); luz('#bfe9ff', .7, -2, 1.7, 1.6); const borde = luz('#5fe3bf', 3.4, -1.5, 2.1, -1.8); luz('#ffb27a', 1.4, 1.8, 1.9, -1.6);

  let yo = await persona(elegida()); escena.add(yo.grupo);

  // Los giros se hacen en ejes del mundo: sirven igual sin importar cómo venga orientado cada hueso.
  const giro = new T.Quaternion(), e = new T.Euler(), inv = new T.Quaternion();
  const girar = (p, x, y, z = 0) => { p.o.parent.getWorldQuaternion(p.padre); inv.copy(p.padre).invert(); giro.setFromEuler(e.set(x, y, z, 'YXZ')); p.o.quaternion.copy(inv).multiply(giro).multiply(p.padre).multiply(p.base); p.o.updateMatrixWorld(true); };

  const pesos = {}; const va = (n, meta, k) => { pesos[n] = (pesos[n] ?? 0) + (meta - (pesos[n] ?? 0)) * k; for (const m of yo.mallas) { const i = m.morphTargetDictionary?.[n]; if (i !== undefined) m.morphTargetInfluences[i] = pesos[n]; } };
  let antes = 0, parpadeo = 2, mx = 0, my = 0, salto = 0, sx = 0, sy = 0, cabX = 0, cabY = 0, cabZ = 0, enfasis = 0, ancho = 0, alto = 0;
  // data-luz="estudio": luz blanca y pareja, sin el color del centro de mando.
  const estudio = lienzo.dataset.luz === 'estudio', [verde, naranjo, azul] = (estudio ? ['#ffffff', '#ffffff', '#ffffff'] : ['#5fe3bf', '#ff7a3d', '#8fd0ff']).map(c => new T.Color(c)); if (estudio) borde.intensity = 1.5;
  let nitidez = Math.min(devicePixelRatio, 2), cuadros = 0, desde = 0, saltar = false;
  function cuadro(ms) {
    requestAnimationFrame(cuadro);
    // Si el equipo no alcanza 40 cuadros por segundo, baja la nitidez; si aun así no llega, dibuja uno por medio.
    cuadros++; if (ms - desde > 2000) { const fps = cuadros / (ms - desde) * 1000; if (desde && fps < 40) { if (nitidez > 1) { nitidez = Math.max(1, nitidez - .5); ancho = 0; } else saltar = true; } cuadros = 0; desde = ms; }
    if (saltar && cuadros % 2) return;
    const {ojos, partes: [torso, cuello, cab, ojoI, ojoD]} = yo;
    const w = lienzo.clientWidth, al = lienzo.clientHeight; if (!w || !al) return;
    if (w !== ancho || al !== alto) { ancho = w; alto = al; r.setPixelRatio(nitidez); r.setSize(w, al, false); camara.aspect = w / al;
      const lejos = Math.max(1.3, 1.16 / camara.aspect); camara.position.set(0, ojos.y - .02, ojos.z + lejos); camara.lookAt(0, ojos.y - .065, ojos.z); camara.updateProjectionMatrix(); }
    const t = ms / 1000, dt = Math.min(.05, t - antes); antes = t;
    const est = $('#alba').dataset.estado, habla = est === 'habla', piensa = est === 'piensa' || $('#consejo').inert, k = v => 1 - Math.exp(-dt * v);

    // Labios: la letra que suena manda la forma y el volumen manda cuánto se abre.
    const fuerza = habla ? Math.min(1, .35 + cara.nivel() * 1.1) : 0, boca = habla && cara.nivel() > .015 ? bocaDe(cara.texto, cara.pos) : null;
    for (const v of ['PP', 'FF', 'TH', 'DD', 'KK', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'I', 'O', 'U']) va(`v_${v}`, v === boca ? (v === 'PP' ? .95 : .68 * fuerza) : 0, k(v === boca ? 24 : 15));
    va('JawOpen', /^(aa|E|O)$/.test(boca) ? .1 * fuerza : 0, k(16));

    // Cara: sonrisa leve, cejas que acompañan y parpadeo irregular.
    enfasis += ((habla ? cara.nivel() : 0) - enfasis) * k(3); const alerta = !!$('.portada.alerta'), sonrie = habla ? .2 : est === 'escucha' ? .42 : alerta ? .12 : .4;
    va('MouthSmileLeft', sonrie, k(3)); va('MouthSmileRight', sonrie * .92, k(3));
    va('BrowInnerUp', piensa ? .3 : est === 'escucha' ? .28 : enfasis * .2, k(5)); va('BrowOuterUpLeft', piensa ? .35 : enfasis * .15, k(5)); va('BrowOuterUpRight', enfasis * .15, k(5));
    if (t > parpadeo + .16) parpadeo = t + 1.8 + Math.random() * 3.4; const cierra = t > parpadeo ? Math.sin(Math.min(1, (t - parpadeo) / .16) * Math.PI) : 0;
    for (const l of ['Left', 'Right']) { va(`EyeBlink${l}`, cierra, 1); va(`EyeSquint${l}`, .18 + sonrie * .5, k(3)); }

    // Mirada: hacia lo que está mostrando; si no, a la persona. Primero los ojos y después la cabeza.
    const foco = $('.alba-foco'); let gx = 0, gy = 0;
    if (piensa) { gx = .22; gy = -.16; }
    else if (foco && Math.sin(t * .9) > -.35) { const a = foco.getBoundingClientRect(), b = lienzo.getBoundingClientRect(); gx = Math.atan2(a.x + a.width / 2 - b.x - b.width / 2, 900) * .62; gy = Math.atan2(Math.min(innerHeight, Math.max(0, a.y + a.height / 2)) - b.y - b.height * .4, 1100) * .5; }
    if (t > salto) { salto = t + .7 + Math.random() * 1.9; sx = (Math.random() - .5) * .05; sy = (Math.random() - .5) * .03; }
    mx += (gx - mx) * k(9); my += (gy - my) * k(9); const vivo = quieto ? 0 : 1;
    cabY += (mx * .62 + vivo * (Math.sin(t * .53) * .022 + Math.sin(t * 1.9) * enfasis * .05) - cabY) * k(4);
    cabX += (my * .5 + vivo * (Math.sin(t * .71) * .012 + Math.sin(t * 3.1) * enfasis * .06) - cabX) * k(5);
    cabZ += ((est === 'escucha' ? .075 : piensa ? -.05 : vivo * Math.sin(t * .37) * .018) - cabZ) * k(3);
    girar(torso, vivo * Math.sin(t * 1.5) * .006, cabY * .18, 0); girar(cuello, cabX * .4, cabY * .4, cabZ * .4); girar(cab, cabX * .6, cabY * .6, cabZ * .6);
    for (const o of [ojoI, ojoD]) girar(o, my * .45 + sy, mx - cabY + sx, 0);
    borde.color.lerp(est === 'escucha' ? azul : alerta ? naranjo : verde, k(3));
    r.render(escena, camara);
  }
  requestAnimationFrame(cuadro);

  // Selector de figura. La elección queda guardada en este navegador.
  let pedido = 0;
  return async cual => {
    const n = ++pedido, otra = await persona(cual); if (n !== pedido) return false;   // ya pidieron otra
    escena.remove(yo.grupo); for (const m of yo.mallas) { m.geometry.dispose(); m.material.map?.dispose(); m.material.normalMap?.dispose(); m.material.dispose(); }
    yo = otra; escena.add(yo.grupo); ancho = 0;   // vuelve a encuadrar
    return true;
  };
}

function selector(cambiar) {
  document.head.append(Object.assign(document.createElement('link'), {rel: 'stylesheet', href: `${RUTA}figuras.css`}));
  const caja = document.createElement('div'); caja.id = 'figuras'; caja.setAttribute('role', 'group'); caja.setAttribute('aria-label', 'Figura de Alba');
  FIGURAS.forEach((nombre, i) => {
    const b = document.createElement('button'), n = i + 1; b.type = 'button'; b.title = nombre; b.setAttribute('aria-label', nombre); b.setAttribute('aria-pressed', n === elegida());
    b.style.backgroundImage = `url(${RUTA}${n}/mini.webp)`;
    b.onclick = async () => { try { if (!await cambiar(n)) return; } catch (e) { return console.warn('No cargó esa figura', e); } try { localStorage.setItem('alba-figura', n); } catch {} caja.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b)); };
    caja.append(b);
  });
  // En el centro de mando va sobre la figura; en otras pantallas, en una fila justo debajo.
  const marco = $('#presencia'); if (marco) marco.append(caja); else { caja.className = 'figuras-debajo'; lienzo.after(caja); }
}

const lienzo = globalThis.document && $('#avatar');
if (lienzo) montar(lienzo).then(cambiar => { $('#alba').classList.add('con-avatar'); selector(cambiar); }).catch(err => { console.warn('Sin avatar 3D', err); lienzo.remove(); });
