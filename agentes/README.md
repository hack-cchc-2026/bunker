# Agentes (T7)

El **Vigía** lee la obra, detecta si faltará caja, deja un aviso y espera la decisión de una persona. Hecho con LangGraph durante el evento.

```
leer → explicar → avisar → esperar (pausa) → registrar
  └ sin novedad: fin    └ ya avisado: fin
```

- **Calcula el motor** (`api/cierre.py`). La IA solo redacta la causa; si agrega cantidades o no responde, va una plantilla.
- **Pausa:** `interrupt` de LangGraph. La memoria queda en Postgres (`bunker_grafo`), así que se puede decidir días después o tras un reinicio.
- **No repite:** un aviso igual no se duplica; si cambian las cifras, se actualiza.
- **Cuándo actúa:** todos los días a las 7:00 (`hack-vigia.timer`) o con `POST /proyectos/{id}/vigia`.

| Consulta (puerto 19007) | Entrega |
|---|---|
| `POST /proyectos/{id}/vigia` | Revisa la obra ahora |
| `GET /avisos?proyecto=&estado=` | Bandeja de avisos |
| `POST /avisos/{id}/decidir` | `{"estado": "aprobado\|editado\|rechazado", "persona": "...", "motivo": "..."}` |
| `GET /vigia/grafo` | Diagrama Mermaid generado desde el código |

## Uso
`pip install -r requirements.txt` · `python vigia.py [proyecto]` · `python -m unittest` (necesita Postgres; borra su obra de prueba)

Variables: `BUNKER_DB`, `BUNKER_LLM_URL`, `BUNKER_LLM_MODELO`, `BUNKER_LLM_LLAVE`. Por defecto usa el modelo local.

## Límites
- Aprobar registra la decisión, pero no cambia la proyección. Proponer acciones es del Consejero (T12).
- Dice el mes en que falta caja, no la semana (T9).
- `valor_hoy` de los supuestos no se actualiza solo.
- `persona` no se verifica: los permisos son T25.
- El control de cifras revisa números y cantidades, no si la frase está bien interpretada.
- Recargar el ejemplo con `api/datos.py` borra los avisos de esas obras.
