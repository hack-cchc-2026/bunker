# datos

Único servicio que lee los datos. Hoy son casos inventados en `ejemplos/<empresa>/<obra>/<tema>.json`.

- `POST /v1/corridas`: solo el orquestador. Devuelve un permiso de cinco minutos para una empresa, una obra y un agente. Se guarda su huella, no el permiso.
- `GET /v1/tema`: el agente recibe su tema. Pide con su permiso y su propia llave: el permiso de otro agente no le sirve.
- `GET /v1/respaldo?ref=`: solo el supervisor.
- `POST /v1/avisos-de-pago`: solo el buzón. Cambia los días y la fecha del aviso en caja y financiamiento de esa obra, con su respaldo, en un solo paso: los dos dicen siempre lo mismo. Lo pactado y el tema contratos no cambian. Vive en memoria: los archivos no se tocan y al reiniciar se pierde.
- `GET /v1/avisos-de-pago`: solo el buzón. El plazo que vale ahora y cuándo cambió.
- `GET /v1/obras`: el orquestador y el buzón.
- `GET /v1/corrida`: solo la biblioteca, con su llave y el permiso que le muestran. Devuelve empresa, obra, agente y corrida; ningún dato.
- `DELETE /v1/corridas/{run_id}`: el permiso deja de servir al instante.

## Empresas de ejemplo, todas inventadas
- `constructora-demo`: la de siempre. Su Edificio T3 ya parte con aviso de pago a 75 días.
- `constructora-piloto`: otro caso inventado, para `levantar.py --demo`. Es copia de `constructora-demo`, y su Edificio T3 cambia en tres cosas: le pagan a los 30 días del contrato, al estado de pago 10 le retuvieron el 5 % pactado y la silicona tiene un pedido que llega a tiempo. Una prueba revisa que nada más sea distinto.
- `constructora-dos`: sirve para probar que una empresa no ve lo de otra.

`ejemplos/<empresa>/<obra>/obra.json` dice el tipo de obra. Solo lo recibe el orquestador, al abrir una corrida.

Para pasar a Postgres se cambia `app/repositorio.py`.
