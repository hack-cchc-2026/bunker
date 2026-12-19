# Cifras finales de la demo

Lo genera `scripts/cifras.py` desde el motor y el modelo. No editar a mano. Una prueba avisa si queda viejo.

**El edificio es ficticio y sus supuestos no están validados.** Los montos muestran cómo decide el agente. No son un promedio del rubro ni un ahorro medido en una empresa.

## Lo que se dice en la demo

| Cifra | Valor | De dónde sale |
|---|---|---|
| Caja mínima si pagan a 30 días | $419 millones, julio de 2027 | `api/cierre.py` |
| Lo que falta si pagan a 75 días | $315 millones, marzo de 2027 | Motor y `modelo/`, por separado |
| Primer mes sin caja | enero de 2027 | `api/cierre.py` |
| Caja al final, aun pagando tarde | $684 millones, si la obra no se detiene | `api/cierre.py` |
| Plazo más largo que aguanta la constructora | 56 días | `modelo/edificio.py` |
| Plazo que propone el agente | 45 días: el más largo, de 15 en 15, sin quedar bajo cero | `agentes/acciones.py` |
| Mejora del peor mes si la inmobiliaria acepta | $505 millones | Resta de los dos peores meses |

## Cada camino, para las dos empresas

| Camino | Peor caja de la constructora | Peor caja del contratista eléctrico | Costo para la constructora |
|---|---|---|---|
| Seguir igual, con pago a 75 días | −$315 millones | $21 millones | — |
| Acordar un calendario de pago con la inmobiliaria | $190 millones | $21 millones | Sin costo financiero |
| Pagar más tarde a contratistas y proveedores | $60 millones | −$36 millones | Sin costo financiero |
| Comprar por anticipado | −$474 millones | $21 millones | Ahorra $4 millones |
| Usar una línea de crédito | $0 millones | $21 millones | $15 millones |

- Los $315 millones suponen que **todos** los estados de pago que siguen se pagan a 75 días, como dice el correo de la demo. Si se atrasa solo el estado de pago 10, en enero de 2027 quedan $2 millones: no falta, pero el margen es muy justo. La pantalla muestra los dos casos. Las opciones se comparan con el atraso de todos.
- La línea es de $319 millones y no de $315 millones, porque también cubre los intereses de los primeros meses.
- Seguir igual supone que todos los pagos se hacen aunque falte caja. Con saldo negativo eso no ocurre: alguien deja de cobrar.
- Al contratista se le simula solo el atraso que le traspasa la constructora.

## Impacto: cómo decirlo

- **Sí:** «En este edificio, el acuerdo evita que falten $315 millones y evita pagar $15 millones por una línea de crédito».
- **No:** «Bunker ahorra $315 millones». Es plata que falta en un mes, no una pérdida: la caja final es la misma con el acuerdo.
- **No:** sumar las dos cifras. Son dos salidas al mismo problema.
- **No:** mezclar estas cifras con las del cobrador, el lector de contratos, la proyección económica o el cálculo de un piloto. Son ejemplos aparte y [no están conectados a la demo](arquitectura.md#qué-está-conectado-y-qué-es-solo-código).

## ¿Y si un supuesto está mal?

Cambiamos un supuesto a la vez, con pago a 75 días.

| Supuesto | Peor caja de la constructora | Aguanta hasta |
|---|---|---|
| Caso de la demo | −$315 millones | 56 días |
| Caja propia al partir: la mitad | −$375 millones | 52 días |
| Caja propia al partir: el doble | −$196 millones | 63 días |
| Sin anticipo | −$622 millones | 39 días |
| Anticipo de 5 % | −$464 millones | 47 días |
| Anticipo de 20 % | −$110 millones | 67 días |
| Retención de 10 % | −$427 millones | 46 días |
| Gastos generales de 12 % del contrato | −$448 millones | 47 días |
| Gastos generales de 14 % del contrato | −$538 millones | 41 días |
| Más mano de obra propia y menos subcontratos (25 % y 20 %) | −$334 millones | 54 días |

**Falta caja en los 9 casos.** El monto va de $110 millones a $622 millones: lo firme es el problema, no la cifra exacta.
En 2 casos no aguantaría 45 días: sin anticipo (39 días); gastos generales de 14 % del contrato (41 días). Ahí el agente tendría que proponer un plazo más corto.

## El límite de los 45 días

**No decir «con el acuerdo la caja nunca baja de $190 millones».** La cuenta es mensual y reparte un pago a 45 días por mitades entre dos meses. Un pago real llega entero:

| Cada pago llega | Peor caja de la constructora |
|---|---|
| Mitad un mes después y mitad dos meses después (así calcula la demo) | $190 millones |
| Entero, un mes después | $419 millones |
| Entero, dos meses después | −$67 millones |

- El edificio no trae el día de cada pago, así que no sabemos cuál de los casos ocurriría.
- La pantalla lo advierte junto a la opción elegida, con la cifra de cada obra.
- Por eso conviene acordar la fecha de cada pago, y no solo un número de días.
- La cuenta mensual tampoco muestra si falta caja unos días dentro de un mismo mes.

## La línea de crédito según la tasa

| Tasa mensual | Costo | ¿Se puede cobrar por ese monto? |
|---|---|---|
| 0,6 % | $11 millones | Sí |
| 0,8 % | $15 millones | Sí |
| 1,0 % | $19 millones | No: supera el máximo legal |
| 1,5 % | $29 millones | No: supera el máximo legal |

- La demo usa 0,8 % mensual, un supuesto del equipo. La línea equivale a unas 7.700 UF.
- Sobre 5.000 UF, el máximo es 10,05 % anual, cerca de 0,84 % mensual, para operaciones en pesos de 90 días o más ([CMF, 15-12-2026](https://www.diariooficial.interior.gob.cl/publicaciones/2026/12/15/44624/01/2918444.pdf)). Cambia cada mes.
- El costo es solo interés. No incluye impuesto de timbres, comisiones ni garantías.
- La recomendación no cambia con ninguna de estas tasas.
