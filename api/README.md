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
| `POST /proyectos/{id}/cierre/simular` | Cierre del mes siguiente: cambios, preguntas, antes y después. **No guarda** |
| `POST /proyectos/{id}/cierre` | Igual, pero lo deja **pendiente** de aprobación. La proyección no cambia |
| `POST /cierres/{aviso}/decidir` | Aprueba, edita o rechaza. Al aprobar o editar, guarda el mes |
| `GET /proyectos/{id}/cierres` | Historial: qué se propuso, quién decidió, cuándo y por qué |

```bash
curl -X POST http://100.65.253.46:19005/proyectos/edificio-inmobiliaria/cierre/simular \
  -H 'content-type: application/json' \
  -d '{"reales":{"construccion":455,"publicidad":18,"administracion":15,"intereses":28,"pies":45,"credito":367.36},
       "decisiones":{"pies":"quitar"}}'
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

## Límites
- Montos en millones de pesos, sin IVA ni conversión de UF.
- TIR sin crédito ni aportes de socios, pero con gastos financieros. Es `null` si no existe o no es única.
- En la constructora la TIR sale muy alta porque casi no invierte capital propio: mirar caja y ROI.
- `valor_hoy` de los supuestos es una copia del 18-12-2026, todavía no se actualiza sola.
- Actualizar un supuesto aún no recalcula las partidas. `persona` no se verifica: los permisos son T25.

## Para el equipo
- Pruebas: `cd api && python -m unittest` (necesita Postgres; borra su proyecto de prueba)
- Recargar el ejemplo: `python datos.py` (solo reemplaza los proyectos de `ejemplo.json`, que sale de `generar_ejemplo.py`). Borra los avisos y cierres de esos proyectos.
- Tablas: `psql hackcchc`, esquema `bunker`. Los `tipo` de la constructora son los mismos de `motor/riesgos.py`.
- Servicio: `systemctl --user restart hack-api`; registro: `journalctl --user -u hack-api`.
