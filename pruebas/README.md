# Prueba de la demo (T34)

`python -m unittest discover -s pruebas` recorre el guion del pitch por HTTP, con las mismas llamadas que hace la pantalla: aviso de pago a 75 días, opciones, aprobación, respuesta negativa, línea de crédito y cambio de la caja. Compara cada cifra que se dice en el escenario y también las de la lámina. Demora unos 4 segundos.

- Levanta su propio PostgreSQL y los dos servicios en 127.0.0.1, con puertos libres, y los borra al final. No toca la base ni los servicios del equipo, así que se puede correr antes de cada ensayo.
- Necesita los paquetes de `agentes/requirements.txt` y los programas `initdb` y `pg_ctl`. Sin PostgreSQL instalado, se salta y lo dice.
- **Si una cifra cambia, hay que cambiarla también en el guion y en las láminas.**

No prueba el navegador ni la redacción con IA: los mensajes salen de la plantilla.
