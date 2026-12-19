# Aviso y pantalla de decisión (T6 y T16)

El aviso que recibe el gerente y la pantalla donde aprueba, edita o rechaza.
Las cifras de caja salen de la API de T5 (puerto 19005). El cierre de diciembre es inventado y está en `app.js`.

Levantar, con la API ya corriendo: `python3 -m http.server 19006 --bind 127.0.0.1 --directory pantalla`
Ver: http://127.0.0.1:19006/

La pantalla busca la API en la misma máquina, puerto 19005.

## Cómo funciona
- **Pendiente:** se calcula con el supuesto más prudente.
- **Aprobar o editar:** se aplica la regla elegida y la API recalcula.
- **Rechazar:** queda la regla normal de la planilla y no se prepara ningún mensaje.
- **Guardar el cierre:** exige decidir las tres tarjetas y poner un nombre. Propone el cierre y lo aprueba o edita en la API. Las tarjetas rechazadas quedan escritas en el motivo.
- Después de guardar, la pantalla muestra quién decidió, cuándo y qué pasó con cada diferencia.
- **Semáforo:** rojo si la caja proyectada baja de cero; amarillo si el peor mes no cubre los gastos de ese mes; verde si los cubre. Son reglas, no IA.
- **Escenarios:** aparecen con el cierre guardado y salen de `GET /proyectos/{id}/escenarios`.

## Probar sin gastar la demo
Guardar avanza el mes de `edificio-constructora` **para todo el equipo**. Para volver atrás: `python api/datos.py`, que también borra los avisos de los ejemplos, incluidos los del Vigía. Avisa antes.
Con `?obra=<id>` se usa otra obra que tenga las mismas partidas y el mes 9 cerrado.

## Límites
- No envía mensajes ni guarda sus textos editados. El registro de clics se borra al recargar; el cierre guardado no.
- El nombre no se verifica: los permisos son T25.
- Las propuestas y los textos están fijos en `app.js`; los redactará el agente en T12.
- Usa la obra de la constructora. Falta que T2 confirme quién es el usuario.
- Tipografía Barlow (licencia OFL).
