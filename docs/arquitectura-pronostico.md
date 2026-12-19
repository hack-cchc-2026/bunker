# Arquitectura del pronóstico con versiones

Un atraso sirve si se sabe antes. Aquí, cuando llega un documento, Bunker vuelve a calcular cuándo termina la obra y cuánto cuesta el desvío, guarda una versión nueva y avisa si una persona debe mirarla.

**Está construido y probado en `backend/`, con una empresa inventada. Viene apagado por defecto: no está en la pantalla ni cambia la demo.** Pruébalo con `python backend/mostrar_pronostico.py`.

## El ciclo

```mermaid
flowchart TB
  G[(Google Drive o carpeta local<br/>entrada y originales)] --> E
  E[Llega un documento<br/>o la hora de revisar] --> O[orquestador<br/>coordina, no escribe versiones]
  O -->|permiso de 5 min| I[planificacion · caja · contratos<br/>leen lo vigente]
  O -->|documento| S
  O -->|pide el pronóstico| S[supervisor]
  X[(economia<br/>fuente externa, solo lectura)] --> S
  subgraph S3[supervisor: tres pasos separados]
    S --> C[estimar_desvio<br/>función pura]
    C --> K[comprobación<br/>con otro documento]
    K --> D{¿Otro documento coincide,<br/>bajo el umbral y sin dudas?}
  end
  D -->|sí| V[(versión vigente)]
  D -->|no| R[(versión a_revisar)]
  R --> P[Una persona<br/>con su propia llave]
  P -->|aprueba| V
  P -->|rechaza| N[sigue la anterior]
  V & R --> H[historico<br/>anota y busca lo que no calza]
  H --> O
  O --> A[Borrador de aviso<br/>nada se envía]
```

`datos` es el único que toca el registro y el único que entra a Google Drive. Todos los demás le piden a él.

## Quién puede qué
Lo comprueba `datos`, con dos cosas a la vez: la **llave** del servicio y un **permiso** de cinco minutos para una empresa, una obra y un servicio. Un permiso ajeno no sirve sin la llave de su dueño.

| Quién | Lee | Escribe | Prueba que lo demuestra (403) |
|---|---|---|---|
| **Agentes internos:** planificacion, caja, contratos | El documento vigente de su tema. Caja, además, los costos | Nada | `test_un_agente_interno_no_escribe_ni_ve_versiones_viejas`, `test_el_interno_lee_solo_lo_vigente_y_solo_su_tema` |
| **economia** (no es un agente) | Cifras públicas | Nada | `test_economia_no_ve_nada_de_la_empresa` |
| **historico** | Todas las versiones de la empresa | Solo su tabla de eventos | `test_el_historico_solo_escribe_en_su_tabla` |
| **supervisor** | Lo vigente, lo que espera revisión, los respaldos y la carpeta de entrada | Versiones y originales. Es el único | `test_el_supervisor_no_toca_el_historico`, `test_solo_el_supervisor_mira_la_entrada` |
| **orquestador** | Nada del registro; recibe las respuestas de los demás | Nada en el registro | `test_el_orquestador_no_escribe_ni_lee_versiones`, `test_el_orquestador_no_puede_usar_un_permiso_de_supervisor` |
| **Una persona** | Lo que muestra el orquestador | Aprueba o rechaza, a través del supervisor. `datos` exige las dos llaves | `test_el_ciclo_completo`, `test_con_la_llave_del_supervisor_no_se_aprueba` |

Las primeras están en `backend/datos/tests/`, en `test_versiones.py` y `test_drive.py`, y las últimas en `backend/tests/`. Ahí mismo, `test_ataques.py` reúne lo que encontró una revisión independiente: cada prueba falló antes de corregirlo.

## Cómo se guardan las versiones
- **Solo se agrega.** Cuatro tablas en SQLite: `versiones`, `estados`, `historico` y `entradas`. La propia base rechaza editar, borrar o reemplazar una fila. Eso evita errores y programas descuidados. **No frena a quien pueda escribir el archivo:** puede quitar los frenos, agregar filas o cambiar el archivo entero.
- **El estado es un evento.** Pasar de `a_revisar` a `vigente` o a `reemplazado` agrega una fila con quién, cuándo y por qué.
- **El contenido va aparte del registro.** El registro guarda metadatos y huella; el contenido se guarda por huella en un almacén. Al leer se vuelve a calcular la huella: si alguien cambió el archivo, no se entrega. Si el dañado ya no está vigente, lo demás sigue funcionando y una alerta dice cuál es. Si es un documento vigente, no se calcula con él; se repone mandándolo de nuevo.
- **Dos a la vez no se pisan.** Quien escribe dice sobre qué versión y con qué documentos calculó. Si algo cambió, recibe un 409 y el ciclo vuelve a calcular.
- **Una lista entra completa o no entra.** Se revisan todos los documentos antes de guardar. Si uno viene malo, se dice cuál y no se guarda ninguno.
- **Si algo se corta antes de calcular,** los documentos quedan guardados y se avisa. Al consultar el pronóstico, `al_dia` dice falso, y la próxima vez que se mira la entrada el ciclo se retoma.
- **Mismo nombre y mismo contenido** es el mismo documento. Mismo nombre y otro contenido es una versión nueva. Con otro nombre conviven, salvo que el documento diga a cuál reemplaza.
- **Un contrato refundido** puede reemplazar al anterior y a sus anexos. Los viejos siguen en el registro.

## Dónde están los archivos
| Qué | Dónde | Por qué |
|---|---|---|
| Registro de versiones | SQLite | Necesita transacciones, y Drive no las da |
| Lo leído de cada documento | Carpeta local, por huella | Se lee en cada ciclo |
| **Los originales** | **Google Drive, si está configurado.** Si no, una carpeta local | Las personas ya trabajan ahí |

Las dos formas cumplen la misma interfaz, en `backend/datos/app/almacen.py`. La fila guarda el nombre, la huella y el id del archivo en Drive.

En Drive, cada obra tiene dos carpetas: `entrada`, donde las personas dejan archivos, y `originales`, donde Bunker guarda su copia.

1. Se mira la carpeta de entrada. La tabla `entradas` dice qué archivos ya se procesaron: el mismo no entra dos veces, aunque dos ciclos corran a la vez. Si alguien lo cambia, cuenta como otro.
2. Cada archivo nuevo se copia a `originales` y se registra como versión. Después corre el ciclo, una sola vez.
3. **Lo que Bunker no sabe leer queda esperando a una persona,** con el motivo y su original. No se inventa el contenido ni entra en el cálculo. Hoy solo lee fichas JSON. Un PDF, una planilla, un `.dwg` o un documento de Google quedan por revisar.

**Antes de calcular se comprueba cada original.** Si alguien lo cambió, lo borró o lo movió, no se calcula con él: el pronóstico anterior sigue vigente y el aviso dice cuál es. Se arregla dejando el archivo bueno en la entrada. Se comprueban otra vez cuando una persona aprueba, porque pudieron cambiar mientras esperaba.

**Si Drive no responde,** se dice, no se publica nada a medias y lo pendiente se toma la próxima vez. Cada pedido espera 10 segundos como máximo, y cada archivo puede pesar hasta 10 MB.

**Con qué límites entra a Drive:**
- Lee con un permiso de solo lectura. Escribe con otro, `drive.file`, que alcanza solo los archivos que creó Bunker.
- El código no sabe borrar, editar, mover ni compartir. Cada original es un archivo nuevo.
- Cada búsqueda va limitada a una unidad y a una carpeta, y al recibir cada archivo se vuelve a comprobar dónde está. Los accesos directos no se siguen.
- La llave se usa por su ruta, en una variable que solo recibe `datos`. Si la configuración de Drive está a medias, no enciende y dice qué falta.

## Cómo se calcula
`backend/supervisor/app/estimar_desvio.py`. Mismas entradas, mismo resultado. Sin IA.

| Cifra | De dónde sale |
|---|---|
| **Días de desvío** | La Gantt con sus dependencias: lo que falta de cada partida empuja a las que la esperan. Es un rango. El mínimo supone que desde hoy se avanza a ritmo normal; el máximo, que se sigue igual de lento |
| **SPI y CPI** | EV ÷ PV y EV ÷ AC. Se muestran, pero **no dan los días:** cerca del término el SPI se acerca a 1 aunque la obra esté atrasada |
| **Días con multa** | Término estimado menos la fecha comprometida, con los aumentos de plazo firmados |
| **Multa** | Días con multa × precio × multa diaria, con el tope. Si nadie confirmó la multa, queda sin cifra. Si nadie confirmó el tope, se calcula sin tope y lo ve una persona |
| **Mes extra** | Días de desvío ÷ 30 × lo que cuesta un mes más. Es un supuesto de la obra |
| **Materiales** | Lo que falta por comprar × lo que los materiales suben por sobre la UF × la mitad del plazo que falta × un peso explícito |

### Tres decisiones que conviene poder explicar
**No promediamos el dato de adentro con el de afuera.** Un alza de precios y un avance de obra no miden lo mismo. El dato externo ajusta solo lo que toca: el alza de materiales cambia el costo de lo que falta comprar, nunca los días. La TPM y los sueldos se informan, con el motivo de por qué no se aplican.

**No sumamos porcentajes de riesgo.** Tres documentos con 10 %, 20 % y 10 % no dan 40 % de la empresa: cada porcentaje tiene su propia base. Con contratos de 1.000, 100 y 100 UF serían 100 + 20 + 10 = 130 UF sobre 1.200, cerca de 11 %. Por eso sumamos plata, en UF y por RUT. Cada obra cuenta una vez, y un mismo contrato cargado en dos obras también.

**Un aumento de plazo no adelanta la obra.** Mueve la fecha comprometida y baja la multa. En el ejemplo, con 12 días más el atraso con multa baja de 13 a 22 días a 1 a 10, y el atraso real sigue entre 13 y 22. Aprobar la carta tampoco cambia nada: el pronóstico se mueve cuando llega el anexo firmado.

## Cuándo decide una persona
La versión queda `a_revisar`, y la anterior sigue vigente, si:
- cambia más de 10 días o más del monto configurado. Se mide contra lo último que aprobó una persona o la primera versión: así, muchos cambios chicos también llegan al umbral;
- **cambia aquello contra lo que se mide:** las fechas del programa, el plazo, el precio o la multa del contrato, o un aumento de plazo. Correr las fechas haría desaparecer un atraso sin que la obra avance;
- **reemplaza a un pronóstico que ya esperaba a una persona** por una de esas dos razones. Otro documento no lo destraba;
- ningún otro documento dice lo mismo, o uno dice otra cosa. El mismo archivo con otro nombre no sirve;
- hay una duda: poco avance para proyectar el ritmo, una multa o un tope sin confirmar, una medición de más de 31 días o un anexo de un contrato reemplazado.

**Los umbrales tampoco se cambian solos.** La primera configuración de una obra entra directo. Desde ahí, cada cambio espera a una persona, llegue por donde llegue, y mientras tanto rige la anterior.

Si falta un documento, hay dos vigentes del mismo tipo o no responde la fuente externa, no se publica nada y se avisa.

Lo que sale hacia afuera, como la carta, siempre lo aprueba una persona. **Nada se envía.**

La persona usa una llave propia. La comprueban el supervisor y `datos`, y no se guarda; en el registro queda su cargo.

### Dos documentos que coinciden no son una segunda fuente verificada
Todo llega con la llave de la empresa, y la «fuente» la escribe quien carga. La misma persona puede subir la Gantt y el informe que la respalda, y hoy no hay cómo saberlo. Por eso el pronóstico dice **«coincide»** y nunca «confirmada». Un cambio chico que coincide se publica solo; lo que limita una mentira es el umbral, no el respaldo.

## Qué falta
**No está hecho**
- **Leer los archivos de verdad.** Los documentos del ejemplo son fichas JSON, ya leídas. No se abre ningún `.mpp`, PDF ni planilla.
- **La pantalla.** Todo esto se ve por la API y en la terminal.
- **El reloj.** Un documento que llega por la API dispara el ciclo. La carpeta de entrada y la revisión diaria existen, pero alguien tiene que llamarlas: Drive no avisa solo.
- **Materiales y financiamiento** no leen todavía obras versionadas.

**Límites del cálculo**
- Días corridos y dependencias de término a inicio. Sin feriados, recursos ni lluvia.
- La comprobación cubre avance, plazo, precio, multa y anexos. Nadie contrasta el avance programado, los costos reales ni lo que falta por comprar: un dato falso ahí puede bajar el resultado sin pasar el umbral.
- La primera configuración y el primer programa de una obra se aceptan como vienen.
- La comprobación de originales usa la huella que calcula Google. Los documentos que llegan por la API sin archivo no tienen original que comprobar.
- Las cifras públicas se cargaron a mano.
- El efecto en la caja usa los días, no los costos: la caja está en pesos y el desvío en UF, y no se convierte sin un valor de UF con fecha.
- Multas, mes extra, pesos, umbrales y confianza del ejemplo son supuestos inventados.

**Qué necesita una empresa real**
- Una base con respaldo y separación por empresa, en vez de un archivo SQLite. Quien administra el servidor hoy podría reemplazar el archivo completo.
- Ingreso por persona, con su cargo verificado. Es lo que falta para hablar de una segunda fuente: que dos personas distintas carguen cada documento. Hoy el cargo se declara, y la llave de la persona pasa por el orquestador: convendría una firma por cada decisión.
- Validar los umbrales y los supuestos con sus propias obras terminadas.
- Su propia unidad de Drive y una cuenta que vea solo esa unidad. La del equipo alcanza otras, y lo que la limita es nuestro código.
- Decidir quién carga cada documento y quién es la segunda fuente.
