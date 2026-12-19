# agente-planificacion (por construir)

Compara el avance real con el programado. Sin IA.

**Datos que lee** (`planificacion.json`): fecha, gasto general por día y, por partida: inicio, término, avance real y si es crítica.

**Qué entrega**
- `planificacion/<partida>/atraso`: días de atraso de una partida crítica, como rango. Impacto: los días por el gasto general diario.
- Una partida atrasada que no es crítica se avisa como baja y sin días de obra.

**Efecto en la caja:** los días van en `efecto_caja`. El motor calcula la plata: no se suma además como costo.
**Respaldo:** informe de la inspección técnica, como segunda fuente del avance. **Decide:** administrador de obra.
