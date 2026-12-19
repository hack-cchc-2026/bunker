# Aviso y pantalla de decisión (T6)

Bosquejo navegable: el aviso que recibe el gerente y la pantalla donde aprueba, edita o rechaza.
Las cifras de caja salen de la API de T5 (puerto 19005). El cierre de diciembre es inventado y está en `app.js`.

Levantar: `python3 -m http.server 19006 --bind 100.65.253.46 --directory pantalla`
Ver: http://100.65.253.46:19006/

## Cómo funciona
- **Pendiente:** se calcula con el supuesto más prudente.
- **Aprobar o editar:** se aplica la regla elegida y la API recalcula.
- **Rechazar:** queda la regla normal de la planilla y no se prepara ningún mensaje.

## Límites
- No envía ni guarda nada: el registro se borra al recargar. Guardar es T20.
- Las propuestas y los textos están fijos en `app.js`; los redactará el agente en T12.
- Usa la obra de la constructora. Falta que T2 confirme quién es el usuario.
- Tipografía Barlow (licencia OFL).
