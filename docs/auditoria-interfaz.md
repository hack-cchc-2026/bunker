# Auditoría de Bunker · 20 de diciembre de 2026

## Actualización de la navegación T273

Base 2fb3d3bd. En benjamin/obra273, el detalle de cada obra usa cuatro pestañas. Alba consulta el caso, los avisos, partidas, materiales, pagos y proyecciones cargados para la obra seleccionada. Los datos son ficticios y se consultan localmente. El chat general sigue su propia ruta.

- **Inicio y economía.** Se mantuvo el Inicio sin la franja de cotizaciones ni los tres indicadores fijos. La tasa, el dólar y el petróleo se consultan en Macroeconomía. El enlace Ver reporte describe la vista previa.
- **Caja.** General indica la cobertura de tres de cinco obras y los nombres excluidos. Los plazos iguales usan la misma serie de ejemplo. Se comprueban fechas y montos antes de sumar. No es una contabilidad consolidada real.
- **Fases.** En Obras, tocar una tarjeta y elegir la fase en la cabecera. La selección cambia el modelo, las preguntas y el historial de Alba por obra y fase. La simulación mantiene las cuatro pestañas y separa sus supuestos de los datos del corte. El enlace de retorno recupera ese corte. Cada enlace profundo conserva su fase al recargar. Los mensajes de la simulación viven en memoria.
- **Prueba de cemento.** En Edificio T3, preguntar «cemento sube 20%». El presupuesto de T1 llega a $6.000.000 por los 1.000 sacos. En T2 quedan 400 por comprar y la proyección sube a $5.400.000. T3 sólo aborda pagos, cuotas y multas.
- **Prueba de cierre.** Desde Inicio elegir Simular postobra. En Edificio Norte se muestran dos cuotas pagadas y una de $6.000.000 con cinco días de atraso. La multa de ejemplo asciende a $30.000. El corte de la obra sigue en ejecución. Las cifras de cemento y el calendario son supuestos de demostración.
- **Decisiones.** Inicio, Decisiones y el chat local comparten las decisiones de la pestaña. El registro de ejemplo aparece también en Chat Alba con enlaces para revisar o deshacer. Si el almacenamiento de sesión está bloqueado, sólo dura en memoria. Las decisiones de demostración nunca aprueban una operación del servidor.
- **Avisos.** La campana indica con un signo de exclamación cuando no es posible verificar el estado de los avisos.

## Recorridos y cambios

| Entrada | Resultado y alcance |
|---|---|
| Inicio y Alba | La raíz lleva a /home. Se revisaron ocho conversaciones grabadas, incluidos estado vacío y falla. Se paralelizaron lecturas de obras y avisos y se descartaron respuestas de turnos anteriores. |
| Navegación | El menú reconoce cambios internos de la maqueta. Al volver a Obras se recupera el listado. Escape cierra el menú y devuelve el foco. La URL exterior conserva la ruta del detalle. |
| Obras | Cinco obras por cuatro pestañas. Resumen, Finanzas, Planificación y Decisiones. Las diferencias están en Finanzas y Planificación. Se comprobaron enlaces inválidos, el salto al contenido, una decisión y su reversión. |
| Obra en 3D | Cifras, proyección, fechas, multas y supuestos probados con datos locales. Se conserva la escena oscura. Queda sin observar el arrastre de Hoy y la reproducción en WebGL. |
| General | Se obtiene la serie de cada plazo avisado. Se rechazan meses incompatibles y saldos inválidos. La curva admite flechas y puntero. El giro y la curva usan el último movimiento de cada cuadro. |
| Macroeconomía | Se recorrieron enlaces y fichas locales. La comprobación externa de informes quedó omitida. |
| Agentes | Se pausa la consulta periódica en segundo plano si no hay una solicitud en curso. Se recorrieron las fichas de ejemplo. La oficina se abre primero. Se renderizaron los dos lienzos en Node y se probó el paso a Economía. Falta validar eventos en vivo. |
| Integraciones | Se probó abrir y cancelar permisos simulados. No se conectaron cuentas ni se modificó la función de integraciones. |
| Reporte | PDF legible de cuatro páginas. Vista previa de tres casos. Sin envío de correo. |
| Ajustes | Se probó carga, pausa oculta, lectura única, cambio y vuelta al valor anterior ante error con respuestas simuladas. Sin activar revisiones reales. |

La hoja compartida pantalla/mockup/sistema.css aplica obsidiana, cobre, Inter y Manrope a la navegación y controles, refuerza el foco visible y adapta pestañas al ancho disponible. Se mantiene el diseño de las escenas. Se añadió un aviso de datos de ejemplo cuando el panel se abre integrado.

## Evidencia reproducible

- Desde pantalla, con Node 22 y jsdom 31.3.0 instalado fuera del repo, ejecutar `NODE_PATH=/tmp/t263/node_modules node ../pruebas/panel.cjs`. Repetir con un argumento por ejecución entre todos, tranquilo, vacio, llegada, correo, no-leido, borradores y error.
- 75 rutas del panel, 11 accesos del menú, 20 pestañas de obra y 60 combinaciones de obra, fase y pestaña. Para probar la oficina, usar el argumento oficina con @napi-rs/canvas 1.2.1 disponible en NODE_PATH. Las pruebas de decisiones, teclado, estados de carga, cambio de fase y chat se ejecutan en DOM simulado. Las cinco pruebas de pruebas/home-cartera.mjs y pruebas/obras-panel.mjs pasan con Node.
- En la auditoría anterior T266 pasaron 63 pruebas Python aprobadas. Una prueba de informes externos omitida por red. Desde scripts usar unittest con test_cifras, test_gantt_3d, test_simular_obra y test_macro_cchc. Desde backend/puerta usar tests.test_gantt.Reglas y tests.test_gantt.Lectura con bunker-shared en PYTHONPATH.
- En T266 se comprobaron referencias de 16 HTML, PDF de cuatro páginas y las respuestas HTTP de la aplicación mediante httpx.ASGITransport en memoria. Pasaron la portada, SAMEORIGIN, 146 recursos permitidos y cuatro rutas fuera de la lista. Las entradas antiguas se revisaron sólo como archivos.
- Sin despliegue, navegador ni capturas. No se verificaron apariencia real en móvil y escritorio, WebGL, voz, adjuntos de punta a punta ni servicios en vivo.
