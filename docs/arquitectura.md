# Arquitectura de Bunker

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
  H[Persona que habla] -->|micrófono| AL[Alba, voz opcional<br/>reconoce una lista cerrada de señales]
  AL -->|muestra, elige opciones y pide calcular| K
```

Los cilindros son tablas que viven en la misma base, Postgres. La pantalla muestra el cierre y los consejos; los avisos del Vigía, por ahora, se ven solo por la API (`GET /avisos`). En la pantalla del cierre los montos reales vienen fijos, con datos inventados; los de otra obra o mes se mandan por la API.

## Las cinco preguntas del desafío
| Pregunta | Respuesta |
|---|---|
| ¿Quién es su dueño? | El gerente de finanzas de la constructora |
| ¿Cuándo actúa? | Cada día a las 7:00, al recibir un correo o anotar un cobro que anuncia atraso, y al aprobar un cierre de mes. El reloj lo pone el servidor: ver [instalación](instalacion.md) |
| ¿Hasta dónde llega solo? | Detecta, calcula, compara, recomienda y redacta. También cierra sus propios avisos cuando el problema ya no existe. No envía, no paga y no firma |
| ¿Cómo se corrige? | Se elige otra opción, se edita el mensaje o se rechaza. Queda registrado quién y cuándo. El motivo es obligatorio al rechazar un cierre o un consejo; en lo demás es opcional |
| ¿Qué necesita en una empresa real? | La caja de la obra por partida y mes (se carga desde una plantilla de Excel), los estados de pago con sus fechas y una persona que decida. Para uso real, además: llaves activas, conexión cifrada, respaldo de la base y validar los supuestos |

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
| Modelo abierto en servidor propio | Para calcular, leer y redactar, las finanzas de la obra no salen a un tercero, y no hay costo por consulta. La voz de Alba es aparte: ver los límites | Un modelo externo. Se puede cambiar con tres variables |
| Aprobar un consejo no cambia la caja | La proyección cambia solo cuando la contraparte acepta. El cierre de mes sí la cambia al aprobarse, porque son montos que ya ocurrieron | Dar por hecho lo que aún no se acuerda |

## Alba, el avatar que mueve la pantalla
Alba es opcional: una capa sobre la pantalla, no un tercer agente de caja. Mientras la persona habla, la pantalla cambia:

1. El navegador pasa la voz a texto.
2. El código busca señales conocidas. «Pagará a 75 días» pide el cálculo; «pagar más tarde a los contratistas» elige esa opción y redibuja las dos cajas.
3. Si la nombran («Alba, ¿qué me recomiendas?»), contesta en voz alta. Si las reglas no entienden la pregunta, la IA local elige una acción de una lista cerrada.

Las cifras que dice salen de la API. Alba no aprueba, no rechaza y no anota respuestas: eso lo hace una persona. Si falla, la pantalla funciona igual sin ella. Más detalle en [alba/](../alba/README.md).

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
| El archivo de llaves falta o está malo | No entra nadie. Es preferible a dejar entrar a todos |
| Se cae Postgres | Bunker se detiene: no calcula ni avisa. No hay una segunda base |
| No corre la revisión de las 7:00 | Nadie se entera. Falta una alarma que vigile al Vigía |

## Permisos con llave
Cada persona tiene su llave, con un rol y sus obras:

| Rol | Puede |
|---|---|
| `ve` | Consultar y simular |
| `propone` | Además, proponer un cierre y pedir un consejo o una revisión |
| `aprueba` | Además, decidir y anotar la respuesta, que cambia la caja |

- **Parten apagados, en modo demostración.** Cada quien escribe su nombre y nadie lo comprueba. Se activan con una variable, `BUNKER_LLAVES`.
- Con llaves, el nombre sale de la llave y no del pedido. Solo se guarda su huella (hash), nunca la llave.
- Si un consejo incluye a un contratista que la persona no puede ver, su nombre y su caja llegan vacíos y el aviso dice «impacto desconocido». La recomendación sí lo tomó en cuenta: si propone pagarle más tarde, se entiende que resiste.
- No hay una llave maestra: los servicios se llaman entre sí con la de quien aprobó.
- **La pantalla todavía no envía llaves.** Activarlas hoy obliga a usar las consultas directas.
- Si la empresa lo pide, nadie aprueba lo que propuso: se activa con `BUNKER_DOS_PERSONAS`. Parte apagado y, sin eso, el registro lo muestra.

## Registro de acciones
La tabla `bunker.acciones` guarda quién, qué, en qué obra, cuándo y si resultó, falló o se negó. También dice si el nombre salió de una llave.

- Solo se agrega. La base rechaza cambiar o borrar filas. Eso protege de errores, no de quien administra la base.
- Se escribe después de la acción. Si esa escritura falla, la acción vale y queda solo en el registro del servicio.
- Lo que el sistema hace solo a las 7:00 no pasa por este registro: queda en la tabla de avisos.

## La ley de pago a 30 días
La [Ley 19.983](https://www.bcn.cl/leychile/navegar?idNorma=233421) cuenta el plazo desde que se recibe la factura. Nuestro plazo parte antes, cuando se presenta el estado de pago. Por eso proponer 45 días significa:

> hasta 15 días para aprobar el estado de pago, más 30 desde que se recibe la factura.

El mensaje a la inmobiliaria lo dice así, y la opción de pagar más tarde al contratista advierte el límite legal. El programa muestra esa nota, pero **no descarta opciones por la ley**: decide la persona.

Es una lectura nuestra de la ley, no asesoría legal. Supone que la factura se emite al aprobarse el estado de pago. **Falta validarla con mentores.**

## Cómo escalaría
**Qué ayuda hoy**
- El mismo cálculo sirve para inmobiliaria, constructora y contratista.
- El cálculo no usa IA. El modelo se llama para el aviso, el correo y el mensaje.
- Los casos en pausa y los candados viven en Postgres, no en la memoria del programa. Por diseño se podría correr más de una copia del servicio; **no lo hemos probado**.

**Qué medimos:** la revisión diaria de 100 copias de la obra de la demo, todas con falta de caja, tardó 5 segundos sin modelo, en nuestro servidor. Con modelo, el límite es otro: redacta una causa por cada obra con falta de caja, una tras otra, y espera hasta 60 segundos cada vez.

**Qué habría que hacer, en este orden (futuro)**
1. Llaves en la pantalla, conexión cifrada y respaldos.
2. Leer planillas con el formato de cada empresa. Hoy hay que pasar la obra a la plantilla de Bunker.
3. Leer solo la casilla de correo, la cartola y los estados de pago del sistema contable.
4. Separar los datos de cada empresa. Hoy las llaves separan obras, no empresas: lo simple es una instalación por constructora.
5. Revisar varias obras a la vez y vigilar que la revisión diaria corra. Hoy van una tras otra.
6. Borrar o archivar los casos cerrados. Hoy se acumulan.

## Límites de hoy
- Una obra se carga desde una planilla de Excel con nuestro formato (`pantalla/cargar.html`). No se conecta al ERP ni lee otros formatos, y parte sin dólar, cobre ni tasa.
- Aprobar un aviso del Vigía solo lo da por visto. Si pregunta «¿Lo actualizo?» por el dólar, aprobarlo no cambia el supuesto: eso se propone y aprueba aparte (`/proyectos/{id}/mercado`), y todavía no tiene pantalla.
- Cuando la contraparte acepta, la caja cambia, pero el Vigía la revisa recién a las 7:00 o si alguien se lo pide.
- Si la persona edita el mensaje del Consejero, el aviso guarda el texto nuevo, no el anterior.
- Alba reconoce las frases del guion y otras parecidas. Falta probarla con un micrófono real.
- En Chrome, el audio del micrófono se procesa en Google. En nuestra demo, la voz la genera ElevenLabs, un servicio externo: recibe las frases que Alba dice, con los montos de la obra inventada. Con datos reales se usa la voz local, que corre en el propio servidor y hoy queda de respaldo.
- El correo se pega o llega por la API. Falta conectar una casilla, el banco o el ERP.
- El edificio de la demo es ficticio. La tasa de la línea de crédito y el alza de los materiales son supuestos sin validar con mentores.
- El control del texto de la IA es una lista de palabras: reduce el riesgo, no lo elimina. Por eso lo lee una persona.
- El Consejero mira una constructora y un contratista a la vez, y no combina opciones.
- No se ha probado en una empresa real. La IA se midió con 45 casos inventados por nosotros.
- El reajuste por dólar, UF, cobre y tasa (`motor/macro.py`) y el gestor de riesgo (`riesgo/`) funcionan por separado: los agentes todavía no los usan. La API sí usa el reajuste para dólar, cobre y tasa.

Para correrlo: [instalacion.md](instalacion.md). Más detalle en [agentes/](../agentes/README.md), [motor/](../motor/README.md) y [api/](../api/README.md).
