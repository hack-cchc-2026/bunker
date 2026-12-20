# Backend por agentes

Un servicio por agente, cada uno en su carpeta, con su código, sus datos y sus pruebas. **Es la demo principal y funciona con obras inventadas:** `python backend/levantar.py --demo`. No comparte datos con la segunda demo, que usa Vigía y Consejero (`agentes/`). Hoy sus agentes son reglas en código, sin IA: revisan, citan la evidencia y proponen; una persona decide.

```mermaid
flowchart LR
  I[Correo de la inmobiliaria] --> B[buzon]
  B -->|solo los días| D
  B -->|pide revisar| O
  R[Reloj] --> O[orquestador<br/>cuida la meta de caja]
  O -->|permiso corto| C[agente-caja]
  O -->|permiso corto| F[agente-financiamiento]
  O -->|permiso corto| M[agente-materiales]
  O -->|permiso corto| K[agente-contratos]
  O -->|permiso corto| P[agente-planificacion]
  C & F & M & K & P -->|solo su tema| D[(datos)]
  O -->|solo la evidencia| S[supervisor]
  S -->|segunda fuente| D
  O --> N[notificaciones<br/>borradores]
  N --> H[Una persona decide]
  N -->|si nadie decide a tiempo| G[Gerente general]
  G <-->|navegador| W[puerta]
  W <-->|una conversación| A[asistente<br/>Alba]
  A --> O & N
  A -->|solo lee, con llave propia| L[(biblioteca)]
  A -->|lee el correo que llegó| B
  W --> B
```

| Carpeta | Qué hace | Estado |
|---|---|---|
| `bunker-shared` | Contrato común, llaves entre servicios y borde igual para todos | Listo |
| `datos` | Único dueño de los datos. Abre permisos de cinco minutos: una empresa, una obra, un agente | Listo, con casos inventados en JSON |
| `buzon` | Lee en un correo a cuántos días pagarán, guarda el dato y pide la revisión. Si hay duda, no adivina | Listo, con correos que le pasan. No está conectado a una casilla |
| `agente-caja` | Cuándo falta caja, cuánto y qué salida conviene, con el motor de Bunker | Listo |
| `agente-financiamiento` | «No me pagan»: caja propia, línea del banco o factoring, con su costo y hasta qué día aguanta la caja | Listo |
| `agente-materiales` | Material de más y material por acabarse | Listo |
| `agente-contratos` | Pagos, retenciones y plazos contra lo que dice el contrato | Listo |
| `agente-planificacion` | Días de atraso de cada partida, como rango, contra el programa de la obra | Listo |
| `supervisor` | Compara cada dato citado con una segunda fuente, sin ver lo que concluyó el agente | Listo |
| `orquestador` | Corre a los agentes a la vez, junta sus efectos, recalcula la meta, ordena por prioridad y decide si vigilar, notificar o escalar | Listo |
| `notificaciones` | Deja borradores por cargo y urgencia, guarda la decisión y sube al gerente general lo que nadie decidió a tiempo | Listo. Puede enviar por correo un aviso aprobado; [viene apagado](notificaciones/README.md#correo-del-aviso-aprobado) |
| `asistente` | Alba conversa con el gerente: habla primero, explica, compara con otro supuesto, muestra de qué documento salió un dato y pide confirmar | Listo. Se ve en `pantalla/gerente.html` |
| `puerta` | Lo único que ve el navegador: entrega la pantalla y deja pasar siete pedidos. Guarda la llave de la empresa | Listo, sin ingreso con clave |
| `bunker_shared/programa.py` | Calcula cuándo termina cada partida de un programa, la ruta que manda y la holgura. Lo usan el supervisor y la puerta, con la misma cuenta | Listo |
| `bunker_shared/registro.py` | Anota en memoria quién trabajó, cuánto demoró y qué encontró, para ver a los agentes en `pantalla/agentes.html`. Sin el texto del correo ni de las preguntas | Listo. Si falla, la revisión sigue |
| `biblioteca` | Documentos de cada obra por sección, con cita y con permiso. Alba los cita cuando le preguntan de dónde salió un dato | Conectada a Alba, con documentos inventados. Contratos puede citar el documento de cada condición, pero **viene apagado**. Los agentes calculan solo con `datos` |
| `historico` | Todas las versiones de una obra: qué cambió, qué no calza y de dónde sale cada número | Listo. En la demo, solo con la obra de ejemplo aparte |
| `economia` | Fuente externa, solo lectura: cifras públicas con fuente y fecha. No es un agente | Listo. En la demo, solo con la obra de ejemplo aparte |
| `conector-ejemplo` | Trae datos de un software **simulado**, los traduce al tema `contratos` y rechaza lo dudoso | Ejemplo aparte, se corre desde la terminal |

## Probarlo
```bash
python backend/levantar.py     # levanta todo en 127.0.0.1, revisa la obra inventada y se apaga
python backend/levantar.py --demo   # la vista del gerente antes del correo, con otra empresa inventada: ver datos/README.md
python backend/probar.py       # pruebas de cada servicio y de todos juntos
```
Usa las dependencias de `requirements.txt`. No usa Postgres.

## Pronóstico con versiones
Para las obras que guardan versiones (con los originales en Google Drive, si se configura), el pronóstico de plazo y costo se calcula solo cuando llega un documento, y **siempre lo aprueba una persona**. Nada se sobrescribe. **[Arquitectura, permisos y límites](../docs/arquitectura-pronostico.md).** **Viene apagado por defecto.** En la demo se ve solo con una obra aparte, y no cambia las obras ni las cifras del gerente. Hoy lee solo fichas JSON, no PDF ni planillas, y nadie mira la carpeta de entrada solo.

```bash
python backend/mostrar_pronostico.py   # el ciclo completo en la terminal, con una empresa inventada
```

## Cómo se relaciona con la demo
- **Vigía y Consejero** son los agentes de la demo: siguen un solo problema, el atraso del pago, de principio a fin.
- **Los cinco de aquí** miran más causas, cada uno la suya. `agente-caja` usa el mismo cálculo y la misma comparación de salidas que la demo.
- **Por qué hay dos cifras:** por el atraso del pago faltan $314,9 millones, los 315 de la demo. Si se suman el material sin explicar y hasta 13 días de atraso, faltarían $350,4 millones. Podría ser más: tres avisos todavía no tienen cifra completa.

## Reglas
1. **El código calcula y decide.** Solo `asistente` puede usar un modelo, y solo para elegir el tema de una pregunta que sus reglas no entendieron. Los documentos se buscan con reglas; que el modelo elija la frase está probado y viene apagado. Si un agente usa IA para leer un documento, el código comprueba lo leído y los montos salen del código.
2. **Sin evidencia no hay aviso.** Cada hallazgo cita un dato que se puede volver a pedir.
3. **La empresa sale del permiso o de la llave,** nunca del texto del pedido.
4. **Los agentes no se hablan entre sí** ni entran a los datos de otro tema.
5. **Lo que mueve plata, atrasa la obra, es crítico, toca un contrato o no calza va a una persona.** Está en código: un agente puede pedir más atención, nunca menos.
6. **Si uno falla, los demás siguen** y el resultado dice qué quedó sin revisar.
7. **Nada se envía solo.** Lo único que puede salir es el correo de un aviso que el gerente aprobó, a la dirección que él escribió, y viene apagado.

## Sumar un agente
Copia la forma de `agente-caja` y toca solo tu carpeta y tu archivo de datos:

```text
agente-<nombre>/app/dominio.py     revisar(datos) -> lista de Hallazgo, sin red ni llaves
agente-<nombre>/app/main.py        app = crear_agente("<nombre>", revisar)
agente-<nombre>/tests/             pruebas
datos/ejemplos/<empresa>/<obra>/<nombre>.json     datos inventados y sus respaldos
```
Si no está en `orquestador/agentes.json`, se agrega ahí. `levantar.py` lo conecta solo. Se acepta cuando:
- pasa `probar.py agente-<nombre>` y `probar.py juntos`;
- tiene pruebas de: hallazgo correcto, obra sin problemas, datos incompletos y mismo `id` al repetir;
- `efecto_caja` trae solo lo que la proyección de caja no tiene. Si ya está ahí, va en cero;
- no inventa: `impacto_clp` y `efecto_caja` vacíos cuando no se sabe. Cero significa que no hay efecto;
- cada `id` parte con el nombre del agente, y `decide` es uno de los cargos del contrato común.

## Límites conocidos
- Los datos son inventados y están en JSON. Falta el adaptador a Postgres con separación por empresa en la propia base.
- Los permisos viven en memoria: si `datos` se reinicia, la corrida se repite.
- En modo `--demo`, si un servicio se cae cuando llega el correo, la obra puede quedar sin revisar, y si se reinicia `datos`, se pierde el plazo avisado y Alba vuelve a responder con el anterior. Nadie reintenta solo: hay que reiniciar la demo completa.
- El buzón entiende pocas formas de avisar un plazo, a propósito: lo que no reconoce no cambia nada y lo revisa una persona.
- **El supervisor contrasta solo lo que un agente avisó.** Si el dato viene mal y el agente no ve un problema, nadie lo compara con la segunda fuente.
- El plazo pactado que usa `agente-caja` no se compara todavía con el que leyó `agente-contratos`.
- Los avisos muestran de cuándo son los datos, pero un archivo viejo no se rechaza.
- La salida recomendada se compara contra quedarse sin caja, no contra una línea roja más alta.
- Un aviso aprobado vuelve a pedir decisión si cambia, aunque sea solo un día más de atraso.
- El aviso de pago que llega por correo vive en memoria, y su respaldo es el mismo correo: el supervisor no tiene otra fuente para confirmarlo.
- Con `--pantalla` o `--demo`, `BUNKER_REVISION_SEGUNDOS=300` vuelve a revisar las tres obras de la pantalla cinco minutos después de terminar cada ciclo. Usa la hora real para escalar y omite el adelanto simulado de cinco horas. La demo privada revisa cada 60 segundos por defecto. La demo estatal mantiene 300 segundos y `--pantalla` viene apagado. Un 0 explícito siempre lo desactiva. Al terminar cada ciclo Alba procesa la bandeja de la empresa de la demo aunque el navegador esté cerrado. Los chats privados se actualizan al abrirlos. Admite 60 a 86400 segundos. Usar un solo lanzador. Si falla una llamada, sigue con la próxima obra y reintenta en el ciclo siguiente. No recupera ciclos perdidos al apagar ni conecta un correo real.
- Los plazos para decidir corren de noche y en feriados.
- Quien aprueba escribe su cargo. Falta unirlo con las cuentas de la API.
- Alba cita documentos solo del Edificio T3 y del Edificio Norte. Los busca con reglas: muchas preguntas quedan en «no lo pude confirmar». [La medición](biblioteca/README.md#cita-el-documento-correcto).
- Si `biblioteca` se cae, Alba dice que no pudo abrir los documentos y lo demás sigue.
- Las reglas de severidad, los plazos para decidir, los pesos por tipo de obra y el 2 % de tolerancia son supuestos del equipo.

## De dónde viene la idea
La separación en servicios, el contrato común y el evaluador aparte siguen el patrón que Bastian Landskron, mentor del evento, usa en sus repositorios públicos KronLearn, KronFlow y KronDocs. Leímos parte de ese código como referencia. **No copiamos código.**
