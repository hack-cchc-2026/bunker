# Alba por teléfono

Cuando a una obra le va a faltar caja, Alba llama al gerente de finanzas, se lo explica y responde sus dudas. **Asesora: no cobra, no aprueba, no paga y no llama a terceros.** Es opcional; la demo funciona sin ella.

| Le preguntan | Hace |
|---|---|
| «¿Quién me tiene que pagar?» | Responde con los datos de la obra |
| «¿Y si me pagan a 90 días?» | Pide el cálculo a `motor/` y cuenta el resultado |
| «Dile al equipo que…» | Lo deja escrito para el equipo. Nadie lo ejecuta solo |
| «Transfiere la plata» | Se niega: eso lo hace una persona |

## Cómo funciona
```
llamar.py ──► Twilio ──► celular
                 │
            ElevenLabs   escucha, conversa y habla
                 │  con clave, por internet
             puerta.py   tres funciones: /obra, /simular y /anotar
                 │
            API de Bunker (19005)   calcula; no guarda nada
```
**Las cifras salen del motor, no de la IA.** `llamar.py` las pide antes de llamar y `puerta.py` durante la conversación.

## Cómo correrlo
Necesitas la API en 19005, `cloudflared`, y cuentas de ElevenLabs y Twilio. En `~/.config/hack/` (permisos 600):

| Archivo | Contenido |
|---|---|
| `elevenlabs.env` | `ELEVENLABS_API_KEY` |
| `alba-puerta.env` | `ALBA_PUERTA_CLAVE`, una clave larga inventada por ti |
| `twilio.env` | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMERO` |

Desde `telefono/`:
```
uvicorn puerta:app --host 127.0.0.1 --port 19011
python3 tunel.py                                        # publica solo la puerta y prepara a Alba
python3 llamar.py llamar +569XXXXXXXX --autorizado
python3 llamar.py resultado                             # la conversación escrita
```
También se puede conversar desde el navegador, con el enlace de prueba que da ElevenLabs para la asistente. Cada conversación gasta saldo: no lo publiques.

`BUNKER_API` y `BUNKER_OBRA` cambian la dirección de la API y la obra. `BUNKER_TELEFONO_PAGINA=<archivo.html>` muestra lo anotado en una página.

## Cuidados
- La puerta exige clave, tiene un tope de 200 usos por hora y no expone el resto de la API.
- Alba dice al saludar que es una inteligencia artificial. Solo se llama a quien aceptó: por eso se pide `--autorizado`.
- Ninguna llave, teléfono ni identificador está en este repositorio.
- **Con datos reales no se debe usar así:** la voz y los montos pasan por servicios externos. Aquí la obra es inventada.

## Pruebas y límites
`python -m unittest` desde `telefono/`. No llaman a nadie ni usan internet. Lo que pasó en llamadas reales está en [EVALUACION.md](EVALUACION.md).
- **El teléfono no siempre conecta:** varias llamadas de prueba dieron «ocupado» y no sabemos por qué.
- Lo que se decide por teléfono queda como nota. La aprobación sigue siendo en la pantalla.
- No compara la línea de crédito ni el efecto en el contratista con cifras: eso lo hace el Consejero, en la pantalla.
