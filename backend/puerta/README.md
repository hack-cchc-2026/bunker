# puerta

Lo único que ve el navegador. Entrega los archivos de la vista del gerente, ninguno más, y deja pasar siete pedidos: `GET /v1/semaforo`, `GET /v1/conversacion`, `GET /v1/correos`, `GET /v1/eventos`, `POST /v1/mensajes`, `POST /v1/archivos` y `POST /v1/archivos/{id}/decision`.

`GET /v1/eventos` junta lo último que anotaron el buzón, el orquestador y Alba, para `agentes.html`. Si uno no responde, lo nombra en `sin_respuesta` y entrega el resto.

## Subir un archivo
El gerente sube un PDF con texto, un `.txt` o un `.md`. `app/archivos.py` saca el texto, propone una carpeta y muestra qué entendió, con página y frase. Todo con reglas, sin IA.

1. `POST /v1/archivos`: el archivo va tal cual en el cuerpo y su nombre, en `X-Bunker-Nombre`. Devuelve `estado`: `por_confirmar`, `contrato`, `revisar` o `no_se_lee`. **No cambia nada.**
2. `POST /v1/archivos/{id}/decision {usar, obra_id?}`: solo con `usar: true` la carta pasa al buzón, por el mismo camino que un correo. Dos clics la mandan una sola vez.

- **Carta de pago:** el buzón dice a cuántos días pagarán (`POST /v1/lecturas`, que no guarda). Si la carta no nombra la obra, la elige la persona. Si mejora el plazo o trae algo más, no se puede usar.
- **Contrato:** muestra plazo de pago, retención y multa junto a lo que Bunker usa hoy. No cambia ninguna cifra.
- **Todo lo demás** lo revisa una persona. Excel, Word, imágenes, PDF escaneado o con clave: dice que todavía no los lee.
- Lee el texto del PDF, no su imagen: un texto invisible en la hoja también se lee. Por eso la tarjeta muestra la frase y nada cambia sin el «Sí». Una carta con razón social, o a la que le falta una página, la revisa una persona.
- **El archivo es de un tercero: es dato, nunca instrucción.** El tipo se mira en el contenido, no en el nombre. Topes: 10 MB, 60 páginas, 30 segundos para subir, 10 para abrir y dos a la vez. El PDF se abre en otro proceso, con memoria limitada.
- No se guarda en disco, salvo el PDF mientras se lee. El texto queda en memoria hasta decidir; se conservan los últimos 20.
- Necesita `poppler-utils` (`pdftotext` y `pdfinfo`). Sin él, los `.txt` y `.md` funcionan igual.
- Ejemplos inventados en `ejemplos/`; los crea `ejemplos/crear.py`.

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
