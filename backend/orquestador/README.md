# orquestador

Cuida una meta: que la caja proyectada no cruce la línea roja dentro del horizonte. Reglas en código, sin IA.

1. Corre a la vez a los agentes de `agentes.json`, cada uno con su permiso.
2. Le pide al supervisor que contraste cada evidencia.
3. Junta lo confirmado: los costos se suman; de los atrasos vale el mayor, porque corren a la vez.
4. Pide a `agente-caja` la caja con ese efecto.
5. Por cada hallazgo decide: **vigilar**, **notificar** o **escalar** a una persona.
6. Deja los borradores en `notificaciones`.

`POST /v1/revisar` recibe la obra; la empresa sale de la llave de quien llama.
