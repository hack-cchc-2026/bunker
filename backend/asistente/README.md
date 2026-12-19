# asistente

Alba, la asistente del gerente general. Una sola conversación que sigue donde quedó, **habla primero** si hay algo nuevo y grave, y pide un «sí» antes de registrar una decisión.

- **Dueño:** gerente general. **Cuándo actúa:** al abrir la conversación, si hay un aviso crítico nuevo o algo subió a su cargo.
- **Hasta dónde llega:** explica, compara y registra una decisión confirmada. No calcula, no envía y no paga.
- **Temas:** sus obras, cómo financiarse (con otro plazo o tasa si lo piden) y el informe de la CChC (`datos/macro-cchc.json`).
- **Lo que no tiene, lo dice:** margen, dólar, quiebras, días que demoran en pagar las inmobiliarias y cotizaciones de bancos. No contesta con otra cifra parecida.
- **Para ensayar:** [21 preguntas con su respuesta](../../docs/preguntas-gerente.md), con prueba automática.

## Uso
Con la llave de la empresa en `X-Bunker-Llave`:
- `GET /v1/conversacion` → `{mensajes: [{id, de: "asistente"|"gerente", texto, cuando, tarjeta}]}`. Al pedirla, Alba revisa si hay novedades.
- `POST /v1/mensajes {"texto": "...", "visto": 12}` → el mensaje nuevo de Alba. `visto` es el último mensaje de Alba que la persona tenía delante: así un «sí» no confirma lo que se preguntó en otra pestaña.

`texto` se entiende sin ver la pantalla: es lo que se lee en voz alta. `tarjeta` trae el detalle para dibujar, o viene vacía:

| `tarjeta.tipo` | `tarjeta.datos` |
|---|---|
| `financiamiento` | Lo que entrega `GET /v1/financiamiento` del orquestador, con `supuestos` |
| `semaforo` | Lo que entrega `GET /v1/semaforo` de notificaciones: una fila por obra, la peor primero |
| `aviso` | Un aviso, con `puedes_decidir`. Si trae `confirmar`, la pantalla muestra «Sí» y «No», que se mandan como texto |
| `borradores` | `[{para, asunto, texto}]`, al confirmar cómo financiar una obra. Correos para copiar: nada se envía |
| `macro` | `cifras`, `informes` con página y enlace, y `nota` |

## Cómo está hecho
1. **Las cifras vienen de los agentes.** Este servicio solo arma la frase. Si un servicio no responde, lo dice y no da una cifra.
2. **Entiende con reglas.** Si no alcanzan y existe `BUNKER_LLM_URL`, un modelo elige un tema de una lista cerrada. Recibe la frase del gerente, no las cifras de sus obras, y no escribe respuestas.
   Una pregunta que no nombra obra sigue en la que se venía hablando. Si no se hablaba de ninguna, o pregunta por todas, va a la que está peor. Si la plata falta en otra, lo dice aparte y con su nombre.
   Lo que se probó en una obra («¿y si me pagan a 60 días?») no pasa a otra, y una obra que no es suya se dice: «No tengo Bodegas Sur entre tus obras».
3. **No tiene llave propia.** Usa la de la empresa que pregunta: no puede ver ni decidir más que ella.
4. **Una decisión son dos pasos.** Solo sobre avisos que le tocan al gerente. «Sí, pero…» no cuenta como sí, y cambiar de tema la suelta. «Sí, rechazo» no confirma una aprobación, y el motivo de un rechazo se repite antes de registrarlo. Si el aviso cambió, no se registra.
   Antes de pedir el «sí» y antes de registrar, mira el plazo de pago vigente en el buzón. Si llegó otro que aún no se calcula, o no puede comprobarlo, no registra.
5. **Aprobar una salida deja el trabajo hecho.** Prepara los correos a la inmobiliaria, al factoring y al banco, según lo aprobado y con el cálculo pedido de nuevo. Si cambió o falla, la decisión queda y lo dice. Lo que no sabe va entre corchetes.

## Límites
- Reconoce una obra ajena si la nombran con su tipo («Bodegas Sur», «Torre Azul») o con «la obra…». «Los materiales de Los Aromos», sin más, no lo nota.
- Quien tiene la llave de la empresa habla como gerente general. Falta unirlo con las cuentas.
- Entiende frases con reglas: solo cambia el plazo de cobro y las tasas, y si duda pregunta. Siempre dice qué supuesto usó, para que un malentendido se note.
- La conversación vive en memoria, salvo que se indique un archivo en `BUNKER_CONVERSACION`.
- Habla primero cuando alguien abre la conversación: no manda notificaciones al celular.
- Las cifras de la CChC las leyó una IA y falta que una persona las apruebe.
