# agente-contratos

Compara cada estado de pago con lo que dice el contrato. El servicio no usa IA.

- **Lee** (`contratos.json`): condiciones del contrato, con página, frase y cargo de quien confirmó; y estados de pago con fecha, monto, retención y pago.
- **Entrega:**
  - `contratos/<estado de pago>/vencido`: pasó el plazo y falta plata por pagar. Impacto: lo que falta. Sin efecto en la caja, porque la proyección ya trae el cobro.
  - `contratos/<estado de pago>/retencion`: retuvieron más que lo pactado. Impacto: la diferencia. Baja la caja solo si el estado de pago sigue por pagar; si ya se pagó, la caja real ya lo trae.
  - `contratos/<condición>/sin_confirmar`: nadie la ha confirmado. No se usa para calcular.
- **Respaldo:** cartola, carátula, factura, liquidación del mandante y acta de adjudicación. Son la segunda fuente del supervisor.
- **Decide:** administrador de contrato.

## Leer el PDF
Es un paso aparte, con `agentes/contrato.py`: la IA local ubica la frase, el código comprueba la cifra y una persona confirma, corrige o descarta. `app/lectura.py` solo pasa ese resultado a la forma de `contratos.json`. Una instrucción escrita en el contrato es un dato: la frase no entra en los avisos.

```bash
cd backend/agente-contratos
PYTHONPATH=../bunker-shared python -m app.lectura ../../agentes/ejemplos/contrato-ejemplo.pdf
```
Muestra las condiciones sin confirmar. No guarda nada.

## Límites
- El plazo se cuenta en días corridos desde que se presenta el estado de pago. Si el contrato dice días hábiles o desde la aprobación, el lector lo marca con una duda y la persona ajusta el dato.
- Falta la pantalla para confirmar y guardar las condiciones: hoy se escriben en `contratos.json`.
- La retención de más entra como un costo del mes siguiente. No se proyecta su devolución al final de la obra.
- No revisa todavía multas ni la devolución del anticipo.
- Una diferencia de hasta $1.000 se toma como redondeo. Es un supuesto.
