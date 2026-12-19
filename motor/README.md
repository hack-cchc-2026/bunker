# Riesgos y caja (T4, T9 y T14)

Cinco riesgos y cómo cada uno mueve la caja, con reglas que se pueden revisar. No usa IA.

Sirve para tres roles: constructora, contratista e inmobiliaria. Cada riesgo es una variable con **valor supuesto, valor actual y efecto en la caja por mes**.

- `riesgos.json`: los 5 riesgos, con dato, señal temprana, probabilidad y tres niveles, y qué mueve cada uno según el rol. **Todo es supuesto, sin validar con mentores.**
- `riesgos.py`: `evaluar_variables(proyecto, variables)` aplica los riesgos a los movimientos y entrega el efecto por mes, la primera semana sin caja, el peor saldo y el saldo final.
- `falta_caja.py`: `diagnostico(proyecto, variables)` une los riesgos con el motor de `api/cierre.py` y responde cuándo falta caja, cuánto y por qué. Recibe el proyecto en el formato de la API y no lo modifica.
- En el mismo archivo, `escenarios(proyecto)` compara caja normal, mala y muy mala con atraso de pago, alza de costos y atraso de obra.
- `test_*.py`: pruebas, varias con resultados calculados a mano.

```
python3 motor/riesgos.py
python3 motor/falta_caja.py
python3 -m unittest discover -s motor
```

## Decisiones
- **Las ventas quedan fuera** de los ejemplos y escenarios. El cálculo de venta lenta sigue en el código, apagado con `"activo": false` en `riesgos.json`.
- Lo ya ocurrido no cambia: los riesgos solo mueven lo que viene.
- Constructora y contratista: venta lenta y pago atrasado atrasan el mismo cobro, así que se toma el mayor, no la suma.
- Inmobiliaria: vender más lento estira en el tiempo las ventas que faltan.
- Si una variable va mejor que lo supuesto, el riesgo es 0: no se cuenta como ganancia.
- Que la venta lenta atrase el pago a la constructora es una hipótesis del equipo.

- Un mes cerrado nunca cambia. Si la obra ya venció, la multa y los gastos extra se cuentan desde hoy.
- Los días de atraso se convierten a meses: 30 días son un mes completo.
- `falta_caja.py` trabaja por mes, como las partidas. Un atraso corto no se redondea a cero: 3 semanas mueven 3/4 del monto al mes siguiente.
- El aporte de cada causa se mide por separado. No suman el total, porque los riesgos se potencian o se tapan.
- La inmobiliaria no cuenta como ingreso la multa que le cobraría a la constructora: es plata en disputa.

## Límites
- Los valores actuales de los cinco riesgos se entregan a mano. Los de la economía se leen solos (ver abajo).
- No calcula TIR ni ROI, ni varía precio de venta o tasa.
- Inmobiliaria: el crédito se paga con las escrituras, así que se corre con ellas, y los intereses y la administración siguen hasta la última venta. Es un supuesto por validar con mentores: el banco podría exigir el pago antes. No se alarga la publicidad.
- A la inmobiliaria no le sube la construcción, porque el contrato es a suma alzada.
- Un mes son 4 semanas.
- No incluye IVA, intereses de constructora o contratista, ni mano de obra improductiva durante un atraso.
- Los proyectos de prueba son inventados. El de la constructora ya queda sin caja en la semana 42 en su caso base.

## Reajuste por la economía (`macro.py`)
Compara los valores con que se planificó con los de hoy, recalcula los meses que faltan y **propone**: una persona elige qué actualizar (`aceptadas`). No guarda nada.

| Variable | Qué mueve | Dato |
|---|---|---|
| Dólar | Materiales y subcontratos | Diario, real |
| UF, que sigue a la inflación | Sueldos, gastos generales y subcontratos; el cobro solo si el contrato está en UF | Diario, real |
| Cobre | Cables y cañerías | Diario, real |
| Tasa del Banco Central | Intereses del crédito de la obra | Diario, real |

- `reajuste(proyecto, leer_hoy(), aceptadas=["dolar"], contrato_en_uf=False)`: efecto de cada variable, antes y después, y la pregunta para la persona.
- Lo aceptado queda como nuevo supuesto del proyecto devuelto: aprobar dos veces no suma dos veces.
- `escenarios(proyecto, contrato_en_uf, hoy)`: hoy, un año malo (p90) y el peor año de 2013 a 2026. Solo cuenta las alzas que empeoran la caja; con contrato en UF, que la UF suba ayuda, así que se deja quieta.
- Los valores salen de mindicador.cl, con 3 segundos de espera y 10 minutos de memoria (1 si algo falló). Si la fuente falla o entrega algo absurdo, se usa la copia de `macro.json` y se informa su fecha.
- `bajar_historia_macro.py` repite el cálculo histórico. Descarta errores de la fuente: dos UF de unos $600 y una tasa de 0 %.

**Supuestos por validar con mentores:** cuánto pesa cada variable en cada costo (por ejemplo, 30 % de los materiales sigue al dólar) y 3 puntos de margen del banco sobre la tasa.

**Límites**
- El cambio se aplica completo desde el mes siguiente; en la práctica llega de a poco.
- El IPC no se suma aparte: ya está en la UF, y sumarlo contaría dos veces la inflación.
- No sumar con el riesgo `alza_costos`: es la misma alza vista desde las compras.
- En la inmobiliaria, la UF solo mueve gastos generales. Sus ingresos son ventas y quedan fuera, así que no se muestra el contrato en UF: saldría solo la mitad del efecto.
- La tasa no mueve a la constructora del ejemplo, porque no tiene intereses en su planilla.
- El petróleo falta: no tenemos una fuente diaria verificada. Tasa hipotecaria, desempleo, PIB e IVA actúan sobre todo a través de las ventas.

## Quién es la empresa (T68, `empresas.py`)
Busca por RUT o nombre entre 159.260 empresas de la construcción y responde **cuánto pesa la obra en sus ventas**. Si pesa mucho, hay pocas ventas de otras obras para cubrir un atraso.

- `ficha(con, rut)`: tamaño, rango de ventas, trabajadores, actividad y obras públicas.
- `buscar(con, texto)`: por RUT o por palabras del nombre.
- `peso_obra(ficha, proyecto)`: nivel `alto`, `medio`, `bajo` o `sin_dato`, con el rango completo.

**De dónde sale:** nómina pública de personas jurídicas del SII (2025) cruzada con Mercado Público. La base es **previa al evento**; este código es nuevo. No viene en el repositorio: el motor lee la tabla `empresas` de la misma base, con las columnas de `CAMPOS`. Sin ella, la API responde 503 en estas rutas y lo demás funciona igual.

**Límites**
- El SII publica un tramo de ventas, no el monto. Por eso el resultado es un rango.
- Los cortes de 25 % y 50 % son supuestos nuestros, sin validar con mentores.
- No predice quiebras ni cambia la proyección de caja. No trae deudas ni personas naturales.
- La obra lleva IVA si su planilla lo lleva; las ventas del SII, no. Con IVA, el peso sale hasta 19 % más alto.

## Prueba con otra obra (T24, `otra_obra.py`)
Dos ofertas reales por el mismo cuartel de bomberos (licitación pública), sin nombres ni número de licitación. Son planes de cobro al ofertar: **no sabemos cómo terminó la obra, así que esto no mide si el motor acierta el futuro.**

- **Cuadratura:** la diferencia con lo declarado es menor a $100.000 en un contrato de más de $810 millones. Es el redondeo del motor, que informa con un decimal de millón.
- **Lo que más pesa si nos equivocamos:** el plazo de pago. Pasar de 1 a 2 meses aumenta el déficit del escenario malo en $88 a $106 millones. Mover 10 puntos del reparto entre materiales y mano de obra casi no importa ($2 a $4 millones).
- **Supuestos nuestros:** plazo de pago, retención, caja inicial, reparto del costo directo y fecha de inicio.

## Para conectarlo
- Agrega `motor/` a `sys.path` e importa los módulos completos: `import falta_caja, macro`. Los dos tienen una función `escenarios`.
- Desde la pantalla envía el `id` y las variables aceptadas, no el proyecto entero: JSON convierte los meses en texto y el motor los necesita como números.
- Los datos malos dan `ValueError` con un mensaje claro, igual que `api/cierre.py`.
- El primer escenario se llama `normal` en `falta_caja` y `hoy` en `macro`.
- Un egreso ya pactado, como devolver una retención, no debe llevar tipo `subcontratos`: subiría con el alza de costos. Usa `retencion` con sentido `egreso`.

## Lámina del pitch
`python3 motor/grafico.py` dibuja la caja de la constructora con y sin Bunker en `docs/img/`. Ninguna cifra está escrita a mano: si cambia el motor o el edificio, `test_grafico.py` falla hasta que se vuelve a dibujar. En la presentación va el PNG. La curva con Bunker supone que la inmobiliaria acepta el acuerdo. La curva sin actuar solo mueve fechas: no cuenta intereses ni una obra detenida, así que el saldo final no prueba que la obra termine.
