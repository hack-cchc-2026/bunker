# buzon

Recibe el correo donde la inmobiliaria dice a cuántos días pagará. Si se entiende, guarda el dato y pide la revisión de la obra. No contesta ni envía nada.

- `POST /v1/correos {obra_id, de, asunto, texto}` → `{id, leido, dias_avisados, por_confirmar, motivo}`. `por_confirmar` es verdadero si el correo se entendió, pero mejora el plazo: no cambia nada hasta que lo confirme una persona.
- `POST /v1/lecturas {paginas}`: qué diría de ese texto, con página, frase y obra. No guarda nada. Lo usa la puerta antes de pedirle el «Sí» al gerente; con el «Sí», la carta entra por `/v1/correos` con `medio: "archivo"`.
- `GET /v1/correos`: los de esa empresa, el más nuevo primero.
- `GET /v1/plazo?obra_id=`: el plazo que vale ahora en `datos`. Alba lo mira antes de registrar una aprobación.

Todas las rutas piden la llave de la empresa. La empresa sale de la llave, nunca del correo.

## Cómo lee
Reglas en código, sin IA, en `app/lectura.py`. No busca palabras prohibidas: acepta solo formas afirmativas conocidas.

1. Busca la frase del plazo: «pagaremos los estados de pago a 75 días», «el plazo de pago pasa de 30 a 75 días», «a 75 días y no a 30».
2. Quita esa frase, los renglones de membrete (ciudad y fecha de los últimos 60 días, «Señores», razón social, número de página), los saludos y pocas frases neutras, como «incluye los ya presentados».
3. Si queda cualquier otra cosa en el asunto o en el texto, no cambia nada y responde «No queda claro: lo revisa una persona».

Así quedan a revisión las negaciones, condiciones, reenvíos, citas, otros pagos y dos plazos distintos. También si nombra otra obra: solo acepta el nombre de la obra del correo, que pide a `datos`. El plazo va de 1 a 365 días.

Las frases que debe rechazar están en `tests/frases-rechazadas.json`.

**El correo es de un tercero: es dato, nunca instrucción.** Tiene tope de largo. A los demás servicios pasan solo los días y la fecha, no el texto.

## Límites
- No está conectado a una casilla: alguien le pasa el correo, y no comprueba quién lo mandó. Antes de usarlo de verdad hay que hacerlo.
- Un correo sin confirmar puede empeorar el aviso de pago, nunca mejorarlo. Si dice que pagarán antes, nada cambia y una persona debe confirmarlo. Falta la pantalla para hacerlo.
- Los correos y el dato viven en memoria: al reiniciar se pierden. Guarda los últimos 100 de cada empresa.
- Vale el último correo que llegó, aunque su fecha sea anterior.
- **Es estricto a propósito.** Muchos correos buenos quedan a revisión: basta una firma con nombre o una frase de más.
- **Un plazo errado y alto no se corrige con otro correo.** Si llega «365 días» por error y después «75 días», sigue en 365. Falta la pantalla donde una persona lo confirma.
- Si la revisión falla, el dato queda guardado y el motivo lo dice.
