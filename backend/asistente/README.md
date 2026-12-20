# asistente

Alba, la asistente del gerente general. Una sola conversación que sigue donde quedó, **habla primero** si hay algo nuevo y grave, y pide un «sí» antes de registrar una decisión.

- **Dueño:** gerente general. **Cuándo actúa:** al abrir la conversación, si hay un aviso crítico nuevo o algo subió a su cargo.
- **Hasta dónde llega:** explica, compara y registra una decisión confirmada. No calcula y no paga. Si el correo está encendido, el aviso aprobado lo manda `notificaciones`.
- **Temas:** sus obras, cómo financiarse (con otro plazo o tasa si lo piden), el informe de la CChC (`datos/macro-cchc.json`) y el alza de la TPM (`datos/tpm.json`).
- **Lo que no tiene, lo dice:** margen, dólar, quiebras, días que demoran en pagar las inmobiliarias y cotizaciones de bancos. No contesta con otra cifra parecida.
- **Simula a pedido:** «simula un edificio de 10 pisos», «¿cómo sería con 40 casas?» o «un hospital en 3D». Entrega la frase y el 3D abre esa obra. Si no tiene simulación propia, como un hotel, abre lo más parecido y lo avisa. Un puente siempre es «de acceso a un loteo», una obra privada. Justo después, «¿y a 60 días?» cambia solo eso. No da cifras ni consulta a nadie, y las obras del gerente ganan siempre (`app/simular.py`).
- **Para ensayar:** [21 preguntas con su respuesta](../../docs/preguntas-gerente.md), con prueba automática.

## «¿De dónde salió ese dato?»
Contesta con el documento, la página y la frase textual: «Contrato, página 2 (pago): “El Mandante pagará cada estado de pago a los 30 (treinta) días…”». Lo hace `app/respaldo.py`.

- **Primero reglas.** Si la pregunta apunta a un aviso, cita los documentos de los datos que usó ese aviso. Si nombra un asunto conocido (plazo, multas, retención, banco, factoring, porcelanato, obra gruesa), cita su sección. Si a la pregunta le sobra una palabra que la regla no explica, la regla no contesta.
- **Viene solo con reglas.** Lo que no reconocen, Alba dice que no lo pudo confirmar.
- **Probado y apagado: que un modelo elija una sección y una frase** entre lo del tema y los contratos completos. El código comprueba que la frase esté escrita igual en esa sección y la muestra en oraciones completas. Si no calza, no se muestra. Alba avisa que la eligió un modelo. Aun así, en 10 preguntas ajenas citó 2 veces algo equivocado sin advertirlo; las reglas, ninguna. Para un gerente vale más «no lo pude confirmar». Se enciende con `BUNKER_LLM_RESPALDO=1`.
- **Una cifra calculada no está en un documento.** Lo dice, y cita los datos de entrada que sí lo están.
- **Dice qué cambió:** el anexo que reemplazó al contrato, la oferta vencida, el correo que avisa otro plazo sin cambiar lo pactado y el anexo que falta.
- **Si no lo encuentra, lo dice.** [Cuántas veces cita bien y cuántas no](../biblioteca/README.md#cita-el-documento-correcto).

## «¿Cómo me afecta el alza de la TPM?»
El alza es un dato cargado a mano, con su fecha y su fuente: Bunker no la busca ni la detecta. Alba pide dos veces la misma comparación a financiamiento, con la tasa cargada y con el alza anual dividida en 12 meses, y dice la diferencia. Supone que el banco traspasa toda el alza a la línea, y lo dice. Otra tasa o una baja no las calcula. Lo hace `app/tpm.py`.

Solo si preguntan por las ventas de vivienda, entrega un escenario del país con las pendientes de `datos/tpm-ventas.json`. Habla de puntos de crecimiento anual, no de un porcentaje de viviendas. Avisa que, si se suman 2020 y 2021, el efecto no es claro. No proyecta la obra, no da montos, no recomienda descuentos y no toca la caja.

## Datos viejos
Si la respuesta usa un tema con datos vencidos, Alba lo agrega: «Ojo: los datos de materiales de Edificio T3 son del 10-10-2026, hace 70 días. Confírmalos antes de decidir». No bloquea, no cambia ninguna cifra y no consulta nada más. Lo hace `app/vigencia.py`.

| Tema | Vence a los |
|---|---|
| Materiales | 7 días |
| Planificación | 7 días |
| Financiamiento | 7 días |
| Caja | 1 día |
| Contratos | No vencen por antigüedad: valen hasta que se modifiquen o terminen |

**Son plazos propuestos por el equipo, por validar con cada empresa.** Se cuentan en días de calendario: la caja de ayer no se advierte; la de anteayer, sí. `BUNKER_DATOS_VIGENTES_DIAS` pone un solo plazo para todos; `levantar.py` lo usa para que los ejemplos, que tienen fecha fija, no envejezcan.

- **Que no avise no prueba que el dato esté vigente.** La fecha es la de la última entrega del tema. Un correo de pago renueva la de los temas con pago aunque el resto de ese tema siga igual.
- La fecha es la de la última revisión de la obra. Si llegaron datos después, la advertencia sigue hasta que se revise de nuevo.
- No cubre los documentos que cita Alba, los borradores ni las cifras de la Cámara, que muestran su propia fecha o se confirman aparte.
- No revisa si un contrato se modificó o terminó.

**Siguiente paso, sin construir:** cuando un dato vence, actualizarlo si el cliente lo entrega o simular qué pasa si cambió. Hoy Alba solo advierte.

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
| `respaldo` | `obra_id`, `obra` y `citas`: `[{documento, seccion, titulo, pagina, fecha, estado, dice, frase}]`. La pantalla todavía no la dibuja: todo está en `texto` |
| `tpm` | `obra_id`, `obra`, `tpm` (el dato, con fecha y fuentes) y las dos comparaciones: `hoy` y `con_el_cambio`. La pantalla todavía no la dibuja: todo está en `texto` |
| `simulacion` | `frase`: lo que pidió el gerente, junto con lo que cambió después, hasta 160 caracteres. La pantalla abre con ella `obra3d.html?describe=`. Son datos inventados, no una de sus obras |
| `animacion` | `caso` (`t3`, `colegio` o `mirador`), `momento` y, en el T3, `dias` (60, 75 o 90). La elige `animacion.py` por reglas y la pantalla la muestra en el chat. Si la respuesta ya trae otra tarjeta, va dentro de ella, en la clave `animacion` |
| `macro` | `cifras`, `informes` con página y enlace, y `nota` |

## Cómo está hecho
1. **Las cifras vienen de los agentes.** Este servicio solo arma la frase. Si un servicio no responde, lo dice y no da una cifra.
2. **Entiende con reglas.** Si no alcanzan y existe `BUNKER_LLM_URL`, un modelo elige un tema de una lista cerrada. Para eso recibe la frase del gerente, no las cifras de sus obras. No recibe documentos, salvo que se encienda `BUNKER_LLM_RESPALDO`. No escribe respuestas.
   Una pregunta que no nombra obra sigue en la que se venía hablando. Si no se hablaba de ninguna, o pregunta por todas, va a la que está peor. Si la plata falta en otra, lo dice aparte y con su nombre.
   Lo que se probó en una obra («¿y si me pagan a 60 días?») no pasa a otra, y una obra que no es suya se dice: «No tengo Bodegas Sur entre tus obras».
3. **Para avisos y decisiones no tiene llave propia.** Usa la de la empresa que pregunta: no puede ver ni decidir más que ella. Para los documentos tiene una aparte por empresa, que solo lee y solo sirve en `biblioteca`. Así no usa el permiso de un agente ni le entrega a la biblioteca una llave que aprueba.
4. **Una decisión son dos pasos.** Solo sobre avisos que le tocan al gerente. «Sí, pero…» no cuenta como sí, y cambiar de tema la suelta. «Sí, rechazo» no confirma una aprobación, y el motivo de un rechazo se repite antes de registrarlo. Si el aviso cambió, no se registra.
   Antes de pedir el «sí» y antes de registrar, mira el plazo de pago vigente en el buzón. Si llegó otro que aún no se calcula, o no puede comprobarlo, no registra.
5. **Aprobar una salida deja el trabajo hecho.** Prepara los correos a la inmobiliaria, al factoring y al banco, según lo aprobado y con el cálculo pedido de nuevo. Si cambió o falla, la decisión queda y lo dice. Lo que no sabe va entre corchetes.

## Límites
- Reconoce una obra ajena si la nombran con su tipo («Bodegas Sur», «Torre Azul») o con «la obra…». «Los materiales de Los Aromos», sin más, no lo nota.
- No entiende apodos ni comunas («la del Sur», «Ñuñoa») ni variantes como «t-5». Hay que decir el nombre de la obra.
- Con una aprobación pendiente, «¿y el Edificio Norte?» la cancela sin decirlo, y «¿cuánto me falta en el Edificio Norte?» no se entiende y la deja pendiente. Al confirmar, siempre nombra la obra.
- Quien tiene la llave de la empresa habla como gerente general. Falta unirlo con las cuentas.
- Entiende frases con reglas: solo cambia el plazo de cobro y las tasas, y si duda pregunta. Siempre dice qué supuesto usó, para que un malentendido se note.
- La conversación vive en memoria, salvo que se indique un archivo en `BUNKER_CONVERSACION`.
- Habla primero cuando alguien abre la conversación: no manda notificaciones al celular.
- Las cifras de la CChC las leyó una IA y falta que una persona las apruebe.

## Revisión al consultar la obra

Antes de una pregunta operativa, Alba pide al orquestador revisar los datos vigentes de la obra. Sin obra indicada revisa la cartera del semáforo. Se omiten saludos breves, confirmaciones, órdenes y emergencias. La revisión puede actualizar, cerrar o escalar avisos reales. El chat de las fichas no puede decidir ni enviar.

Prueba en Edificio T3 de constructora-piloto con el plazo original de 30 días.
1. «En Edificio T3, si me pagan a 75 días, paramos 10 días y gasto 8 millones extra, ¿qué hago?»
2. «¿Y si paramos 3 semanas?»
3. «¿Y si me pagan a 90 días?»

Se proyectan los saldos mensuales del flujo guardado con los tres supuestos. También se puede sumar un alza en compras pendientes de acero, hormigón, terminaciones o todos los materiales. Por ejemplo, «En Edificio T3, si me pagan a 75 días y sube el acero 20 %, ¿cómo queda la caja?». El porcentaje se aplica a las compras futuras de la partida, sin modificar el presupuesto guardado. Si se cruza el límite y se indicó un plazo de cobro, se prueba además cobrar 15 días antes cuando el contrato lo permite. No incluye gastos recurrentes ni suma dos veces hallazgos que podrían coincidir. El modelo local opcional puede clasificar cantidades expresas en preguntas ambiguas. Los importes salen del cálculo.

La tabla SQLite revisiones_alba vincula cada respuesta con el resultado de la revisión y los supuestos, sin reemplazar el contrato ni el presupuesto. Para mantener historial y avisos al reiniciar, configurar BUNKER_CONVERSACION y BUNKER_BANDEJA con rutas distintas en un directorio privado fuera del repositorio. Por defecto son temporales. No reutilizar estos archivos entre una prueba y una demo limpia. El buzón de ejemplo sigue en memoria.

### Conocimiento financiero local

Al iniciar Alba se reconstruye la tabla SQLite `conocimiento_financiero` desde las 46 variables de `datos/variables.json`. Los vectores son léxicos, con frecuencia de términos binaria, frecuencia inversa de documentos y similitud coseno. El catálogo contiene hipótesis del equipo y se mantiene separado de los hallazgos privados. No es un índice semántico de contratos ni un repositorio de importes oficiales.

La recuperación selecciona hasta dos fichas. Cuando BUNKER_LLM_URL apunta al modelo local, este puede seleccionar identificadores de variables y hallazgos de la revisión actual. El servidor limita la selección a fuentes conocidas y arma el texto con ellas. El modelo no escribe cifras ni ejecuta pagos. Sin modelo se usa el índice local. Si no hay coincidencias, se conserva el análisis de los agentes sin añadir una fuente financiera. Las referencias se guardan junto a la revisión. Las consultas personales no entrenan el modelo.
