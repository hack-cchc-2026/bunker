# puerta

Lo único que ve el navegador. Entrega `pantalla/` y deja pasar tres pedidos: `GET /v1/semaforo`, `GET /v1/conversacion` y `POST /v1/mensajes`.

- **La llave de la empresa se queda aquí.** El navegador nunca la recibe.
- **Solo la propia pantalla puede pedir:** cada pedido lleva `X-Bunker-Pantalla: 1`. Una página ajena no puede agregarla.
- **Si un servicio se cae,** responde 502 sin detalles internos.

## Límites
- No tiene ingreso con clave: quien abre la pantalla habla como gerente general de la empresa de ejemplo. Antes de usar datos reales hay que unirla con las cuentas de la API.
- Atiende a una sola empresa, la de `BUNKER_LLAVE_EMPRESA`.
