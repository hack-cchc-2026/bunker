# notificaciones

Deja borradores para un cargo, con urgencia y acción recomendada. **No envía:** no hay correo ni WhatsApp conectados.

- Crítica: WhatsApp, a la brevedad. Media: correo, durante el día. Baja: resumen semanal. Son canales previstos.
- Un aviso repetido se actualiza. Si cambia después de decidido, vuelve a quedar pendiente.
- **Se aprueba lo que se leyó:** cada aviso trae una `huella`. Si cambió antes de decidir, responde 409 y hay que leerlo de nuevo.
- Decide el cargo al que va dirigido. El registro guarda qué decía el aviso en ese momento: `GET /v1/registro`.
- `datos_al` dice de cuándo son los datos. Todavía no hay un plazo que obligue a revisar de nuevo.
- `GET /v1/avisos` y `POST /v1/avisos/decision` usan la llave de la empresa: cada una ve y decide solo lo suyo.
- `BUNKER_BANDEJA` dice en qué archivo SQLite guardar. Sin ella, los avisos se pierden al apagar.
