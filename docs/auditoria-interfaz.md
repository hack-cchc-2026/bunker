# Auditoría de Bunker · 20 de diciembre de 2026

Revisión local sobre a879310. Cambios en 809cf81 y 6c4feb6. Se probó también una unión temporal con 7ba7148, sin publicar ni alterar la demo. Todos los montos describen ejemplos.

## Decisiones pendientes antes de presentar

1. **Alta · Unificar el corte de los indicadores.** Al cambiar de Inicio a Macroeconomía, la tasa y el petróleo incluso invierten su dirección. Los números siguientes se leyeron del código. No son cotizaciones verificadas. El Home del PR 53 mantiene las cifras y los tres indicadores de cartera en pausa. Usar una sola serie con fecha, fuente y período de comparación para ambas secciones. Mientras se resuelve, evitar interpretar las diferencias como variaciones del mercado.

| Indicador | Inicio del PR 53 | Macroeconomía |
|---|---|---|
| Dólar | $948,30 | $1.012,7 |
| TPM | 4,50 % a la baja | 4,75 % al alza |
| Brent | US$71,4 a la baja | US$89,66 al alza |

2. **Alta · Aclarar qué representa cada saldo.** Los $4.820 MM, las 312 de 480 unidades y el desvío de 4,1 % de Inicio son fijos. General proyecta tres obras con series por plazo. Mall Poniente y Edificio Norte usan la misma serie a 30 días. No se debe conciliar ese ejemplo con una caja disponible real. El panel ya muestra su cobertura y excluye a Mirador y Colegio.
3. **Alta · Falta el recorrido de postobra.** Mirador está en T1. Colegio, Edificio T3, Mall Poniente y Edificio Norte están en T2. Edificio T3 es el nombre de una obra. No hay un caso activo de cuotas y multas en T3 ni selector de fase que contextualice el chat en esta base. Agregar un caso validado con calendario de pagos antes de ofrecer esa demostración. No se reasignaron obras arbitrariamente.
4. **Media · Evitar promesas de ejecución.** En el Home del PR 53 «Nuevo reporte» abre una muestra de cuatro páginas. Conviene llamarlo «Ver reporte». La simulación local y el chat conectado no comparten un registro de decisiones. Las acciones de ejemplo se pierden al recargar.

## Recorridos y cambios

| Entrada | Resultado y alcance |
|---|---|
| Inicio y Alba | La raíz lleva a /home. Se revisaron ocho conversaciones grabadas, incluidos estado vacío y falla. Se paralelizaron lecturas de obras y avisos y se descartaron respuestas de turnos anteriores. Una falla aislada de avisos aún puede parecer una lista vacía. |
| Navegación | El menú reconoce cambios internos de la maqueta. Al volver a Obras se recupera el listado. Escape cierra el menú y devuelve el foco. La URL exterior sigue sin representar todos los detalles del marco. |
| Obras | Cinco obras por cinco pestañas. Etapa, Caja, Riesgos, Planificación y Desviaciones. Se comprobaron enlaces inválidos, el salto al contenido, una decisión y su reversión. |
| Obra en 3D | Cifras, proyección, fechas, multas y supuestos probados con datos locales. Se conserva la escena oscura. Queda sin observar el arrastre de Hoy y la reproducción en WebGL. |
| General | Se obtiene la serie de cada plazo avisado. Se rechazan meses incompatibles y saldos inválidos. La curva admite flechas y puntero. El giro y la curva usan el último movimiento de cada cuadro. |
| Macroeconomía | Se recorrieron enlaces y fichas locales. La comprobación externa de informes quedó omitida. |
| Agentes | Se pausa la consulta periódica en segundo plano si no hay una solicitud en curso. Se recorrieron las fichas de ejemplo. Falta validar la escena y eventos en vivo. |
| Integraciones | Se probó abrir y cancelar permisos simulados. No se conectaron cuentas ni se modificó la función de integraciones. |
| Reporte | PDF legible de cuatro páginas. Vista previa de tres casos. Sin envío de correo. |
| Ajustes | Se probó carga, pausa oculta, lectura única, cambio y vuelta al valor anterior ante error con respuestas simuladas. Sin activar revisiones reales. |

La hoja compartida pantalla/mockup/sistema.css aplica obsidiana, cobre, Inter y Manrope a la navegación y controles, refuerza el foco visible y adapta pestañas al ancho disponible. Se mantiene el diseño de las escenas. Se añadió un aviso de datos de ejemplo cuando el panel se abre integrado.

## Evidencia reproducible

- Desde pantalla, con Node 22 y jsdom 31.3.0 instalado fuera del repo, ejecutar `NODE_PATH=/tmp/t263/node_modules node ../pruebas/panel.cjs`. Repetir con un argumento por ejecución entre todos, tranquilo, vacio, llegada, correo, no-leido, borradores y error.
- 75 rutas de maqueta y 9 entradas principales en la rama. Con el PR 53 fueron 76 y 10, además de la prueba home-cartera.mjs. El recorrido valida estructura y acciones específicas, sin simular una sesión completa de producción.
- 63 pruebas Python aprobadas y una omitida por red. Desde scripts usar unittest con test_cifras, test_gantt_3d, test_simular_obra y test_macro_cchc. Desde backend/puerta usar tests.test_gantt.Reglas y tests.test_gantt.Lectura con bunker-shared en PYTHONPATH.
- Se comprobó la sintaxis JS, referencias estáticas de 16 HTML, los 139 recursos permitidos y el PDF. Las entradas antiguas se comprobaron solo como archivos. La prueba HTTP con TestClient agotó 8 segundos. Se comprobaron las funciones de rutas directamente, sin verificar cabeceras HTTP ni despliegue.
- Sin navegador ni capturas. Falta comprobar composición en móvil y escritorio, contraste efectivo, voz, carga de adjuntos de punta a punta y servicios en vivo.
