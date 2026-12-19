# Bunker: la demo y las reglas del agente (T2)

Viernes 18-12-2026. **Aprobada por Francisco el 18-12, 23:10.** Cifras de un edificio ficticio, con supuestos sin validar.

## Cliente y dueño
**Cliente:** la constructora mediana que construye para inmobiliarias. **Dueño del agente:** su gerente de finanzas.
La inmobiliaria y el contratista están en la demo como quien le paga y a quien ella paga. El mismo motor sirve a los tres.

**En una frase:** Bunker vigila la caja de cada obra, avisa antes de que falte plata y deja lista la decisión.

## La demo: «la inmobiliaria empieza a pagar a 75 días»
Obra: el edificio de 80 departamentos de T3, vista desde la constructora.

1. **Calma.** Con pago a 30 días, la caja nunca baja de $419 millones.
2. **Señal.** La inmobiliaria avisa que pagará a 75 días. Se carga el dato.
3. **Aviso.** El agente recalcula y dice qué mes falta plata, cuánto y por qué.
4. **Opciones.** El Consejero simula y compara:
   - **Pagar 4 semanas más tarde a los contratistas:** la constructora queda con $60 millones a favor, pero al eléctrico le faltan $36 millones. El agente lo advierte y no lo recomienda.
   - **Comprar terminaciones por anticipado:** ahorra $4 millones, pero la falta de caja sube a $474 millones. Por ahora, no.
   - **Línea de crédito:** alcanza justo y cuesta $15 millones. Es el plan B.
   - **Acordar un calendario de pago con la inmobiliaria, a 45 días:** en la cuenta mensual, la caja no baja de $190 millones y no tiene costo financiero. **Es la recomendada.**
5. **Decisión.** El gerente aprueba y queda el mensaje redactado. Lo envía una persona.
6. **Respuesta.** Si la inmobiliaria acepta, la curva cambia. Si no, el agente propone solo la línea de crédito.

**Cierre:** una constructora puede salvar su caja quebrando a su contratista. Bunker muestra ese costo antes de decidir.

## Los 8 datos de una obra
| # | Dato | ¿Está en la API? |
|---|---|---|
| 1 | Contrato: monto, plazo, anticipo, retención y multa | Falta |
| 2 | Caja de hoy y línea de crédito disponible | Caja sí, línea falta |
| 3 | Estados de pago: monto y fechas de presentado, aprobado y pagado | Monto, presentación, pago anunciado y pago real sí; aprobación falta |
| 4 | Costos por partida y mes: proyectado y real | Sí |
| 5 | Pagos por vencer: a quién, cuánto y cuándo | Solo por mes |
| 6 | Compras pendientes: precio presupuestado y cotizado | Falta |
| 7 | Avance de la obra: programado y real | Falta |
| 8 | Supuestos: UF, dólar, tasa y costos | Sí, salvo costos |

Para la demo bastan 2, 3, 4 y 6, más el plazo de pago.

## Reglas del agente
**Qué mira hoy:** la caja proyectada, los estados de pago anotados y los supuestos. Lo hace cada mañana a las 7:00, si se programa al instalar, al anotar un cobro o un correo y al aprobar un cierre de mes.

| Cuándo avisa | Nivel |
|---|---|
| La caja proyectada queda bajo cero | Rojo |
| El peor mes no cubre un mes de gastos | Amarillo |
| Un pago pasó su fecha, no llegó y por eso falta caja | Amarillo |
| Un supuesto cambió 3 % o más | Pregunta si lo actualiza |

Hoy funcionan la primera, la tercera y la última; falta la del peor mes que no cubre un mes de gastos. No repite un aviso si nada cambió.

**Qué redacta:** el aviso al gerente y el cobro o calendario de pago para la inmobiliaria. La solicitud de reajuste está pendiente: todavía no la redacta.

| Hace solo | Pide aprobación | Nunca hace |
|---|---|---|
| Leer, calcular, simular, avisar en la app y redactar | Cambiar la proyección o un supuesto, cerrar el mes, dar por bueno un mensaje | **Enviar, pagar o firmar** |

- Las cifras salen del motor. La IA explica, compara y redacta.
- Toda opción muestra su efecto en la constructora **y** en el contratista.
- Si falta un dato, lo pide. No lo toma como cero.
- **Cómo se corrige:** la persona edita o rechaza y escribe el motivo. Queda registrado quién y cuándo, y el motivo si rechaza.
- **Qué necesita en una empresa real:** planilla de la obra, cartola, facturas y una persona que apruebe.

## Por resolver
1. **Cifra del pago a 75 días: resuelta.** Francisco aprobó partir sin traspaso del atraso a los contratistas; el traspaso se muestra como opción del Consejero.

   | | Caja en el peor mes | Primer mes sin caja |
   |---|---|---|
   | Paga a 30 días | +$419 millones (julio 2027) | No falta |
   | **Paga a 75 días, sin traspaso** | **−$315 millones (marzo 2027)** | **Enero 2027** |

   - `modelo/`, `motor/` y el Consejero dan los mismos $315 millones, calculados por separado en `modelo/` y `motor/`.
   - Enero supone que el estado de pago de diciembre también se paga a 75 días. Si ese se paga a 30, el primer mes sin caja es febrero; el monto no cambia.
   - Si la constructora traspasa todo el atraso, se salva (peor saldo +$239 millones), pero al contratista eléctrico le faltan $62 millones en marzo; sin traspaso su mínimo es +$21 millones.
   - Son cifras de un edificio ficticio, con supuestos sin validar.
2. **Validar con mentores el sábado:** plazo real de pago, si se traspasa el atraso y quién decide en la constructora.
