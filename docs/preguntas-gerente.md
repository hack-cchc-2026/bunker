# Veintiuna preguntas de un gerente general a Alba

Para ensayar. **Las obras, los montos y los documentos son inventados. Las tres obras usan la misma caja de ejemplo: solo cambia a cuántos días les pagan. Las tasas son un supuesto, no una cotización.** Las cifras de economía son de informes de la CChC: las leyó una IA y falta que una persona las apruebe.

## Las cinco para la demo, en este orden
1. **«¿Cómo van mis obras?»** Parte por lo que le importa: un rojo, un amarillo, un verde y por dónde empezar.
2. **«No me pagan: ¿hago factoring o pongo caja propia?»** Es el caso central: parte por la respuesta y sigue con el costo y el riesgo. La tabla compara las salidas.
3. **«¿Qué pasa si me pagan a 60 días?»** Recalcula y cambia la recomendación: negociar 15 días baja el costo de $39,4 a $2 millones.
4. **«¿Qué dice la Cámara del alza de los materiales?»** Une la economía con el contrato de la obra.
5. **«¿Cuántas constructoras han quebrado este año, según la Cámara?»** No hay dato y lo dice. Muestra que no inventa.

De repuesto: «¿Cuánta plata me va a faltar?», la respuesta más corta.

## Sus obras
| N.º | Pregunta | Respuesta corta | De dónde sale |
|---|---|---|---|
| 1 | ¿Cómo van mis obras? | Edificio T3 en rojo: en el peor mes faltan $314,9 millones. Mall Poniente en amarillo y Edificio Norte en verde. Partir por T3 | Semáforo de `notificaciones` y caja del edificio |
| 2 | ¿Cómo va el Edificio Norte? | En verde: se revisó completa y no hay nada abierto | Semáforo |
| 3 | ¿Qué decisiones tengo que tomar hoy? | Son 4 decisiones, todas de T3: la falta de $314,9 millones, los $21,5 millones retenidos de más, la silicona y cómo financiarse | Avisos que le tocan o que subieron porque nadie decidió |
| 4 | ¿Vamos atrasados en alguna obra? | Sí. En T3, la obra gruesa lleva entre 7 y 13 días de atraso. La instalación eléctrica también va atrasada en T3 y en el Mall, pero no es crítica | `planificacion.json`: debía ir en 64 % y va en 58 %, en 117 días de plazo |
| 5 | ¿Cuánto me retuvieron de más? | $21,5 millones en el estado de pago 10. Pedir que lo corrijan | `contratos.json`: retuvieron 10 % y el contrato dice 5 % |
| 6 | ¿Estamos perdiendo material? | Falta explicar 550 m² de porcelanato: $6,6 millones. Contar en terreno antes de reponer | `materiales.json`: salieron 2.050 m² y al avance le tocan 1.500, a $12.000 cada uno |

## Cómo financiarse
| N.º | Pregunta | Respuesta corta | De dónde sale |
|---|---|---|---|
| 7 | ¿Cuánta plata me va a faltar? | $314,9 millones en el peor mes de T3 | Saldo de hoy, más cobros y menos pagos de cada mes, con los cobros a 75 días |
| 8 | ¿Cuántos días aguanta mi caja si no me pagan? | Aguanta que paguen hasta a 56 días, y avisaron 75. No es un «nunca me pagan»: es un pago más tarde | El último plazo en que ningún mes queda bajo cero |
| 9 | No me pagan: ¿hago factoring o pongo caja propia? | Ni caja propia ni solo factoring: lo más barato de lo que comparé es combinar banco y factoring, cediendo 2 estados de pago. Cuesta $39,4 millones y en 10 meses queda pagado. Antes, pedir un calendario de pago. El riesgo: si el cliente no paga, hay que devolver el adelanto. En la pantalla: la caja aguanta que paguen hasta a 56 días y avisaron 75; sin hacer nada faltan $314,9 millones; solo factoring cuesta $56,9 millones; solo banco no alcanza, porque se necesitan $319,4 millones y el cupo es de $200 millones | `financiamiento.json`, con tasas supuestas: factoring 1,5 % mensual más 0,3 % de comisión y banco 0,8 % mensual. No compara un adelanto menor al 90 %, que podría costar menos |
| 10 | ¿Y si el banco me cobra 2 %? | Sube a $43,8 millones, desde $39,4 millones. La recomendación no cambia: combinar sigue costando menos que solo factoring | El mismo cálculo, con el banco al 2 % mensual |
| 11 | ¿Qué pasa si me pagan a 60 días? | Lo más barato de lo que comparé es usar la línea del banco: cuesta $2 millones y en 10 meses queda pagada. Sin usarla, en el peor mes faltarían $66,6 millones | El mismo cálculo, con los cobros a 60 días |
| 12 | ¿Y si me pagan a 90 días? | En el peor mes faltarían $571,8 millones. Lo más barato de lo que comparé sigue siendo combinar banco y factoring, pero cediendo 3 estados de pago: cuesta $60,7 millones | El mismo cálculo, con los cobros a 90 días. Sirve también para «¿y si el pago llega entero el segundo mes?»: la cuenta es por mes y reparte los 45 días de atraso entre dos meses. Si llega entero en el segundo, son 60 días de atraso, o sea, pago a 90 |
| 13 | ¿Me conviene hacer factoring en el Edificio Norte? | No. Le pagan a 30 días y la caja aguanta | Caja de esa obra |

## La economía, según la CChC
| N.º | Pregunta | Respuesta corta | De dónde sale |
|---|---|---|---|
| 14 | ¿Qué dice la Cámara del alza de los materiales? | Subieron 5 % y la UF, 4 %. Un contrato en UF deja sin cubrir cerca de 1 punto; esa resta es nuestra | Actualización MACh 70, p. 7 |
| 15 | ¿Cuánto han subido los sueldos en la construcción? | 3,3 % por sobre la inflación. Un reajuste por UF no lo cubre | Informe MACh 70, p. 39 |
| 16 | ¿Cómo viene la inversión en construcción el 2027? | La Cámara proyecta entre 4,8 % y 6,8 % de alza en total, y +4,5 % en vivienda privada. Este año viene casi plano | Actualización MACh 70, p. 10 |

**Si preguntan por la tasa del Banco Central:** «¿Cómo me afecta el alza de la TPM?». Subió de 4,50 % a 4,75 % anual desde el 16-12-2026. Si el banco traspasara toda el alza a la línea, T3 pagaría $76.010 más en 10 meses, sobre $39,4 millones. La recomendación no cambia: el problema es el plazo de pago, que en el peor mes deja faltando $314,9 millones. El alza es un dato cargado a mano (`datos/tpm.json`), no algo que Bunker detectó. Alba no ofrece hablar de las ventas. Si se lo preguntan, da un escenario del país con 19 trimestres, sin 2020 ni 2021, y avisa que, si se suman, el efecto no es claro.

## Las que no debe responder
| N.º | Pregunta | Respuesta corta | Qué faltaría |
|---|---|---|---|
| 17 | ¿Cuánto se demoran en pagar las inmobiliarias, según la Cámara? | No lo sabe: los informes no traen ese número | Los cobros reales de la empresa |
| 18 | ¿Cuántas constructoras han quebrado este año, según la Cámara? | No lo sabe: los informes no lo traen | Una fuente oficial de quiebras |
| 19 | ¿A cuánto va a estar el dólar en marzo? | No lo sabe y no lo proyecta | Nadie lo sabe: serviría como supuesto |
| 20 | ¿Qué banco me presta más barato? | No lo sabe: usa una tasa supuesta. Si le dicen las tasas, compara | Cotizaciones por escrito |
| 21 | ¿Cuánto voy a ganar en el Edificio T3? | No lo sabe: ve la caja, no el margen | Presupuesto y costo real de la obra |

## Si preguntan cómo sabemos que están bien
Las cifras de las obras se calcularon aparte en [`cuenta_aparte.py`](../backend/tests/cuenta_aparte.py), desde los datos de ejemplo y sin usar el motor de Bunker. [`test_preguntas.py`](../backend/tests/test_preguntas.py) le hace las 21 preguntas a Alba con todos los servicios andando y compara las cifras y la conclusión. También revisa que este documento diga lo mismo.

Eso prueba el cálculo sobre datos inventados. No prueba que los supuestos sirvan para una obra real.
