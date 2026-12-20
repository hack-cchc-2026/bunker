# Pantallas de Bunker (T6, T11 y T16)

## Entrar: `entrar.html` y `sesion.js` (T106)
Todas las pantallas hablan con un solo servidor, el de `alba/`, que reenvía `/api/caja/*` a la API y `/api/agentes/*` a los agentes. Por eso **hay que abrirlas desde ese servidor**: con uno de archivos solos no hay datos. Cómo encenderlo: [docs/instalacion.md](../docs/instalacion.md).

- Con `BUNKER_LOGIN=1`, quien no ha entrado pasa por `entrar.html`. Arriba se ven la empresa, la obra y la persona, con el botón «Salir».
- La lista de obras, el nombre que firma y el rol los entrega el servidor. La pantalla no puede leer la cookie ni cambiarlos.
- Al salir se borra lo que quedó en el navegador, y las otras pestañas vuelven a la entrada.
- Sin login es el modo demostración: cada quien escribe su nombre y nadie lo comprueba.

## Atraso de pago: `consejo.html` (T11, respaldo de `mando.html`)
La inmobiliaria avisa que pagará más tarde. La pantalla compara las opciones del Consejero y muestra su efecto en la caja de la constructora **y** del contratista.

Orden de la pantalla, pensado para el gerente: cuánto falta y cuándo, qué se recomienda, las opciones junto a la curva y, al final, la decisión. Al elegir, la curva se mueve con la escala fija. Con «reducir movimiento» activado no hay animaciones.

1. La persona pega el correo de la inmobiliaria (`POST /api/agentes/proyectos/{id}/correos`). El agente saca la fecha, cita la frase y compara. Requiere un estado de pago anotado y sin fecha (`POST .../cobros`); si no hay, o si se prefiere, se escriben los días (`POST .../consejero`).
2. Elige una opción, corrige el mensaje si quiere y aprueba, o rechaza con motivo. Aprobar no envía nada ni cambia la proyección.
3. Envía el mensaje por su cuenta y anota la respuesta. Si aceptaron, cambia la proyección; si no, el Consejero propone otra opción.

Usa `edificio-t3-constructora`; con `?obra=<id>` usa otra. Busca al contratista con el mismo nombre terminado en `-contratista`. Con login usa la primera obra de la empresa, y solo acepta las de ella. Todas las cifras salen de las API.
Decidir gasta el aviso de la demo **para todo el equipo**: para ensayar, usa una copia de la obra.

## Cargar una obra: `cargar.html` (T76)
Sube una planilla de Excel, muestra qué entendió Bunker o qué celda corregir, y recién entonces crea la obra. La lectura la hace la API (`POST /api/caja/planillas/revisar` y `/planillas`). Al final se anota un estado de pago de la obra (`cobro.js`, `POST /api/agentes/proyectos/{id}/cobros`); corregirlo o marcarlo como pagado se hace por la API.

## Avisos: `avisos.html` (T193, diseño sin conectar)
Cómo vería cada cargo los avisos del backend por agentes (`backend/`): urgencia, recomendación, respaldo y decisión. **Muestra avisos inventados y ninguna otra pantalla la enlaza.**

- Sigue el formato de `GET /v1/avisos`. Nueve ejemplos de `avisos-ejemplo.json` son los que entrega `backend/levantar.py` con la obra de ejemplo; dos más muestran fuentes que no calzan y un problema resuelto. Todos los datos son inventados.
- **Aprobar no envía nada,** y la pantalla lo dice. Rechazar exige un motivo. Solo decide el cargo indicado en el aviso.
- **Se aprueba lo que se leyó:** si el aviso cambió (409), dice «Este aviso cambió, léelo de nuevo», muestra el nuevo y no guarda la decisión.
- El historial sale de `GET /v1/registro` y guarda qué decía el aviso en cada paso.
- Si dos fuentes no calzan, muestra las dos cifras. Si algo quedó sin revisar, no lo presenta como que está todo bien.
- `?ejemplo=` muestra los otros estados: `parcial`, `cambia`, `vacio`, `error` y `lento`.
- **Para conectarla** se cambia solo `avisos-datos.js`. La llave de la empresa no puede llegar al navegador: la agrega el servidor, igual que el cargo, según la sesión.
- **Límites:** el cargo se elige en la lista; debe salir de la sesión. Al recargar, se pierden las decisiones del ejemplo.

## Alba de noche: `alba-nueva.html` (la principal)

Otra cara de `gerente.html`, con la misma lógica: carga `gerente.js` sin copiarlo y agrega `alba-nueva.css` y `alba-nueva.js`. Es la que abre la demo; `gerente.html` queda como versión simple.

- **Las obras son edificios y sus luces muestran el semáforo.** Cuando falta caja, el Edificio T3 queda encendido hasta el día que aguanta y de ahí al pago arde en naranjo. No calcula nada: lee lo que la página ya muestra.
- **Al elegir una obra para simular** se arma una maqueta desde cero y se queda hasta elegir otra. La maqueta es un dibujo; la simulación con cifras está en `obra3d.html`.
- **Voz:** el micrófono y la voz son los del navegador. El micrófono solo funciona con https o en `localhost`. Chrome puede enviar el audio a los servidores de Google para reconocerlo: en una empresa real hay que decidirlo antes. Si Alba espera un «Sí», lo escuchado queda escrito y lo envía la persona.
- **Subir un archivo** (`alba-archivos.js`): con el clip o arrastrándolo. Alba muestra qué entendió, con página y frase, y espera «Sí, úsalo». Con el «Sí», los agentes revisan la obra y ella habla, igual que con el correo. Del contrato muestra las condiciones y no cambia nada. Ejemplos en `backend/puerta/ejemplos/`; límites en `backend/puerta/README.md`.
- **Subir una carta Gantt en Excel** (`alba-gantt.js`): muestra cuántos días se pueden ganar, los tres problemas mayores, las barras de antes y después, lo que queda sin resolver y el botón para descargar la mejorada. No cambia ninguna cifra de Bunker. En `obra3d.html`, al abrir el programa completo, se puede descargar la carta de esa obra (`obra3d-gantt.js`).
- **«Ver esta obra en 3D»**: aparece al subir una Gantt del Edificio T3 o al usar una carta de pago suya. Abre `obra3d.html` con la simulación de esos archivos, que calcula la puerta, y dice cuáles son.
- **Las obras y los montos son inventados.** Se declara aquí y en el README principal.
- Sin 3D en el navegador, la conversación funciona igual. Con «reducir movimiento» no hay animaciones.

## Gerente general: `gerente.html` (T196 y T202)
A la izquierda, cómo está cada obra. Al centro, una conversación con Alba: habla primero si hay algo grave, compara factoring, banco y caja propia, y registra una decisión solo después de un «sí».

Ver: `python backend/levantar.py --pantalla` y abrir la dirección que muestra. **Los datos son inventados** y la demo anterior no la enlaza.

- Habla solo con `backend/puerta`, que guarda la llave de la empresa. Todavía no tiene ingreso con clave.
- El texto sale del asistente. Aquí se dibuja el detalle: la línea de días, la tabla de salidas, el aviso y las cifras de la Cámara con su página.
- Cada 15 segundos mira si hay algo nuevo. Si un servicio se cae, lo dice; nunca muestra un ejemplo en su lugar.
- `?ejemplo=` muestra una conversación grabada y los otros estados: `todos`, `tranquilo`, `vacio` y `error`.

## Cierre de mes: `index.html` (T6 y T16)

El aviso que recibe el gerente y la pantalla donde aprueba, edita o rechaza.
Las cifras de caja salen de la API de T5. El cierre de diciembre es inventado y está en `app.js`.

Ver: http://127.0.0.1:19006/, con los tres programas encendidos.
Con login, el enlace aparece solo si la empresa tiene la obra `edificio-constructora`: el caso es inventado para ella.

## Cómo funciona
- **Pendiente:** se calcula con el supuesto más prudente.
- **Aprobar o editar:** se aplica la regla elegida y la API recalcula.
- **Rechazar:** queda la regla normal de la planilla y no se prepara ningún mensaje.
- **Guardar el cierre:** exige decidir las tres tarjetas y, sin login, poner un nombre. Propone el cierre y lo aprueba o edita en la API. Las tarjetas rechazadas quedan escritas en el motivo.
- Después de guardar, la pantalla muestra quién decidió, cuándo y qué pasó con cada diferencia.
- **Semáforo:** rojo si la caja proyectada baja de cero; amarillo si el peor mes no cubre los gastos de ese mes; verde si los cubre. Son reglas, no IA.
- **Escenarios:** aparecen con el cierre guardado y salen de `GET /proyectos/{id}/escenarios`.

## Probar sin gastar la demo
Guardar avanza el mes de `edificio-constructora` **para todo el equipo**. Para volver atrás: `python api/datos.py`, que también borra los avisos de los ejemplos, incluidos los del Vigía. Avisa antes.
Con `?obra=<id>` se usa otra obra que tenga las mismas partidas y el mes 9 cerrado.

## Límites
- No envía mensajes ni guarda sus textos editados. El registro de clics se borra al recargar; el cierre guardado no.
- Sin login, el nombre no se verifica.
- Las propuestas y los textos del cierre de mes están fijos en `app.js`.
- Tipografías Barlow, Inter, Manrope y JetBrains Mono (licencia OFL).

## Centro de mando (`mando.html`)
La misma lógica de `consejo.js` y `alba.js`, con otro aspecto: la agente a la izquierda, con lo que hizo, y el caso a la derecha. `mando.js` arma los pasos con lo que guardaron las API; no muestra pasos de adorno. Necesita el servidor de `alba/` para la voz. `mando-paginas.css` da el mismo aspecto a `index.html` y `flujo.html`. `consejo.html` queda de respaldo.

## Planilla (`planilla.html`)
Segunda vista del mismo caso, para quien trabaja con Excel: la caja de la empresa y la de su contratista, mes a mes, con Alba al lado. Lee y escribe en las mismas API que el centro de mando. Un caso que parte en una pantalla sigue en la otra. Se cambia desde el menú y se conserva la obra.
- `marca.css`, de Agustín, le da el aspecto: una portada dice qué pasa y de ella sale la planilla. Estructura inspirada en los sitios de Premier Construction Software, Citadel y la CChC; no usa su código, imágenes ni logos.
- Tipografías Outfit y Roboto (OFL). Foto `obra.jpg`: obra en Santiago, de Oreo Priest, dominio público, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Costanera_Center_dec_24_2007.JPG), recortada, en gris y sin marcas. Solo ilustra: los datos son de un edificio ficticio.

## Mockup
`mockup/` es una propuesta de pantalla, aparte de las demos: inicio, obras, global, agentes e integraciones. Se navega, pero nada se guarda, se envía ni se conecta. Sus cifras salen del motor y de los agentes con `python scripts/datos_mockup.py`. Las obras son inventadas y las integraciones, simuladas.
