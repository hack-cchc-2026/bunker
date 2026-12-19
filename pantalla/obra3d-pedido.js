// Entiende una frase como «edificio de 10 pisos, me pagan a 90 días» y elige la obra ya calculada que más se parece. Siempre muestra una.
// Son reglas fijas: corre en el navegador, sin modelo ni servidor. No calcula cifras: si algo no está en la grilla, muestra lo más cercano y lo dice.
export const PLAZOS = ['60', '75', '90'];
export const LARGO = 160; // letras de la frase, en el campo y en el enlace ?describe=
const PLAZO_SI_FALTA = 75, PLAZO_CORTO = 45; // con 45 días o menos no se alcanza a ver el atraso
/** Las obras calculadas, por tipo y tamaño. `siFalta`: el tamaño cuando no lo dicen. El T3 no está: es una obra del gerente y quien describe pide un ejemplo. */
export const GRILLA = {
  edificio: {unidad: 'pisos', siFalta: 10, obras: {4: 'edificio-4', 6: 'seis-pisos', 8: 'edificio-8', 10: 'edificio-10', 12: 'edificio-12', 18: 'edificio-18', 20: 'edificio-20', 24: 'edificio-24'}},
  casas: {unidad: 'casas', siFalta: 24, obras: {6: 'casas-6', 12: 'casas-12', 18: 'casas-18', 24: 'casas', 36: 'casas-36', 48: 'casas-48', 60: 'casas-60'}},
};
const CUENTA_PISOS = /(\d+) (?:pisos?|niveles|nivel|plantas?)\b(?! subterr)/;
/** Obras con partidas propias, de scripts/obras_3d.py: una sola medida de cada una. Todas son privadas. `mide`: cómo se lee el tamaño en la frase. */
export const OTRAS = {
  puente: {nombre: 'Puente de acceso a un loteo', tamano: '80 metros', mide: /(\d+) ?(?:m|mts?|metros?)\b/},
  hospital: {nombre: 'Hospital privado', tamano: '3 pisos', mide: CUENTA_PISOS},
  colegio: {nombre: 'Colegio particular', tamano: '2 pisos', mide: CUENTA_PISOS},
  galpon: {nombre: 'Galpón industrial', tamano: '2.400 m²', mide: /(\d+) ?(?:m2|m²|mts2|metros cuadrados)/},
};
/** Las que vienen con los tres plazos en un archivo, con su nombre. */
export const DE_GRILLA = Object.fromEntries([...Object.entries(GRILLA).flatMap(([tipo, g]) => Object.entries(g.obras).filter(([n, k]) => k === `${tipo}-${n}`).map(([n, k]) => [k, tipo === 'edificio' ? `Edificio de ${n} pisos` : `Conjunto de ${n} casas`])), ...Object.entries(OTRAS).map(([k, x]) => [k, x.nombre])]);
// Qué palabra abre cada una. Con un segundo valor no es lo mismo: se muestra como lo más parecido y se avisa.
const CON_MODELO = {puente: ['puente'], puentes: ['puente'], pasarela: ['puente', 'pasarela'], viaducto: ['puente', 'viaducto'], hospital: ['hospital'], hospitales: ['hospital'], clinica: ['hospital'], clinicas: ['hospital'], consultorio: ['hospital', 'consultorio'], cesfam: ['hospital', 'consultorio'],
  colegio: ['colegio'], colegios: ['colegio'], escuela: ['colegio'], escuelas: ['colegio'], liceo: ['colegio'], liceos: ['colegio'], jardin: ['colegio', 'jardín infantil'], galpon: ['galpon'], galpones: ['galpon'], bodega: ['galpon', 'bodega'], bodegas: ['galpon', 'bodega'], fabrica: ['galpon', 'fábrica'], industria: ['galpon', 'industria']};

const UNIDADES = ['cero', 'un', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve', 'diez', 'once', 'doce', 'trece', 'catorce', 'quince', 'dieciseis', 'diecisiete', 'dieciocho', 'diecinueve', 'veinte', 'veintiun', 'veintidos', 'veintitres', 'veinticuatro', 'veinticinco', 'veintiseis', 'veintisiete', 'veintiocho', 'veintinueve'];
const NUMEROS = {...Object.fromEntries(UNIDADES.map((x, i) => [x, i])), uno: 1, una: 1, veintiuno: 21, veintiuna: 21, docena: 12, treinta: 30, cuarenta: 40, cincuenta: 50, sesenta: 60, setenta: 70, ochenta: 80, noventa: 90, cien: 100};
// Lo que no tiene modelo propio. El valor es cómo se nombra en el aviso.
const COMO_EDIFICIO = {universidad: 'universidad', hotel: 'hotel', hostal: 'hostal', mall: 'mall', 'centro comercial': 'centro comercial', supermercado: 'supermercado', locales: 'locales comerciales', 'local comercial': 'local comercial', iglesia: 'iglesia', gimnasio: 'gimnasio', estadio: 'estadio', carcel: 'cárcel', comisaria: 'comisaría', museo: 'museo', teatro: 'teatro', cine: 'cine', biblioteca: 'biblioteca', aeropuerto: 'aeropuerto', restaurante: 'restaurante', restaurant: 'restaurante'};
const OBRA_CIVIL = {tunel: 'túneles', tuneles: 'túneles', camino: 'caminos', caminos: 'caminos', carretera: 'carreteras', autopista: 'autopistas', calle: 'calles', vereda: 'veredas', pavimento: 'pavimentos', planta: 'plantas', metro: 'líneas de metro', tren: 'vías de tren', puerto: 'puertos', muelle: 'muelles', represa: 'represas', embalse: 'embalses', tranque: 'tranques', canal: 'canales', alcantarillado: 'alcantarillados', estacionamiento: 'estacionamientos', estacionamientos: 'estacionamientos', parque: 'parques', plaza: 'plazas', cancha: 'canchas', piscina: 'piscinas', mina: 'minas'};
const EDIFICIO = /\b(edificios?|torres?|departamentos?|deptos?|dptos?|oficinas?|rascacielos|lofts?|placa)\b/, CASAS = /\b(casas?|casitas?|viviendas?|condominios?|villas?|loteos?|cabanas?|chalets?|parcelas?|poblacion|bungalows?|mansion(?:es)?|palafitos?|duplex|barrios?|conjuntos?)\b/;
const CUENTA_CASAS = /(\d+) (?:(?:lindas |nuevas )?(?:casas?|casitas?|viviendas?|cabanas?|chalets?|parcelas?|bungalows?))\b/, CASAS_CUENTA = /\b(?:casas|viviendas|cabanas|condominio|villa|loteo) ?(?:de |con |: ?)?(\d+)\b(?! ?(?:dias?|mes|semanas?|pisos?|metros|m2|uf|departamentos|deptos|torres|edificios|%))/;
const PISOS_CUENTA = /\b(?:edificio|torre|rascacielos)(?: de oficinas| de departamentos)? ?(?:de |con |: ?)?(\d+)\b(?! ?(?:dias?|mes|semanas?|departamentos|deptos|dptos|oficinas|unidades|subterraneos|metros|m2|uf|pisos? subterr|%))/;
const EJEMPLO = 'Prueba con «edificio de 10 pisos, me pagan a 90 días» o «24 casas a 60 días».';

/** Minúsculas, sin tildes y con los números en cifras. */
export function ordenar(frase) {
  return String(frase).slice(0, LARGO).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/(\d)\.(?=\d{3}\b)/g, '$1')
    .replace(/[a-z]+/g, p => Object.hasOwn(NUMEROS, p) ? NUMEROS[p] : p)
    .replace(/\b([3-9]0) y ([1-9])\b/g, (_, a, b) => Number(a) + Number(b))
    .replace(/\s+/g, ' ').trim();
}

const cerca = (n, opciones) => opciones.map(Number).reduce((a, b) => Math.abs(b - n) <= Math.abs(a - n) ? b : a); // si empatan, el mayor
const clave = palabras => new RegExp(`\\b(${Object.keys(palabras).join('|')})\\b`);
const PARECIDO = clave(COMO_EDIFICIO), CIVIL = clave(OBRA_CIVIL), MODELO = clave(CON_MODELO);

const numeroDe = x => Number(x.replace('.', '').match(/\d+/)[0]);

/** Los días en que pagan, o null si la frase no los dice. Una obra también dura meses: eso no es el plazo de pago. */
function plazoDe(t) {
  if (/\b(al contado|pago inmediato|de inmediato)\b/.test(t)) return 0;
  const enDias = (n, unidad, medio) => unidad.startsWith('dia') ? Number(n) : unidad.startsWith('semana') ? n * 7 : n * 30 + (medio ? 15 : 0);
  const todos = [...t.matchAll(/(\d+) ?(dias?|semanas?|mes(?:es)?)\b( y medio)?/g)].map(m => ({dias: enDias(m[1], m[2], m[3]), antes: t.slice(0, m.index), dicho: m[2].startsWith('dia')}))
    .filter(x => !/\b(dura\w*|duracion|construir\w*|construccion|obra|plazo de obra|demora\w*|atras\w*|termina\w*|entrega\w*)( \w+){0,2} $/.test(x.antes));
  return (todos.find(x => /\b(pag|cobr|factur)\w*[^,.;]*$/.test(x.antes)) ?? todos.find(x => x.dicho) ?? todos.find(x => x.dias <= 180 && /\b(a|en) $/.test(x.antes)))?.dias ?? null;
}

/** Qué obra es: {tipo, n, avisos}. `n` es null si no dicen el tamaño. Sin obra en la frase, null. */
function obraDe(t) {
  const donde = r => { const i = t.search(r); return i < 0 ? Infinity : i; }, numero = (...rs) => { for (const r of rs) { const m = t.match(r); if (m) return Number(m[1]); } return null; };
  const pisos = numero(CUENTA_PISOS, PISOS_CUENTA), cuantas = numero(CUENTA_CASAS, CASAS_CUENTA);
  const edificio = donde(EDIFICIO), casas = donde(CASAS), parecido = donde(PARECIDO), civil = donde(CIVIL), modelo = donde(MODELO), para = /\b(edificio|torre)s?( nuevo)?( de| del| para)+( 1| el| la)? ([a-z]+)/.exec(t);
  if (modelo < Math.min(edificio, casas, parecido, civil) || (para && MODELO.test(para[5]))) {
    const [tipo, otro] = CON_MODELO[t.match(MODELO)[1]], {nombre, tamano, mide} = OTRAS[tipo], n = numero(mide);
    return {tipo, n, avisos: otro ? [`No tengo un modelo de ${otro}. Te muestro un ${nombre[0].toLowerCase()}${nombre.slice(1)}.`] : n !== null && n !== numeroDe(tamano) ? [`Te muestro uno de ${tamano}, lo más parecido que tengo calculado.`] : []};
  }
  if (parecido < Math.min(edificio, casas, civil) || (para && PARECIDO.test(para[5]))) {
    const nombre = COMO_EDIFICIO[t.match(PARECIDO)[1]], n = pisos ?? 6;
    return {tipo: 'edificio', n, avisos: [`No tengo un modelo de ${nombre}. Te muestro un edificio de ${cerca(n, Object.keys(GRILLA.edificio.obras))} pisos; la plata y los plazos son de un edificio.`], dicho: true};
  }
  if (civil < Math.min(edificio, casas) && !/\d+ plantas?\b/.test(t)) return {tipo: 'edificio', n: GRILLA.edificio.siFalta, avisos: [`No simulo ${OBRA_CIVIL[t.match(CIVIL)[1]]}. El problema del pago tardío lo puedes ver en un edificio de ${GRILLA.edificio.siFalta} pisos.`], dicho: true};
  if (edificio < Infinity && cuantas !== null) return edificio < casas ? {tipo: 'edificio', n: pisos, avisos: ['Te muestro solo el edificio.']} : {tipo: 'casas', n: cuantas, avisos: ['Te muestro solo las casas.']};
  if (edificio < Infinity || (casas === Infinity && pisos !== null) || (cuantas === null && pisos > 3)) return {tipo: 'edificio', n: pisos, avisos: /\b([2-9]|\d\d+) (edificios|torres)\b/.test(t) ? ['Te muestro un solo edificio.'] : []};
  return casas < Infinity ? {tipo: 'casas', n: cuantas, avisos: []} : null;
}

/** Siempre devuelve una obra calculada: {proyecto, dias, avisos}. Los avisos dicen qué se aproximó. */
export function entender(frase) {
  const t = ordenar(frase).replace(/[¿?¡!()"«»]/g, ' ').replace(/\s+/g, ' ').replace(/(?<=[a-z0-9].*)\b(frente|al lado|cerca|junto|detras)( a| al| de| del)+( 1| el| la)? [a-z]+/g, ''); // el vecino no es la obra
  const obra = obraDe(t), g = GRILLA[obra?.tipo], avisos = obra ? [...obra.avisos] : [`No tengo un modelo de eso. Te muestro un edificio de ${GRILLA.edificio.siFalta} pisos. ${EJEMPLO}`];
  let proyecto = GRILLA.edificio.obras[GRILLA.edificio.siFalta];
  if (obra && Object.hasOwn(OTRAS, obra.tipo)) proyecto = obra.tipo;
  else if (obra) {
    const tamano = cerca(obra.n ?? g.siFalta, Object.keys(g.obras)); proyecto = g.obras[tamano];
    if (obra.n === null) avisos.push(`No dijiste ${obra.tipo === 'casas' ? 'cuántas casas' : 'cuántos pisos'}: te muestro ${tamano}.`);
    else if (tamano !== obra.n && !obra.dicho) avisos.push(`Te muestro ${tamano} ${g.unidad}, lo más parecido que tengo calculado.`);
  }
  const pedido = plazoDe(t), dias = pedido === null ? PLAZO_SI_FALTA : cerca(pedido, PLAZOS);
  if (pedido === null) { if (obra) avisos.push(`Sin plazo de pago, uso ${dias} días.`); }
  else if (pedido <= PLAZO_CORTO) avisos.push(`Con ese pago no alcanzo a mostrarte el atraso; te muestro ${dias}.`);
  else if (dias !== pedido) avisos.push(`Te muestro pago a ${dias} días, lo más parecido a ${pedido}.`);
  return {proyecto, dias: String(dias), avisos};
}
