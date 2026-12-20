# notificaciones

Deja borradores para un cargo, con urgencia y acción recomendada. Solo puede enviar por correo un aviso ya aprobado, y viene apagado. WhatsApp no está conectado.

- Crítica: WhatsApp, a la brevedad. Media: correo, durante el día. Baja: resumen semanal. Son canales previstos.
- Un aviso repetido se actualiza. Si cambia después de decidido, vuelve a quedar pendiente.
- **Se aprueba lo que se leyó:** cada aviso trae una `huella`. Si cambió antes de decidir, responde 409 y hay que leerlo de nuevo.
- **Si nadie decide a tiempo, sube.** Cada severidad tiene su plazo en `plazos.json`: 4 horas, un día o una semana. Son supuestos. Al vencer, el aviso queda marcado como escalado a «Gerente general», que también puede decidirlo. El registro lo anota. No se envía nada.
- El plazo corre desde que el aviso pide decisión. Que cambie el texto no lo reinicia.
- `POST /v1/avisos/escalar` recibe la hora, así se puede mostrar sin esperar. El orquestador lo llama con la hora real en cada revisión. El registro guarda la hora usada y la real.
- **Orden:** primero lo crítico; después, por la prioridad que calcula el orquestador. `orden_por` explica la cuenta. Cambiar la prioridad no reabre una decisión.
- Decide el cargo al que va dirigido. El registro guarda qué decía el aviso en ese momento: `GET /v1/registro`.
- `datos_al` dice de cuándo son los datos. No hay un plazo que obligue a revisar de nuevo; `datos_por_tema` guarda la fecha de cada tema, y con eso [Alba advierte si uno está viejo](../asistente/README.md#datos-viejos).
- `GET /v1/avisos` y `POST /v1/avisos/decision` usan la llave de la empresa: cada una ve y decide solo lo suyo.
- `BUNKER_BANDEJA` dice en qué archivo SQLite guardar. Sin ella, los avisos se pierden al apagar.

## Correo del aviso aprobado

Viene apagado y todavía no se ha probado con un envío real: las pruebas usan un Resend simulado.
- **Encender:** `BUNKER_CORREO=1` al partir `levantar.py`. **Apagar:** quitarla y reiniciar. Solo este servicio la recibe.
- Al aprobar, el gerente escribe a quién mandarlo (`enviar_a`, una sola dirección). Si lo deja vacío, aprueba sin enviar. Ni el texto del aviso ni el modelo eligen la dirección.
- Sale con [Resend](https://resend.com) el texto que se aprobó. Un aviso rechazado, pendiente o con `huella` vieja no sale.
- **Un correo por aviso aprobado:** el envío queda guardado en la bandeja y va con `Idempotency-Key`. Una demo que parte de cero tiene avisos nuevos: aprobarlos otra vez sí manda otro correo.
- Si Resend falla o falta la llave, la aprobación queda igual y la pantalla dice el motivo. «Enviado» significa que Resend lo aceptó, no que alguien lo leyó.
- La llave se lee de `~/.config/hack/resend-alba.env` (o `BUNKER_CORREO_LLAVE_ARCHIVO`), con `RESEND_ALBA_API_KEY` y `RESEND_ALBA_FROM`. No va en el repositorio ni en los registros.

## Semáforo del gerente
`GET /v1/semaforo`, con la llave de la empresa: una fila por obra con `nombre`, `color`, `razon`, `revisada_al`, `datos_al`, `datos_por_tema`, `por_decidir` y `escalados`. La peor va primero.

| Color | Cuándo |
|---|---|
| `rojo` | Hay un aviso crítico por decidir, aunque la revisión sea vieja. Si ya se aprobó cómo cubrir la falta de caja, sigue rojo y la razón dice que falta la respuesta de la inmobiliaria; si la falta cambia, vuelve la razón normal |
| `sin_revisar` | Nunca se revisó, o la última revisión tiene 26 horas o más |
| `amarillo` | Queda algo abierto, faltó revisar una parte o los datos tienen más de 7 días (`BUNKER_DATOS_VIGENTES_DIAS`; `levantar.py` lo apaga, porque los ejemplos tienen una fecha fija). Un aviso ya decidido cuenta: decidir no es resolver |
| `verde` | Se revisó completa y no queda nada abierto |
