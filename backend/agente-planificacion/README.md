# agente-planificacion

Compara el avance real con el programado y dice cuántos días se atrasa la obra. Sin IA.

- **Lee** (`planificacion.json`): fecha, gasto general por día y, por partida: inicio, término, avance real y si es crítica.
- **Entrega:** `planificacion/<partida>/atraso`, con un rango de días corridos.
- **Respaldo:** el informe de la inspección técnica, como segunda fuente del avance.
- **Decide:** administrador de obra.

## Cómo cuenta los días
El programa se toma parejo: a mitad de plazo, mitad del avance.

| | Qué supone | Cuenta |
|---|---|---|
| **Mínimo** | Desde hoy se avanza al ritmo programado | días corridos − plazo × avance |
| **Máximo** | Se sigue al ritmo real | días corridos ÷ avance − plazo |

Ejemplo: plazo de 100 días, van 40 y el avance es 32 %. Ya se perdieron 40 − 32 = **8 días**. A ese ritmo la partida toma 40 ÷ 0,32 = 125 días: **25 de atraso**.

## Qué hace con la plata
- **Los días van en `efecto_caja`** y el motor calcula cuánto mueven la caja.
- `impacto_clp` es una referencia para la persona: el máximo de días por el gasto general diario. **No se suma a la caja,** porque el motor ya alarga ese gasto.
- Sin gasto general, avisa los días y deja la plata vacía.

## Qué no avisa, o avisa distinto
- Menos de un día de atraso, una partida terminada o una que aún no parte: no avisa.
- Una partida que no es crítica: aviso bajo, sin días de obra.
- Menos de 10 % de avance: dice «al menos», porque el ritmo todavía no permite proyectar.
- Un dato que falta o no se entiende: el agente responde error. No se salta la partida en silencio.

## Límites
- Un avance programado parejo es un supuesto. Una partida que parte lento puede dar un aviso de más.
- Qué partida es crítica lo dice el programa de la obra: el agente no calcula la ruta crítica ni las holguras. Una partida no crítica muy atrasada puede volverse crítica.
- Si una partida atrasada empuja a otra, hay que actualizar el programa. El orquestador toma el mayor atraso, no la suma.
- El 10 % y el corte de un día son supuestos del equipo, por validar con una obra.
