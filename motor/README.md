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

- `falta_caja.py` trabaja por mes, como las partidas. Un atraso corto no se redondea a cero: 3 semanas mueven 3/4 del monto al mes siguiente.
- El aporte de cada causa se mide por separado. No suman el total, porque los riesgos se potencian o se tapan.
- La inmobiliaria no cuenta como ingreso la multa que le cobraría a la constructora: es plata en disputa.

## Límites
- Los valores actuales de las variables se entregan a mano: ninguna fuente los lee todavía.
- No calcula TIR ni ROI, ni varía precio de venta o tasa.
- Inmobiliaria: el crédito se paga con las escrituras, así que se corre con ellas, y los intereses y la administración siguen hasta la última venta. Es un supuesto por validar con mentores: el banco podría exigir el pago antes. No se alarga la publicidad.
- A la inmobiliaria no le sube la construcción, porque el contrato es a suma alzada.
- Un mes son 4 semanas.
- No incluye IVA, intereses de constructora o contratista, ni mano de obra improductiva durante un atraso.
- Los proyectos de prueba son inventados. El de la constructora ya queda sin caja en la semana 42 en su caso base.
