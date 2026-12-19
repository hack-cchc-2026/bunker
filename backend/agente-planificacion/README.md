# agente-planificacion

Compara el avance real con el programado y dice cuántos días se atrasa la obra. Sin IA.

- **Lee** (`planificacion.json`): fecha, fecha en que se midió el avance, gasto general por día y, por partida: inicio, término, avance programado y real, y si es crítica.
- **Entrega:** `planificacion/<partida>/atraso`, con un rango de días corridos.
- **Respaldo:** el informe de la inspección técnica, como segunda fuente del avance.
- **Decide:** administrador de obra.

## Cómo cuenta los días
| | Qué supone | Cuenta |
|---|---|---|
| **Mínimo** | Desde hoy se avanza al ritmo programado | plazo × (programado − real) |
| **Máximo** | Se sigue igual de lento respecto del programa | plazo × (programado ÷ real − 1) |

Ejemplo: plazo de 100 días, debería llevar 40 % y lleva 32 %. Ya se perdieron **8 días**. A ese ritmo la partida toma 100 × 40 ÷ 32 = 125 días: **25 de atraso**.

- Son días corridos hasta la fecha en que se midió el avance. Una medición vieja no suma atraso. El plazo incluye el primer y el último día; el día en que parte todavía no cuenta como corrido.
- El mínimo se redondea hacia abajo y el máximo hacia arriba, con tope de 730.
- **Si la obra no entrega el avance programado,** se supone parejo: a mitad de plazo, mitad del avance. Desde el último día del plazo se usa siempre el parejo, para que cada día que pasa sume.
- **Con menos de 10 % de avance,** el ritmo todavía dice poco. El aviso dice «al menos», la confianza baja a 0,5 y el máximo se calcula como si llevara 10 %, sin bajar nunca del mínimo. El mismo aviso sale si el máximo llega al tope.

## Qué hace con la plata
- **Los días van en `efecto_caja`** y el motor calcula cuánto mueven la caja.
- `impacto_clp` es una referencia para la persona: el máximo de días por el gasto general diario. **No se suma a la caja,** porque el motor ya alarga ese gasto.
- Severidad según ese monto: crítica desde $20 millones y media desde $5 millones. Una partida crítica nunca baja de media. Sin gasto general, avisa los días y deja la plata vacía.

## Qué no avisa, o avisa distinto
- Menos de un día de atraso, una partida terminada o una que aún no parte: no avisa.
- Una partida que no es crítica: aviso bajo, sin días de obra. El título dice que el programa no la marca como crítica.
- Una obra sin partidas, una medición de más de 31 días, o un dato que falta o no se entiende: el agente responde error. No se salta la partida en silencio.

## Límites
- **Se ven dos montos para un mismo atraso, y los dos están bien.** El de este agente es solo el gasto general de esos días. El de la caja incluye también los cobros y pagos que se corren.
- **El máximo no es un pronóstico:** es lo que pasa si nada cambia, y con poco avance se mueve mucho.
- Con avance parejo, una partida que parte lento puede dar una falsa alarma. Conviene entregar el avance programado.
- Qué partida es crítica lo dice el programa de la obra: el agente no calcula la ruta crítica ni las holguras. Una partida no crítica muy atrasada puede volverse crítica.
- Si una partida atrasada empuja a otra, hay que actualizar el programa.
- El supervisor contrasta solo el avance real. No revisa fechas, programa, gasto diario ni qué es crítico.
- El 10 %, los 31 días, el corte de un día, los montos de severidad y la confianza (0,8 o 0,5) son supuestos del equipo, por validar con una obra.
