# agente-contratos

Compara cada estado de pago con lo que dice el contrato. El servicio no usa IA.

- **Lee** (`contratos.json`): condiciones del contrato, con página, frase y cargo de quien confirmó; y estados de pago con fecha, monto, retención y pago. Cada dato lleva su fecha.
- **Entrega:**
  - `contratos/<estado de pago>/vencido`: pasó el plazo y falta plata por pagar. Impacto: lo que falta. Sin efecto en la caja, porque la proyección ya trae el cobro.
  - `contratos/<estado de pago>/retencion`: retuvieron más que lo pactado. Impacto: la diferencia. Si ya se pagó, el efecto en la caja es cero: la caja real ya lo trae. Si sigue por pagar, va vacío.
  - `contratos/<condición>/sin_confirmar`: nadie la ha confirmado. No se usa para calcular y su efecto en la caja va vacío: no se sabe.
- **Respaldo:** cartola, carátula, factura, liquidación del mandante y acta de adjudicación. Son la segunda fuente del supervisor.
- **Decide:** administrador de contrato.
- **Cita el documento, si se enciende:** con `BUNKER_AGENTES_LEEN=1` al levantar, abre en `biblioteca` la sección que respalda cada condición y la agrega a la evidencia. Solo informa: no cambia ninguna cifra. Viene apagado. [Qué hace y qué no](../biblioteca/README.md#contratos-cita-su-documento).

## Leer el PDF
Es un paso aparte, con `agentes/contrato.py`: la IA local ubica la frase, el código comprueba la cifra y una persona confirma, corrige o descarta. `app/lectura.py` solo pasa ese resultado a la forma de `contratos.json`. Una instrucción escrita en el contrato es un dato: la frase va solo como cita en la evidencia, nunca en el título ni en la acción.

Distingue tres casos: la condición no aparece, aparece sin una cifra única, o no se sabe porque faltó leer una página. Una página queda por revisar si no se distingue el texto, si la IA falla o si cita algo que no está ahí. También se avisa cuando la condición sí se encontró, porque en esa página puede haber un anexo que la cambie.

```bash
cd backend/agente-contratos
PYTHONPATH=../bunker-shared python -m app.lectura ../../agentes/ejemplos/contrato-ejemplo.pdf 2026-03-02
```
La fecha es la del contrato. Muestra las condiciones sin confirmar. No guarda nada.

## Límites
- El plazo se cuenta en días corridos desde que se presenta el estado de pago. Si el contrato dice días hábiles o desde la aprobación, el lector lo marca con una duda y la persona ajusta el dato.
- Falta la pantalla para confirmar y guardar las condiciones: hoy se escriben en `contratos.json`.
- La retención de más de un cobro pendiente no se suma a la proyección. Baja la caja el día del cobro y `efecto_caja` no lleva fecha: sumarla hoy adelantaría en falso la falta de caja.
- Todas las condiciones leídas de un PDF quedan con la fecha del contrato. Si una viene de un anexo, la persona corrige esa fecha.
- Si la IA responde bien pero se salta una cláusula, no hay cómo notarlo: por eso «no aparece» también lo revisa una persona.
- Una página en blanco queda por revisar: no se distingue de una que no se pudo leer.
- No revisa todavía multas ni la devolución del anticipo.
- Una diferencia de hasta $1.000 se toma como redondeo. Es un supuesto.
