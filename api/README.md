# API y motor de caja (T5)

Un motor común para inmobiliaria, constructora o contratista: partidas por mes, con lo original, lo proyectado y lo real.
Todo se escribió durante el evento. **Los datos de ejemplo son inventados**; la obra oficial es la de T3.

- API: http://100.65.253.46:19005 (solo por Tailscale). Se prueba desde el navegador en `/docs`.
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
| `POST /proyectos/{id}/cierre` | Igual, pero lo deja **pendiente** de aprobación. La proyección no cambia |
| `POST /cierres/{aviso}/decidir` | Aprueba, edita o rechaza. Al aprobar o editar, guarda el mes y el Vigía revisa la obra de nuevo |
| `GET /proyectos/{id}/cierres` | Historial: qué se propuso, quién decidió, cuándo y por qué |

```bash
curl -X POST http://100.65.253.46:19005/proyectos/edificio-inmobiliaria/cierre/simular \
  -H 'content-type: application/json' \
  -d '{"reales":{"construccion":455,"publicidad":18,"administracion":15,"intereses":28,"pies":45,"credito":367.36},
       "decisiones":{"pies":"quitar"}}'

curl -X POST http://100.65.253.46:19005/proyectos/edificio-constructora/diagnostico \
  -H 'content-type: application/json' \
  -d '{"variables":{"pago_atrasado":{"supuesto":28,"actual":56},"alza_costos":{"supuesto":100,"actual":108}}}'
```
Variables del diagnóstico: los `id` de `motor/riesgos.json`. Un valor que no se puede calcular responde 422.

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

## El Vigía después del cierre
Al aprobar o editar, la API guarda el cierre y recién entonces llama a `POST /proyectos/{id}/vigia` del servicio de agentes. La respuesta trae `vigia`:

- `{"revision": "hecha", "resultado": ..., "aviso": ..., "cerrados": [...]}`: avisos al día. `cerrados` son los que ya no corresponden, por ejemplo porque ya no falta caja.
- `{"revision": "pendiente", "mensaje": ...}`: el servicio no respondió en 20 segundos o falló. **El cierre quedó guardado igual.** El Vigía lo revisa a las 7:00, o antes con esa misma ruta.
- `null`: se rechazó y la proyección no cambió.

Por qué así: una sola llamada, sin cola ni tabla nueva. La API no carga LangGraph ni el modelo, y la revisión diaria ya sirve de reintento. Repetirla no duplica avisos.

`BUNKER_AGENTES_URL` indica dónde está el servicio (por defecto, puerto 19007). Si usas otra base con `BUNKER_DB`, defínela también: sin ella la revisión queda pendiente, para no tocar los avisos reales.

## Límites
- Montos en millones de pesos, sin IVA ni conversión de UF.
- TIR sin crédito ni aportes de socios, pero con gastos financieros. Con más de un cambio de signo (por ejemplo, IVA al final) se calcula si lo acumulado pasa de negativo a positivo una sola vez (criterio de Norstrom). Si no, es `null`: no existe o no se puede asegurar que sea única.
- En la constructora la TIR sale muy alta porque casi no invierte capital propio: mirar caja y ROI.
- `valor_hoy` de los supuestos es una copia del 18-12-2026, todavía no se actualiza sola.
- Actualizar un supuesto aún no recalcula las partidas. `persona` no se verifica: los permisos son T25.

## Para el equipo
- Pruebas: `cd api && python -m unittest` (necesita Postgres; borra su proyecto de prueba). `test_punta_a_punta.py` levanta el servicio de agentes en 127.0.0.1:19108, sin modelo, y lo apaga
- **Reiniciar la demo antes de cada ensayo:** `python datos.py --demo`. Deja como al inicio la proyección, los supuestos, los avisos y los casos del Consejero de `edificio-t3-constructora` y `edificio-t3-contratista`. No toca las demás obras.
- Recargar el ejemplo: `python datos.py` (solo reemplaza los proyectos de `ejemplo.json`, que sale de `generar_ejemplo.py`). Borra los avisos y cierres de esos proyectos.
- Tablas: `psql hackcchc`, esquema `bunker`. Los `tipo` de la constructora son los mismos de `motor/riesgos.py`.
- Servicio: `systemctl --user restart hack-api`; registro: `journalctl --user -u hack-api`.
