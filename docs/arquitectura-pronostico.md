# Arquitectura del pronóstico con versiones

Un atraso sirve si se sabe antes. Aquí, cuando llega un documento, Bunker vuelve a calcular cuándo termina la obra y cuánto cuesta el desvío, guarda una versión nueva y avisa si una persona debe mirarla.

**Está construido y probado en `backend/`, con una empresa inventada. No está en la pantalla ni cambia la demo.** Pruébalo con `python backend/mostrar_pronostico.py`.

## El ciclo

```mermaid
flowchart TB
  E[Llega un documento<br/>o la hora de revisar] --> O[orquestador<br/>coordina, no escribe versiones]
  O -->|permiso de 5 min| I[planificacion · caja · contratos<br/>leen lo vigente]
  O -->|documento| S
  O -->|pide el pronóstico| S[supervisor]
  X[(economia<br/>fuente externa, solo lectura)] --> S
  subgraph S3[supervisor: tres pasos separados]
    S --> C[estimar_desvio<br/>función pura]
    C --> K[comprobación<br/>con otro documento]
    K --> D{¿Confirmado, bajo el umbral<br/>y sin dudas?}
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

`datos` es el único que toca el registro. Todos los demás le piden a él.

## Quién puede qué
Lo comprueba `datos`, con dos cosas a la vez: la **llave** del servicio y un **permiso** de cinco minutos para una empresa, una obra y un servicio. Un permiso ajeno no sirve sin la llave de su dueño.

| Quién | Lee | Escribe | Prueba que lo demuestra (403) |
|---|---|---|---|
| **Agentes internos:** planificacion, caja, contratos | El documento vigente de su tema. Caja, además, los costos | Nada | `test_un_agente_interno_no_escribe_ni_ve_versiones_viejas`, `test_el_interno_lee_solo_lo_vigente_y_solo_su_tema` |
| **economia** (no es un agente) | Cifras públicas | Nada | `test_economia_no_ve_nada_de_la_empresa` |
| **historico** | Todas las versiones de la empresa | Solo su tabla de eventos | `test_el_historico_solo_escribe_en_su_tabla` |
| **supervisor** | Lo vigente, lo que espera revisión y los respaldos | Versiones. Es el único | `test_el_supervisor_no_toca_el_historico` |
| **orquestador** | Nada del registro; recibe las respuestas de los demás | Nada en el registro | `test_el_orquestador_no_escribe_ni_lee_versiones`, `test_el_orquestador_no_puede_usar_un_permiso_de_supervisor` |
| **Una persona** | Lo que muestra el orquestador | Aprueba o rechaza, a través del supervisor | `test_el_ciclo_completo`: con la llave de la empresa o de otra persona, 403 |

Las primeras están en `backend/datos/tests/test_versiones.py` y la última en `backend/tests/test_pronostico.py`.

## Cómo se guardan las versiones
- **Solo se agrega.** Tres tablas en SQLite: `versiones`, `estados` e `historico`. La propia base rechaza editar o borrar una fila.
- **El estado es un evento.** Pasar de `a_revisar` a `vigente` o a `reemplazado` agrega una fila con quién, cuándo y por qué.
- **El contenido va aparte del registro.** El registro guarda metadatos y huella; el contenido se guarda por huella en un almacén. Al leer se vuelve a calcular la huella: si alguien cambió el archivo, no se entrega.
- **Dos a la vez no se pisan.** Quien escribe dice sobre qué versión y con qué documentos calculó. Si algo cambió, recibe un 409 y el ciclo vuelve a calcular.
- **Mismo nombre y mismo contenido** es el mismo documento. Mismo nombre y otro contenido es una versión nueva. Con otro nombre conviven, salvo que el documento diga a cuál reemplaza.
- **Un contrato refundido** puede reemplazar al anterior y a sus anexos. Los viejos siguen en el registro.

Cada fila puede llevar la referencia al archivo original: nombre, huella y dónde está.

## Cómo se calcula
`backend/supervisor/app/estimar_desvio.py`. Mismas entradas, mismo resultado. Sin IA.

| Cifra | De dónde sale |
|---|---|
| **Días de desvío** | La Gantt con sus dependencias: lo que falta de cada partida empuja a las que la esperan. Es un rango. El mínimo supone que desde hoy se avanza a ritmo normal; el máximo, que se sigue igual de lento |
| **SPI y CPI** | EV ÷ PV y EV ÷ AC. Se muestran, pero **no dan los días:** cerca del término el SPI se acerca a 1 aunque la obra esté atrasada |
| **Días con multa** | Término estimado menos la fecha comprometida, con los aumentos de plazo firmados |
| **Multa** | Días con multa × precio × multa diaria, con el tope. Si nadie confirmó la multa, queda sin cifra |
| **Mes extra** | Días de desvío ÷ 30 × lo que cuesta un mes más. Es un supuesto de la obra |
| **Materiales** | Lo que falta por comprar × lo que los materiales suben por sobre la UF × la mitad del plazo que falta × un peso explícito |

### Tres decisiones que conviene poder explicar
**No promediamos el dato de adentro con el de afuera.** Un alza de precios y un avance de obra no miden lo mismo. El dato externo ajusta solo lo que toca: el alza de materiales cambia el costo de lo que falta comprar, nunca los días. La TPM y los sueldos se informan, con el motivo de por qué no se aplican.

**No sumamos porcentajes de riesgo.** Tres documentos con 10 %, 20 % y 10 % no dan 40 % de la empresa: cada porcentaje tiene su propia base. Con contratos de 1.000, 100 y 100 UF serían 100 + 20 + 10 = 130 UF sobre 1.200, cerca de 11 %. Por eso sumamos plata, en UF y por RUT. Cada obra cuenta una vez, y un mismo contrato cargado en dos obras también.

**Un aumento de plazo no adelanta la obra.** Mueve la fecha comprometida y baja la multa. En el ejemplo, con 12 días más el atraso con multa baja de 13 a 22 días a 1 a 10, y el atraso real sigue entre 13 y 22. Aprobar la carta tampoco cambia nada: el pronóstico se mueve cuando llega el anexo firmado.

## Cuándo decide una persona
La versión queda `a_revisar`, y la anterior sigue vigente, si:
- cambia más de 10 días o más del monto configurado. Se mide contra lo último que aprobó una persona o la primera versión: así, muchos cambios chicos también llegan al umbral;
- falta la segunda fuente o dice otra cosa. Tiene que ser **otro documento, de otra fuente**. El mismo archivo con otro nombre no sirve;
- hay una duda: poco avance para proyectar el ritmo, una multa sin confirmar, una medición de más de 31 días o un anexo de un contrato reemplazado.

Si falta un documento, hay dos vigentes del mismo tipo o no responde la fuente externa, no se publica nada y se avisa.

Lo que sale hacia afuera, como la carta, siempre lo aprueba una persona. **Nada se envía.**

La persona usa una llave propia, que solo el supervisor sabe comprobar. No se guarda; en el registro queda su cargo.

## Qué falta
**No está hecho**
- **Los originales en Drive.** El almacén tiene dos operaciones, guardar y leer por huella, y hoy usa una carpeta local. El registro seguirá en una base, porque Drive no da transacciones.
- **Leer los archivos.** Los documentos del ejemplo llegan ya leídos. No se abre ningún `.mpp`, PDF ni planilla.
- **La pantalla.** Todo esto se ve por la API y en la terminal.
- **El reloj.** Un documento nuevo dispara el ciclo. La revisión diaria existe, pero alguien tiene que llamarla.
- **Materiales y financiamiento** no leen todavía obras versionadas.

**Límites del cálculo**
- Días corridos y dependencias de término a inicio. Sin feriados, recursos ni lluvia.
- La comprobación cubre avance, plazo, precio, multa y anexos. Los costos reales, las fechas de la Gantt y lo que falta por comprar no tienen segunda fuente.
- Las cifras públicas se cargaron a mano.
- El efecto en la caja usa los días, no los costos: la caja está en pesos y el desvío en UF, y no se convierte sin un valor de UF con fecha.
- Multas, mes extra, pesos, umbrales y confianza del ejemplo son supuestos inventados.

**Qué necesita una empresa real**
- Una base con respaldo y separación por empresa, en vez de un archivo SQLite. Quien administra el servidor hoy podría reemplazar el archivo completo.
- Ingreso por persona, con su cargo verificado. Hoy el cargo se declara, y la llave de la persona pasa por el orquestador: convendría una firma por cada decisión.
- Validar los umbrales y los supuestos con sus propias obras terminadas.
- Decidir quién carga cada documento y quién es la segunda fuente.
