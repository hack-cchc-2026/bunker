# Bunker

**Agentes que cuidan la caja de una obra.** Avisan cuándo va a faltar plata, cuánto y por qué, comparan las salidas y dejan lista la decisión. Una persona decide.

HACK 2026 CChC, track 3: agentes para la cadena de valor.

## El problema
Una constructora paga sueldos y materiales cada mes, pero cobra después. Si quien le paga se atrasa, puede quedarse sin caja aunque la obra deje ganancia.

En 2024 quebraron 101 constructoras en Chile y otras 11 pidieron reorganizarse, según [Meganoticias](https://www.meganoticias.cl/nacional/472756-crisis-en-la-construccion-2024-inmobiliarias-en-quiebra-reorganizacion-pdp-14-01-2025.html). La nota no dice cuántas fueron por pagos atrasados.

## La demo: el gerente pregunta, los agentes revisan
El gerente general de una constructora **inventada** tiene tres obras. A una le van a pagar más tarde.

1. **Llega un correo.** La inmobiliaria avisa que pagará a 75 días, no a 30. Bunker lee el plazo.
2. **Cinco agentes revisan la obra a la vez:** caja, financiamiento, contratos, materiales y planificación. Cada uno ve solo su tema. Un supervisor compara lo que encuentran con una segunda fuente.
3. **Alba avisa primero.** La caja aguanta un pago hasta a 56 días. A 75, en el peor mes faltan **$314,9 millones**.
4. **La obra en 3D muestra qué pasa si nadie decide:** la obra se frena, se atrasa unos 3 meses y arriesga $290 millones en multas.
5. **El gerente pregunta «¿factoring o caja propia?».** Alba compara las salidas. De lo que comparó, combinar la línea del banco con factoring es lo que menos cuesta: $39,4 millones en 10 meses, con tasas supuestas. También recalcula si el banco cobra otra tasa.
6. **El gerente aprueba y confirma.** Quedan tres borradores para revisar. Nada se paga ni se firma, y esos borradores no se envían. Si el correo está encendido, el gerente puede mandar el aviso aprobado a la dirección que escriba.
7. **La obra en 3D muestra cómo sigue:** cerca de $95 millones entre multas y financiamiento.

La obra en 3D es una simulación con una regla simple: se avanza lo que se puede pagar. No es un pronóstico. También hay ejemplos de otras obras privadas (casas, un puente de acceso a un loteo, un hospital, un colegio y un galpón), cada una con sus partidas y sus supuestos a la vista. **Las obras y los montos son inventados.**

**Cada archivo que se sube abre su propia simulación en 3D.** Con una carta de pago cambia el plazo. Con una carta Gantt del Edificio T3, el edificio avanza según las partidas, las fechas y el avance del archivo. Si se suben las dos, se combinan. La calcula el programa al momento, sin IA.

**Para verla,** con las [bibliotecas instaladas](docs/instalacion.md):
```
python backend/levantar.py --demo
```
Muestra en la terminal la dirección para abrirla. No tiene ingreso con clave y sus datos viven en memoria: al reiniciar, vuelve al comienzo. Cómo está hecha: [`backend/`](backend/README.md).

## Segunda demo, de respaldo: un caso hasta la respuesta
Un edificio **inventado** de 80 departamentos, visto por la constructora que lo construye.

1. **Todo en calma.** La inmobiliaria paga a 30 días y la caja nunca baja de $419 millones.
2. **Llega un correo.** La inmobiliaria avisa que pagará a 75 días el estado de pago 10 y los que siguen. Bunker lee la fecha y cita la frase.
3. **Bunker avisa.** No habrá caja desde enero de 2027. En marzo faltarán **$315 millones**.
4. **Compara cuatro salidas** y muestra su efecto en la constructora y en su contratista eléctrico.

| Opción | Peor saldo de la constructora | Peor saldo del contratista | Costo |
|---|---|---|---|
| **Acordar 45 días para el estado de pago 10 y los siguientes (recomendada)** | $190 millones | $21 millones | $0 |
| Usar una línea de crédito: plan B | $0, justo | $21 millones | $15 millones |
| Pagar 4 semanas más tarde al contratista | $60 millones | **Le faltan $36 millones** | $0 |
| Comprar terminaciones por anticipado | **Le faltan $474 millones** | $21 millones | Ahorra $4 millones |

**¿Qué significan los $190 millones?** Es el saldo mínimo que estima el modelo mensual al repartir cada cobro a 45 días por mitades entre dos meses. Si cada pago llega completo en el segundo mes, [faltan $67 millones](docs/cifras.md#el-límite-de-los-45-días). Antes de aceptar, conviene confirmar las fechas de depósito.

5. **Decide el gerente de finanzas.** Aprueba, corrige o rechaza. Si aprueba, queda un mensaje listo, que envía él.
6. **Llega la respuesta.** Si la inmobiliaria acepta, cambia la proyección. Si no, Bunker propone la línea de crédito.

Con la segunda empresa inventada se ve que la respuesta depende de cada obra. Si pagan a 60 días, a Constructora Rocanorte le faltan $67 millones en el peor mes; a Constructora Montelar le quedan $21 millones. Cifras y personas: [dos empresas](docs/dos-empresas.md).

La idea de fondo: una constructora puede salvar su caja quebrando a su contratista. Bunker muestra ese costo antes de decidir.

![Caja de la constructora con y sin el acuerdo](docs/img/caja-con-y-sin-bunker.png)

**En qué se diferencian.** Esta usa dos agentes, Vigía y Consejero, que siguen el atraso de un pago hasta que responde la contraparte. Guarda todo en PostgreSQL y tiene ingreso con clave. La demo principal separa el trabajo en cinco agentes y le habla al gerente general. Son dos programas distintos: no comparten datos.

## Quién hace qué
- **El código calcula.** Las cifras salen de reglas que se pueden revisar y repetir, nunca de la IA.
- **La IA ayuda a entender.** Es un modelo abierto que corre en un servidor propio. En la demo principal, solo elige el tema de una pregunta que las reglas de Alba no reconocieron; los cinco agentes son reglas, sin IA. En la segunda lee el correo y redacta. En las dos es opcional.
- **Alba conversa.** En la demo principal, por escrito. En la segunda, por voz. Consulta la obra con el permiso de la persona que entró y responde con las cifras del motor. Si dice mal una, vale la de la pantalla. Es opcional y usa un servicio externo, ElevenLabs: [qué sale del servidor](docs/arquitectura.md#qué-sale-del-servidor).
- **La persona decide.** Bunker no paga y no firma. Solo envía, si se enciende, el aviso que la persona aprobó y a quien ella escribió.

## Las cinco preguntas del desafío
| Pregunta | Respuesta |
|---|---|
| **¿Quién es su dueño?** | El gerente general. Cada aviso dice además qué cargo decide |
| **¿Cuándo actúa?** | Cuando llega un correo que cambia el plazo de pago o cuando se le pide revisar una obra. Todavía no tiene un reloj propio; la segunda demo sí puede revisar cada día a las 7:00 |
| **¿Hasta dónde llega solo?** | Detecta, calcula, compara, recomienda y redacta. No aprueba, no paga y no firma. Solo envía por correo un aviso ya aprobado, a quien escriba el gerente; viene apagado |
| **¿Cómo se corrige?** | La persona cambia el plazo o la tasa y Alba recalcula, o rechaza y explica por qué. La decisión queda registrada mientras la demo está encendida |
| **¿Qué necesita en una empresa real?** | La caja de la obra por mes, los estados de pago, los contratos, el programa y los materiales, más alguien que decida. Además, ingreso con clave, base de datos, conexión a su correo y validar los supuestos |

Las respuestas de la segunda demo están en [arquitectura y decisiones](docs/arquitectura.md#las-cinco-preguntas-del-desafío).

## Qué funciona y qué es solo código
| Dónde se usa | Qué |
|---|---|
| **Demo principal, en la pantalla** | Llegada del correo de ejemplo, revisión de los cinco agentes, semáforo de obras, conversación con Alba, comparación de salidas, aprobación con confirmación, borradores y obra en 3D con su carta Gantt, a 60, 75 y 90 días, y simulación en 3D de los archivos que se suben |
| **Demo principal, en la oficina de los agentes** | Qué hizo cada agente en cada revisión, paso a paso. Aparte, una obra de ejemplo con historia: llega una medición, se calcula una versión nueva del atraso y queda esperando a una persona. Si dos documentos no calzan, avisa y no corrige. Lee fichas ya preparadas, no PDF ni planillas. [Cómo funciona](docs/arquitectura-pronostico.md) |
| **Segunda demo, en la pantalla** | Leer el correo, detectar el atraso, comparar las cuatro salidas, decidir, anotar la respuesta y pasar al plan B. También el cierre de mes, la carga de una obra desde Excel, el ingreso con clave y Alba |
| **Segunda demo, solo por la API** | Los avisos del Vigía, actualizar el dólar, el cobre y la tasa, y simular las ventas |
| **Solo desde la terminal, sin conectar** | El cobrador de promesas de pago, el lector de contratos escaneados, la proyección económica a 11 meses, el gestor de riesgo, la combinación de medidas y el cálculo del retorno de un piloto |
| **Otra vista, aparte** | [`avance-obra/`](avance-obra/README.md): el mismo edificio en 3D, que se construye mes a mes al lado de su caja. Se simulan lluvia, ventas, tasas y precios. Compara fotos con un plano, por ahora solo simuladas. No tiene ingreso con clave |

Lo de las dos últimas filas tiene pruebas y se puede [correr por separado](docs/instalacion.md#opcional-probar-lo-que-todavía-no-está-conectado). No participa en ninguna cifra ni decisión de las demos.

## Cómo correrlo
Necesitas Python 3.12 o más nuevo. La segunda demo necesita además PostgreSQL. La guía paso a paso, desde cero, está en **[docs/instalacion.md](docs/instalacion.md)**.

Si solo quieres ver el cálculo, basta Python, sin instalar nada más:
```
python3 modelo/edificio.py
```

La segunda demo parte en modo demostración, sin clave. Para entrar con correo y clave, y que cada empresa vea solo sus obras, sigue [estos pasos](docs/instalacion.md#opcional-entrar-con-correo-y-clave).

## Mapa de carpetas
| Carpeta | Qué hay |
|---|---|
| [`api/`](api/README.md) | Cálculo de la caja, cierre de mes, ingreso con clave, empresas, permisos, registro de acciones y tablas |
| [`motor/`](motor/README.md) | Riesgos que mueven la caja: cuándo falta, cuánto y por qué |
| [`agentes/`](agentes/README.md) | **Vigía** avisa si faltará caja. **Consejero** compara opciones y sigue el caso hasta la respuesta. Sin conectar: el cobrador y el lector de contratos |
| [`backend/`](backend/README.md) | **La demo principal:** un servicio por agente (caja, financiamiento, materiales, contratos y planificación), un supervisor que busca una segunda fuente y un orquestador que junta todo y deja avisos por aprobar. Encima, el semáforo y la asistente del gerente general |
| [`pantalla/`](pantalla/README.md) | Lo que ve y decide la persona |
| [`alba/`](alba/README.md) | Entrega la pantalla, reenvía los pedidos a la API y a los agentes, y da la voz a **Alba**, que conversa sobre la obra y mueve la pantalla. No aprueba ni rechaza |
| [`modelo/`](modelo/README.md) | El edificio inventado: sus parámetros y la caja de cada empresa |
| [`riesgo/`](docs/gestor-de-riesgo.md) | Revisión de datos de economía y de obra. También, la proyección a 11 meses. Funciona aparte: todavía no alimenta a los agentes |
| `datos/` | La obra de la demo y las variables que mueven la caja |
| [`pruebas/`](pruebas/README.md) | Recorre el guion de la demo, por la API y en el navegador, y compara cada cifra |
| [`avance-obra/`](avance-obra/README.md) | Segunda demo: avance de la obra en 3D, ventas, caja y fotos |
| `casos/` | Obras inventadas que ponen a prueba el cálculo: [resultados](docs/casos-ficticios.md) |
| `scripts/` | Genera las cifras y la lista de variables, y calcula el retorno de un piloto |

**Para leer más:** [de dónde sale cada dato](docs/origen-de-los-datos.md), [arquitectura y decisiones](docs/arquitectura.md), [la demo y las reglas del agente](docs/demo-y-reglas.md) y [variables con sus fuentes](docs/variables-y-actores.md).

## Límites de hoy
- **La carta Gantt que se sube mueve la obra en 3D, pero no la conversación.** Se analiza, se devuelve mejorada y, si es del Edificio T3, se simula. El gasto de cada mes sale de los datos de la obra, no del archivo. Si preguntas por una obra detenida, Alba usa el programa que ya tenía guardado, y lo dice.
- **La pantalla muestra los consejos y el cierre de mes, no los avisos del Vigía.** Esos se ven solo por la API.
- En la pantalla del cierre, los montos reales vienen fijos: todavía no se pueden escribir.
- Para [cargar una obra](docs/instalacion.md#cargar-tu-propia-obra) hay que usar nuestra plantilla de Excel: todavía no lee planillas con otra forma. Los estados de pago se anotan de a uno, en esa misma pantalla; sin ellos no lee correos ni detecta atrasos, pero se pueden escribir los días. La pantalla no permite corregirlos ni marcarlos como pagados: eso se hace [por la API](docs/instalacion.md#cargar-tu-propia-obra). El correo solo anota la fecha de pago anunciada.
- La revisión de las 7:00 se programa [al instalar](docs/instalacion.md#opcional-revisión-diaria).
- **Las obras de la demo son inventadas.** Las cifras de mercado llevan enlace a su fuente.
- **Hay supuestos sin validar con mentores:** la tasa de la línea de crédito, el alza de los materiales y nuestra lectura de la ley de pago a 30 días.
- El correo se pega en la pantalla. Falta conectar una casilla, el banco y el sistema contable.
- El ingreso con correo y clave parte apagado: se activa al instalar. No hay recuperación de clave ni segundo factor, y la conexión va sin cifrar si no se agrega HTTPS.
- La conversación por voz necesita el ingreso con clave y una cuenta de ElevenLabs. Sin ella, Alba sigue por texto y botones.
- No se ha probado en una empresa real.

## Pruebas
| Qué se comprueba | Dónde |
|---|---|
| La demo completa da las cifras de este README | `pruebas/test_demo.py` |
| Una empresa no puede ver ni cambiar lo de otra | `pruebas/test_empresas.py` |
| Si un cobro vence y por eso falta caja, la revisión diaria avisa sin que nadie pregunte | `pruebas/test_vencido.py` |
| Dos cálculos hechos por separado llegan a los mismos $315 millones | `scripts/test_cifras.py` |
| El avance, las ventas y la caja de `avance-obra/` calzan con los pagos del modelo | `avance-obra/test_caja.py` |
| Los cinco agentes de `backend/` revisan una obra inventada, cada uno con su permiso | `backend/probar.py` |
| La IA lee 41 correos inventados y redacta 4 mensajes. Usa el modelo real y se corre aparte: [resultados y límites](agentes/README.md) | `agentes/evaluar.py` |

**Cómo correrlas.** `python -m unittest` dentro de `api/`, `motor/`, `agentes/`, `modelo/`, `riesgo/`, `alba/`, `scripts/`, `casos/` y `avance-obra/`. Las de `api/` y `agentes/` necesitan PostgreSQL y [una base aparte](docs/instalacion.md#correr-las-pruebas).

`python -m unittest discover -s pruebas`, desde la raíz, recorre la demo completa con su propia base. También intenta cruzar de una empresa a otra.

`python backend/probar.py` corre las de `backend/`. No necesita base de datos.

## Qué existía antes del evento
Investigación propia y un README de 5 líneas, sin código de la solución. El detalle, con lo que descartamos, está en [DECLARACION.md](DECLARACION.md).
