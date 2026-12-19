# agente-materiales

Dice qué material se gastó de más y cuál está por acabarse. Sin IA y sin cámara.

**Lee** (`datos/ejemplos/constructora-demo/edificio/materiales.json`, inventado): por material, avance de su partida, presupuesto total, despachado, en bodega, precio, consumo por día corrido, plazo de entrega y fecha en que llega el pedido, si hay.

**Entrega**
- `materiales/<id>/sobreconsumo`: lo usado (despachado menos bodega) pasa en más de 5 % lo que corresponde al avance. El impacto es toda la diferencia por el precio. Va en `efecto_caja.costo_clp`, porque habrá que reponerlo.
- `materiales/<id>/quiebre`: el material se acaba antes de que llegue más. Avisa desde 3 días antes del último día para pedir. Es crítico si ese día ya pasó. Sin monto ni días de atraso: no los inventa.

**Respaldo:** guías de despacho, conteo de bodega y libro de obra.

**Decide:** la diferencia, el administrador de obra, para que no la revise solo quien cuida la bodega. El pedido, el encargado de compras. No acusa de robo: dice que falta explicar una diferencia.

## Límites
- El 5 % y los 3 días son supuestos por validar con una empresa.
- Si un material viene mal, no revisa ninguno y el estado queda en `error`.
- Supone que el pedido en camino trae lo suficiente: no mira la cantidad.
- Supone que nada del material de más está ya en la proyección de caja.
