# agente-financiamiento

«La inmobiliaria no me paga: ¿hago factoring o pongo caja propia?» Compara las salidas con el motor de Bunker. Sin IA.

- **Lee** (`financiamiento.json`): la caja de la obra, los días pactados y avisados, la cotización de factoring y la línea del banco.
- **Entrega:** `financiamiento/pago/salida`, solo si la caja propia no alcanza. `POST /v1/comparar` da las salidas lado a lado; para la pantalla se pide por el orquestador, `GET /v1/financiamiento?obra_id=`.
- **Decide:** gerente general, porque es endeudar la empresa o ceder sus facturas. Es el plan B de `agente-caja`, que primero propone acordar un calendario de pago sin costo.

## Qué responde
1. **`equilibrio_dias`:** el último día en que pueden pagar sin que la caja propia cruce la línea roja. Hasta ahí no conviene pagar por adelantar plata.
2. **Qué cuesta cada salida** en el horizonte: caja propia, línea, factoring o combinar las dos últimas. Recomienda la más barata que alcanza.
3. **`tasa_equilibrio_pct`:** si el banco cobrara esa tasa mensual, la línea costaría lo mismo que el factoring.

En la obra inventada, pactado a 30 días y avisado a 75: la caja propia aguanta 56 días. El factoring solo cuesta $56,9 millones en 10 meses; combinado con la línea, $39,4 millones, y en esos 10 meses la deuda queda pagada.

## Cómo calcula
- **Factoring:** cada factura se cede al presentarla. Ahí entra el adelanto y desde ahí corre el descuento, hasta que paga el cliente; se suma la comisión sobre la factura. La que ya está presentada se cede el mes que viene. El resto de la factura llega cuando paga el cliente. Se prueban todas las combinaciones de estados de pago del horizonte.
- **Línea:** gira lo justo para no cruzar la línea roja y paga interés cada mes. No pasa del cupo ni de la tasa máxima legal.
- **`ceder`:** qué facturas se ceden en `factoring` y `mixta`, una fila por factura, con el mes en que se esperaba cobrarla. Con `presentada: false` la factura todavía no existe según el plan y hoy no se puede ceder. No trae número de factura: el plan no lo tiene.

## Límites
- **Las condiciones son inventadas:** 90 % de anticipo, 1,5 % mensual, 0,3 % de comisión, línea al 0,8 % y cupo de $200 millones. Hay que cambiarlas por una cotización real.
- **Falta confirmar el máximo legal del factoring.** La línea respeta la tasa máxima; el factoring no la revisa. Las dos facturas del ejemplo superan las 5.000 UF, y sobre ese monto el máximo publicado el 15-12-2026 es 10,05 % anual para deudas en pesos. Nuestro 1,5 % mensual es 18 %. La Ley 18.010 incluye el descuento de documentos, pero no encontramos una fuente que lo resuelva para el factoring: debe confirmarlo un abogado. Con 0,83 % mensual la recomendación es la misma y la combinación cuesta $24 millones.
- El costo es lo que se paga a terceros. Poner caja propia figura en $0: no cuenta lo que esa plata rendiría en otra parte.
- Supone que todos los estados de pago se atrasan igual. Cada uno se cede entero, al 90 %.
- **Un adelanto menor puede salir más barato y no se compara.** Con 60 % la combinación costaría $29,6 millones en vez de $39,4, porque se adelanta menos plata. A cambio, la deuda más alta sube de $169,7 a $174 millones; con 50 % llega a $198, casi todo el cupo. Falta confirmar con una empresa de factoring si lo acepta.
- Con responsabilidad, si el cliente no paga hay que devolver el adelanto. Eso no está en la cifra.
- **«Alcanza» vale hasta el final del horizonte**, 10 meses en el ejemplo, que es el máximo. Desde unos 99 días de pago puede quedar deuda al mes 10, y se informa. Con atrasos mucho más largos, la falta podría aparecer después de ese mes sin que se vea. Por qué no 6: ahí salía más barata otra combinación, $35,7 millones, pero al mes siguiente necesitaba una línea de $265,8 millones y el cupo es de $200. La deuda con el banco que queda viva se informa en `deuda_final_clp`, pero sus intereses posteriores no están en el costo.

Los 56 días, la falta de $314,9 millones, el costo de ceder facturas por 75 días y los $39,4 millones de la combinación calzan con cálculos hechos aparte, sin ver este código.
