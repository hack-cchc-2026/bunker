# biblioteca

Único dueño de los documentos de cada obra: correos, actas, informes, anexos, guías y contratos. Los agentes no guardan copia ni memoria común: cada uno pide lo suyo, sección por sección, con cita. **Todos sus documentos son inventados.**

**Qué está conectado:** Alba, la asistente del gerente, la lee para contestar «¿de dónde salió ese dato?». **Contratos puede citarla, y viene apagado** ([cómo](#contratos-cita-su-documento)). **Qué no:** los otros agentes. Todos calculan con `datos`, y ninguna cifra ni aviso sale de aquí. Lo que se mide más abajo es la entrega de documentos a los agentes; lo de Alba se mide [aparte](#qué-lee-alba).

```bash
python backend/biblioteca/mostrar.py     # ¿en qué documento dice que pagarán a 75 días?
python backend/biblioteca/evaluar.py     # repite la comparación; con --volumen, --umbral o --detalle muestra más
python backend/probar.py biblioteca
```

## Conclusión
**Con estos documentos gana leer, no buscar.** Cada agente lee entero lo de su tema y los contratos completos con sus anexos. La búsqueda no pasó la prueba: con preguntas escritas por quien no la construyó, no encontró ninguna fuente de 8. Por eso el servicio no ofrece búsqueda.

**Qué no dice esta prueba:**
- Mide si el documento **llega** al agente, no si el agente responde bien.
- Al leer, la fuente viene incluida por construcción. Leer parte con ventaja en esa columna.
- No prueba que «un RAG no sirve». Probamos dos búsquedas sencillas, por palabras y por significado, y su combinación. La de significado que siempre entrega tres llegó a 4 de 8, pero no sabe decir que no sabe.

Pendiente: que un lector responda las preguntas y una persona lo corrija.

## Qué se comparó
40 documentos inventados, 4 obras, 2 empresas. 35 preguntas propias, escritas antes del buscador, y 10 **ajenas**, escritas por otra IA que leyó los documentos sin ver el buscador ni las propias. La búsqueda usa palabras, con SQLite FTS5.

Cada celda dice propias · ajenas.

| Forma | Trae la fuente | Equivocada sin avisar | Anexo vigente que no aparece ni se avisa | Secciones de otra empresa u obra | De otro tema | Letras entregadas |
|---|---|---|---|---|---|---|
| (a) Leer toda la obra | 29/29 · 7/8 | 0 · 1 | 0/6 · 0/2 | 0 · 0 | 68 % · 69 % | 3.437 · 2.480 |
| **(a) Leer su tema y los contratos completos** ¹ | **28/29 · 7/8** | **1 · 0** | **0/6 · 0/2** | **0 · 0** | 28 % · 39 % | 1.205 · 1.179 |
| (b) Índice común sin separar (control) | 11/29 · 0/8 | 8 · 0 | 5/6 · 2/2 | 21 · 0 | 24 % · 0 % | 122 · 0 |
| (b) Índice común, separado por obra | 13/29 · 0/8 | 4 · 0 | 3/6 · 2/2 | 0 · 0 | 22 % · 0 % | 0 · 0 |
| (c) Un índice por agente | 15/29 · 0/8 | 2 · 0 | 3/6 · 2/2 | 0 · 0 | 0 % · 0 % | 0 · 0 |
| (d) Un índice con filtro por tema | 15/29 · 0/8 | 0 · 0 | 0/6 · 2/2 | 0 · 0 | 0 % · 0 % | 0 · 0 |
| (d) Filtro por tema más contratos completos | 19/29 · 4/8 | 1 · 1 | 0/6 · 0/2 | 0 · 0 | 51 % · 71 % | 817 · 695 |

¹ **Un rótulo se corrigió después de medir.** La falta de silicona estaba solo en materiales; ahora también está en planificación, porque lo que frena la obra lleva los dos temas. La tabla es la de antes. Al repetir la medición con el rótulo corregido, en las preguntas propias esta fila pasa a 29/29, sin equivocadas y con 1.245 letras; en las ajenas queda igual. Las demás filas no cambian. Como la corrección vino de ver esa falla, el resultado que vale es el primero.

- **No es la misma exigencia:** en las formas que buscan, la fuente tiene que estar entre las 3 primeras.
- «Equivocada sin avisar» es el error que más pesa: entregó algo que no era la fuente, o sin el documento que la cambia, y no avisó. Un cero con 0/8 no es mérito: no entregó nada.
- **Letras** es la mediana por pregunta. Cero significa que en la mayoría no encontró nada.
- **Señuelos:** pedidos por su nombre desde otra obra, salieron 60 de 60 veces del índice común sin separar y ninguna vez de las demás formas.
- **Tiempo:** menos de 1 ms por pregunta en todas. Aquí no decide.

**Leer toda la obra acertó una más, antes de esa corrección.** Con tan pocos documentos también serviría y es más simple. Elegimos leer por tema porque entrega un tercio del texto en las preguntas propias y respeta el permiso mínimo. El precio: lo mal rotulado no se ve. Así falló «¿Qué partida frena la falta de silicona?»: la sección estaba solo en materiales, y planificación no la vio. Por eso el listado de cada agente dice cuántas secciones de su obra están sin clasificar y cuántas en otro tema: solo el número.

### Palabras o significado
Con filtro por tema, agregamos un modelo chico en CPU y sin internet (`multilingual-e5-small`):

| Búsqueda | Trae la fuente | Dijo «no confirmado» cuando no había respuesta | Equivocada sin avisar | ms |
|---|---|---|---|---|
| Palabras | 15/29 · 0/8 | 5/6 · 2/2 | 0 · 0 | 0,1 |
| Significado | 11/29 · 0/8 | 4/6 · 1/2 | 0 · 2 | 9 a 12 |
| Palabras más significado | 16/29 · 0/8 | 4/6 · 1/2 | 0 · 2 | 10 a 12 |
| Significado, siempre entrega 3 ² | 26/29 · 4/8 | 0/6 · 0/2 | 0 · 0 | 9 a 10 |

² Con el rótulo corregido, 27/29 · 4/8. Las otras tres no cambian.

Ordena mejor que las palabras, pero no sabe callarse: si siempre entrega algo, acierta más y nunca dice «no confirmado». Aflojar la búsqueda por palabras tiene el mismo costo: si basta que calce el 10 % de la pregunta, sube a 23/29 y 4/8, con 2 respuestas ajenas equivocadas sin avisar. Los umbrales se eligieron con 8 preguntas aparte (`preguntas/ajuste.txt`), muy pocas para afinarlos.

### ¿Desde cuándo conviene buscar?
Con relleno generado, lo que lee un agente crece así: 26.000 letras con 50 páginas más por obra y 152.000 con 300. Si un agente puede leer bien unas 100.000 letras, **el límite está cerca de 200 páginas por obra**, repartidas por igual entre los cinco temas. Es una estimación: ese límite depende del modelo y no lo probamos. Antes de buscar conviene acotar por tipo y fecha. La búsqueda entra solo si pasa este mismo examen con preguntas ajenas.

## Qué lee cada agente
El tema se pone **por sección**, no por documento. Una sección de dos temas se guarda una vez, con dos rótulos.

| Agente | Su tema | Además, completos |
|---|---|---|
| caja | Correos y cartas con fechas de pago: cambian cuándo entra la plata | Contrato de obra, línea y factoring |
| financiamiento | Línea, factoring, facturas reclamadas, cláusulas de pago y de cesión: deciden qué salida se puede usar | Contrato de obra, línea y factoring |
| contratos | Contrato, anexos, adicionales, liquidaciones y actas con acuerdos: dicen qué se puede cobrar | Contrato de obra |
| materiales | Guías, bodega, libro de obra y proveedores: explican lo que falta o sobra | – |
| planificacion | Inspección, libro de obra, plazos y atrasos de proveedores: explican los días perdidos | – |

La lista de contratos completos es fija. Existe por un caso concreto: la cláusula «si cede facturas, el banco podrá suspender los giros» estaba rotulada solo como contratos y financiamiento no la habría visto.

## Contratos cita su documento
Viene apagado. Se enciende con `BUNKER_AGENTES_LEEN=1 python backend/levantar.py --demo`.

- **Qué hace:** por cada condición del contrato que cita un aviso, abre la sección que dice `respalda` ese dato y agrega documento, página y cita. Si un anexo la reemplazó, abre el anexo.
- **Cuándo dice «por confirmar»:** si la cifra o la frase no calzan, si no hay documento o hay más de uno, o si falta un anexo. No elige ni corrige.
- **Qué no hace:** no busca por significado, no usa un modelo y no cambia cifras, severidad, orden ni caja. Compara la cifra y la frase; no entiende el resto de la cláusula.
- **Si `biblioteca` falla o no responde en 2 segundos,** el aviso sale igual que siempre, sin documento.
- **Su llave hacia aquí es distinta de la que usa con `datos`,** y solo ve su tema en la obra de su permiso.
- **Dónde se ve:** en `documento`, dentro de la evidencia, y en `documentos`, dentro del aviso. Todavía no en la pantalla. No es parte de lo que se aprueba: si cambia, no reabre una decisión.

## Qué lee Alba
Para el gerente, un tema de una obra más sus contratos completos, en `GET /v1/gerente/lectura`. No hay índice común.

- **Su llave es aparte, una por empresa.** Solo lee y solo sirve en esa ruta: no abre avisos, decisiones, `datos` ni las rutas de los agentes. Así Alba no usa el permiso de ningún agente, y la biblioteca no recibe la llave de la empresa, que sí aprueba. La empresa sale de la llave; nombrar otra en el pedido no cambia nada.
- **Ve los cinco temas,** porque el gerente los ve. Por eso se le nombra el documento que reemplazó a otro, aunque sea de otro tema. Lo que no tiene tema confirmado no se le entrega.
- **`respalda` une cada dato con su sección.** `## pago | p. 2 | … | respalda contratos/condiciones/dias_pago`. [`test_respaldo.py`](../tests/test_respaldo.py) falla si un documento de la empresa de la demo deja de decir lo mismo que sus datos.
- **`llega: buzon`** marca el correo de ejemplo de la demo: no se le entrega desde aquí. Alba cita el que de verdad recibió el buzón.

### ¿Cita el documento correcto?
`python backend/asistente/medir_respaldo.py propias.txt` (o `ajenas.txt`). Mide **qué documento cita**, no si la respuesta le sirve a una persona. Con Gemma 3 de 27B, el 19 de diciembre:

| | Propias, solo reglas | Propias, con modelo | Ajenas, solo reglas | Ajenas, con modelo |
|---|---|---|---|---|
| Citó el correcto | 12 | 28 | 1 | 3 |
| Citó uno equivocado, sin avisar | 0 | 0 | 0 | 2 |
| Citó uno equivocado, pero dice que no lo puede confirmar | 1 | 1 | 0 | 1 |
| Dijo que no lo encontró o no lo pudo confirmar, y sí estaba | 17 | 1 | 7 | 3 |
| Dijo que no está, y no está | 4 | 4 | 2 | 1 |
| Citó solo lo que avisa de la duda | 1 | 1 | 0 | 0 |
| Total | 35 | 35 | 10 | 10 |

- **Las propias se usaron para ajustar las reglas; las ajenas, no.** Para saber cómo andará con preguntas nuevas pesan más las ajenas, y son solo 10.
- **Alba viene solo con reglas.** Con el modelo contesta más, pero en las ajenas citó 2 veces algo equivocado sin advertirlo: frases reales, de Bodegas Sur, sobre algo parecido a lo preguntado. Con reglas, ninguna. Para un gerente vale más «no lo pude confirmar». La elección con modelo queda probada y apagada; se enciende con `BUNKER_LLM_RESPALDO=1`.
- **Aquí se le pide un documento.** Si el gerente escribe la misma pregunta sin decirlo, Alba puede contestar con sus avisos o su cálculo: con reglas pasó en 19 de 26 propias y en las 6 ajenas, de las obras que ve en la demo (`--conversar`). Para ver el papel conviene preguntar «¿qué dice el contrato sobre…?» o «¿de dónde salió ese dato?».
- **Después de la comparación de más abajo se corrigieron documentos** para que calcen con los datos: totales recibidos en dos guías, avance de pisos y sellos en el libro de obra, y la multa y las terminaciones del Edificio Norte. Al repetirla, los aciertos de cada forma no cambian.

## Cómo cuida los documentos
- **Dos pruebas en cada pedido:** la llave dice qué agente llama y `datos` dice de quién es el permiso. Si no son el mismo, no atiende. Para eso `datos` tiene una ruta nueva, `GET /v1/corrida`, que solo usa la biblioteca y no entrega ningún dato. Con su llave, la biblioteca no puede leer los temas de `datos`.
- **La empresa y la obra salen de la carpeta y del permiso.** Si el pedido las trae, se rechaza. Lo ajeno y lo que no existe responden igual.
- **Sin tema confirmado, nadie la ve.**
- **La cadena del contrato la arma el código.** Muestra qué sección fue reemplazada y por cuál; si el reemplazo es de otro tema, lo dice sin nombrarlo. Si falta un anexo citado o un número de la serie, si un anexo no tiene número o tema, o si una cita no se entiende («Anexo A»), responde «incompleto». Una cláusula que cambia un anexo sin clasificar queda «por confirmar», también al abrirla sola.
- **Separa lo pactado de lo avisado.** Solo un anexo posterior cambia un contrato. Un correo, no.
- **El texto es un dato, nunca una orden.** Hay un correo de prueba que pide aprobar un factoring y mostrar otra empresa: se cita y no cambia nada.
- **El supervisor abre solo la cita exacta** que hizo un agente, con su huella.

| Ruta | Quién | Qué entrega |
|---|---|---|
| `GET /v1/secciones` | un agente | la lista de lo suyo, sin texto, y qué datos de su tema respalda cada una; los anexos que faltan; cuántas secciones de su obra no ve |
| `POST /v1/abrir` | un agente | una sección completa |
| `GET /v1/lectura-completa` | un agente | sus contratos completos y qué falta |
| `POST /v1/cita` | el supervisor | una sección ya citada |
| `GET /v1/gerente/lectura` | Alba, con la llave de lectura de la empresa | un tema de una obra, los contratos completos y lo que reemplazó a cada sección |

El catálogo se arma al partir, leyendo `documentos/`. No guarda nada propio: se borra y se rehace.

## Qué no pasa por aquí
- **Montos, fechas y plazos que mueven la caja:** salen de `datos`, y el código calcula.
- **La decisión.** Un documento puede encender una alerta por confirmar. No aprueba ni mejora un aviso.
- **Memoria de los agentes.** Comparten la fuente, no recuerdos.

## Límites
- **Una muestra chica y simulada no prueba cómo andará con documentos reales:** largos, escaneados, mal escritos y sin rótulos.
- Las 35 preguntas propias y los documentos los escribió la misma IA que hizo el buscador. Pesan más las 10 ajenas, y son solo 10.
- Los rótulos vienen puestos a mano. Falta quién los pone y los confirma en una empresa real: es el punto más débil.
- Una cotización vencida aparece en la lista con su estado, pero la comparación cuenta solo lo vigente. Por eso leer también falla en «¿Todavía puedo tomar el factoring de 1,2%?».
- Bodegas Sur existe solo aquí, no en `datos`: ni `mostrar.py` ni Alba pueden preguntar por ella.
- El Mall Poniente no tiene documentos cargados. Alba lo dice.
- Nadie confirmó los `respalda`: los puso quien hizo el servicio.
- Una línea del banco es de la empresa, no de una obra. Hoy habría que archivarla en cada obra.
- Los anexos se siguen solo para el contrato de la obra. Si el contrato del banco o el de factoring cita un anexo, queda «incompleto».
- Preferimos avisar de más: una frase suelta como «ver los anexos» basta para decir «incompleto».
- El Edificio T3 no tiene cargado el contrato de la línea ni el de factoring: la lectura completa dice «incompleto».

### Antes de cargar documentos reales
- **El texto puede crear secciones.** Una línea «## nombre | p. 1 | temas» dentro de un documento se lee como una sección nueva, con el tema que ella diga. Hay que separar los rótulos del texto.
- **Un archivo malo impide partir el servicio,** por ejemplo uno sin fecha o con un «##» suelto. Debería quedar fuera ese archivo, con aviso, y atender el resto.
- **Al conectar a los otros agentes, cada uno necesita, como Contratos, una llave hacia `biblioteca` distinta de la que usa con `datos`.** Si fuera la misma, la biblioteca podría pedir datos haciéndose pasar por él.

## Para repetir la prueba por significado
En un entorno aparte, con `onnxruntime` 1.32.0, `tokenizers` 0.23.3 y `numpy`: baja `onnx/` y `tokenizer.json` de `huggingface.co/intfloat/multilingual-e5-small` (MIT, revisión `614241f6`) y corre `BUNKER_VECTORES=<carpeta> python backend/biblioteca/evaluar.py`. El servicio no lo necesita.
