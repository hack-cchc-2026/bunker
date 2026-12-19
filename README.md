# Bunker

**Agentes que cuidan la caja de una obra.** Avisan cuándo va a faltar plata, cuánto y por qué, comparan las salidas y dejan lista la decisión. Una persona decide.

HACK 2026 CChC, track 3: agentes para la cadena de valor.

## El problema
Una constructora paga sueldos y materiales cada mes, pero cobra después. Si quien le paga se atrasa, puede quedarse sin caja aunque la obra deje ganancia.

En 2024 quebraron 101 constructoras en Chile y otras 11 pidieron reorganizarse, según [Meganoticias](https://www.meganoticias.cl/nacional/472756-crisis-en-la-construccion-2024-inmobiliarias-en-quiebra-reorganizacion-pdp-14-01-2025.html). La nota no dice cuántas fueron por pagos atrasados.

## La demo: faltan $315 millones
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

**Qué funciona y qué sigue.** La demo usa dos agentes, Vigía y Consejero, que siguen un problema completo: el atraso de un pago. El siguiente paso ya tiene código y pruebas, pero no está conectado: cinco agentes que revisan caja, financiamiento, materiales, contratos y planificación ([`backend/`](backend/README.md)).

## Quién hace qué
- **El código calcula.** Las cifras salen de reglas que se pueden revisar y repetir, nunca de la IA.
- **La IA lee el correo y redacta.** Es un modelo abierto que corre en un servidor propio. Es opcional: sin él, los textos salen de plantillas y los días se escriben a mano.
- **Alba conversa por voz.** Consulta la obra con el permiso de la persona que entró y responde con las cifras del motor. Si dice mal una, vale la de la pantalla. Es opcional y usa un servicio externo, ElevenLabs: [qué sale del servidor](docs/arquitectura.md#qué-sale-del-servidor).
- **La persona decide.** Bunker no envía, no paga y no firma.

## Las cinco preguntas del desafío
| Pregunta | Respuesta |
|---|---|
| **¿Quién es su dueño?** | El gerente de finanzas de la constructora |
| **¿Cuándo actúa?** | Al recibir el correo que anuncia un atraso, al aprobar un cierre de mes y cada día a las 7:00, si se programa al instalar |
| **¿Hasta dónde llega solo?** | Detecta, calcula, compara, recomienda y redacta. No aprueba, no envía, no paga y no firma |
| **¿Cómo se corrige?** | La persona elige otra opción, edita el mensaje o rechaza. Queda registrado quién y cuándo |
| **¿Qué necesita en una empresa real?** | La caja de la obra por mes, los estados de pago con sus fechas y alguien que decida. Además, conexión cifrada, respaldos y validar los supuestos |

El detalle está en [arquitectura y decisiones](docs/arquitectura.md#las-cinco-preguntas-del-desafío).

## Qué funciona en la demo y qué es solo código
| Dónde se usa | Qué |
|---|---|
| **En la pantalla** | Leer el correo, detectar el atraso, comparar las cuatro salidas, decidir, anotar la respuesta y pasar al plan B. También el cierre de mes, la carga de una obra desde Excel, el ingreso con clave y Alba |
| **Solo por la API** | Los avisos del Vigía, actualizar el dólar, el cobre y la tasa, y simular las ventas |
| **Solo desde la terminal, sin conectar** | El cobrador de promesas de pago, el lector de contratos escaneados, la proyección económica a 11 meses, el gestor de riesgo, la combinación de medidas y el cálculo del retorno de un piloto. También [`backend/`](backend/README.md): cinco agentes separados, con supervisor y orquestador |
| **Vista aparte, con datos inventados** | El gerente general ve el semáforo de sus obras y conversa con Alba por escrito: `python backend/levantar.py --pantalla`. No es parte de la demo y todavía no tiene ingreso con clave |
| **Simulación aparte, con datos inventados** | La obra en 3D con su carta Gantt: qué pasa con la caja, el plazo y las multas si nadie decide o si se financia a tiempo. Regla simple: se avanza lo que se puede pagar; no es un pronóstico. Con la misma orden, en `/obra3d.html` |
| **Segunda demo, aparte** | [`avance-obra/`](avance-obra/README.md): el mismo edificio en 3D, que se construye mes a mes al lado de su caja. Se simulan lluvia, ventas, tasas y precios. Compara fotos con un plano, por ahora solo simuladas. No tiene ingreso con clave |

Lo de las cuatro últimas filas tiene pruebas y se puede [correr por separado](docs/instalacion.md#opcional-probar-lo-que-todavía-no-está-conectado). No participa en ninguna cifra ni decisión de la demo.

## Cómo correrlo
Necesitas Python 3.12 o más nuevo y PostgreSQL. La guía paso a paso, desde cero, está en **[docs/instalacion.md](docs/instalacion.md)**.

Si solo quieres ver el cálculo, basta Python, sin instalar nada más:
```
python3 modelo/edificio.py
```

Parte en modo demostración, sin clave. Para entrar con correo y clave, y que cada empresa vea solo sus obras, sigue [estos pasos](docs/instalacion.md#opcional-entrar-con-correo-y-clave).

## Mapa de carpetas
| Carpeta | Qué hay |
|---|---|
| [`api/`](api/README.md) | Cálculo de la caja, cierre de mes, ingreso con clave, empresas, permisos, registro de acciones y tablas |
| [`motor/`](motor/README.md) | Riesgos que mueven la caja: cuándo falta, cuánto y por qué |
| [`agentes/`](agentes/README.md) | **Vigía** avisa si faltará caja. **Consejero** compara opciones y sigue el caso hasta la respuesta. Sin conectar: el cobrador y el lector de contratos |
| [`backend/`](backend/README.md) | **El siguiente paso, aparte de la demo:** un servicio por agente (caja, financiamiento, materiales, contratos y planificación), un supervisor que busca una segunda fuente y un orquestador que junta todo y deja avisos por aprobar. Encima, el semáforo y la asistente del gerente general |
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
