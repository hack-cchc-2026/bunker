// Lo que Alba puede consultar mientras conversa. Corre en el navegador con la sesión de la persona: el permiso lo pone el servidor.
// Devuelve textos cortos con las cifras de las API ya redondeadas. Aquí no se calcula la caja, y no hay forma de aprobar, enviar ni pagar.
// Sin red ni pantalla propias: se prueba con `node --test alba/*.test.mjs`.
import {AVISO_MENSUAL} from './salvedades.js';
export const SIN_ACCESO = 'No tienes acceso a esa obra.';
export const SIN_LECTURA = 'No pude leer la obra. Inténtalo de nuevo.';
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const VISTAS = {caja: 'aviso', opciones: 'opciones', contratista: 'contratista', decision: 'decision'};
const ABIERTOS = ['espera_decision', 'espera_respuesta'], COMPRA = 'materiales__terminaciones_out';

const corto = (t, n = 90) => String(t ?? '').replace(/\s+/g, ' ').trim().slice(0, n);
const plano = t => corto(t).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const millones = n => { const v = Math.round(Math.abs(n)); return v === 1 ? '1 millón de pesos' : `${v.toLocaleString('es-CL')} millones de pesos`; };
export const saldo = n => Math.round(n) < 0 ? `faltan ${millones(n)}` : Math.round(n) === 0 ? 'queda justo en cero' : `quedan ${millones(n)}`;
// «Sin costo» es solo para cero: lo que no llega a un millón se dice así, igual que en la pantalla.
const monto = n => Math.abs(n) <= .5 ? 'menos de un millón de pesos' : millones(n);
export const costo = n => typeof n !== 'number' ? 'costo sin calcular' : n > 0 ? `cuesta ${monto(n)}` : n < 0 ? `ahorra ${monto(n)}` : 'sin costo financiero';

/** «julio de 2027» para el mes 17 de una obra que partió en marzo de 2026. */
export function mes(inicio, n) {
  const [a, m] = String(inicio).split('-').map(Number), i = a * 12 + m - 1 + n - 1;
  return `${MESES[i % 12]} de ${Math.floor(i / 12)}`;
}

// «¿Cómo está mi obra?» es la que está en pantalla. Con un nombre, se busca solo entre las que el servidor entregó.
const RELLENO = new Set('a al como con de del e el en esa ese esta este la las lo los mi mis nuestra nuestro obra obras pantalla proyecto que su tu un una actual edificio constructora'.split(' '));
export function buscar(obras, texto, actual) {
  const palabras = plano(texto).split(/[^a-z0-9ñ]+/).filter(p => p && !RELLENO.has(p));
  const mias = obras.filter(o => o.rol === 'constructora');
  if (!palabras.length) return mias.find(o => o.id === actual) ?? null;
  const calzan = mias.filter(o => { const n = plano(`${o.nombre} ${o.id}`).split(/[^a-z0-9ñ]+/); return palabras.every(p => n.includes(p)); });
  return calzan.find(o => o.id === actual) ?? calzan[0] ?? null;
}

const caja = c => ({situacion: c.sin_caja ? `falta caja desde ${c.sin_caja}` : 'la caja alcanza', peor_mes: c.mes_peor, en_el_peor_mes: saldo(c.saldo_peor)});

/**
 * pedir(url, cuerpo): la llamada con la sesión de la persona; si falla, el error trae `codigo`.
 * senalar(marca): mueve la pantalla. actualizar(): la vuelve a leer. ocupada(): la persona está escribiendo su decisión.
 * mensajeVisible(): el borrador se ve en la página.
 */
export function crear({pedir, API, AGENTES, obra, senalar = () => {}, actualizar = async () => {}, ocupada = () => false, mensajeVisible = () => true, paciencia = 25000}) {
  const id = encodeURIComponent(obra);
  const ultimo = async () => (await pedir(`${AGENTES}/avisos?proyecto=${id}`)).find(a => a.propuesta?.agente === 'consejero') ?? null;   // del más nuevo al más antiguo

  const acciones = {
    async ver_obras() {
      const obras = (await pedir(`${API}/proyectos`)).filter(o => o.rol === 'constructora');
      return {obras: obras.slice(0, 12).map(o => corto(o.nombre)), en_pantalla: corto(obras.find(o => o.id === obra)?.nombre), total: obras.length};
    },

    async ver_caja({obra: nombre} = {}) {
      const o = buscar(await pedir(`${API}/proyectos`), nombre, obra);
      if (!o) return SIN_ACCESO;
      const ruta = `${API}/proyectos/${encodeURIComponent(o.id)}`, [datos, c] = await Promise.all([pedir(ruta), pedir(`${ruta}/caja`)]);
      const r = {obra: corto(o.nombre), proyeccion_vigente: caja({sin_caja: c.mes_sin_caja && mes(datos.mes_inicio, c.mes_sin_caja), mes_peor: mes(datos.mes_inicio, c.mes_peor), saldo_peor: c.saldo_peor})};
      if (o.id !== obra) return r;
      senalar('aviso');
      const a = await ultimo(), p = a?.propuesta;
      if (p && ABIERTOS.includes(p.seguimiento) && a.vigente !== false) r.alerta = {si_pagan_a_dias: p.evento.dias_pago, ...caja(p.sin_actuar), estado: p.seguimiento === 'espera_decision' ? 'hay una propuesta esperando la decisión de la persona' : 'una persona ya aprobó una salida y se espera la respuesta'};
      return r;
    },

    async simular_atraso({dias} = {}) {
      const d = Number(dias);
      if (dias == null || !Number.isInteger(d) || d < 1 || d > 365) return 'Falta el plazo. Pregunta a cuántos días pagarían, entre 1 y 365.';
      const ruta = `${API}/proyectos/${id}`, o = await pedir(ruta);
      const pactados = Number(o.supuestos?.find(s => s.id === 'dias_pago')?.valor) || 30;
      if (d <= pactados) return {dias: d, resultado: `El plazo considerado hoy ya es de ${pactados} días: no hay atraso. Para la cifra, usa ver_caja.`};
      // Esta consulta no guarda nada: preguntar «¿y si…?» no cambia la obra.
      const {hoy} = await pedir(`${ruta}/diagnostico`, {variables: {pago_atrasado: {supuesto: pactados, actual: d}}});
      const r = {obra: corto(o.nombre), si_pagan_a_dias: d, en_vez_de: pactados, ...caja({sin_caja: hoy.mes_sin_caja && hoy.fecha_sin_caja, mes_peor: mes(o.mes_inicio, hoy.mes_peor), saldo_peor: hoy.saldo_peor})};
      if (!hoy.mes_sin_caja) {
        const a = await ultimo().catch(() => null), igual = a?.vigente !== false && a?.propuesta?.opciones?.find(x => x.id === 'calendario' && x.datos?.dias_pago === d);
        return {...r, ...fechas(igual?.entero)};   // si ese plazo es el del acuerdo propuesto, con la cifra de su límite
      }
      return {...r, salida: await proponer(d, o)};
    },

    async ver_opciones() {
      const a = await ultimo(), p = a?.propuesta;
      if (!p || !ABIERTOS.includes(p.seguimiento)) return 'No hay opciones calculadas. Pregunta a cuántos días pagarían y usa simular_atraso.';
      if (a.vigente === false) return 'La caja cambió después de calcular las opciones. Hay que simular el atraso de nuevo.';
      senalar('opciones');
      return {si_pagan_a_dias: p.evento.dias_pago, recomendada: corto(p.opciones.find(o => o.id === p.recomendada)?.nombre) || 'ninguna alcanza por sí sola', ...condicion(p.opciones.find(o => o.id === p.recomendada)), si_no_aceptan: siguiente(p),
        opciones: p.opciones.map(o => opcion(o, p)), nota: AVISO_MENSUAL};
    },

    async mostrar({vista} = {}) {
      if (!Object.hasOwn(VISTAS, vista)) return 'Esa vista no existe.';
      senalar(VISTAS[vista]);
      return vista === 'decision' ? `La decisión la toma la persona con el botón. ${await mensaje()}` : 'Listo, está en pantalla.';
    },
  };

  // La que propondría el Consejero si dicen que no a la recomendada: mismo orden que agentes/acciones.py.
  function siguiente(p) {
    const o = p.opciones.filter(x => x.id !== p.recomendada && !x.por_que_no?.length).sort((a, b) => a.costo - b.costo || b.constructora.saldo_peor - a.constructora.saldo_peor)[0];
    if (!o) return 'ninguna otra alcanza por sí sola';
    const {nombre, detalle, tu_caja, costo} = opcion(o, p);
    return {nombre, detalle, tu_caja, costo, ...condicion(o)};
  }

  // Dice si el mensaje está escrito de verdad en la pantalla. Enviarlo es de la persona, por su cuenta.
  async function mensaje() {
    const a = await ultimo().catch(() => null), p = a?.propuesta;
    if (!p || !ABIERTOS.includes(p.seguimiento) || !p.mensaje || !mensajeVisible()) return 'Ahora no hay un mensaje escrito en pantalla, y desde aquí no se envía nada.';
    return p.seguimiento === 'espera_respuesta' ? 'El mensaje aprobado está escrito en pantalla, con un botón para copiarlo. Lo manda la persona: desde aquí no se envía nada.'
      : 'El mensaje ya está escrito en pantalla para que la persona lo revise. Si aprueba, aparece un botón para copiarlo, y lo manda por su cuenta: desde aquí no se envía nada.';
  }

  // El límite viaja pegado a la cifra del acuerdo: en una nota aparte, Alba a veces lo omitía.
  // La cifra es la misma que muestra la pantalla (salvedades.js): la calcula el agente, no esta herramienta.
  function fechas(e) {
    const base = 'hay que fijar la fecha de cada pago';
    if (!e?.sin_caja) return {condicion: base};
    return {condicion: `${base}: si un pago llega entero en el segundo mes, ${Math.round(e.saldo_peor) < 0 ? `podrían faltar ${millones(e.saldo_peor)}` : 'podría faltar caja'} en ${corto(e.mes_peor)}`};
  }
  const condicion = o => o?.id === 'calendario' && !o.constructora.sin_caja ? fechas(o.entero) : {};
  function opcion(o, p) {
    const d = o.datos ?? {}, c = o.contratista;
    const detalle = {calendario: () => `pago a ${d.dias_pago} días como máximo`, traspaso: () => `${d.semanas} semanas más tarde`, linea: () => `línea de hasta ${millones(d.monto)}`,
      compra: () => `compra por ${millones(d.compra)}`}[o.id]?.();
    return {nombre: corto(o.nombre), detalle, recomendada: o.id === p.recomendada, tu_caja: `${saldo(o.constructora.saldo_peor)} en el peor mes, ${o.constructora.mes_peor}`, costo: costo(o.costo), ...condicion(o),
      ...(c ? {contratista: c.sin_caja ? `le ${saldo(c.saldo_peor)} y se queda sin caja desde ${c.sin_caja}` : 'no se queda sin caja'} : {}),
      ...(o.por_que_no?.length ? {por_que_no: corto(o.por_que_no[0], 160)} : {})};
  }

  // Deja la propuesta en pantalla, igual que el formulario. Nunca pasa por encima de algo que una persona ya decidió o está decidiendo.
  async function proponer(dias, o) {
    const previo = await ultimo(), p = previo?.propuesta;
    const contar = (q, nueva) => { const r = q.opciones.find(x => x.id === q.recomendada); return r ? {recomendada: `${corto(r.nombre)}: ${opcion(r, q).detalle}`, ...(condicion(r).condicion ? fechas() : {}), estado: nueva ? 'dejé una propuesta a nombre de la persona, para que la decida con el botón' : 'no dejé una nueva: esta propuesta ya estaba pendiente; decide la persona con el botón'} : 'Ninguna opción alcanza por sí sola.'; };
    if (p?.seguimiento === 'espera_respuesta') return 'Ya hay una salida aprobada por una persona que espera respuesta. No la cambié.';
    if (p?.seguimiento === 'espera_decision' && previo.vigente !== false && p.evento.dias_pago === dias) { senalar('aviso'); return contar(p); }
    if (ocupada()) return 'La persona está escribiendo su decisión, así que no cambié la propuesta en pantalla.';
    const trabajo = (async () => {
      const obras = await pedir(`${API}/proyectos`), otro = obra.replace(/constructora$/, 'contratista');
      const {resultado} = await pedir(`${AGENTES}/proyectos/${id}/consejero`, {dias_pago: dias, contratista: otro !== obra && obras.some(x => x.id === otro) ? otro : null,
        compra_partida: o.partidas?.some(x => x.id === COMPRA) ? COMPRA : null, visto: previo ? `${previo.id} ${p.seguimiento}` : ''});
      const nuevo = await ultimo(), en = nuevo?.propuesta, pendiente = en && ABIERTOS.includes(en.seguimiento) ? en.evento.dias_pago : null;
      // Ya hay un cobro anunciado para más tarde: la pregunta no cambia esa alerta, y sus opciones no sirven para este plazo.
      if (resultado === 'solo_pregunta') return `No guardé nada: fue solo una pregunta. ${pendiente ? `La propuesta pendiente es la de ${pendiente} días` : 'Hay un cobro que se atrasa más'}, y sigue igual. No hay una salida calculada para ${dias} días: no uses la de otro plazo.`;
      await actualizar(); senalar('aviso');
      return nuevo?.propuesta.evento.dias_pago === dias ? contar(nuevo.propuesta, true) : 'Usa ver_opciones para la recomendación.';
    })();
    let reloj;
    const tarda = new Promise(listo => { reloj = setTimeout(() => listo('La propuesta se está preparando. Usa ver_opciones en un momento.'), paciencia); });
    try { return await Promise.race([trabajo, tarda]); }
    catch (e) { return e.codigo === 403 ? 'Esta persona no tiene permiso para pedir propuestas: su cuenta solo puede ver. No se guardó nada.' : 'No pude preparar la propuesta. Las cifras de arriba sí valen.'; }
    finally { clearTimeout(reloj); trabajo.catch(() => {}); }
  }

  // Todo lo que sale hacia el agente es texto. De un error no sale ningún detalle.
  return Object.fromEntries(Object.entries(acciones).map(([nombre, f]) => [nombre, async parametros => {
    try { const r = await f(parametros ?? {}); return typeof r === 'string' ? r : JSON.stringify(r); }
    catch (e) { return [401, 403, 404].includes(e?.codigo) ? SIN_ACCESO : SIN_LECTURA; }
  }]));
}
