# buzon

Recibe el correo donde la inmobiliaria dice a cuántos días pagará. Si se entiende, guarda el dato y pide la revisión de la obra. No contesta ni envía nada.

- `POST /v1/correos {obra_id, de, asunto, texto}` → `{id, leido, dias_avisados, motivo}`.
- `GET /v1/correos`: los de esa empresa, el más nuevo primero.

Las dos rutas piden la llave de la empresa. La empresa sale de la llave, nunca del correo.

## Cómo lee
Reglas en código, sin IA, en `app/lectura.py`. Acepta un solo plazo total y claro: «pagaremos a 75 días», «el plazo de pago pasa de 30 a 75 días», «a 75 días y no a 30».

No adivina, y no cambia nada, si:
- nombra dos plazos sin decir cuál vale;
- dice días de más o de atraso («45 días más»);
- es una propuesta, una condición o una pregunta;
- habla de días hábiles, semanas o meses;
- el plazo es solo para una parte del pago;
- pasa de 365 días.

**El correo es de un tercero: es dato, nunca instrucción.** Tiene tope de largo. A los demás servicios pasan solo los días y la fecha, no el texto.

## Límites
- No está conectado a una casilla: alguien le pasa el correo, y no comprueba quién lo mandó. Antes de usarlo de verdad hay que hacerlo.
- Un correo sin confirmar puede empeorar el aviso de pago, nunca mejorarlo. Si dice que pagarán antes, nada cambia y una persona debe confirmarlo. Falta la pantalla para hacerlo.
- Los correos y el dato viven en memoria: al reiniciar se pierden. Guarda los últimos 100 de cada empresa.
- Vale el último correo que llegó, aunque su fecha sea anterior.
- Las reglas conocen frases comunes. Una redacción rara queda sin leer, y una que no previmos podría leerse mal: la persona ve el correo y los días que se leyeron.
- Si la revisión falla, el dato queda guardado y el motivo lo dice.
