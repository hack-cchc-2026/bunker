# agente-caja

Dice cuándo faltará caja, cuánto y qué salida conviene. Sin IA.

- **Lee:** proyección de la obra, plazo de pago pactado y avisado, línea roja y horizonte.
- **Entrega:** `caja/falta`, con el monto del peor mes y la salida que elige el comparador del Consejero (`agentes/acciones.py`).
- **Además:** `POST /v1/proyectar` recalcula la meta con los costos y atrasos que encontraron los otros agentes.
- **Unidades:** el motor trabaja en millones; `bunker_shared/motor.py` es el único lugar que los pasa a pesos. Precisión: $100.000.
- **Atraso:** la meta usa el peor caso entre 0 y los días informados. Un atraso muy largo correría los pagos fuera del horizonte y escondería la falta.
- **Límites:** el motor cuenta cuatro semanas por mes, así que 30 días de atraso mueven hasta 7 % de más, del lado prudente. La salida recomendada no mira el atraso que encontraron otros agentes.
- **Horizonte:** en los ejemplos mira 6 meses y `agente-financiamiento`, 10. Con plazos muy largos la falta sigue creciendo después del sexto mes y los dos montos no coinciden: en el Edificio T3 calzan hasta 180 días, pero a 240 este agente dice $2.444 millones y el otro $2.868 millones. Falta usar un solo horizonte.
- **Decide:** gerente de finanzas.

## Costos de una obra versionada
`POST /v1/costos` lee el presupuesto y los costos reales vigentes, en UF, y los suma. Va aparte: no cambia `/run` ni la proyección.
