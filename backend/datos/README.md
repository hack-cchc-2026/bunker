# datos

Único servicio que lee los datos. Hoy son casos inventados en `ejemplos/<empresa>/<obra>/<tema>.json`.

- `POST /v1/corridas`: solo el orquestador. Devuelve un permiso de cinco minutos para una empresa, una obra y un agente. Se guarda su huella, no el permiso.
- `GET /v1/tema`: el agente recibe su tema. No hay forma de pedir otro.
- `GET /v1/respaldo?ref=`: solo el supervisor.
- `DELETE /v1/corridas/{run_id}`: el permiso deja de servir al instante.

`ejemplos/<empresa>/<obra>/obra.json` dice el tipo de obra. Solo lo recibe el orquestador, al abrir una corrida.

Para pasar a Postgres se cambia `app/repositorio.py`.
