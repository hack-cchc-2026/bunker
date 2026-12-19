# orquestador

Cuida una meta: que la caja proyectada no cruce la línea roja dentro del horizonte. Reglas en código, sin IA.

1. Corre a la vez a los agentes de `agentes.json`, cada uno con su permiso.
2. Le pide al supervisor que contraste cada evidencia.
3. Junta los efectos como rango. Si no se sabe si dos avisos son el mismo problema, muestra el mejor y el peor caso; no elige en silencio.
4. Pide a `agente-caja` la caja en ambos casos. La meta se mide con el peor, y cuenta también lo contradicho o sin segunda fuente. El aviso dice cuánto quedaría solo con lo confirmado.
5. Por cada hallazgo decide: **vigilar**, **notificar** o **escalar** a una persona.
6. Deja los borradores en `notificaciones` y cierra los que ya no aparecen, solo si su agente alcanzó a revisar.

Siempre revisa todo, aunque nada haya cambiado: así ningún problema sale de la cuenta por no haberse mirado.

`POST /v1/revisar` recibe la obra; la empresa sale de la llave de quien llama.
