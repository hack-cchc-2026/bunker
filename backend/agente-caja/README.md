# agente-caja

Dice cuándo faltará caja, cuánto y qué salida conviene. Sin IA.

- **Lee:** proyección de la obra, plazo de pago pactado y avisado, línea roja y horizonte.
- **Entrega:** `caja/falta`, con el monto del peor mes y la salida que elige el comparador del Consejero (`agentes/acciones.py`).
- **Además:** `POST /v1/proyectar` recalcula la meta con los costos y atrasos que encontraron los otros agentes.
- **Unidades:** el motor trabaja en millones; `bunker_shared/motor.py` es el único lugar que los pasa a pesos. Precisión: $100.000.
- **Atraso:** la meta usa el peor caso entre 0 y los días informados. Un atraso muy largo correría los pagos fuera del horizonte y escondería la falta.
- **Límites:** el motor cuenta cuatro semanas por mes, así que 30 días de atraso mueven hasta 7 % de más, del lado prudente. La salida recomendada no mira el atraso que encontraron otros agentes.
- **Decide:** gerente de finanzas.
