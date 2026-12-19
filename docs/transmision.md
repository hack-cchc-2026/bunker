# Transmisión de pagos | T54

## Ejecución local desde la raíz

```sh
python3 motor/ejemplo_cadena.py
python3 agentes/transmision.py contratista --fechas '{"EP1":"2027-01-20"}' --limitar constructora
python3 -m unittest discover -s motor
```

Ejemplo sintético independiente de T3. La inmobiliaria debe $100 millones el 6 de enero. La constructora tiene $10 millones disponibles después de sus costos y debe $60 millones ese día. El contratista inicia con $10 millones y paga $60 millones en remuneraciones el 10. Si EP1 pasa al 20, honrar EP2 el 6 exige financiar $50 millones. Si se limita el pago a la caja disponible, el contratista recibe $10 millones el 6 y $50 millones el 20. El día 10 le faltan $40 millones. La deuda vencida y el déficit son magnitudes distintas.

## Revisión de motores en la base 5ded66b y T50

- cobros.dias_de agrupa en intervalos de 15 días y anotar admite constructora. Conservar la fecha original para el cálculo diario.
- acciones.construir desplaza grupos de materiales y subcontratos por semanas. falta_caja reparte atrasos entre meses e incluye retenciones. La nueva ruta vincula cada cuota individualmente. No aplicar ambas perturbaciones al mismo saldo.
- ventas.simular y macro.reajuste calculan escenarios mensuales. Para transmitir una venta usar su fecha de abono y el monto libre después de deuda e impuestos, o registrar esos egresos aparte una sola vez. No atribuir una fecha diaria a una cifra mensual sin respaldo.
- plazos.desde_fuentes reconcilia aritméticamente lo liquidado según la entrada. El conector debe verificar la conciliación bancaria y evitar duplicación de cuentas y documentos entre obras.

## Contrato de integración

Instanciar Transmision(lector, rol_autorizado) por cadena y sesión en un proceso de confianza. Cada revisar vuelve a leer una instantánea completa. El lector debe entregar el esquema de motor/ejemplo_cadena.py. También se acepta --archivo con ese JSON. La versión debe cambiar al sustituir datos. La última lectura en memoria solo controla el corte y versiones consecutivas. El origen debe garantizar orden y persistencia. Una lectura inválida detiene el cálculo.

Usar tres cuentas CLP al mismo cierre. ERP contiene solo documentos externos. Registrar cada cuota interna una vez en obligaciones con ID canónico, pagador, receptor, vencimiento contractual, fecha prevista, total y parte liquidada ya contabilizada por ambos bancos. Separar retenciones. Los conectores deben cotejar ambas contabilidades antes de usar el modelo. Si una parte carece de permiso o datos, no inferir su caja.

Las fechas de escenario sustituyen únicamente previsiones pendientes en una copia. Las obligaciones sin límite se proyectan completas aunque requieran fondos, sin modelar costo financiero. Para pagadores limitados se procesan primero movimientos externos netos y después obligaciones elegibles por vencimiento e ID. Se admite abono parcial, reintento diario y uso de fondos recibidos ese día. Son hipótesis de estrés, sin orden de pago ni modificación contractual. Vencido significa fecha contractual anterior al día observado. Los resultados incluyen el cierre inicial. No se modelan horas, feriados ni demora interbancaria.

## Vistas que debe consumir el agente

| Rol | Pregunta prioritaria propuesta | Visualización sugerida |
|---|---|---|
| Inmobiliaria | ¿Alcanzan los abonos de escrituras para cubrir obra y deuda? | Calendario de escrituras y pagos con curva de caja |
| Constructora | ¿Qué brecha debo financiar para cumplir los subcontratos? | Cobros y desembolsos enfrentados, saldo y deuda vencida |
| Contratista | ¿Qué abono falta antes de remuneraciones? | Fechas de abono, saldo mínimo y cuentas vencidas |

Validar prioridades con Finanzas. Cada respuesta lleva datos del rol, versión, horizonte y política. Los importes del panel son transferencias internas acumuladas. La serie diaria muestra liquidez y vencidos. Un atraso resuelto puede mantener la alerta del horizonte. El rol se debe fijar con permisos del servidor. La interfaz local no autentica usuarios. No exponer el lector ni aceptar rutas o cambios arbitrarios de terceros. El componente aún no está registrado en el agente en vivo ni conectado a bancos, MCP o ERP reales.
