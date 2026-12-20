# Arquitectura del pronóstico con versiones

Un atraso sirve si se sabe antes. Aquí, cuando llega un documento, Bunker vuelve a calcular cuándo termina la obra y cuánto cuesta el desvío, guarda una versión nueva y le dice a una persona qué mirar. **El cálculo es automático; la aprobación, nunca.**

**Está construido y probado en `backend/`, con una empresa inventada. Viene apagado por defecto.** En la demo se ve trabajar sobre una obra aparte, también inventada, en `pantalla/agentes.html`, y no cambia las obras ni las cifras del gerente. Pruébalo con `python backend/mostrar_pronostico.py`.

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
    K --> D[motivos<br/>qué mirar]
  end
  D --> R[(versión a_revisar)]
  R --> P[Una persona<br/>con su propia llave]
  P -->|aprueba| V[(versión vigente)]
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
3. **La entrada puede venir ordenada por tema:** `1-contratos`, `2-pagos-y-caja`, `3-materiales`, `4-programa` y `5-por-clasificar`. Los archivos sueltos siguen valiendo. La carpeta es una pista, no una confirmación: si lo leído es otro tipo de documento, si está por clasificar o si hay otro con su nombre y distinto contenido, no entra en el cálculo y espera a una persona. Cuando alguien lo mueve, se vuelve a mirar. Bunker no mueve nada.
4. **Lo que Bunker no sabe leer queda esperando a una persona,** con el motivo y su original. No se inventa el contenido ni entra en el cálculo. Hoy solo lee fichas JSON. Un PDF, una planilla, un `.dwg` o un documento de Google quedan por revisar.

**Antes de calcular se comprueba cada original.** Si alguien lo cambió, lo borró o lo movió, no se calcula con él: el pronóstico anterior sigue vigente y el aviso dice cuál es. Se arregla dejando el archivo bueno en la entrada. Se comprueban otra vez cuando una persona aprueba, porque pudieron cambiar mientras esperaba.

**Si Drive no responde,** se dice, no se calcula a medias y lo pendiente se toma la próxima vez. Cada pedido espera 10 segundos como máximo, y cada archivo puede pesar hasta 10 MB.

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
| **Multa** | Días con multa × precio × multa diaria, con el tope. Si nadie confirmó la multa, queda sin cifra. Si nadie confirmó el tope, se calcula sin tope y se dice |
| **Mes extra** | Días de desvío ÷ 30 × lo que cuesta un mes más. Es un supuesto de la obra |
| **Materiales** | Lo que falta por comprar × lo que los materiales suben por sobre la UF × la mitad del plazo que falta × un peso explícito |

### Tres decisiones que conviene poder explicar
**No promediamos el dato de adentro con el de afuera.** Un alza de precios y un avance de obra no miden lo mismo. El dato externo ajusta solo lo que toca: el alza de materiales cambia el costo de lo que falta comprar, nunca los días. La TPM y los sueldos se informan, con el motivo de por qué no se aplican.

**No sumamos porcentajes de riesgo.** Tres documentos con 10 %, 20 % y 10 % no dan 40 % de la empresa: cada porcentaje tiene su propia base. Con contratos de 1.000, 100 y 100 UF serían 100 + 20 + 10 = 130 UF sobre 1.200, cerca de 11 %. Por eso sumamos plata, en UF y por RUT. Cada obra cuenta una vez, y un mismo contrato cargado en dos obras también.

**Un aumento de plazo no adelanta la obra.** Mueve la fecha comprometida y baja la multa. En el ejemplo, con 12 días más el atraso con multa baja de 12 a 20 días a 0 a 8, y el atraso real sigue entre 12 y 20. Aprobar la carta tampoco cambia nada: el pronóstico se mueve cuando llega el anexo firmado.

## Siempre decide una persona
**Ningún pronóstico se publica solo.** Todo pronóstico nace `a_revisar`, en un solo punto del registro (`_agregar`, en `backend/datos/app/versiones.py`), sin excepciones ni configuración que lo cambie. A vigente se llega solo por `/decision`, con la llave de una persona. Mientras espera, la versión anterior sigue vigente y un aviso dice que hay otra esperando.

Cada versión lleva sus `motivos`: qué conviene mirar, siempre contra la última versión aprobada.
- El salto pasa el umbral de la obra, en días o en UF. Muchos cambios chicos sin aprobar también llegan al umbral.
- Cambió algo más que el avance medido: fechas, partidas, contrato, multa, configuración, costos o un anexo. Se nombra cada campo.
- Antes no había cifra, o ahora falta.
- La fecha del avance es anterior a la aprobada, futura, de hace más de 31 días o distinta de la del informe que lo respalda.
- El avance programado declarado no es el que dan las fechas. Se usa siempre el calculado.
- Un término real que ningún otro documento dice.
- Ningún otro documento dice lo mismo, o uno dice otra cosa.
- Hay dudas del cálculo, documentos que no calzan o dañados.

Si no hay ninguno, dice «Cambio chico, dentro del umbral», y espera igual.

**La configuración y el contrato tampoco cambian solos.** Los primeros de la obra entran directo. Desde ahí, cada cambio espera a una persona antes de regir, llegue por donde llegue. Si un documento espera, el siguiente con ese nombre también.

Si falta un documento, hay dos vigentes del mismo tipo o no responde la fuente externa, no se calcula y se avisa.

Lo que sale hacia afuera, como la carta, también lo aprueba una persona. **Nada se envía.**

La persona usa una llave propia. La comprueban el supervisor y `datos`, y no se guarda; en el registro queda su cargo.

### Dos documentos que coinciden no son una segunda fuente verificada
Quien carga el avance y su respaldo puede inventar los dos, y van a coincidir. Por eso el pronóstico dice **«coincide»** y nunca «confirmada». La persona que aprueba es la que debe contrastarlo.

El mentor proponía publicar solo los cambios bajo el umbral. Lo dejamos para cuando haya identidad real y una segunda fuente.

## Cómo se ve en la demo
`levantar.py --demo` enciende `historico` y `economia` con el registro en una carpeta temporal, sin Drive, que se borra al apagar. Cada demo parte igual.
- **La obra** es «Edificio Mirador», de otra empresa inventada (`constructora-historia`), con su propia llave. Por eso no entra en el semáforo, la caja ni las respuestas de Alba.
- **Las tres versiones pasadas** pasan por el ciclo de verdad al partir. Su aprobación es parte de los datos de ejemplo: nadie las decidió, y la pantalla lo dice.
- **Un botón** hace llegar la medición siguiente, y después un programa que no calza. Son documentos fijos (`backend/puerta/historia-ejemplo.json`): el navegador elige el paso y no puede mandar otra obra ni otro documento. Nadie puede aprobar desde ahí.
- **«Ver de nuevo»** repite lo que respondió el backend, sin consultar a nadie.

## Qué falta
**No está hecho**
- **Leer los archivos de verdad.** Los documentos del ejemplo son fichas JSON, ya leídas. No se abre ningún `.mpp`, PDF ni planilla.
- **La pantalla para decidir.** La oficina de los agentes muestra la historia de la obra de ejemplo, pero ahí no se aprueba nada. Aprobar una versión se hace por la API o en la terminal.
- **El reloj.** Un documento que llega por la API dispara el ciclo. La carpeta de entrada y la revisión diaria existen, pero alguien tiene que llamarlas: Drive no avisa solo.
- **Materiales y financiamiento** no leen todavía obras versionadas. En `3-materiales` hoy solo entra un respaldo.
- **Una carpeta de la empresa,** con lo que vale para todas sus obras (`00-empresa`). Tampoco se lee un nivel «obras» entre la empresa y la obra.

**Límites del cálculo**
- Días corridos y dependencias de término a inicio. Sin feriados, recursos ni lluvia.
- La comprobación cubre avance, plazo, precio, multa, término real y anexos. Nadie contrasta las fechas del programa, los costos reales ni lo que falta por comprar: si cambian, se dice, pero la persona tiene que revisarlos por su cuenta.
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
