// La obra de ejemplo con historia: qué hizo cada servicio cuando llegó un documento, y la línea de tiempo de sus versiones.
// Cada paso sale de lo que respondió el ciclo real (POST /v1/ejemplo/historia). Si un dato no está, ese paso no se muestra.
const TIPOS = {gantt: 'programa de obra', presupuesto: 'control de costos', contrato: 'contrato', configuracion: 'supuestos', flujo_caja: 'flujo de caja'};
const PAPEL = {'informe-inspeccion': 'informe de inspección'};
const papel = n => PAPEL[n.replace(/\.\w+$/, '')] ?? n.replace(/\.\w+$/, '').replaceAll('-', ' ');
const lista = xs => xs.length > 1 ? `${xs.slice(0, -1).join(', ')} ${/^h?i(?!e)/i.test(xs.at(-1)) ? 'e' : 'y'} ${xs.at(-1)}` : xs[0] ?? '';
const claro = t => t.replace(/(\d) %/g, '$1\u00a0%').replace(/\w+\/([\w-]+\.\w+) \(([^)]*)\)/g, (_, x, campos) => `«${papel(x)}»${/^(es nuevo|ya no está)$/.test(campos) ? `, que ${campos}` : ''}`).replace(/de tipo (\w+)/g, (_, x) => `de ${TIPOS[x] ?? x}`).replace(/[\w-]+\.(mpp|xlsx|pdf|json|eml)\b/g, x => `«${papel(x)}»`);
const atraso = ({min, max}) => max <= 0 ? 'Sin atraso' : min === max ? `${max} ${max === 1 ? 'día' : 'días'} de atraso` : `${min} a ${max} días de atraso`;
const ESTADO = {vigente: 'Vigente', a_revisar: 'Espera a una persona', reemplazado: 'Reemplazada'};
const MOTIVO = 'Cambio chico, dentro del umbral';

export function historia({$, nodo, poner, trabajar, terminar, paso, espera, escena, cuantos, minuscula, punto, fecha, NOMBRE}) {
  let datos = null, volverA = null;
  const caja = $('#linea');

  function dibujar() {
    const {linea, alertas, nombre, rotulo} = datos;
    caja.querySelector('h2').textContent = `Historial: ${nombre}`; caja.querySelector('.rotulo').textContent = rotulo;
    const aviso = caja.querySelector('.no-calza'); aviso.hidden = !alertas.length; aviso.textContent = alertas.length ? `No calza: ${minuscula(claro(alertas.join('. ')))}. El histórico avisa y no corrige.` : '';
    caja.querySelector('ol').replaceChildren(...linea.map(v => {
      const li = nodo('li', '', {estado: v.estado}), que = nodo('p'), texto = nodo('div');
      que.append(nodo('strong', atraso(v.desvio_dias)), nodo('span', ESTADO[v.estado] ?? v.estado));
      texto.append(que, nodo('p', `${v.de_version ? `Versión ${v.de_version} → ${v.version}. Cambió: ${lista(v.documentos.map(papel)) || 'el cálculo'}.` : `Versión ${v.version}. Es la primera medición.`} ${[v.calculo && `Calculó: ${v.calculo}`, v.decidio ? `Aprobó: ${minuscula(v.decidio)}, de ejemplo` : v.estado === 'a_revisar' && `Falta decidir: ${minuscula(claro(v.motivo || MOTIVO))}`].filter(Boolean).join('. ')}.`));
      li.append(nodo('time', fecha(v.medido_el)), texto); return li;
    }));
  }
  function cerrar() { if (caja.hidden) return; const dentro = caja.contains(document.activeElement); caja.hidden = true; if (dentro) (volverA?.isConnected ? volverA : $('#repetir')).focus({preventScroll: true}); }
  function abrir(desde) {
    if (!datos) return;
    dibujar(); caja.hidden = false; const ol = caja.querySelector('ol'); ol.scrollTop = desde ? 0 : ol.scrollHeight; volverA = desde;
    if (desde) caja.querySelector('button').focus({preventScroll: true});   // al terminar una historia se abre sola y no mueve el foco
  }
  caja.querySelector('button').onclick = cerrar; caja.onkeydown = e => { if (e.key === 'Escape') cerrar(); };

  async function leer(r) {
    const quienes = Object.entries(r.lecturas);
    trabajar('orquestador', 'Pide leer lo nuevo');
    const li = paso(`El orquestador les pidió leerlo a ${lista(quienes.map(([id]) => minuscula(NOMBRE[id])))}.`), ul = nodo('ul'); li.append(ul);
    await Promise.all(quienes.map(([id]) => escena().volar('orquestador', id, {dura: .6})));
    quienes.forEach(([id]) => trabajar(id, 'Leyendo…', 'lee')); await espera(900);
    for (const [id, x] of quienes) {
      const bien = x.estado === 'ok', [uno, ...mas] = x.hallazgos, dice = !bien ? r.alertas.length ? 'No leyó: hay más de un documento' : 'No pudo leer su documento' : uno ? `Encontró: ${minuscula(uno)}` : 'No encontró problemas';
      terminar(id, bien ? 'hecho' : 'duda', dice, bien && mas.length ? {texto: `y ${cuantos(mas.length, 'aviso más', 'avisos más')}`} : null);
      const item = nodo('li', '', {tono: bien ? 'ok' : 'duda'}); item.append(nodo('b', `${NOMBRE[id]}: `), punto(minuscula(dice.replace('Encontró: ', '')))); ul.append(item); await espera(220);
    }
    li.scrollIntoView({block: 'nearest'}); await espera(700);
  }

  async function contar(h) {
    const r = h.r, llegan = r.documentos, nueva = r.resultado === 'sin_version' ? null : r.linea.at(-1), vigente = r.linea.findLast(v => v.estado === 'vigente');
    poner('orquestador', 'trabaja', 'Llega un documento'); paso(`Llegó a la obra de ejemplo: ${lista(llegan.map(d => papel(d.nombre)))}.`);
    await escena().volar(null, 'orquestador', {sobre: true, dura: .8}); await espera(400);
    trabajar('supervisor', 'Guarda lo que llegó', 'lee'); await escena().volar('orquestador', 'supervisor'); await espera(600);
    const iguales = llegan.length > 1 && llegan.every(d => d.antes && d.version === llegan[0].version);
    paso(`El supervisor guardó ${iguales ? `la versión ${llegan[0].version} de cada uno. Las anteriores siguen en el registro` : lista(llegan.map(d => `«${papel(d.nombre)}», versión ${d.version}`))}.`); terminar('supervisor', 'hecho', 'Guardó lo nuevo');
    trabajar('historico', 'Busca si algo no calza', 'lee'); await escena().volar('orquestador', 'historico'); await espera(900);
    if (r.alertas.length) { terminar('historico', 'duda', 'Avisó: no calzan'); paso(`El histórico encontró algo que no calza. ${claro(r.alertas.join('. '))}. Lo avisa y no corrige nada.`, {tono: 'duda'}); }
    else { terminar('historico', 'hecho', 'Todo calza'); paso('El histórico comparó los documentos vigentes y calzan.'); }
    await espera(600);
    await leer(r);
    trabajar('supervisor', 'Calcula el atraso'); await escena().volar('orquestador', 'supervisor'); await espera(1000);
    if (nueva) {
      terminar('supervisor', 'duda', `Versión ${nueva.version}: ${minuscula(atraso(nueva.desvio_dias))}`);
      paso(`El supervisor calculó la versión ${nueva.version}: ${minuscula(atraso(nueva.desvio_dias))}.${nueva.comprobacion === 'coincide' ? ' Otro documento dice el mismo avance.' : ' Falta otro documento que lo confirme.'}`);
    } else { terminar('supervisor', 'duda', 'No calculó'); paso(`El supervisor no calculó. ${punto(claro(r.motivo))}`, {tono: 'duda'}); }
    await espera(600); trabajar('historico', 'Anota qué cambió'); await escena().volar('supervisor', 'historico'); await espera(900);
    terminar('historico', r.alertas.length ? 'duda' : 'hecho', nueva?.de_version ? `Anotó: versión ${nueva.de_version} → ${nueva.version}` : r.alertas.length ? 'Anotó lo que no calza' : 'Anotó lo que llegó');
    paso(`El histórico anotó ${cuantos(r.anotados, 'cambio', 'cambios')} en su registro${nueva?.de_version ? `, de la versión ${nueva.de_version} a la ${nueva.version}` : ''}.`); await espera(500);
    if (r.falto.includes('entrega de avisos')) { terminar('notificaciones', 'falla', 'No respondió'); paso('No se pudieron entregar todos los avisos.', {tono: 'falla'}); }
    else if (r.avisos) { trabajar('notificaciones', 'Guarda los avisos'); await escena().volar('orquestador', 'notificaciones'); await espera(500); terminar('notificaciones', 'hecho', `${cuantos(r.avisos, 'aviso', 'avisos')} en la bandeja`); paso(`Notificaciones dejó ${cuantos(r.avisos, 'aviso', 'avisos')} en la bandeja de esa obra. Nada se envía.`); }
    const fallo = !nueva && !r.alertas.length;   // no calculó y ningún documento choca: faltó una fuente, no una decisión
    terminar('orquestador', fallo ? 'falla' : 'duda', fallo ? 'No pudo terminar' : 'Espera a una persona');
    paso(`${fallo ? 'No se pudo calcular porque falló una fuente. Vuelve a intentarlo.' : `Espera a una persona. ${nueva ? punto(claro(nueva.motivo || MOTIVO)) : 'Tiene que decir cuál documento vale.'}`}${vigente ? ` Mientras tanto sigue vigente la versión ${vigente.version}.` : ''}`, {tono: fallo ? 'falla' : 'duda'});
    await espera(900); datos = r; abrir();
  }
  return {contar, abrir, cerrar, guardar(d) { datos = d; }};
}
