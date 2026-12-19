# Pantallas de Bunker (T6, T11 y T16)

## Atraso de pago: `consejo.html` (T11, la demo)
La inmobiliaria avisa que pagará más tarde. La pantalla compara las opciones del Consejero y muestra su efecto en la caja de la constructora **y** del contratista.

Orden de la pantalla, pensado para el gerente: cuánto falta y cuándo, qué se recomienda, las opciones junto a la curva y, al final, la decisión. Al elegir, la curva se mueve con la escala fija. Con «reducir movimiento» activado no hay animaciones.

1. La persona pega el correo de la inmobiliaria (`POST :19007/proyectos/{id}/correos`). El agente saca la fecha, cita la frase y compara. Requiere un estado de pago anotado y sin fecha (`POST .../cobros`); si no hay, o si se prefiere, se escriben los días (`POST .../consejero`).
2. Elige una opción, corrige el mensaje si quiere y aprueba, o rechaza con motivo. Aprobar no envía nada ni cambia la proyección.
3. Envía el mensaje por su cuenta y anota la respuesta. Si aceptaron, cambia la proyección; si no, el Consejero propone otra opción.

Usa `edificio-t3-constructora`; con `?obra=<id>` usa otra. Busca al contratista con el mismo nombre terminado en `-contratista`. Todas las cifras salen de las API, puertos 19005 y 19007 de la misma máquina que sirve la página.
Decidir gasta el aviso de la demo **para todo el equipo**: para ensayar, usa una copia de la obra.

## Cargar una obra: `cargar.html` (T76)
Sube una planilla de Excel, muestra qué entendió Bunker o qué celda corregir, y recién entonces crea la obra. La lectura la hace la API (`POST :19005/planillas/revisar` y `/planillas`).

## Cierre de mes: `index.html` (T6 y T16)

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

## Centro de mando (`mando.html`)
La misma lógica de `consejo.js` y `alba.js`, con otro aspecto: la agente a la izquierda, con lo que hizo, y el caso a la derecha. `mando.js` arma los pasos con lo que guardaron las API; no muestra pasos de adorno. Necesita el servidor de `alba/` para la voz. `mando-paginas.css` da el mismo aspecto a `index.html` y `flujo.html`. `consejo.html` queda de respaldo.

## Planilla (`planilla.html`)
Segunda vista del mismo caso, para quien trabaja con Excel: la caja de la empresa y la de su contratista, mes a mes, con Alba al lado. Lee y escribe en las mismas API que el centro de mando. Un caso que parte en una pantalla sigue en la otra. Se cambia desde el menú y se conserva la obra.
- `marca.css`, de Agustín, le da el aspecto: una portada dice qué pasa y de ella sale la planilla. Estructura inspirada en los sitios de Premier Construction Software, Citadel y la CChC; no usa su código, imágenes ni logos.
- Tipografías Outfit y Roboto (OFL). Foto `obra.jpg`: obra en Santiago, de Oreo Priest, dominio público, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Costanera_Center_dec_24_2007.JPG), recortada, en gris y sin marcas. Solo ilustra: los datos son de un edificio ficticio.
