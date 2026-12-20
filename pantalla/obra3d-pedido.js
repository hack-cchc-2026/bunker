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
// Las que se parecen a una de esas, pero no son lo mismo: se muestra y se avisa.
const SE_PARECE = ['pasarela', 'viaducto', 'consultorio', 'cesfam', 'jardin', 'bodega', 'fabrica', 'industria'];
// Cuándo una frase pide el ejemplo propio de un puente, un hospital, un colegio o un galpón. Lista cerrada: antes y después de la palabra solo cabe lo que está aquí.
// Es la misma regla de Alba (backend/asistente/app/propias.py): las pruebas comparan las dos tablas y les pasan las mismas frases.
export const REGLA = {
  palabra: String.raw`\b(puentes?|hospital(?:es)?|clinicas?|colegios?|escuelas?|liceos?|galpon(?:es)?|pasarelas?|viaductos?|consultorios?|cesfam|jardin(?:es)? infantil(?:es)?|jardin|bodegas?|fabricas?|industrias?)\b`,
  numero: String.raw`^(?:tarde|atrasad[oa]|\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)$`,
  antes: String.raw`^(?:(?:(?:(?:y|si|que|pasa|pasaria|pero|cuando|donde|con|el|la|me|nos|se|cliente|mandante|inmobiliaria|pag[a-z]*|cobr[a-z]*|demor[a-z]*|atras[a-z]*|tard[a-z]*|plazo|de) )*(?:al contado|de inmediato|tarde|atrasad[oa]|con atraso|(?:(?:a|en|de) )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:dias?|semanas?|mes(?:es)?)(?: y medio)?(?: (?:de pago|plazo|en pag[a-z]+))?)|en (?:3|tres) d|por favor|(?:edificio|torre) (?:de|para)|(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))*|y|o|ahora|mejor|pero|entonces|alba|oye|hola|bueno|ok|con|para|en|de|a|si|me|nos|se|es|son|sea|fuera|fueran|fuese|como|que|tal|pasa|pasaria|ve|ven|veria|verian|seria|serian|queda|quedaria|quedarian|quiero|quisiera|queremos|necesito|necesitamos|ver|veamos|hacer|hago|hacemos|hiciera|hicieramos|haz|hazme|haznos|tuviera|prob[a-z]+|prueb[a-z]+|simul[a-z]+|muestr[a-z]+|mostr[a-z]+|dibuj[a-z]+|imagin[a-z]+|constru[a-z]+|pued[a-z]+|podemos|podrias|dejame|dejanos|vamos|funciona|sirve|resulta|ejemplo|proyecto|obra|unos|unas|otro|otra|el|la|los|las|nuev[oa]s?|gran|grande|pequen[oa]s?|modern[oa]s?|tambien) )*$`,
  despues: String.raw`^(?: (?:(?:(?:y|si|que|pasa|pasaria|pero|cuando|donde|con|el|la|me|nos|se|cliente|mandante|inmobiliaria|pag[a-z]*|cobr[a-z]*|demor[a-z]*|atras[a-z]*|tard[a-z]*|plazo|de) )*(?:al contado|de inmediato|tarde|atrasad[oa]|con atraso|(?:(?:a|en|de) )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:dias?|semanas?|mes(?:es)?)(?: y medio)?(?: (?:de pago|plazo|en pag[a-z]+))?)|en (?:3|tres) d|(?:(?:y|si|que|con|me|nos|el|de|pag[a-z]*|cobr[a-z]*|plazo) )*a (?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))*$|(?:(?:de|con|y) )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:metros?(?: cuadrados)?|mts?2?|m2?|pisos?|niveles|nivel|plantas?|tramos?|kilometros?|km|salas?|camas?|alumnos|pabellones)(?: (?:de )?(?:largo|ancho|construidos))?|(?:(?:que|y|con|un|por|de|cuesta|vale|costo|presupuesto|valor) )*(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:uf|pesos|dolares|millones)(?: de (?:pesos|dolares))?|por favor|gracias|alba|ahora|tambien|entonces|nuev[oa]s?|pequen[oa]s?|chic[oa]s?|grandes?|modern[oa]s?|como (?:seria|quedaria|se veria)|USO))*$`,
  nada_antes: String.raw`\b(?:credito|prestamo|linea|financiamiento|feriado|dia|calle|avenida|pasaje|sector|comuna|contrato|correo|factura|boleta|lo|paga|pagara|debe)s?(?: (?:de|del|al|a|el|la|las|los|un|una))* $|\ben (?:el|la|los|las) $`,
  cliente: String.raw`(?:^(?!u(?:n|na) [a-z]+ (?:(?:me|nos) pagan\b|pago a\b))|\b(?:que|si) )(?:un|una|el|la|los|las) (?:puentes?|hospital(?:es)?|clinicas?|colegios?|escuelas?|liceos?|galpon(?:es)?|pasarelas?|viaductos?|consultorios?|cesfam|jardin(?:es)? infantil(?:es)?|jardin|bodegas?|fabricas?|industrias?) (?:(?:no|me|nos|se|lo) )*(?:pag|deb|demor|tard|atras|cobr|pidio factura)[a-z]*`,
  sueltas: String.raw`^(?:bodega|fabrica|industria|jardin)$`,
  clase: String.raw`^ (?:veterinari[oa]s?|dental(?:es)?|estetic[oa]s?|peatonal(?:es)?|colgantes?|atirantad[oa]s?|ferroviari[oa]s?|agricolas?|frigorific[oa]s?|de madera)\b`,
  publica: String.raw`\b(?:public[oa]s?|municipal(?:es)?|municipalidad|municipio|minister[a-z]+|minvu|mop|serviu|junji|ejercito|armada|carabineros|gendarmeria|fuerza aerea|estatal(?:es)?|fiscal(?:es)?|del estado|gobierno|regional(?:es)?|concesion[a-z]*)\b`,
  nombre: String.raw` [A-Z][a-z]{2,}`,
  esa_misma: String.raw`\b(?:el|la|los|las) $`,
  cola_libre: String.raw`^(?: (?:a|con|como|cuando|donde|para|pero|por|que|se|me|si|sin|y)\b|$)`,
  nada_despues: String.raw`^ (?:alto|grua|termico|financier[oa]|(?:de )?(?:financiamiento|plata|caja|credito|ingenieros|arquitectos|constructores|abogados|profesores)|(?:con|entre) (?:el|la|mi|un|una) (?:banco|inmobiliaria|cliente|mandante|factoring))\b`,
  vecino: String.raw`\b(?:frente|al lado|cerca|junto|detras)(?: (?:a|al|de|del))+(?: (?:un|una|el|la|los|las))? [a-z]+`,
  otra: String.raw`\b(edificio|torre|rascacielos|departamento|depto|oficina|casa|vivienda|condominio|conjunto|villa|loteo|cabana|parcela|barrio|hotel|mall|centro comercial|supermercado|universidad|iglesia|gimnasio|estadio|tunel|camino|carretera|autopista|represa|parque|plaza|cancha|piscina|estacionamiento)(?:s|es)?\b`,
  suma: String.raw` (?:y|e|mas|con) (?:(?:otro|otra|(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))*) )(?:nuev[oa]s? )?(puentes?|hospital(?:es)?|clinicas?|colegios?|escuelas?|liceos?|galpon(?:es)?|pasarelas?|viaductos?|consultorios?|cesfam|jardin(?:es)? infantil(?:es)?|jardin|bodegas?|fabricas?|industrias?|edificios?|torres?|rascacielos|departamento|depto|oficina|casas?|vivienda|condominio|conjunto|villa|loteo|cabana|parcela|barrio|hotel|mall|centro comercial|supermercado|universidad|iglesia|gimnasio|estadio|tunel|camino|carretera|autopista|represa|parque|plaza|cancha|piscina|estacionamiento)(?: (?:de|con) (?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:pisos|niveles|casas|viviendas|metros))?(?= |$)`,
};
const MAX_NUMEROS = 8; // con más, las reglas largas pueden tardar minutos: no es un pedido
export const USO = {
  puente: String.raw`privad[oa]s?|(?:(?:de|para) acceso(?: (?:a|al|de|para|en))?|de|para|en)(?: (?:un|el))? (?:nuevo )?(?:loteo|condominio)(?: privado)?(?: (?:de|con) (?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones)(?: (?:y )?(?:\d+|cero|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci[a-z]+|veint[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien|ciento|[a-z]+cientos|quinientos|setecientos|novecientos|mil|millon|millones))* (?:casas|viviendas))?|(?:de|para) acceso`,
  hospital: String.raw`privad[oa]s?|particular(?:es)?`,
  colegio: String.raw`privad[oa]s?|particular(?:es)?`,
  galpon: String.raw`industrial(?:es)?|privad[oa]s?|particular(?:es)?`,
};
export const NOMBRES = {puente: 'el puente', hospital: 'el hospital', clinica: 'la clínica', colegio: 'el colegio', escuela: 'la escuela', liceo: 'el liceo', galpon: 'el galpón', pasarela: 'la pasarela', viaducto: 'el viaducto', consultorio: 'el consultorio', cesfam: 'el consultorio', jardin: 'el jardín infantil', bodega: 'la bodega', fabrica: 'la fábrica', industria: 'la industria', edificio: 'el edificio', torre: 'la torre', rascacielos: 'el rascacielos', departamento: 'los departamentos', depto: 'los departamentos', oficina: 'las oficinas', casa: 'las casas', vivienda: 'las viviendas', condominio: 'el condominio', conjunto: 'el conjunto', villa: 'la villa', loteo: 'el loteo', cabana: 'las cabañas', parcela: 'las parcelas', barrio: 'el barrio', hotel: 'el hotel', mall: 'el mall', 'centro comercial': 'el centro comercial', supermercado: 'el supermercado', universidad: 'la universidad', iglesia: 'la iglesia', gimnasio: 'el gimnasio', estadio: 'el estadio', tunel: 'el túnel', camino: 'el camino', carretera: 'la carretera', autopista: 'la autopista', represa: 'la represa', parque: 'el parque', plaza: 'la plaza', cancha: 'la cancha', piscina: 'la piscina', estacionamiento: 'el estacionamiento'};
export const OBRA_DE = {puente: 'puente', hospital: 'hospital', clinica: 'hospital', colegio: 'colegio', escuela: 'colegio', liceo: 'colegio', galpon: 'galpon', pasarela: 'puente', viaducto: 'puente', consultorio: 'hospital', cesfam: 'hospital', jardin: 'colegio', bodega: 'galpon', fabrica: 'galpon', industria: 'galpon'};
export const EJEMPLOS = {puente: 'un puente de acceso a un loteo, obra privada', hospital: 'un hospital privado', colegio: 'un colegio particular', galpon: 'un galpón industrial, obra privada'};
const raiz = palabra => Object.keys(NOMBRES).find(k => palabra.startsWith(k));

/** null si no nombra ninguna. `que`: «propia», se abre el ejemplo; y `libre` si dijo algo más que no se entiende; «ese», pide uno con nombre o público; «otra», manda la obra que nombró antes. */
export function cual(frase) {
  // Las mayúsculas sirven para ver un nombre propio, pero no las que abren una oración.
  const conMayusculas = String(frase).slice(0, LARGO).replace(/(^|[.?!¿¡:;]\s*)(\p{Lu})/gu, (_, a, b) => a + b.toLowerCase()).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/²/g, '2').replace(/(\d)\.(?=\d{3}(?!\d))/g, '$1').replace(/[^A-Za-z0-9%]+/g, ' ').replace(/(\d)([A-Za-z])/g, '$1 $2').trim();
  const numero = new RegExp(REGLA.numero);
  if (conMayusculas.toLowerCase().split(' ').filter(x => numero.test(x)).length > MAX_NUMEROS) return null;
  let t = conMayusculas.toLowerCase().replace(new RegExp(REGLA.vecino, 'g'), '').trim(); // el vecino no es la obra
  const halla = x => [...x.matchAll(new RegExp(REGLA.palabra, 'g'))].find(m => !new RegExp(REGLA.nada_antes).test(x.slice(0, m.index)) && !new RegExp(REGLA.nada_despues).test(x.slice(m.index + m[0].length)));
  let m = new RegExp(REGLA.cliente).test(t) ? null : halla(t); if (!m) return null; // «que un hospital me paga a 90 días»: es el cliente
  const palabra = raiz(m[1]), obra = OBRA_DE[palabra], base = {palabra, obra, fuera: null, clase: false, libre: false}, cabe = (x, y) => new RegExp(REGLA.antes).test(x.slice(0, y.index)) && new RegExp(REGLA.despues.replace('USO', USO[obra])).test(x.slice(y.index + y[0].length));
  if (cabe(t, m)) return {...base, que: 'propia'};
  const otra = t.match(new RegExp(REGLA.otra)), suma = new RegExp(REGLA.suma).exec(t);
  if (otra && otra.index < m.index) return {...base, que: 'otra', fuera: suma && raiz(suma[1]) === palabra ? palabra : null};
  if (suma && suma.index >= m.index) { const n = m, resto = t.slice(0, suma.index) + t.slice(suma.index + suma[0].length); m = halla(resto); if (m && cabe(resto, m)) return {...base, que: 'propia', fuera: raiz(suma[1])}; m = n; }
  if (new RegExp(REGLA.sueltas).test(palabra)) return null;
  const sigue = t.slice(m.index + m[0].length), dicha = halla(conMayusculas.toLowerCase()), fuera = suma && suma.index >= m.index ? raiz(suma[1]) : null;
  if (!dicha) return null; // solo la nombró para decir dónde queda
  const esa = new RegExp(REGLA.publica).test(t) || new RegExp(REGLA.nombre).test(conMayusculas.slice(dicha.index + dicha[0].length)) || (new RegExp(REGLA.esa_misma).test(t.slice(0, m.index)) && !new RegExp(REGLA.cola_libre).test(sigue));
  return esa ? {...base, que: 'ese', fuera} : {...base, que: 'propia', fuera, libre: true, clase: new RegExp(REGLA.clase).test(sigue)};
}
/** Con qué archivos se ve la obra. El 3D se mueve con el plazo de la carta; la Gantt se nombra, con la fecha que trae. */
export function conArchivos(p, dias) {
  const nombre = k => (p.get(k) ?? '').slice(0, 80), termina = /^(\d{4})-(\d\d)-(\d\d)$/.exec(p.get('termina') ?? '');
  return [nombre('carta') && `Con tu archivo «${nombre('carta')}»: pagan a ${dias} días.`,
    nombre('gantt') && termina && `Tu «${nombre('gantt')}» termina el ${termina[3]}-${termina[2]}-${termina[1]}: el plan mejorado está en el chat y no mueve este 3D.`].filter(Boolean);
}
export const noSimulo = c => `No simulo ${NOMBRES[c.palabra].replace(/^el/, 'ese').replace(/^la/, 'esa')}. Te muestro un ejemplo: ${EJEMPLOS[c.obra]}.`;
const dejoFuera = c => c.fuera ? [`Dejé fuera ${NOMBRES[c.fuera]}.`] : [];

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
const PARECIDO = clave(COMO_EDIFICIO), CIVIL = clave(OBRA_CIVIL);

const numeroDe = x => Number(x.replace('.', '').match(/\d+/)[0]);

/** Los días en que pagan, o null si la frase no los dice. Una obra también dura meses: eso no es el plazo de pago. */
function plazoDe(t) {
  if (/\b(al contado|pago inmediato|de inmediato)\b/.test(t)) return 0;
  const enDias = (n, unidad, medio) => unidad.startsWith('dia') ? Number(n) : unidad.startsWith('semana') ? n * 7 : n * 30 + (medio ? 15 : 0);
  const todos = [...t.matchAll(/(\d+) ?(dias?|semanas?|mes(?:es)?)\b( y medio)?/g)].map(m => ({dias: enDias(m[1], m[2], m[3]), antes: t.slice(0, m.index), dicho: m[2].startsWith('dia')}))
    .filter(x => !/\b(dura\w*|duracion|construir\w*|construccion|obra|plazo de obra|demora\w*|atras\w*|termina\w*|entrega\w*)( \w+){0,2} $/.test(x.antes));
  if (!todos.length) { const m = /\b(?:pag\w*|cobr\w*|plazo)(?: \w+){0,2} a (\d{2,3})\b(?! ?(?:m|m2|metros|pisos|casas|uf|%))|\ba (\d{2,3})\s*$/.exec(t); if (m) return Number(m[1] ?? m[2]); } // «pago a 90», sin decir días
  return (todos.find(x => /\b(pag|cobr|factur)\w*[^,.;]*$/.test(x.antes)) ?? todos.find(x => x.dicho) ?? todos.find(x => x.dias <= 180 && /\b(a|en) $/.test(x.antes)))?.dias ?? null;
}

/** Qué obra es: {tipo, n, avisos}. `n` es null si no dicen el tamaño. Sin obra en la frase, null. */
function obraDe(t) {
  const donde = r => { const i = t.search(r); return i < 0 ? Infinity : i; }, numero = (...rs) => { for (const r of rs) { const m = t.match(r); if (m) return Number(m[1]); } return null; };
  const pisos = numero(CUENTA_PISOS, PISOS_CUENTA), cuantas = numero(CUENTA_CASAS, CASAS_CUENTA);
  const edificio = donde(EDIFICIO), casas = donde(CASAS), parecido = donde(PARECIDO), civil = donde(CIVIL), para = /\b(edificio|torre)s?( nuevo)?( de| del| para)+( 1| el| la)? ([a-z]+)/.exec(t);
  if (parecido < Math.min(edificio, casas, civil) || (para && PARECIDO.test(para[5]))) {
    const nombre = COMO_EDIFICIO[t.match(PARECIDO)[1]], n = pisos ?? 6;
    return {tipo: 'edificio', n, avisos: [`No tengo un modelo de ${nombre}. Te muestro un edificio de ${cerca(n, Object.keys(GRILLA.edificio.obras))} pisos; la plata y los plazos son de un edificio.`], dicho: true};
  }
  if (civil < Math.min(edificio, casas) && !/\d+ plantas?\b/.test(t)) return {tipo: 'edificio', n: GRILLA.edificio.siFalta, avisos: [`No simulo ${OBRA_CIVIL[t.match(CIVIL)[1]]}. El problema del pago tardío lo puedes ver en un edificio de ${GRILLA.edificio.siFalta} pisos.`], dicho: true};
  if (edificio < Infinity && cuantas !== null) return edificio < casas ? {tipo: 'edificio', n: pisos, avisos: ['Te muestro solo el edificio.']} : {tipo: 'casas', n: cuantas, avisos: ['Te muestro solo las casas.']};
  if (edificio < Infinity || (casas === Infinity && pisos !== null) || (cuantas === null && pisos > 3)) return {tipo: 'edificio', n: pisos, avisos: /\b([2-9]|\d\d+) (edificios|torres)\b/.test(t) ? ['Te muestro un solo edificio.'] : []};
  return casas < Infinity ? {tipo: 'casas', n: cuantas, avisos: []} : null;
}

/** El ejemplo propio de un puente, un hospital, un colegio o un galpón, o null si la frase pide otra cosa. */
function propiaDe(c, t) {
  if (!c || c.que === 'otra') return null;
  const {nombre, tamano, mide} = OTRAS[c.obra], n = t.match(mide), avisos = [];
  if (c.que === 'ese') avisos.push(noSimulo(c));
  else if (SE_PARECE.includes(c.palabra)) avisos.push(`No tengo un modelo de ${NOMBRES[c.palabra].slice(3)}. Te muestro un ${nombre[0].toLowerCase()}${nombre.slice(1)}.`);
  else if (c.libre) avisos.push(`Es un ejemplo: ${EJEMPLOS[c.obra]}.${c.clase ? ' Es lo más parecido que tengo.' : ''}`);
  else if (n && Number(n[1]) !== numeroDe(tamano)) avisos.push(`Te muestro uno de ${tamano}, lo más parecido que tengo calculado.`);
  return {tipo: c.obra, avisos: [...avisos, ...dejoFuera(c)]};
}

/** Siempre devuelve una obra calculada: {proyecto, dias, avisos}. Los avisos dicen qué se aproximó. */
export function entender(frase) {
  const t = ordenar(frase).replace(/[¿?¡!()"«»]/g, ' ').replace(/\s+/g, ' ').replace(/(?<=[a-z0-9].*)\b(frente|al lado|cerca|junto|detras)( a| al| de| del)+( 1| el| la)? [a-z]+/g, ''); // el vecino no es la obra
  const c = cual(frase), una = c?.fuera ? t.replace(new RegExp(REGLA.suma), '') : t, propia = propiaDe(c, una), obra = propia ?? obraDe(una), g = GRILLA[obra?.tipo], avisos = obra ? [...obra.avisos] : [`No tengo un modelo de eso. Te muestro un edificio de ${GRILLA.edificio.siFalta} pisos. ${EJEMPLO}`];
  let proyecto = GRILLA.edificio.obras[GRILLA.edificio.siFalta];
  if (obra && Object.hasOwn(OTRAS, obra.tipo)) proyecto = obra.tipo;
  else if (obra) {
    const tamano = cerca(obra.n ?? g.siFalta, Object.keys(g.obras)); proyecto = g.obras[tamano];
    if (obra.n === null) avisos.push(`No dijiste ${obra.tipo === 'casas' ? 'cuántas casas' : 'cuántos pisos'}: te muestro ${tamano}.`);
    else if (tamano !== obra.n && !obra.dicho) avisos.push(`Te muestro ${tamano} ${g.unidad}, lo más parecido que tengo calculado.`);
  }
  if (!propia && c) avisos.push(...dejoFuera(c));
  const pedido = plazoDe(t), dias = pedido === null ? PLAZO_SI_FALTA : cerca(pedido, PLAZOS);
  if (pedido === null) { if (obra) avisos.push(`Sin plazo de pago, uso ${dias} días.`); }
  else if (pedido <= PLAZO_CORTO) avisos.push(`Con ese pago no alcanzo a mostrarte el atraso; te muestro ${dias}.`);
  else if (dias !== pedido) avisos.push(`Te muestro pago a ${dias} días, lo más parecido a ${pedido}.`);
  return {proyecto, dias: String(dias), avisos};
}
