# API y motor de caja (T5)

Un motor común para inmobiliaria, constructora o contratista: partidas por mes, con lo original, lo proyectado y lo real.
Todo se escribió durante el evento. **Los datos de ejemplo son inventados**; la obra oficial es la de T3.

- Cómo levantarla: [docs/instalacion.md](../docs/instalacion.md). Queda en http://127.0.0.1:19005 y se prueba desde el navegador en `/docs` (con el ingreso con clave activo, esa página no está).
- Proyectos de ejemplo: `edificio-inmobiliaria` y `edificio-constructora`, el mismo edificio visto por cada una.

| Consulta | Entrega |
|---|---|
| `GET /proyectos` | Lista de proyectos |
| `GET /proyectos/{id}` | Datos, supuestos y partidas por mes |
| `GET /proyectos/{id}/caja` | Saldo por mes, primer mes sin caja, TIR y ROI |
| `GET /proyectos/{id}/alertas` | Falta de caja y supuestos que cambiaron |
| `POST /proyectos/{id}/diagnostico` | Cuándo falta caja, cuánto y por qué, según los riesgos de hoy (`motor/falta_caja.py`). No guarda |
| `GET /proyectos/{id}/escenarios` | Caja normal, mala y muy mala, y cuánto pesa cada riesgo. Son supuestos |
| `POST /proyectos/{id}/cierre/simular` | Cierre del mes siguiente: cambios, preguntas, antes y después. **No guarda** |
| `POST /proyectos/{id}/cierre` | Igual, pero lo deja **pendiente** de aprobación. La proyección no cambia. Pide `mes`: si otra persona ya lo cerró, responde 409 |
| `POST /cierres/{aviso}/decidir` | Aprueba, edita o rechaza. Al aprobar o editar, guarda el mes y el Vigía revisa la obra de nuevo |
| `GET /proyectos/{id}/cierres` | Historial: qué se propuso, quién decidió, cuándo y por qué |
| `POST /proyectos/{id}/ventas/simular` | Antes y después de cambiar `precio_pct`, `velocidad_pct` y `tasa_puntos` |
| `GET /proyectos/{id}/ventas/precios` | Tabla: tres precios abajo, el actual y tres arriba |
| `GET /proyectos/{id}/ventas/necesaria?baja_precio_pct=5` | Cuánto más rápido hay que vender para que la rebaja convenga |
| `GET /proyectos/{id}/ventas/semaforo?umbral_tir=12` | Verde, amarillo o rojo, con sus motivos |
| `GET /proyectos/{id}/mercado` | Dólar, cobre y tasa: valor de la planificación y de hoy, con fuente y fecha, y la caja antes y después. **No guarda** |
| `POST /proyectos/{id}/mercado` | Igual, pero lo deja **pendiente** de aprobación. `variables` elige cuáles |
| `POST /mercado/{aviso}/decidir` | Aprueba o rechaza. Solo al aprobar cambian los supuestos y la caja |
| `GET /planillas/plantilla` | Plantilla de Excel para cargar una obra |
| `GET /proyectos/{id}/planilla` | La obra en ese mismo formato |
| `POST /planillas/revisar` | Qué entendió, qué celda corregir y cómo queda la caja. El archivo va como cuerpo. **No guarda** |
| `POST /planillas?persona=` | Crea la obra. 422 con los errores, 409 si ya existe |
| `GET /acciones?proyecto=&resultado=&limite=` | Registro de acciones, de la más nueva a la más antigua |
| `GET /estado` | Cómo se entra: `demostracion`, `login`, `activos` (llaves) o `error`. No necesita llave ni sesión |

Las rutas de ventas son solo para proyectos de inmobiliaria (si no, 422) y no guardan nada. Cada respuesta trae sus supuestos o reglas.

```bash
curl -X POST http://127.0.0.1:19005/proyectos/edificio-inmobiliaria/cierre/simular \
  -H 'content-type: application/json' \
  -d '{"reales":{"construccion":455,"publicidad":18,"administracion":15,"intereses":28,"pies":45,"credito":367.36},
       "decisiones":{"pies":"quitar"}}'

curl -X POST http://127.0.0.1:19005/proyectos/edificio-constructora/diagnostico \
  -H 'content-type: application/json' \
  -d '{"variables":{"pago_atrasado":{"supuesto":28,"actual":56},"alza_costos":{"supuesto":100,"actual":108}}}'
```
Variables del diagnóstico: los `id` de `motor/riesgos.json`. Un valor que no se puede calcular responde 422.

## Cargar una obra desde Excel
`planilla.py`, sin IA. Tres hojas: «Obra», «Proyectado» y «Real».
- Una celda vacía es un error con su hoja y su celda, nunca un cero. Con un solo error no se crea nada.
- Solo crea: no reemplaza una obra que existe. Con llaves activas, exige rol `aprueba` y acceso a todas las obras (`*`).
- La obra parte sin supuestos de mercado ni cobros anotados. Solo lee `.xlsx`, hasta 2 MB, 300 partidas y 120 meses.

```bash
curl -o obra.xlsx http://127.0.0.1:19005/planillas/plantilla
curl --data-binary @obra.xlsx http://127.0.0.1:19005/planillas/revisar
```

## Reglas del cierre
Si falta el dato real de una partida con monto en el mes, es un error: no se toma como cero.

| Desvío | Opciones | Por defecto |
|---|---|---|
| Menos de lo proyectado | `redistribuir` en los meses que quedan, pasar al mes `siguiente`, o `quitar` (no va a ocurrir) | `redistribuir` |
| Más de lo proyectado | `sumar` al total, o `descontar` de lo que queda | Gasto: `sumar`. Ingreso: `descontar` |

`preguntar: true` marca los desvíos de 5 % y 5 millones o más: ahí decide una persona. Ese umbral es un supuesto nuestro.

## Aprobación
`{"estado": "aprobado|editado|rechazado", "persona": "...", "motivo": "...", "decisiones": {"pies": "quitar"}}`

- `decisiones` va solo al editar. Rechazar exige un motivo y no cambia nada.
- Cada propuesta guarda los montos reales, las cifras del motor y los supuestos con su fuente y fecha.
- Si la proyección cambió después de proponer, responde 409 y hay que proponer de nuevo: nadie aprueba cifras que no vio.
- Una propuesta nueva reemplaza a la pendiente. La planilla original se conserva siempre.

## Dólar, cobre y tasa al día
`mercado.py` lee el Banco Central y mindicador.cl, revisa cada dato con `riesgo/curar.py`, calcula el efecto con `motor/macro.py` y **propone**. La caja cambia solo si una persona aprueba.

- **Un dato dudoso no mueve nada**, ni pidiéndolo por su nombre: fuera de rango, con un salto anormal, distinto en la segunda fuente, con más de 4 días o sin respuesta. La respuesta trae el motivo.
- El dólar, el cobre y la tasa se leen en el Banco Central y se comparan con mindicador.cl. Esa página republica los mismos datos: sirve de respaldo, no como segunda opinión.
- Lo aprobado queda como nuevo supuesto: repetirlo no suma la misma alza dos veces. Los meses cerrados y la planilla original no cambian.
- Si la caja cambió después de proponer, responde 409.
- Solo mira lo que la obra trae entre sus supuestos. Una obra cargada desde Excel parte sin ellos.
- **La UF no se actualiza por aquí:** la proyección ya supone cuánto subirá, y se contaría dos veces.
- Cuánto pesa cada variable en cada costo es un supuesto nuestro, por validar con mentores.
- Si se aprueba un valor nuevo, un consejo calculado antes ya no se puede aprobar: hay que pedir otro.
- **Nadie lo corre todos los días.** El Vigía no usa estas lecturas: sus avisos siguen con `valor_hoy`. Alguien tiene que pedir la revisión.
- Para conectarlo falta que la revisión de las 7:00 llame a `proponer` cuando el cambio importe en la caja, que el aviso se pueda aprobar en la pantalla y decidir desde qué monto avisar.

## Entrar con correo y clave, y empresas
Con `BUNKER_LOGIN=1` en la API y en los agentes, cada persona entra con su correo y su clave y alcanza **solo las obras de su empresa**. No rigen las llaves ni el modo demostración: sin sesión, todo responde 401, salvo `GET /estado` y las rutas para entrar y salir.

| Ruta | Qué hace |
|---|---|
| `POST /sesion` `{correo, clave}` | Entra. Responde `{persona, rol, empresa: {id, nombre}, proyectos}` y deja la cookie. 401 si no calza, 429 tras 5 fallas en 5 minutos |
| `GET /sesion` | Quién está adentro, o 401 |
| `POST /sesion/salir` | Cierra la sesión en el servidor |

```bash
python sesiones.py empresa constructora-a "Constructora A"
python sesiones.py usuario ana@ejemplo.invalid "Ana" aprueba constructora-a   # pide la clave sin mostrarla
python sesiones.py obra edificio-t3-constructora constructora-a
```
- **Lo decide el servidor en cada pedido,** con la base: cambiar un rol o mover una obra rige al instante. Nada de lo que mande el navegador (persona, rol, llave) lo cambia.
- **Una obra ajena y una que no existe responden lo mismo** (403), y un aviso ajeno también. El registro de acciones muestra lo que hizo la propia empresa.
- **La clave** se guarda con scrypt y sal. **La sesión** dura 8 horas; la cookie `bunker_sesion` es HttpOnly y SameSite=Strict, y la base guarda solo el hash de su token. Cambiar la clave cierra las sesiones.
- **Una obra cargada por planilla** queda en la empresa de quien la carga. Su id parte con la empresa, así dos empresas pueden usar el mismo nombre.
- **La API llama al Vigía** con la sesión de quien aprobó: no hay una llave maestra.
- **Límites:** el bloqueo es por correo, así que alguien puede bloquear 5 minutos a otra persona. La cookie viaja por http, salvo con `BUNKER_HTTPS=1`: fuera de una red privada hace falta https. No hay recuperación de clave ni segundo factor. Los servicios deben escuchar solo en `127.0.0.1`, detrás del reenvío que revisa el origen. El aislamiento está en el código de la API y los agentes; la base no lo exige por sí sola.
- El código está en `sesiones.py` y `permisos.py`; las pruebas, en `test_sesiones.py`.

## Permisos
**Por defecto no se piden llaves** (modo demostración): `persona` viene en el pedido y no se verifica. Lo dicen `GET /estado` y el registro de arranque.

Para activarlos, define `BUNKER_LLAVES` con la ruta de un archivo **fuera del repo**, la misma en la API y en los agentes. Cada persona manda su llave en el encabezado `X-Bunker-Llave`.

| Rol | Puede |
|---|---|
| `ve` | Consultar y simular en sus proyectos, y leer su registro de acciones |
| `propone` | Además: proponer un cierre o una actualización de mercado, pedir un consejo y pedir una revisión del Vigía |
| `aprueba` | Además: decidir cierres, actualizaciones de mercado y avisos, y anotar la respuesta de la contraparte, que cambia la caja |

```bash
export BUNKER_LLAVES=~/.bunker-llaves.json
python permisos.py crear "Ana" aprueba edificio-t3-constructora edificio-t3-contratista   # '*' = todos
curl -H "X-Bunker-Llave: $LLAVE" http://127.0.0.1:19005/proyectos
```
Desde la pantalla: `fetch(url, {headers: {'content-type': 'application/json', 'X-Bunker-Llave': llave}})`, en **todas** las llamadas a la API y a los agentes, también las `GET`. La llave la escribe la persona: no va en el código.

- El comando muestra la llave una sola vez; el archivo guarda solo su hash. Repetirlo para la misma persona reemplaza su llave. Para quitarla, borra su entrada. Rige al instante, sin reiniciar.
- **Entre empresas:** cada llave lleva solo las obras de su empresa. Para que la constructora vea el efecto en su contratista, quien administra el servidor agrega esa obra a su llave: se crea de nuevo con las dos, y la anterior deja de servir. Antes, el contratista debe autorizarlo por escrito: Bunker no guarda ese permiso.
- **Para quitarlo,** crea otra vez la llave solo con su obra. Los consejos ya hechos también ocultan esa caja al instante, pero no lo que alguien copió o bajó antes. Los casos y cobros que ya nombraban a ese contratista lo siguen usando en el cálculo: para cortarlo, pide un consejo nuevo y anota el cobro sin él.
- El nombre identifica la llave: dos personas con el mismo nombre se reemplazan. Usa nombre y apellido o empresa.
- La persona que queda registrada sale de la llave. Si el pedido trae `persona`, se ignora.
- Responde 401 sin llave o con una que no existe, y 403 si el rol o el proyecto no alcanzan.
- **Falla cerrado:** si la variable está definida y el archivo falta o está malo, todo responde 503, salvo `GET /estado`.
- No piden llave `GET /estado` ni la documentación (`/docs`, `/redoc` y `/openapi.json`): muestran el código, no datos.
- Tras aprobar, la API llama al Vigía con la llave de quien aprobó. Así no existe una llave maestra entre servicios.
- El código está en `permisos.py` y lo usan los dos servicios.

**Dos personas, si la empresa lo pide.** Con login o llaves y `BUNKER_DOS_PERSONAS=1` en los dos servicios, nadie aprueba lo suyo: responde 403 y queda en el registro.
- En un cierre, lo suyo es lo que propuso. En un consejo, el que pidió, o el que se abrió al anotar un cobro o un correo. Sigue siendo suyo si la contraparte no acepta y el agente propone otra opción.
- Rechazar lo propio siempre se puede. Lo que el agente detectó solo lo aprueba cualquiera con ese rol.
- Parte apagado: en una empresa chica puede haber una sola persona que aprueba. No rige en modo demostración, porque ahí el nombre no se verifica.

## Registro de acciones
La tabla `bunker.acciones` guarda quién, qué, sobre qué proyecto, cuándo y el resultado: `hecho`, `fallido` (se permitió, pero no resultó) o `negado`. `verificada` dice si la persona salió de una llave o de una sesión.

- Anota lo que cambia el estado y todo intento negado. No anota las consultas permitidas.
- Tampoco anota un pedido con llave válida y formato inválido (un texto donde va un monto, por ejemplo): responde 422 antes de intentar la acción. Si lo que falla es una regla, sí queda como `fallido`.
- Un pedido sin llave, o con una que no existe, queda sin proyecto y con la ruta en el detalle: así no tapa las acciones de una obra. `?resultado=hecho` las separa en la vista de quien alcanza todos los proyectos.
- Solo se agrega: la base rechaza cambiar, borrar o vaciar. Protege de errores, no de quien administra la base.
- Recargar una obra o reiniciar la demo no lo borra.
- Se escribe después de la acción. Si esa escritura falla, la acción vale y la fila queda en el registro del servicio.

## El Vigía después del cierre
Al aprobar o editar, la API guarda el cierre y recién entonces llama a `POST /proyectos/{id}/vigia` del servicio de agentes. La respuesta trae `vigia`:

- `{"revision": "hecha", "resultado": ..., "aviso": ..., "cerrados": [...]}`: avisos al día. `cerrados` son los que ya no corresponden, por ejemplo porque ya no falta caja.
- `{"revision": "pendiente", "mensaje": ...}`: el servicio no respondió en 20 segundos o falló. **El cierre quedó guardado igual.** El Vigía lo revisa a las 7:00, o antes con esa misma ruta.
- `null`: se rechazó y la proyección no cambió.

Por qué así: una sola llamada, sin cola ni tabla nueva. La API no carga LangGraph ni el modelo, y la revisión diaria ya sirve de reintento. Repetirla no duplica avisos.

`BUNKER_AGENTES_URL` indica dónde está el servicio (por defecto, la misma dirección de la API, puerto 19007). Si usas otra base con `BUNKER_DB`, defínela también: sin ella la revisión queda pendiente, para no tocar los avisos reales.

## Límites
- Montos en millones de pesos, sin IVA ni conversión de UF.
- TIR sin crédito ni aportes de socios, pero con gastos financieros. Con más de un cambio de signo (por ejemplo, IVA al final) se calcula si lo acumulado pasa de negativo a positivo una sola vez (criterio de Norstrom). Si no, es `null`: no existe o no se puede asegurar que sea única.
- En la constructora la TIR sale muy alta porque casi no invierte capital propio: mirar caja y ROI.
- `valor_hoy` de los supuestos es una copia del 18-12-2026. Solo cambia al aprobar una actualización de mercado, que aún no tiene pantalla.
- Las llaves no vencen y no hay límite de intentos. Viajan por HTTP, sin cifrar: fuera del mismo computador hace falta una red privada cifrada o HTTPS.
- Quien aprueba también puede proponer. Sin `BUNKER_DOS_PERSONAS` puede aprobar lo suyo, y el registro lo muestra. Con ella, una persona con dos llaves a nombres distintos igual podría: hay que entregar una por persona.

## Para el equipo
- Pruebas: `cd api && python -m unittest` (necesita Postgres; borra su proyecto de prueba). `test_punta_a_punta.py` levanta el servicio de agentes en un puerto libre, sin modelo, y lo apaga. Las pruebas dejan filas `prueba-...` en el registro de acciones, porque no se pueden borrar: usa una base aparte con `BUNKER_DB`
- **Reiniciar la demo antes de cada ensayo:** `python datos.py --demo`. Deja como al inicio la proyección, los supuestos, los avisos y los casos del Consejero de `edificio-t3-constructora` y `edificio-t3-contratista`. No toca las demás obras.
- Recargar el ejemplo: `python datos.py` (solo reemplaza los proyectos de `ejemplo.json`, que sale de `generar_ejemplo.py`). Borra los avisos y cierres de esos proyectos.
- Tablas: esquema `bunker`. Los `tipo` de la constructora son los mismos de `motor/riesgos.py`.
- Las tablas que falten se crean solas al partir la API o los agentes.
- El navegador solo puede llamar a la API desde una página servida en su misma dirección, o en `localhost`.
