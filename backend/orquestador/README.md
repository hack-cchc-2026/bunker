# orquestador

Cuida una meta: que la caja proyectada no cruce la línea roja dentro del horizonte. Reglas en código, sin IA.

1. Corre a la vez a los agentes de `agentes.json`, cada uno con su permiso.
2. Le pide al supervisor que contraste cada evidencia.
3. Junta los efectos como rango. Si no se sabe si dos avisos son el mismo problema, muestra el mejor y el peor caso; no elige en silencio.
4. Pide a `agente-caja` la caja en ambos casos. La meta se mide con el peor, y cuenta también lo contradicho o sin segunda fuente. El aviso dice cuánto quedaría solo con lo confirmado.
5. Por cada hallazgo decide: **vigilar**, **notificar** o **escalar** a una persona.
6. Los ordena: primero lo crítico y, dentro de eso, por prioridad.
7. Deja los borradores en `notificaciones` y cierra los que ya no aparecen, solo si su agente alcanzó a revisar.
8. Sube al gerente general lo que nadie decidió a tiempo.

## Prioridad
`confianza × impacto en pesos × peso del tema según el tipo de obra`. Los pesos están en `prioridad.json`: en vivienda pesa más la caja; en un mall, el plazo. **Son supuestos del equipo, por validar.**

- El tipo de obra sale de `obra.json`, en los datos. Sin tipo, todos pesan 1.
- Lo que no tiene cifra usa el mínimo de su severidad solo para ordenar; no se muestra como impacto. Lo crítico sin cifra queda siempre antes que todo lo que no es crítico.
- La confianza del agente hace de probabilidad. Es una estimación, no una frecuencia medida.
- La prioridad ordena. No cambia la severidad ni quién decide.

Siempre revisa todo, aunque nada haya cambiado: así ningún problema sale de la cuenta por no haberse mirado.

`POST /v1/revisar` recibe la obra; la empresa sale de la llave de quien llama.

## Obras versionadas
`app/pronostico.py` corre el ciclo del pronóstico y deja los avisos. No calcula ni escribe versiones. No toca `POST /v1/revisar`.

`POST /v1/pronostico/documentos` · `POST /v1/pronostico/entrada` · `POST /v1/pronostico/ciclo` · `GET /v1/pronostico` · `GET /v1/pronostico/historial` · `GET /v1/pronostico/traza` · `GET /v1/pronostico/exposicion` · `POST /v1/pronostico/decision`

[Arquitectura del pronóstico](../../docs/arquitectura-pronostico.md).
