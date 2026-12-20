# Control presupuestario

Abre Presupuesto en el menú de `/home` o en la ficha de una obra. La ruta directa es `/home#/presupuesto`. Requiere reiniciar el servicio puerta tras integrar el cambio.

## Ensayo con una obra de prueba

1. Crea una ficha presupuestaria vacía. Registra Acero en enero con base de $1.000.000, reajuste de $100.000, avance de 40 %, gasto de $550.000, pago de $400.000 y compromisos sin facturar de $300.000. Ingresa un costo final de $1.350.000.
2. Registra 20 unidades a $25.000 frente a $20.000 presupuestados. La variación es 25 % y el efecto es $100.000. No se suma otra vez al gasto.
3. Guarda. La brecha es $250.000. Pulsa Otro mes, elige febrero y reduce el costo final a $1.200.000. Anota la medida tomada y guarda. La brecha baja $150.000. El selector permite volver a enero.
4. Abre la partida en Decisiones y seguimiento. Consultar a Alba prepara una pregunta editable en el chat. El usuario decide si la envía.

## Alcance y supuestos

- Cada fila es un corte acumulado de una partida. El último valor se conserva hasta el siguiente corte de esa partida. El avance se pondera por presupuesto vigente. El gasto incluye los pagos realizados. El saldo resta el gasto y los compromisos sin facturar al presupuesto reajustado.
- La proyección se ingresa o se estima de forma lineal a pedido. Compras anticipadas y gastos iniciales pueden distorsionar esa estimación. Un cambio de alcance o reajuste también puede bajar la brecha. La vista no certifica ahorro.
- La compra representa una cantidad acumulada homogénea con precios medios comparables. El consumo del ejemplo se calcula aparte con los archivos de materiales. Usar en corte precarga valores de referencia, sin inferir pagos.
- Las fichas creadas aquí pertenecen al presupuesto. No crean proyectos 3D, no importan facturas ni activan revisiones de los cinco agentes. Una anotación no autoriza pagos.
- La puerta guarda por cuenta firmada en `~/.local/state/bunker/presupuestos.sqlite`. La demo anónima comparte datos entre visitantes y admite solo ejemplos de prueba. Los cortes sobreviven al reinicio y son independientes del reinicio de la conversación. Si otra sesión guarda, el servidor responde 409 para evitar sobrescribir cambios.

## Pruebas focalizadas

Desde `backend/puerta`, con el entorno Python del proyecto, ejecuta `PYTHONPATH=../bunker-shared python -m unittest tests.test_presupuesto`.
Desde `pantalla`, con jsdom en NODE_PATH, ejecuta `node ../pruebas/presupuesto.cjs` y `node ../pruebas/panel.cjs`.
