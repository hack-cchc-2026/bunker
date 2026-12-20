# Alba por WhatsApp

Es la versión que contesta en la demo. Corre aparte de la aplicación, en un equipo del equipo, y contesta solo a quien escribe primero.

- `whatsapp.py`: lee los mensajes, le pregunta a Bunker y responde. No guarda teléfonos ni mensajes en el registro.
- `cabeza.py`: cuando las reglas no alcanzan, redacta un modelo local. Si una cifra no está en los datos, la respuesta no sale.
- `acciones.py`: cambios de presupuesto y correos, siempre después de un «sí».
- `oido.py`: pasa los audios a texto en el mismo equipo. `papeles.py`: foto de la obra e informe en PDF.
- `wa_codigo.py`: une una inscripción con un WhatsApp.

**No están aquí, a propósito:** `whatsapp.env`, `resend.env` y las bases de datos. Las variables que necesita se ven en `wa_codigo.py` y `acciones.py`.
