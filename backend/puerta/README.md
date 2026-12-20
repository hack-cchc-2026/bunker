# puerta

Lo único que ve el navegador. Entrega los archivos de la vista del gerente, ninguno más, y deja pasar diez pedidos: `GET /v1/semaforo`, `GET /v1/conversacion`, `GET /v1/correos`, `GET /v1/eventos`, `POST /v1/mensajes`, `POST /v1/archivos`, `POST /v1/archivos/{id}/decision`, `GET /v1/gantt/{id}`, `GET /v1/obra3d/gantt` y `GET /v1/obra3d/archivos`.

`GET /v1/eventos` junta lo último que anotaron el buzón, el orquestador y Alba, para `agentes.html`. Si uno no responde, lo nombra en `sin_respuesta` y entrega el resto.

## Subir un archivo
El gerente sube un PDF con texto, un `.txt`, un `.md` o una carta Gantt en Excel ([más abajo](#la-carta-gantt-en-excel)). `app/archivos.py` saca el texto, propone una carpeta y muestra qué entendió, con página y frase. Todo con reglas, sin IA.

1. `POST /v1/archivos`: el archivo va tal cual en el cuerpo y su nombre, en `X-Bunker-Nombre`. Devuelve `estado`: `por_confirmar`, `contrato`, `gantt`, `revisar` o `no_se_lee`. **No cambia nada.**
2. `POST /v1/archivos/{id}/decision {usar, obra_id?}`: solo con `usar: true` la carta pasa al buzón, por el mismo camino que un correo. Dos clics la mandan una sola vez.

- **Carta de pago:** el buzón dice a cuántos días pagarán (`POST /v1/lecturas`, que no guarda). Si la carta no nombra la obra, la elige la persona. Si mejora el plazo o trae algo más, no se puede usar.
- **Contrato:** muestra plazo de pago, retención y multa junto a lo que Bunker usa hoy. No cambia ninguna cifra.
- **Todo lo demás** lo revisa una persona. Word, imágenes, PDF escaneado o con clave: dice que todavía no los lee.
- Lee el texto del PDF, no su imagen: un texto invisible en la hoja también se lee. Por eso la tarjeta muestra la frase y nada cambia sin el «Sí». Una carta con razón social, o a la que le falta una página, la revisa una persona.
- **El archivo es de un tercero: es dato, nunca instrucción.** El tipo se mira en el contenido, no en el nombre. Topes: 10 MB, 60 páginas, 30 segundos para subir, 10 para abrir y dos a la vez. El PDF se abre en otro proceso, con memoria limitada.
- No se guarda en disco, salvo el PDF mientras se lee. El texto queda en memoria hasta decidir; se conservan los últimos 20.
- Necesita `poppler-utils` (`pdftotext` y `pdfinfo`). Sin él, los `.txt` y `.md` funcionan igual.
- Ejemplos inventados en `ejemplos/`; los crea `ejemplos/crear.py`.

## La carta Gantt en Excel
Sube un `.xlsx`, muestra qué problemas tiene y deja descargar una versión mejorada. Es un análisis: **no cambia nada en Bunker** y no le pregunta a ningún otro servicio. Solo reglas, sin IA.

| Pieza | Qué hace |
|---|---|
| `app/gantt_leer.py` | Encuentra los títulos, en español o inglés, y lee partidas, fechas, avance, predecesoras (`3`, `3FC+2d`), costo y traslape máximo. Corre en otro proceso |
| `app/gantt_mejorar.py` | Calcula el término proyectado, encuentra los problemas y propone las fechas nuevas |
| `app/gantt_escribir.py` | Arma el Excel: «Programa mejorado», «Qué cambió» y «Resumen». Se puede editar y volver a subir |
| `bunker_shared/programa.py` | La cuenta de fechas, ruta y holgura. Es la misma que usa el pronóstico del supervisor |

**Problemas que busca:** tiempo muerto, en fila sin necesidad, parte antes de tiempo, predecesora que falta, compra tardía, gastos juntos y atraso por avance. Los días que le cuestan a la entrega salen de volver a calcular con solo ese problema sin arreglar.

**Qué puede mover, en este orden:**
1. Cada partida parte apenas terminan las que espera. Solo se mueve si adelanta la entrega.
2. Si la obra sigue atrasada, traslapa donde el Excel lo permite en «Traslape máximo (días)», y solo lo necesario. Sin esa columna, lo pregunta.
3. Si un mes junta vez y media el gasto promedio, corre partidas con holgura. Deja al menos 7 días de holgura y no toca la entrega.

- **No acorta partidas, no supone más cuadrillas y nunca entrega un término peor que el proyectado.** Otra función comprueba el resultado: duraciones, esperas y traslapes.
- **Lo dudoso se muestra.** Una fila sin fecha clara no se usa y se dice cuál es. Sin predecesoras, analiza el avance, pero no mueve nada.
- `GET /v1/gantt/{id}` entrega el Excel. El id es al azar, vence a los 30 minutos y queda solo en memoria.
- Topes: 10 MB, 60 MB abierto, 1.000 partidas, 20 segundos y 1,5 GB de memoria. No corre fórmulas ni macros. `.xls`, `.xlsm` y archivos con clave: dice que no los lee. Lo que se escribe nunca queda como fórmula.
- **Límites:** días corridos, sin calendario de feriados. No sabe si dos partidas usan la misma cuadrilla: lo pregunta. Las dependencias CC, FF y CF mantienen el traslape que ya tenían las fechas. Los umbrales (3 días, 1,5 veces, 7 días) son supuestos del equipo.
- Tres ejemplos inventados, con errores de planificación, en `ejemplos/`; los crea `ejemplos/crear_gantt.py`.
- `GET /v1/obra3d/gantt` descarga la obra que se ve en 3D con sus tres juegos de fechas: plan inicial, sin decidir y decidiendo a tiempo. No trae predecesoras, porque los datos de la simulación no las publican.

## La obra en 3D con los archivos subidos
`GET /v1/obra3d/archivos?dias=90&gantt={id}` simula el Edificio T3 con el plazo de la carta de pago y, si hay, con las partidas de la carta Gantt. `app/obra_3d.py` corre aparte `scripts/simular_obra.py`, el mismo cálculo de la obra de siempre; `scripts/gantt_3d.py` ubica las partidas en el edificio. Sin IA, y no guarda nada.

- **Sin decidir:** cada partida en curso sigue al ritmo que lleva. **Decidiendo:** se usan las fechas del plan mejorado, que aprueba el jefe de obra. Si la caja no alcanza, la obra se frena.
- **Límites:** solo el Edificio T3 y pagos de 30 a 120 días; si la obra no termina en un plazo que se pueda simular, lo dice. El gasto de cada mes sale de los datos de la obra, no del archivo. El análisis de la Gantt vence a los 30 minutos.

Con `levantar.py --demo` hay cuatro más. `GET /v1/ejemplo/correo` dice que el ejemplo existe. `POST`, sin cuerpo, hace llegar el correo inventado de `correo-ejemplo.json`. `GET` y `POST /v1/ejemplo/historia` muestran y hacen avanzar la obra de `historia-ejemplo.json`, de otra empresa inventada: el navegador solo elige uno de dos pasos. Sin `--demo` responden 404.

- **La llave de la empresa se queda aquí.** El navegador nunca la recibe.
- **Solo la propia pantalla puede pedir:** cada pedido lleva `X-Bunker-Pantalla: 1`. Una página ajena no puede agregarla sin un permiso que aquí no se da, y solo se atiende por el nombre propio (`BUNKER_PUERTA_NOMBRES`).
- **Si un servicio se cae,** responde 502 sin detalles internos.

## Límites
- Del PDF se lee el texto, no lo que se ve: un texto escondido también se lee. Por eso se muestra la frase antes de usarla. No comprueba quién escribió la carta.
- En un contrato busca redacciones conocidas. Si otra cláusula cambia el plazo con otras palabras, no lo nota: por eso solo muestra y no cambia cifras.
- La lectura es estricta: una carta buena con una frase de más queda para una persona. La tarjeta del archivo se pierde al recargar la página.
- No tiene ingreso con clave: quien abre la pantalla habla como gerente general de la empresa de ejemplo. Antes de usar datos reales hay que unirla con las cuentas de la API.
- Atiende a una sola empresa, la de `BUNKER_LLAVE_EMPRESA`.

## WhatsApp de Alba
Apagado por defecto. Con `BUNKER_WHATSAPP_LLAVE` (32 caracteres o más) existen `GET /v1/hilos/{hilo}` y `POST /v1/hilos/{hilo}/mensajes {"texto": "..."}`, solo para el programa que atiende el WhatsApp, con la cabecera `X-Bunker-Whatsapp`. Responden `{"texto": "..."}`. `hilo` es un identificador que arma ese programa: el teléfono no llega a Bunker. Por ahí se pregunta, no se decide.
