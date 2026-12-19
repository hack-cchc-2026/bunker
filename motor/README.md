# Riesgos y caja (T4)

Cinco riesgos y cómo cada uno mueve la caja, con reglas que se pueden revisar. No usa IA.

**Estado:** versión para una constructora a suma alzada. Si el equipo confirma el caso de la inmobiliaria, hay que adaptarla: ahí la venta lenta mueve los ingresos por ventas y se agregan precio, tasa, TIR y ROI.

- `riesgos.json`: los 5 riesgos, con dato, señal temprana, probabilidad y tres niveles. **Todo es supuesto, sin validar con mentores.**
- `riesgos.py`: aplica los riesgos a los movimientos de una obra y calcula la primera semana sin caja, el peor saldo y el saldo final.
- `test_riesgos.py`: pruebas, con resultados calculados a mano.

```
python3 motor/riesgos.py
python3 -m unittest discover -s motor
```

## Decisiones
- Lo ya ocurrido no cambia: los riesgos solo mueven lo que viene.
- Venta lenta y pago atrasado atrasan el mismo cobro: se toma el mayor, no la suma.
- Que la venta lenta atrase el pago a la constructora es una hipótesis del equipo.

## Límites
- No incluye IVA, intereses ni mano de obra improductiva durante un atraso.
- La obra de prueba es inventada y ya queda sin caja en la semana 42 en su caso base.
