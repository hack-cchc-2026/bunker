# Arquitectura de Bunker

> **Hay dos demos.** La principal son los cinco agentes, el supervisor y Alba para el gerente general: su arquitectura está en [`backend/`](../backend/README.md). Esta página explica la segunda, con Vigía y Consejero.

**En una frase:** la IA lee y redacta, el motor calcula y una persona decide.

```mermaid
flowchart TD
  E[Correo de la inmobiliaria] --> L[La IA ubica la frase<br/>el código lee la fecha]
  L --> C[Estado de pago<br/>con fecha tardía o vencido]
  C --> D[cobros.py<br/>detecta el atraso]
  R[Reloj, 7:00] --> V[Vigía<br/>¿faltará caja?]
  R --> D
  D --> K[Consejero<br/>compara 4 opciones]
  N[Montos reales del mes] --> X[Cierre de mes<br/>compara con lo proyectado]
  M[Motor de caja<br/>reglas, sin IA] -.-> V & K & X
  K --> I[La IA redacta el mensaje<br/>el código pone las cifras]
  V & I & X --> A[(Tabla de avisos<br/>en pausa)]
  A --> G{Gerente de finanzas<br/>aprueba, corrige o rechaza}
  G -->|aprueba el cierre| B[(Proyección de caja)]
  B -->|tras un cierre: de inmediato<br/>tras un acuerdo: a las 7:00| V
  G -->|aprueba el consejo| S[La persona envía el mensaje<br/>y anota la respuesta]
  S -->|aceptaron| B
  S -->|no aceptaron| K
  G -.->|quién, qué y cuándo| Z[(Registro de acciones)]
  H[Persona que entró<br/>con su cuenta] <-->|voz o texto| AL[Alba, opcional<br/>cinco herramientas, ninguna decide]
  AL -->|pide la cifra, con la sesión de la persona| M
  AL -->|pide comparar opciones| K
```

Los cilindros son tablas que viven en la misma base, Postgres. La pantalla muestra el cierre y los consejos; los avisos del Vigía, por ahora, se ven solo por la API (`GET /avisos`). En la pantalla del cierre los montos reales vienen fijos, con datos inventados; los de otra obra o mes se mandan por la API.

## Por dónde pasa cada pedido
```mermaid
flowchart LR
  N[Navegador] -->|un solo origen<br/>cookie de sesión| P[alba/servidor.py<br/>entrega la pantalla y reenvía]
  P -->|"/api/caja"| A[API: caja, cierre<br/>e ingreso con clave]
  P -->|"/api/agentes"| G[Vigía y Consejero]
  A & G -->|revisan persona, rol<br/>y empresa en cada pedido| D[(Postgres)]
  N <-->|voz, con una conexión<br/>firmada por el servidor| E[ElevenLabs<br/>servicio externo, opcional]
  E -.->|pide una herramienta, que corre<br/>en el navegador con su sesión| N
```
El navegador habla con un solo servidor propio. Quién puede ver cada obra lo deciden la API y los agentes; ni la pantalla ni Alba.

## Las cinco preguntas del desafío
| Pregunta | Respuesta |
|---|---|
| ¿Quién es su dueño? | El gerente de finanzas de la constructora |
| ¿Cuándo actúa? | Al recibir un correo o anotar un cobro que anuncia atraso, al aprobar un cierre de mes y cada día a las 7:00. El reloj no viene en el repo: se programa [al instalar](instalacion.md#opcional-revisión-diaria) |
| ¿Hasta dónde llega solo? | Detecta, calcula, compara, recomienda y redacta. También cierra sus propios avisos cuando el problema ya no existe. No envía, no paga y no firma |
| ¿Cómo se corrige? | Se elige otra opción, se edita el mensaje o se rechaza. Queda registrado quién y cuándo. El motivo es obligatorio al rechazar un cierre o un consejo; en lo demás es opcional |
| ¿Qué necesita en una empresa real? | La caja de la obra por partida y mes (se carga desde una plantilla de Excel), los estados de pago con sus fechas y una persona que decida. Para uso real, además: ingreso con clave activo, conexión cifrada, respaldo de la base y validar los supuestos |

## Qué está conectado y qué es solo código
| Pieza | Estado |
|---|---|
| Correo, cobros atrasados, Consejero, decisión, respuesta y plan B | En la pantalla |
| Cierre de mes | En la pantalla, con montos reales fijos. Los de otra obra van por la API |
| Cargar una obra desde Excel, ingreso con clave, registro de acciones y Alba | En la pantalla. El registro se consulta por la API |
| Avisos del Vigía | Se guardan solos y se ven por la API |
| Cambio de dólar, cobre o tasa (`api/mercado.py`) | Por la API: propone, y cambia la caja solo si una persona aprueba |
| Simular ventas (`api/ventas.py`) | Por la API, para la inmobiliaria |
| Cobrador de promesas de pago (`agentes/cobrador.py`) | **Sin conectar.** Se corre desde la terminal, con sus propias tablas |
| Combinar medidas (`agentes/combinar.py`) | **Sin conectar.** Se corre desde la terminal |
| Lector de contratos escaneados (`agentes/contrato.py`) | **Sin conectar.** Probado con un solo contrato, inventado |
| Proyección económica a 11 meses (`riesgo/proyeccion.py`) | **Sin conectar.** Es un escenario para comparar |
| Gestor de riesgo (`riesgo/gestor.py`) | **Sin conectar.** Entrega un informe. La API sí usa su revisión de datos (`curar.py`) |
| Cinco agentes separados, supervisor y orquestador ([`backend/`](../backend/README.md)) | **La demo principal, en otro programa.** Revisan obras inventadas y dejan avisos por aprobar. El gerente general los ve en `pantalla/gerente.html`, con un semáforo y una conversación por escrito. No envían nada |
| Retorno de un piloto (`scripts/piloto.py`) | **Sin conectar.** Es una planilla de cálculo: no hemos hecho un piloto |

Lo que está sin conectar no participa en ninguna cifra ni decisión de la demo. Cómo correrlo: [instalación](instalacion.md#opcional-probar-lo-que-todavía-no-está-conectado).

## Decisiones técnicas
| Decisión | Por qué | Qué dejamos de lado |
|---|---|---|
| La caja se calcula con reglas en Python | Una cifra de plata debe poder revisarse y repetirse | Que el modelo calcule o estime |
| La IA lee y redacta; no calcula ni elige | Al leer un correo, el código comprueba la frase y la fecha. Al redactar, usa casilleros y el código pone los números | Usar la respuesta del modelo sin revisar |
| Medimos a la IA | `agentes/evaluar.py` corre 45 casos inventados. Medir y romper la demo a propósito nos mostró siete fallas de lectura, ya corregidas | Confiar en que los ejemplos de la demo bastan |
| LangGraph | Un caso queda en pausa días, hasta que alguien responde, y sigue donde quedó | Guardar cada estado a mano |
| Una sola base, Postgres | Datos, avisos y memoria de los agentes juntos. Un reinicio no pierde casos | Sumar otra base o una cola de mensajes |
| Una sola tabla de avisos | El Vigía, el Consejero y el cierre dejan ahí lo que espera decisión. Hay una sola bandeja y una sola historia | Una tabla por agente |
| Dos agentes, Vigía y Consejero | Uno vigila y el otro sigue un caso. Cada uno se prueba por separado | Un agente único con muchas herramientas |
| Modelo abierto en servidor propio | Para calcular, leer y redactar, las finanzas de la obra no salen a un tercero, y no hay costo por consulta. La voz de Alba es aparte: ver [qué sale del servidor](#qué-sale-del-servidor) | Un modelo externo. Se puede cambiar con tres variables |
| Conversar por voz con un servicio externo | Responde hablando y deja que la interrumpan. Sus herramientas corren en el navegador, con la sesión de la persona: Alba no puede ver ni hacer más que ella | Un agente con su propia llave a la base. También armar aquí el reconocimiento y la voz en tiempo real |
| Sesión guardada en la base | Salir, cambiar un rol o mover una obra rige en el pedido siguiente | Un permiso firmado que sigue valiendo hasta que vence |
| Un solo origen para la pantalla | La cookie no llega a JavaScript y una página ajena no puede mandar acciones | Que el navegador llame a cada servicio en su puerto |
| Aprobar un consejo no cambia la caja | Esa proyección cambia recién cuando una persona anota que la contraparte aceptó. Un cierre de mes o un valor nuevo de mercado sí la cambian al aprobarse | Dar por hecho lo que aún no se acuerda |
| El siguiente paso separa un servicio por agente ([`backend/`](../backend/README.md)) | Si uno falla, los demás siguen, y cada uno ve solo los datos de su tema | Sumar más causas a los dos agentes de la demo. El costo: más servicios que operar, y todavía falta unirlos a Postgres y a las cuentas |

## Alba, el avatar que mueve la pantalla
Alba es opcional: una capa sobre la pantalla, no un tercer agente de caja. Tiene dos formas de usarse.

**Conversar por voz** (solo con ingreso con clave). Un agente de ElevenLabs oye, entiende y contesta. Para cada cifra llama a una de cinco herramientas: `ver_obras`, `ver_caja`, `simular_atraso`, `ver_opciones` y `mostrar`. Al preguntar por un atraso que deja sin caja, guarda una propuesta pendiente a nombre de la persona, igual que el formulario. Si ya hay un cobro que se atrasa más, o una salida aprobada que espera respuesta, no la cambia. No existe una herramienta para aprobar, enviar ni pagar.

| Parte | Qué hace | Qué no puede hacer |
|---|---|---|
| ElevenLabs, con el modelo Claude Haiku 5.5 | Oye, entiende, elige la herramienta y contesta | Entrar a la base o a la API. Solo recibe lo que le entrega la herramienta |
| Herramientas, en el navegador | Piden el dato con la sesión de la persona (`pantalla/alba-herramientas.js`) | Ver otra empresa: la API responde 403 |
| Motor de caja | Calcula cada cifra y compara las salidas | Conversar |
| La persona | Aprueba o rechaza con el botón | |

**Seguir a quien habla, o escribirle.** Funciona sin cuenta de ElevenLabs:

1. El navegador pasa la voz a texto.
2. El código busca señales conocidas. «Pagará a 75 días» pide el cálculo; «pagar más tarde a los contratistas» elige esa opción y redibuja las dos cajas.
3. Si la nombran («Alba, ¿qué me recomiendas?»), contesta en voz alta. Si las reglas no entienden la pregunta, la IA local elige una acción de una lista cerrada.

En los dos casos las cifras salen de la API. Al conversar, la frase la arma un modelo: puede decir mal un número, y si no coincide vale la pantalla. Alba no aprueba, no rechaza y no anota respuestas: eso lo hace una persona. Si falla, la pantalla funciona igual sin ella. Más detalle en [alba/](../alba/README.md).

## Cómo se elige la recomendación
1. Se descarta lo que deja sin caja a la constructora o al contratista.
2. De lo que queda, gana la opción de menor costo.

El modelo no participa en esa elección. Por eso se puede explicar paso a paso, y cambiar la regla es cambiar código con pruebas.

## Qué pasa si algo falla
| Falla | Respuesta |
|---|---|
| El correo no es claro | No anota nada y pide que lo lea una persona |
| La IA no responde o escribe algo que no corresponde | Sale el mismo cálculo, con un texto fijo |
| La IA no responde al leer un correo | Lo dice y pide escribir los días a mano |
| Se reinicia el servicio | El caso sigue donde estaba |
| La caja cambió después de la propuesta | No deja aprobarla: hay que calcular de nuevo |
| Se corta al anotar una respuesta | Se puede repetir sin aplicar dos veces el cambio |
| Dos personas deciden a la vez | Vale la primera; la segunda recibe un error claro |
| El servicio de agentes está caído al cerrar un mes | El cierre se guarda igual. La respuesta dice que la revisión quedó pendiente |
| Una obra da error en la revisión diaria | Las demás se revisan igual y el comando termina con error |
| La sesión vence o se cierra en otra pestaña | La pantalla se borra y pide entrar de nuevo |
| Alguien escribe a mano la dirección de una obra ajena | Responde 403, lo mismo que si la obra no existiera |
| ElevenLabs no responde o no está configurado | Avisa, y se sigue con Alba por texto y botones. El cálculo y la decisión no dependen de la voz |
| La API no responde al revisar la sesión | No pasa nadie |
| El archivo de llaves falta o está malo | No entra nadie. Es preferible a dejar entrar a todos |
| Se cae Postgres | Bunker se detiene: no calcula ni avisa. No hay una segunda base |
| No corre la revisión de las 7:00 | Nadie se entera. Falta una alarma que vigile al Vigía |

## Quién entra y qué puede hacer
Hay tres formas de usar Bunker. Se elige al instalar:

| Forma | Cómo se activa | Para qué |
|---|---|---|
| Demostración | Es la que viene. Cada quien escribe su nombre y nadie lo comprueba | Verlo en un computador propio |
| **Correo y clave** | `BUNKER_LOGIN=1` en los tres programas | Varias empresas, cada una con sus personas y obras |
| Llaves | `BUNKER_LLAVES` | Consultas directas, sin pantalla |

El rol es el mismo con clave o con llave:

| Rol | Puede |
|---|---|
| `ve` | Consultar y simular |
| `propone` | Además, proponer un cierre y pedir un consejo o una revisión |
| `aprueba` | Además, decidir y anotar la respuesta, que cambia la caja |

**Con correo y clave**
- Cada persona es de una empresa y ve solo las obras de esa empresa. Se revisa en la base en cada pedido. Con esta forma activa no valen ni las llaves ni el modo demostración.
- Una obra ajena responde lo mismo que una que no existe. El registro de acciones muestra solo lo de la propia empresa.
- En la base, de la clave y de la sesión se guarda solo una huella. La sesión dura 8 horas y hay límite de intentos.
- El aislamiento está en el código de la API y de los agentes: la base no lo exige por sí sola. `pruebas/test_empresas.py` intenta cruzar de una empresa a otra.

**Con llaves**
- El nombre sale de la llave y no del pedido. Solo se guarda su huella (hash), nunca la llave.
- La pantalla no las envía: hay que usar las consultas directas.

**Con las dos**
- Si un consejo incluye a un contratista que la persona no puede ver, su nombre y su caja llegan vacíos y el aviso dice «impacto desconocido». La recomendación sí lo tomó en cuenta: si propone pagarle más tarde, se entiende que resiste.
- No hay una llave maestra: los servicios se llaman entre sí con la sesión o la llave de quien aprobó.
- Si la empresa lo pide, nadie aprueba lo que propuso: se activa con `BUNKER_DOS_PERSONAS`. Parte apagado y, sin eso, el registro lo muestra.

## Registro de acciones
La tabla `bunker.acciones` guarda quién, qué, en qué obra, cuándo y si resultó, falló o se negó. También dice si el nombre salió de una sesión o de una llave, o si lo escribió la persona.

- Solo se agrega. La base rechaza cambiar o borrar filas. Eso protege de errores, no de quien administra la base.
- Se escribe después de la acción. Si esa escritura falla, la acción vale y queda solo en el registro del servicio.
- Lo que el sistema hace solo a las 7:00 no pasa por este registro: queda en la tabla de avisos.

## Qué sale del servidor
| Qué | A dónde va | Cómo se evita |
|---|---|---|
| Cálculo, lectura del correo y redacción | A ninguna parte, con el modelo local | Es lo que viene configurado |
| Conversar por voz: el audio, lo que la persona dice o escribe y todo lo que devuelven las herramientas, aunque Alba no lo diga: obras, montos, meses, opciones, costos y cómo queda el contratista | ElevenLabs y el modelo de lenguaje que usa el agente, Claude, también externo | No configurar la cuenta, o no apretar «Conversar con Alba» |
| Lo que Alba dice fuera de la conversación: montos, el mensaje si le piden leerlo y el nombre de quien aprobó | ElevenLabs, si están la llave y `ELEVENLABS_VOICE_ID` | No definir `ELEVENLABS_VOICE_ID` |
| Las mismas frases, si habla la voz del navegador | Depende del navegador: algunas voces funcionan en servidores externos | Instalar la voz local |
| El audio de «Sígueme mientras hablo» y «Hablar» | Google, en Chrome | Escribir en vez de hablar |

La llave de ElevenLabs nunca llega al navegador: el servidor entrega una conexión firmada, que hay que usar antes de 15 minutos. El agente se configura para no guardar el audio y borrar el texto a los 2 días (`alba/agente-voz.json`). **Hoy solo hay datos inventados.** Con datos reales, cada empresa tendría que aceptarlo antes.

## La ley de pago a 30 días
La [Ley 19.983](https://www.bcn.cl/leychile/navegar?idNorma=233421) cuenta el plazo desde que se recibe la factura. Nuestro plazo parte antes, cuando se presenta el estado de pago. Por eso proponer 45 días significa:

> hasta 15 días para aprobar el estado de pago, más 30 desde que se recibe la factura.

El mensaje a la inmobiliaria lo dice así, y las opciones de acordar un calendario y de pagar más tarde al contratista traen una nota legal. La pantalla la muestra junto al resultado de la opción elegida. Bunker **no descarta opciones por la ley**: decide la persona.

Es una lectura nuestra de la ley, no asesoría legal. Supone que la factura se emite al aprobarse el estado de pago. **Falta validarla con mentores.**

## Cómo escalaría
**Qué ayuda hoy**
- El mismo cálculo sirve para inmobiliaria, constructora y contratista.
- El cálculo no usa IA. El modelo se llama para el aviso, el correo y el mensaje.
- Los casos en pausa y los candados viven en Postgres, no en la memoria del programa. Por diseño se podría correr más de una copia del servicio; **no lo hemos probado**.

**Qué medimos:** la revisión diaria de 100 copias de la obra de la demo, todas con falta de caja, tardó 5 segundos sin modelo, en nuestro servidor. Fue una medición puntual: el repo no trae el programa para repetirla. Con modelo, el límite es otro: redacta una causa por cada obra con falta de caja, una tras otra, y espera hasta 60 segundos cada vez.

**Qué habría que hacer, en este orden (futuro)**
1. Conexión cifrada, respaldos, recuperación de clave y segundo factor.
2. Leer planillas con el formato de cada empresa. Hoy hay que pasar la obra a la plantilla de Bunker.
3. Leer solo la casilla de correo, la cartola y los estados de pago del sistema contable.
4. Que la base también exija la separación entre empresas. Hoy la exige el código: con clientes reales, lo prudente es partir con una instalación por constructora.
5. Revisar varias obras a la vez y vigilar que la revisión diaria corra. Hoy van una tras otra.
6. Borrar o archivar los casos cerrados. Hoy se acumulan.

## Límites de hoy
- Una obra se carga desde una planilla de Excel con nuestro formato (`pantalla/cargar.html`). No se conecta al ERP ni lee otros formatos, y parte sin dólar, cobre ni tasa.
- Aprobar un aviso del Vigía solo lo da por visto. Si pregunta «¿Lo actualizo?» por el dólar, aprobarlo no cambia el supuesto: eso se propone y aprueba aparte (`/proyectos/{id}/mercado`), y todavía no tiene pantalla.
- Cuando la contraparte acepta, la caja cambia, pero el Vigía la revisa recién a las 7:00 o si alguien se lo pide.
- Si la persona edita el mensaje del Consejero, el aviso guarda el texto nuevo, no el anterior.
- En «Sígueme mientras hablo», Alba reconoce las frases del guion y otras parecidas.
- La conversación por voz usa un servicio externo: ver [qué sale del servidor](#qué-sale-del-servidor). El límite de conversaciones por persona se cuenta en la memoria de un solo proceso.
- Para que la constructora vea el efecto en su contratista, las dos obras deben estar en la misma empresa de Bunker. Compartir una obra entre dos empresas todavía no existe.
- El correo se pega o llega por la API. Falta conectar una casilla, el banco o el ERP. En una obra propia, el estado de pago se anota en «Cargar obra».
- Bunker no comprueba quién mandó el correo. Uno falso con una fecha mejor puede cerrar una alerta que esperaba decisión. No puede pagar, enviar ni aprobar. Para uso real hay que leer solo la casilla de la empresa y validar al remitente.
- El edificio de la demo es ficticio. La tasa de la línea de crédito y el alza de los materiales son supuestos sin validar con mentores.
- El control del texto de la IA es una lista de palabras: reduce el riesgo, no lo elimina. Por eso lo lee una persona.
- El Consejero mira una constructora y un contratista a la vez, y no combina opciones.
- No se ha probado en una empresa real. La IA se midió con 45 casos inventados por nosotros.
- Seis piezas con pruebas todavía no están conectadas a la API ni a las pantallas: ver [qué está conectado](#qué-está-conectado-y-qué-es-solo-código).
- El reajuste por dólar, UF, cobre y tasa (`motor/macro.py`) y el gestor de riesgo (`riesgo/`) funcionan por separado: los agentes todavía no los usan. La API sí usa el reajuste para dólar, cobre y tasa.

Para correrlo: [instalacion.md](instalacion.md). Más detalle en [agentes/](../agentes/README.md), [motor/](../motor/README.md) y [api/](../api/README.md).
