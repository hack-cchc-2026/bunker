# conector-ejemplo

Muestra cómo un dato del software que ya usa una constructora llega a un agente de Bunker y cambia su aviso.

**El software es simulado y todos los datos son inventados.** No imita a ninguna marca, no usa cuentas ni claves, y no está conectado a la demo ni a la vista del gerente.

```bash
python backend/conector-ejemplo/mostrar.py      # antes, traer datos, después y una entrega rechazada
python backend/probar.py conector-ejemplo
```

## Qué hace
1. `software_simulado/` hace de programa externo. Entrega documentos sueltos: estados de pago, liquidaciones del mandante y abonos, con fechas `18/12/2026` y montos `"75.000.000"`. Solo tiene rutas de lectura.
2. `conector/traductor.py` los junta por estado de pago y los pasa al tema `contratos`. Anota en `origen` de qué documento salió cada dato.
3. `conector/traer.py` pide la entrega y reemplaza el archivo de una sola vez.
4. El agente de contratos revisa igual que siempre: no sabe que existe un conector.

En el ejemplo llega un abono de $75 millones y el aviso baja de $91,2 a $16,2 millones por cobrar.

## Reglas
- **Entra completo o no entra.** Se rechaza, con el motivo, si falta un dato, un monto o una fecha no se entiende, los totales no cuadran, un abono no tiene su estado de pago, es más antiguo que lo que ya hay o desaparece algo que Bunker ya sabía.
- **El software no confirma sus propios datos.** Tras traerlos, el supervisor dice que a lo pagado le falta una segunda fuente, como la cartola del banco.
- **Las condiciones del contrato no se tocan:** las confirmó una persona.
- **El texto de afuera no llega a los avisos.** Solo pasan números, fechas y folios con forma conocida.

## Qué faltaría para un software real
- Acceso de solo lectura que entregue la constructora, guardado fuera del repo, y un traductor para el formato de ese programa.
- Un reloj que lo corra y un aviso a una persona cuando una entrega se rechaza. Hoy el motivo solo se ve en la terminal.
- Una tabla que diga qué obra de afuera es cuál en Bunker. Hoy está escrita en `mostrar.py`.
- Guardar por el servicio `datos`, en una transacción. Hoy se reemplaza un JSON en una copia temporal, y `datos` solo lee.
- Notas de crédito, documentos anulados y entregas por páginas. Hoy una clase desconocida rechaza toda la entrega.
