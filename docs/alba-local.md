# Alba en consola para el ensayo

Desde la raíz de este repositorio, con Python del equipo. Cada sesión de Codex puede ejecutar el mismo comando. Usa identificadores de sesión distintos para ensayos independientes. Solo se usa la constructora ficticia. No hay que conectar un correo, un modelo ni un servicio remoto.

```bash
~/venv/bin/python backend/alba_local.py --sesion ensayo 'Si me pagan a 75 días, paramos 10 días y gasto 8 millones extra, ¿qué hago?'
~/venv/bin/python backend/alba_local.py --sesion ensayo '¿Y si paramos 3 semanas?'
~/venv/bin/python backend/alba_local.py --sesion ensayo '¿Y si me pagan a 90 días?'
~/venv/bin/python backend/alba_local.py --sesion ensayo 'Volvamos a la base'
~/venv/bin/python backend/alba_local.py --sesion ensayo 'Recupera el último escenario'
```

Con `--json` se devuelven también las series, los supuestos y los hallazgos. Sin pregunta, lee de la entrada estándar una línea por pregunta. Las obras disponibles mediante `--obra` son `edificio`, `edificio-norte` y `mall-poniente`. La simulación se guarda por sesión y obra bajo `~/.local/state/bunker-ensayo/`. Los datos oficiales de la obra no cambian. La consola de consulta no permite tomar decisiones por otra persona.

Para revisar las tres obras periódicamente desde otra terminal, usa `~/venv/bin/python backend/alba_local.py --sesion ensayo --vigilar 300`. Detén la revisión con Ctrl+C. El plazo comienza cuando termina la revisión anterior. Solo hay avisos locales. Las bases del ensayo son independientes del servicio web.

El orquestador y el supervisor usan las mismas reglas y motores que la demo. Esta vía no prueba HTTP, el modelo generativo ni las credenciales del servidor. El sistema operativo separa directorios por usuario, pero en el servidor del equipo la cuenta se comparte. No cargar antecedentes de empresas reales.

## Petróleo y acero en la consola local

En una misma sesión prueba «Petróleo a 120», «¿Y si me baja el acero un 17%?» y «¿Y si el 50% del acero está a precio fijo?». Para cambiar la referencia usa «Brent de 90 a 120». Para limpiar los supuestos usa «Volvamos a la base».

Caja copia los egresos posteriores al corte. El efecto en cada partida es el monto pendiente multiplicado por la fracción sin precio fijo y por la variación del insumo multiplicada por el traspaso. Un precio directo del acero prevalece sobre un traspaso indirecto en esa partida. El presupuesto abarca todos los meses pendientes y la caja muestra seis meses. No se recalculan impuestos, contratos ni efectos de una guerra sin un cambio cuantificado.

| Variable | Partida | Traspaso inicial |
| --- | --- | --- |
| Brent en USD/barril | Hormigón | 10 % |
| Brent en USD/barril | Terminaciones | 5 % |
| Cambio directo del precio local del acero | Acero | 100 % |

La referencia de 95,66 USD del 30 de noviembre de 2026 procede del ejemplo en `riesgo/indicadores.json`. Los traspasos indirectos de `modelo/parametros.py` son hipótesis. Las viviendas y el mall comparten un presupuesto ficticio y estos coeficientes. Cambia el control que se recomienda según el tipo. Para diferenciar contratos, en `caja.json` bajo `datos` se puede definir, por ejemplo,

```json
{"sensibilidad":{"brent_base":100,"partidas":{"materiales__hormigon_out":{"petroleo":0.2,"fijo_pct":25}}}}
```

El ejemplo de configuración es sintético. Sin datos de cobertura, se supone 0 % fijo. Para un tipo nuevo se requiere definir `sensibilidad.rubros` con los nombres de las partidas que siguen el patrón `materiales__<rubro>_out` y sus coeficientes. Si falta toda la exposición de una variable solicitada se rechaza el total. El sistema no conoce la porción contratada por sí solo.
