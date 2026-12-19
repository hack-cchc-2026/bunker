# datos

Único servicio que lee los datos. Hoy son casos inventados en `ejemplos/<empresa>/<obra>/<tema>.json`.

- `POST /v1/corridas`: solo el orquestador. Devuelve un permiso de cinco minutos para una empresa, una obra y un agente. Se guarda su huella, no el permiso.
- `GET /v1/tema`: el agente recibe su tema. No hay forma de pedir otro.
- `GET /v1/respaldo?ref=`: solo el supervisor.
- `POST /v1/avisos-de-pago`: solo el buzón. Cambia los días y la fecha del aviso en caja y financiamiento de esa obra, con su respaldo, en un solo paso: los dos dicen siempre lo mismo. Lo pactado y el tema contratos no cambian. Vive en memoria: los archivos no se tocan y al reiniciar se pierde.
- `GET /v1/obras`: el orquestador y el buzón.
- `DELETE /v1/corridas/{run_id}`: el permiso deja de servir al instante.

`ejemplos/<empresa>/<obra>/obra.json` dice el tipo de obra. Solo lo recibe el orquestador, al abrir una corrida.

Para pasar a Postgres se cambia `app/repositorio.py`.
