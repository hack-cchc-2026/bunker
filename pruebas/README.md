# Pruebas de la demo (T34)

`python -m unittest discover -s pruebas` recorre el guion del pitch y compara cada cifra que se dice en el escenario. Demora unos minutos.

| Archivo | Qué recorre |
|---|---|
| `test_demo.py` | Las API: correo de la inmobiliaria con pago a 75 días, o los días a mano si el modelo se cae, opciones, aprobación, reinicio del servicio o de la base a medio caso, negativa, línea de crédito y cambio de la caja. También los textos completos, la lámina, el orden de los pasos y el comando que reinicia la demo |
| `test_pantalla.py` | Lo mismo en el navegador, con las curvas dibujadas mes a mes, más rechazar, recargar a mitad de camino y verla en un celular |
| `test_vencido.py` | Un cobro vence y nadie pregunta: `vigia.py`, el comando del reloj de las 7:00, avisa una vez, espera la respuesta y, si no aceptan, propone el plan B. Rechazarlo dentro de la empresa no apaga la alerta |
| `test_decision.py` | Con login, aprobar, rechazar y pasar al plan B. Las dos pantallas deben contar el mismo caso |
| `test_empresas.py` | Con login, intenta cruzar de una empresa a otra en la API, los agentes y el reenvío, y compara las cifras de cada una |
| `test_voz.py` | La conversación con Alba en el navegador, con micrófono y agente simulados: las cifras salen de las API y hablando no se aprueba nada. No gasta cuota |
| `test_plazos.py` | Los plazos que se le escriben a Alba cuando no hay voz ni micrófono. Preguntar por otro plazo no reemplaza lo que anunció la inmobiliaria, y vale siempre la última pregunta |
| `test_entrada.py` | La entrada con dos empresas, en el navegador |
| `test_cargar.py` | Una empresa que todavía no tiene obras carga la primera desde su planilla y la ve. También anotar un estado de pago en una obra propia: datos malos, doble envío, sin permiso y la obra de otra empresa |
| `un_origen.py` | Levanta la pantalla con login para esas pruebas |
| `servicios.py` | Levanta un PostgreSQL y los dos servicios en 127.0.0.1, con puertos libres, y los borra al final, también si se corta con Ctrl+C |

- **Antes de un ensayo, corre también `python -m unittest discover -s motor`:** avisa si la imagen de la lámina quedó vieja.
- No toca la base ni los servicios del equipo: se puede correr antes de cada ensayo.
- Necesita `agentes/requirements.txt`, `initdb` y `pg_ctl`. La pantalla necesita además `playwright` y Chrome. **Si falta algo, esa parte se salta: antes de un ensayo, el final debe decir `Ran 104 tests` y `OK`, sin `skipped`.**
- El correo de ejemplo dice «14 de febrero» sin año: desde el 15 de febrero de 2027 se leería como 2028, y la prueba y la demo fallarían.
- `BUNKER_CAPTURAS=<carpeta>` guarda una imagen de cada paso.
- **Si una cifra cambia, hay que cambiarla también en el guion y en las láminas.**

No prueba el reloj de systemd que lanza la revisión diaria, los avisos del Vigía (lo hace `api/test_punta_a_punta.py`), cómo lee y redacta el modelo real (aquí uno simulado ubica la fecha del correo, y los mensajes salen de la plantilla; la lectura real la mide `agentes/evaluar.py`), el cierre de mes ni a dos personas decidiendo a la vez.
