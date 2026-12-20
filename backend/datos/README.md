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

## Obras versionadas
Si `obra.json` dice `"versionada": true`, los documentos de esa obra no salen de los archivos: viven en un registro donde solo se agrega. Las demás obras siguen igual. El porqué está en [la arquitectura del pronóstico](../../docs/arquitectura-pronostico.md).

- `BUNKER_VERSIONES`: ruta del registro en SQLite. Sin ella, estas rutas responden 503.
- `GET /v1/tema`: el agente recibe el documento vigente de su tema. `GET /v1/costos`: solo caja, el presupuesto y los costos reales.
- `GET /v1/vigentes`, `POST /v1/versiones`, `POST /v1/versiones/lote` (todas o ninguna), `POST /v1/versiones/{id}/decision`: solo el supervisor. La decisión pide además la llave de una persona, en `BUNKER_LLAVES_PERSONA`.
- `GET /v1/versiones`, `GET` y `POST /v1/historico`: solo el histórico.
- `app/versiones.py` guarda metadatos, estado y huella. `app/almacen.py` guarda archivos por huella: lo leído, siempre en una carpeta local; los originales, en esa carpeta o en Google Drive.
- `GET /v1/entrada` y `POST /v1/entrada/{id}/original`: solo el supervisor. Los archivos nuevos de la carpeta de entrada, y la copia de uno al almacén de originales.
- `constructora-versiones` es la empresa inventada de este caso, con un RUT de mentira.

### La carpeta de entrada
Los archivos pueden ir sueltos en `<empresa>/<obra>/entrada` o en una de estas cinco carpetas. Vale igual en Google Drive y en la carpeta local.

| Carpeta | Documentos que entran |
|---|---|
| `1-contratos` | contrato, anexo, configuración (los supuestos de la obra), respaldo |
| `2-pagos-y-caja` | flujo de caja, presupuesto, respaldo |
| `3-materiales` | respaldo |
| `4-programa` | Gantt, respaldo |
| `5-por-clasificar` | ninguno: espera a que una persona lo mueva |

- Solo esos nombres exactos y un nivel. Otra carpeta no se mira, y se avisa cuál es.
- La carpeta es una pista. Si lo leído es de otro tipo, queda por revisar y dice por qué. `datos` lo exige al guardar.
- El original anota su `carpeta`. Moverlo o copiarlo a otra con el mismo contenido no lo trae de nuevo, salvo que estuviera esperando por la carpeta.
- Mismo nombre y distinto contenido en dos carpetas: los dos esperan hasta que una persona deje uno.

Las reglas están en `app/carpetas.py`.

### Originales en Google Drive
Sin configurar nada, se usa una carpeta local junto al registro (`<registro>.archivos/<empresa>/<obra>/`). Las pruebas no necesitan llaves ni red. Para usar Drive:

| Variable | Qué es |
|---|---|
| `BUNKER_DRIVE_LLAVE` | Ruta al archivo de la cuenta de servicio. Va fuera del repositorio |
| `BUNKER_DRIVE_UNIDAD` | Id de la unidad compartida |
| `BUNKER_DRIVE_CARPETA` | Id de la carpeta base. `python backend/preparar_drive.py` la crea y lo muestra |
| `BUNKER_DRIVE_MAX_MB` | Tamaño máximo por archivo. 10 si no se dice |

Las tres primeras van juntas: si falta una, `datos` no enciende y dice cuál. Solo `datos` recibe estas variables. La prueba contra Google está aparte, en `backend/tests/test_drive_real.py`.
