# puerta

Lo único que ve el navegador. Entrega los archivos de la vista del gerente, ninguno más, y deja pasar cinco pedidos: `GET /v1/semaforo`, `GET /v1/conversacion`, `GET /v1/correos`, `GET /v1/eventos` y `POST /v1/mensajes`.

`GET /v1/eventos` junta lo último que anotaron el buzón, el orquestador y Alba, para `agentes.html`. Si uno no responde, lo nombra en `sin_respuesta` y entrega el resto.

Con `levantar.py --demo` hay cuatro más. `GET /v1/ejemplo/correo` dice que el ejemplo existe. `POST`, sin cuerpo, hace llegar el correo inventado de `correo-ejemplo.json`. `GET` y `POST /v1/ejemplo/historia` muestran y hacen avanzar la obra de `historia-ejemplo.json`, de otra empresa inventada: el navegador solo elige uno de dos pasos. Sin `--demo` responden 404.

- **La llave de la empresa se queda aquí.** El navegador nunca la recibe.
- **Solo la propia pantalla puede pedir:** cada pedido lleva `X-Bunker-Pantalla: 1`. Una página ajena no puede agregarla sin un permiso que aquí no se da, y solo se atiende por el nombre propio (`BUNKER_PUERTA_NOMBRES`).
- **Si un servicio se cae,** responde 502 sin detalles internos.

## Límites
- No tiene ingreso con clave: quien abre la pantalla habla como gerente general de la empresa de ejemplo. Antes de usar datos reales hay que unirla con las cuentas de la API.
- Atiende a una sola empresa, la de `BUNKER_LLAVE_EMPRESA`.
