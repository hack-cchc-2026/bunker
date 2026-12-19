# Arquitectura de Bunker

**En una frase:** la IA lee y redacta, el motor calcula y una persona decide.

```mermaid
flowchart LR
  E[Correo de la inmobiliaria] --> L[IA local ubica la frase<br/>el código lee la fecha]
  L --> C
  C[Estado de pago<br/>con fecha tardía o vencido] --> D[cobros.py<br/>detecta el atraso]
  R[Reloj, 7:00] --> V[Vigía<br/>¿faltará caja?]
  R --> D
  D --> K[Consejero<br/>compara 4 opciones]
  M[Motor de caja<br/>reglas, sin IA] --- V
  M --- K
  K --> I[IA local<br/>solo redacta]
  V --> P[Pantalla]
  I --> P
  P -->|aprueba o rechaza| G[Gerente de finanzas]
  G -->|envía el mensaje y anota la respuesta| K
  K -->|aceptaron| B[(Postgres<br/>proyección nueva)]
  H[Persona que habla] -->|micrófono| A[Alba, avatar de voz<br/>reconoce una lista cerrada de señales]
  A -->|muestra, elige opciones y pide calcular| P
  P -->|cifras ya calculadas| A
```

## Las cinco preguntas del desafío
| Pregunta | Respuesta |
|---|---|
| ¿Quién es su dueño? | El gerente de finanzas de la constructora |
| ¿Cuándo actúa? | Cada día a las 7:00, al recibir un correo o anotar un cobro que anuncia atraso, y al aprobar un cierre de mes |
| ¿Hasta dónde llega solo? | Detecta, calcula, compara, recomienda y redacta. No envía, no paga y no firma |
| ¿Cómo se corrige? | Se elige otra opción, se edita el mensaje o se rechaza con un motivo. Queda registrado |
| ¿Qué necesita en una empresa real? | La planilla de caja de la obra, los estados de pago con sus fechas y una persona que decida |

## Decisiones técnicas
| Decisión | Por qué | Qué dejamos de lado |
|---|---|---|
| La caja se calcula con reglas en Python | Una cifra de plata debe poder revisarse y repetirse | Que el modelo calcule o estime |
| La IA lee y redacta; no calcula ni elige | Al leer un correo, el código comprueba la frase y la fecha. Al redactar, usa casilleros y el código pone los números | Usar la respuesta del modelo sin revisar |
| Medimos a la IA | `agentes/evaluar.py` corre 33 casos. Así encontramos y corregimos tres fallas de lectura | Confiar en que los ejemplos de la demo bastan |
| LangGraph | Un caso queda en pausa días, hasta que alguien responde, y sigue donde quedó | Guardar cada estado a mano |
| Una sola base, Postgres | Datos, avisos y memoria de los agentes juntos. Un reinicio no pierde casos | Sumar otra base o una cola de mensajes |
| Dos agentes, Vigía y Consejero | Uno vigila y el otro sigue un caso. Cada uno se prueba por separado | Un agente único con muchas herramientas |
| Modelo abierto en servidor propio | Las finanzas de la obra no salen a un tercero, y no hay costo por consulta | Un modelo externo. Se puede cambiar con tres variables |
| Aprobar no cambia la caja | La proyección cambia solo cuando la contraparte acepta | Dar por hecho lo que aún no se acuerda |

## Alba, el avatar que mueve la pantalla
Alba es una capa sobre la pantalla, no un tercer agente de caja. Mientras la persona habla, la pantalla cambia:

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
| Se reinicia el servicio | El caso sigue donde estaba |
| La caja cambió después de la propuesta | No deja aprobarla: hay que calcular de nuevo |
| Se corta al anotar una respuesta | Se puede repetir sin aplicar dos veces el cambio |
| Dos personas deciden a la vez | Vale la primera; la segunda recibe un error claro |

## Límites de hoy
- Alba reconoce las frases del guion y otras parecidas. En Chrome, el audio del micrófono se procesa en Google; la voz de ElevenLabs es opcional y también es externa.
- El correo se pega o llega por la API. Falta conectar una casilla, el banco o el ERP.
- El edificio de la demo es ficticio. La tasa de la línea de crédito y el alza de los materiales son supuestos.
- El control del texto de la IA es una lista de palabras: reduce el riesgo, no lo elimina. Por eso lo lee una persona.
- El Consejero mira una constructora y un contratista a la vez, y no combina opciones.

Más detalle en [agentes/](../agentes/README.md), [motor/](../motor/README.md) y [api/](../api/README.md).
