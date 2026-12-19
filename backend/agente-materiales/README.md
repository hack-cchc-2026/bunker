# agente-materiales (por construir)

Compara lo comprado y despachado con el avance de la obra. Sin IA y sin cámara.

**Datos que lee** (`datos/ejemplos/constructora-demo/edificio/materiales.json`): fecha, avance de la obra y, por material: presupuesto total, despachado, en bodega, precio, consumo diario, plazo de entrega y si hay un pedido en camino.

**Qué entrega**
- `materiales/<id>/sobreconsumo`: lo usado (despachado menos bodega) supera lo que corresponde al avance. Impacto: la diferencia por el precio. Va también en `efecto_caja.costo_clp`, porque habrá que reponerlo.
- `materiales/<id>/quiebre`: la bodega dura menos que el plazo de entrega y no hay pedido. Sin monto. Dice el último día para pedir.

**Respaldo:** total de las guías de despacho, como segunda fuente de lo despachado.
**Decide:** jefe de bodega o encargado de compras. No acusa de robo: dice que falta explicar una diferencia.
