# Riesgos y caja (T4)

Cinco riesgos y cómo cada uno mueve la caja, con reglas que se pueden revisar. No usa IA.

Sirve para tres roles: constructora, contratista e inmobiliaria. Cada riesgo es una variable con **valor supuesto, valor actual y efecto en la caja por mes**.

- `riesgos.json`: los 5 riesgos, con dato, señal temprana, probabilidad y tres niveles, y qué mueve cada uno según el rol. **Todo es supuesto, sin validar con mentores.**
- `riesgos.py`: `evaluar_variables(proyecto, variables)` aplica los riesgos a los movimientos y entrega el efecto por mes, la primera semana sin caja, el peor saldo y el saldo final.
- `test_riesgos.py`: pruebas, con resultados calculados a mano.

```
python3 motor/riesgos.py
python3 -m unittest discover -s motor
```

## Decisiones
- Lo ya ocurrido no cambia: los riesgos solo mueven lo que viene.
- Constructora y contratista: venta lenta y pago atrasado atrasan el mismo cobro, así que se toma el mayor, no la suma.
- Inmobiliaria: vender más lento estira en el tiempo las ventas que faltan.
- Si una variable va mejor que lo supuesto, el riesgo es 0: no se cuenta como ganancia.
- Que la venta lenta atrase el pago a la constructora es una hipótesis del equipo.

## Límites
- No calcula TIR ni ROI, ni varía precio de venta o tasa.
- El crédito no se mueve. Por eso, a la inmobiliaria un atraso de obra le sale mejor de lo real: recibe la multa y no paga más intereses.
- Un mes son 4 semanas.
- No incluye IVA, intereses ni mano de obra improductiva durante un atraso.
- Los proyectos de prueba son inventados. El de la constructora ya queda sin caja en la semana 42 en su caso base.
