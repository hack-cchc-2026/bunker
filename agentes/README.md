# Agentes (T7 y T12)

Dos agentes hechos con LangGraph durante el evento. **El motor calcula, la IA redacta y una persona decide.** Nunca envían, pagan ni firman.

## Vigía: avisa antes de que falte caja
```
leer → explicar → avisar → [decide una persona] → registrar
```
Revisa todas las obras cada día a las 7:00, o cuando se le pide. Si un aviso no cambió, no lo repite; si cambiaron las cifras, lo actualiza. Cuando la API aprueba un cierre de mes, el Vigía vuelve a revisar esa obra; si ya no falta caja, el aviso pendiente se cierra solo, con su motivo.

## Consejero: compara opciones y sigue el caso
Parte solo, cuando detecta que un estado de pago se atrasará. También se le puede pedir.

**Lee el correo de la inmobiliaria** (`correo.py`): la IA ubica de qué cobro habla y en qué frase está la fecha. El código comprueba que esa frase exista, lee la fecha y la anota. Si hay dudas, no anota nada y lo dice. El correo no se guarda, solo la frase. Aunque el correo traiga instrucciones, lo único que puede salir de ahí es un cobro de la lista y una fecha escrita en el texto.

**Cómo lo detecta** (`cobros.py`, sin IA): la inmobiliaria anunció una fecha más tardía que el plazo vigente, o el plazo venció y el cobro sigue sin pagarse. Lo revisa al anotar un cobro y cada día a las 7:00, después del Vigía. Redondea el atraso hacia arriba, de 15 en 15 días, y no repite uno que ya consultó.
```
comparar → redactar → proponer → [decide el gerente] → [responde la contraparte] → aplicar
   ↑                                                             │
   └──────────── no aceptó: compara de nuevo sin esa opción ─────┘
```

| Opción | Cómo se calcula |
|---|---|
| Calendario de pago con la inmobiliaria | El plazo más largo, de 15 en 15 días, con que la caja no queda bajo cero |
| Pagar más tarde a contratistas y proveedores | Lo menos que hay que atrasar para no quedar bajo cero, y qué le pasa al contratista |
| Comprar por anticipado | Junta compras futuras en el mes siguiente y descuenta el alza que se evita |
| Línea de crédito | Gira lo justo, paga interés cada mes y devuelve apenas hay caja |

**Regla para recomendar:** se descarta lo que deja sin caja a la constructora o al contratista. De lo que queda, la de menor costo.

**Ejemplo: de 30 a 75 días, edificio ficticio de T3**

| Opción | Peor saldo constructora | Peor saldo contratista | Costo |
|---|---|---|---|
| No hacer nada | −$315 millones | $21 millones | – |
| **Calendario a 45 días (recomendada)** | $190 millones | $21 millones | $0 |
| Traspasar 4 semanas | $60 millones | **−$36 millones** | $0 |
| Comprar terminaciones antes | −$474 millones | $21 millones | Ahorra $4 millones |
| Línea de crédito | $0 | $21 millones | $15 millones |

## Cobranza del contratista: ¿alcanza para los sueldos?
`cobranza.py` es un cálculo aparte, sin IA. **Todavía no está conectado a la API ni a la pantalla.** Pruébalo con `python3 agentes/cobranza.py`.

- **Usa solo datos del contratista:** caja, facturas por cobrar y compromisos, con sus fechas. No ve la caja de quien le debe.
- **Una factura vencida sin fecha nueva no cuenta como plata segura.** Lo que entra un día tampoco cubre un pago de ese mismo día.
- **Orden de las salidas:** cobrar lo vencido, adelantar facturas por vencer y, al final, pedir plazo a proveedores. Nunca propone atrasar sueldos ni cotizaciones.
- **Sigue el caso:** si el cliente paga, lo cierra. Si promete una fecha que no alcanza o dice que no, propone otra salida.
- **El mensaje de cobranza no dice que falta caja.** Es información del contratista.

En el ejemplo inventado, faltan $10 millones para los sueldos del 29 de enero. Si el cliente promete pagar el 5 de febrero, propone adelantar otra factura, con un costo de $396 mil.

**Supuestos sin validar:** el factoring adelanta 90 % y cobra 2 % mensual; los proveedores dan 30 días. Solo sigue la respuesta a una cobranza, no la del factoring ni la de los proveedores.

## Decisiones de diseño
- **Por qué LangGraph:** el caso queda en pausa hasta que alguien responde, quizás días después. La memoria está en Postgres (`bunker_grafo`) y resiste un reinicio.
- **La IA no pone cifras.** Escribe el mensaje con casilleros, como `{dias_propuestos}`, y el código los completa. Si agrega un número, cambia los casilleros o menciona problemas de caja, se usa un texto fijo. El control es una lista de palabras: reduce el riesgo, no lo elimina. Por eso una persona lee el mensaje antes de usarlo.
- **Si la IA falla,** el cálculo, la recomendación y el mensaje salen igual.
- **Aprobar no cambia la caja.** La proyección cambia solo cuando una persona anota que la contraparte aceptó.
- **Propuesta vencida:** si la caja cambió después de calcularla, no se puede aprobar. Hay que pedir otra.

## API (puerto 19007, detalle en `/docs`)
| Consulta | Para qué |
|---|---|
| `POST /proyectos/{id}/vigia` | Revisar la obra ahora |
| `POST /proyectos/{id}/consejero` | Pedir un consejo: `{"dias_pago": 75, "contratista": "...", "compra_partida": "..."}` |
| `POST /proyectos/{id}/cobros` | Anotar un estado de pago; si hay atraso y falta caja, el consejo sale solo |
| `POST /proyectos/{id}/correos` | `{"texto": "..."}`: lee la fecha de pago del correo y hace lo mismo |
| `GET /proyectos/{id}/cobros` | Ver los estados de pago |
| `GET /avisos?proyecto=&estado=` | Bandeja. La comparación completa viene en `propuesta` |
| `POST /avisos/{id}/decidir` | `aprobado`, `editado` (otra `opcion` u otro `mensaje`) o `rechazado` (con `motivo`) |
| `POST /avisos/{id}/respuesta` | `{"acepta": true, "persona": "..."}` |
| `GET /estado` | Cómo se entra: demostración, clave o llaves |
| `GET /vigia/grafo`, `GET /consejero/grafo` | Diagramas generados desde el código |

**Permisos:** son los mismos de la API (`api/permisos.py`, guía en `api/README.md`). Con `BUNKER_LOGIN=1` manda la sesión: cada persona alcanza solo las obras de su empresa, y sin sesión responde 401. Sin `BUNKER_LOGIN` ni `BUNKER_LLAVES`, modo demostración: no se piden llaves y `persona` viene en el pedido. Con `BUNKER_LLAVES`, cada llamada lleva `X-Bunker-Llave` y la persona sale de la llave:
- `ve`: leer los avisos de sus proyectos. Si un consejo o un cobro incluye un contratista que la llave no alcanza, su caja y su nombre llegan vacíos, y el aviso dice «impacto en el contratista desconocido».
- `propone`: además, pedir una revisión o un consejo. Para incluir un contratista, la llave también debe alcanzar ese proyecto.
- `aprueba`: además, decidir avisos y anotar la respuesta de la contraparte.

Cada acción e intento negado queda en `bunker.acciones`. Con `BUNKER_DOS_PERSONAS=1`, quien pidió un consejo o anotó el cobro que lo abrió no puede aprobarlo. La revisión diaria corre `vigia.py` directo, sin pasar por la API, y no necesita llave.

## Uso
```
pip install -r requirements.txt
python vigia.py [proyecto]
uvicorn servidor:app --port 19007
python -m unittest          # necesita Postgres; borra sus obras de prueba
python evaluar.py           # mide a la IA: llama al modelo de verdad
```
Variables: `BUNKER_DB`, `BUNKER_LLM_URL`, `BUNKER_LLM_MODELO`, `BUNKER_LLM_LLAVE`, `BUNKER_LOGIN`, `BUNKER_LLAVES`, `BUNKER_DOS_PERSONAS`. Por defecto usa un modelo local con Ollama.

Archivos: `acciones.py` (opciones y regla, sin IA), `combinar.py` (combina medidas, sin conectar todavía), `consejero.py` y `vigia.py` (grafos), `cobros.py` (detecta atrasos), `correo.py` (lee el correo), `redactor.py` (IA y controles), `memoria.py` y `servidor.py`.

## Cuánto acierta la IA
Medido el 18-12-2026 con `evaluar.py`, sobre casos inventados por nosotros: 4 mensajes y 41 correos. Con los controles actuales, 45 de 45. Cuatro de los correos son errores que encontró el equipo al romper la demo: se corrigieron y quedaron como casos, así que esta cifra no predice el acierto con correos reales.

| Tanda de correos | Al primer intento | Qué corregimos |
|---|---|---|
| Primera, 16 | 15 | Adivinaba el cobro si había dos pendientes |
| Segunda, 6 | 4 | Leía mal «no alcanzamos a pagar el…» y los pagos en partes |
| Tercera, 7 | 7 | – |
| Cuarta, 12 | No quedó anotado | Los cuatro errores que encontró el equipo, y correos parecidos |

Son pocos casos y ninguno es un correo real: sirve para encontrar fallas, no para prometer un porcentaje.

## Límites
- El correo se pega o llega por la API: todavía no hay conexión con una casilla, el banco ni el ERP. El estado de pago debe estar anotado antes.
- No entiende pagos en partes ni plazos en días hábiles: pide que los lea una persona.
- Sin fecha anunciada, el atraso se estima con los días que ya pasaron: es un mínimo y crece con el tiempo.
- Se supone que los pagos siguientes tardarán lo mismo que el cobro atrasado.
- **Máximo legal de la tasa:** si la línea lo supera, el Consejero no la recomienda, dice el límite, su fecha y su fuente, y no deja aprobarla. El valor es `TASA_LEGAL` en `acciones.py`, para deudas en pesos a 90 días o más. Cambia cada mes y hay que actualizarlo a mano.
- **Combinar medidas:** `python combinar.py` muestra las que cierran en el edificio de la demo. Son tres y tienen márgenes chicos. No incluye la compra anticipada. Dependen de que la otra parte acepte, y el contratista debe cobrar dentro de los 30 días que fija la ley, salvo excepciones.
- La tasa de la línea (0,8 % mensual, bajo el máximo legal para ese monto) y el alza de las compras (7,7 % anual) son supuestos por validar con mentores.
- El Consejero trabaja solo para la constructora, con un contratista a la vez, y no combina opciones.
- **Ley de pago a 30 días** ([Ley 19.983](https://www.bcn.cl/leychile/navegar?idNorma=233421), artículos 2 a 2 ter): el plazo legal corre desde que se recibe la factura; el nuestro, desde que se presenta el estado de pago. Por eso 45 días se proponen como 15 para aprobar y 30 desde la factura. El calendario y el pago más tardío a contratistas traen una `nota` legal, que la pantalla muestra. Es una lectura nuestra, no asesoría legal, y supone que la factura se emite al aprobarse el estado de pago: falta validarlo con mentores.
- La línea supone que el banco la aprueba. El monto que se pide incluye girar para pagar intereses: a 75 días son $319 millones, para un déficit de $315 millones.
- Si la inmobiliaria cambia el plazo otra vez, se cuenta el atraso completo desde los cobros originales. Si entre medio se cerró un mes o cambió la caja, se cuenta desde la caja vigente, y con medios meses el resultado es aproximado.
- Solo hay un consejo vivo por obra: si una persona pide otro, reemplaza al anterior, aunque esperara respuesta. Con llaves, reemplazar uno ya aprobado exige el rol `aprueba`. Un atraso detectado solo nunca anula un acuerdo ya aprobado: queda anotado y se consulta cuando respondan.
- Ollama saca el modelo de la memoria tras unos 5 minutos sin uso. Al abrir una obra con un cobro sin fecha de pago, se carga de nuevo en segundo plano (`redactor.despertar`). La lectura del correo espera 15 segundos; si no alcanza, la persona escribe los días.
- Sin login ni llaves, `persona` no se verifica.
- Recargar una obra con `api/datos.py` borra sus avisos.

## Cobrador: sigue solo una promesa de pago (T107)

`cobrador.py` es un proceso que corre sin que nadie lo llame. Guarda todo en Postgres, en el esquema `bunker_cobranza`. No usa IA y todavía no está conectado a la demo.

1. Lee las cartolas que llegan a `CARPETA/<empresa>/*.csv` (`id;fecha;glosa;monto`) y calza cada abono con la factura que nombra. Si no está claro, lo deja por identificar y avisa: no cuenta esa plata además del cobro que espera. Con un abono así no recomienda nada hasta que una persona diga de qué factura es, o que no es de ninguna.
2. Revisa si cada promesa se cumplió y si alcanza para los sueldos.
3. Deja un aviso con la salida recomendada y el mensaje escrito. No repite un aviso si nada cambió y lo cierra si ya no hace falta.

No envía, no paga y no firma: decide una persona. Si el cliente no contesta en 2 días (supuesto), pasa a otra salida.

```
python cobrador.py ejemplos/cartola --ejemplo --ensayo-desde 2027-01-28   # empresa y cartola inventadas
python cobrador.py CARPETA              # una revisión, con la fecha de hoy
python cobrador.py CARPETA --cada 300   # queda mirando, cada 300 segundos
BUNKER_DB=... python -m unittest test_cobrador   # usar una base de prueba
```

Límites: la cartola llega como archivo, no desde un banco. Las promesas, las decisiones y los movimientos por identificar se anotan por código; falta su pantalla.

## Lector de contratos escaneados (T111)

`contrato.py` lee un contrato en PDF, aunque sea una foto, y calcula cuánto cambia la caja. Es una herramienta, no otro agente. Todavía no está conectado a la API ni a la demo.

| Paso | Quién |
|---|---|
| Pasa la imagen a texto, con su grado de certeza | `pdftoppm` y `tesseract`, en el servidor |
| Señala en qué frase está el plazo, el anticipo, la retención, la multa y su tope | La IA local |
| Comprueba que la frase exista, lee la cifra y marca dudas: borrosa, mal leída, con condición, días hábiles, dos cifras en la frase o dos cláusulas que no coinciden | El código |
| Acepta, corrige o descarta cada dato | Una persona |
| Calcula el efecto en la caja | El motor |

```
python contrato.py ejemplos/contrato-ejemplo.pdf    # pide tesseract con español, poppler-utils y el modelo local
python ejemplos/crear_contrato.py                   # vuelve a crear el contrato inventado
python -m unittest test_contrato                    # no usa el modelo; sin esos programas, se salta la lectura del escaneo
```

**Sin RAG, a propósito:** las condiciones que mueven la caja son pocas y conocidas, y se lee el contrato completo. Buscar por semejanza podría saltarse un anexo. RAG serviría para preguntas abiertas sobre muchos contratos.

El contrato del ejemplo es solo de prueba: cambia el plazo a 60 días a propósito, para ver si lo detecta. No es el de la demo, que parte de 30 días pactados.

Límites: probado con un solo contrato inventado y de letra clara. No lee manuscritos ni tablas, y una frase cortada entre dos páginas queda como no encontrada. «No la encontré» no significa que el contrato no lo diga.
