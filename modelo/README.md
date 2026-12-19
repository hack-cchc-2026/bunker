# Edificio ficticio: caja de todos los actores (T3 y T8)

**Cifra de la demo:** si la inmobiliaria pasa a pagar a 75 días, a la constructora le faltan $315 millones en marzo de 2027 y queda bajo cero desde enero. Supone que no traspasa el atraso y que la factura de diciembre también se paga tarde. `test_cifra_de_la_demo` la protege.

Cambias un parámetro y se recalcula la caja de 2027 de la inmobiliaria, la constructora y el contratista eléctrico. Todo se escribió en el evento. **El edificio es inventado y los supuestos no están validados con mentores.**

```
cd modelo
python3 edificio.py                   # escenarios y sensibilidad
python3 -m unittest                   # pruebas
~/venv/bin/python exportar.py         # planilla, JSON para la API y lista de variables
```

- `parametros.py`: los parámetros (plan de marzo y hoy), los escenarios y los pesos. **Se edita aquí.**
- `edificio.py`: parámetros → libro de pagos entre actores → caja de cada uno.
- Salidas: `datos/edificio.xlsx`, `datos/edificio-api.json` y `docs/lista-de-variables.md`.

## Reglas
- Los escenarios cambian las variables desde enero de 2027. Lo ocurrido no se toca.
- **Rojo:** falta caja. **Amarillo:** el peor mes no cubre un mes de gastos, o la deuda de la inmobiliaria supera su caja a diciembre. **Verde:** el resto. Es la caja antes de usar líneas de crédito o factoring.
- Desde hoy los materiales suben igual que la inflación, salvo que el escenario diga otra cosa.

## Límites
- Si a la inmobiliaria le falta caja, el modelo no atrasa solo los pagos a la constructora: eso se prueba con `dias_pago`.
- Los pesos (cuánto del dólar llega al acero, etc.) son supuestos. No hay probabilidades todavía.
- La venta lenta, que Mauricio dejó apagada en sus escenarios, aquí sí entra.
- El cable es un parámetro propio (`e_cables`, `a_cables`, `g_cables`) y se puede comprar por anticipado (`acopio_cables`).
- Los otros subcontratos van en UF y sin detalle. El contrato eléctrico va en pesos, sin reajuste.
- No modela impuesto a la renta, seguros, adicionales ni la exención de IVA a viviendas, que no aplicaría a un edificio sin recepción.
