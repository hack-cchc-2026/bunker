# Alba: voz para la pantalla de Bunker (T31)

Le preguntas algo, lo explica hablando y la pantalla cambia en la palabra justa. Página aparte: `pantalla/consejo.html` sigue funcionando sin ella.

```
uvicorn servidor:app --host 127.0.0.1 --port 19008     # desde alba/, con las API en 19005 y 19007
```
Ver: http://127.0.0.1:19008/mando.html

| Dile | Hace |
|---|---|
| «¿Cómo estamos?» | Cuenta el estado del caso |
| «¿Y si nos pagan a 75 días?» | Pide el cálculo al Consejero y cuenta el resultado |
| «¿Y si les pagamos más tarde a los contratistas?» | Elige esa opción y muestra a quién perjudica |
| «¿Y una línea de crédito?», «¿qué me recomiendas?», «léeme el mensaje» | Muestra y explica |
| «Aprueba», «envía», «rechaza» | Se niega: **eso lo hace una persona con el botón** |

## Sígueme mientras hablo (en vivo)
Cuentas el caso con tus palabras y la pantalla cambia a medida que hablas, sin que Alba te interrumpa. «Avisa que pagará a 75 días» calcula; «pagar más tarde a los contratistas» elige esa opción; «el contratista queda sin caja» muestra su gráfico. Las señales están en `SENALES`, en `pantalla/alba-guion.js`, y siguen el guion del pitch.
Para que conteste en voz alta, nómbrala: «Alba, ¿qué me recomiendas?». Con «Parar» deja de escuchar.

## Un solo origen
El navegador habla solo con este servidor (`reenvio.py`): `/api/caja/*` va a la API y `/api/agentes/*` a los agentes.

- Pasan la cookie `bunker_sesion`, el cuerpo (hasta 10 MB), su tipo y de qué página viene (`Origin` y `Sec-Fetch-Site`). Cualquier otro encabezado se descarta: nadie inventa su identidad.
- Qué obra ve cada persona lo deciden la API y los agentes. Sus códigos (401, 403, 429) vuelven iguales.
- Un pedido que cambia algo se rechaza si viene de una página de otra dirección o puerto.
- Con `BUNKER_LOGIN=1`, la voz y `/api/entender` también piden sesión. Si la API no responde, no pasa nadie.
- `BUNKER_CAJA_URL` y `BUNKER_AGENTES_URL` dicen dónde están los servicios (por defecto, 127.0.0.1:19005 y 19007).

## Conversar por voz (T106)
Botón «Conversar con Alba», solo con login. Un agente de ElevenLabs escucha y habla; las cifras las pide el navegador a Bunker con la sesión de la persona.

1. `POST /api/voz/sesion` (`conversacion.py`) revisa la sesión y devuelve una conexión firmada que vence a los 15 minutos. La llave no sale del servidor. Máximo 20 por persona cada 10 minutos.
2. El navegador se conecta directo a ElevenLabs (`pantalla/alba-llamada.js`).
3. Cuando Alba necesita un dato, llama a una de cinco herramientas (`pantalla/alba-herramientas.js`): `ver_obras`, `ver_caja`, `simular_atraso`, `ver_opciones` y `mostrar`. Ninguna aprueba, envía ni paga.

- **El permiso lo pone el servidor,** no las instrucciones de Alba: una obra ajena responde 403 y ella dice «no tienes acceso a esa obra».
- `simular_atraso` primero calcula sin guardar. Solo si falta caja deja una propuesta, igual que el botón, y lo dice. No toca una salida ya aprobada.
- **Quién es Alba** está en `agente-voz.json`: instrucciones, primera frase, voz y límites. Para publicar un cambio: `python alba/agente_voz.py`. Se puede repetir. Los identificadores quedan en `~/.config/hack/bunker-voz-agente.json`.
- **Privacidad:** no se graba el audio y el texto se borra a los 2 días. ElevenLabs y el modelo de lenguaje del agente reciben lo que se habla o escribe y todo lo que devuelven las herramientas, aunque Alba no lo diga. Por ahora, solo obras inventadas.
- Cada llamada dura 5 minutos como máximo y se corta tras 2 minutos de silencio. Sin micrófono o sin HTTPS, la misma conversación sigue por escrito. Si ElevenLabs falla, queda la Alba de siempre.
- Probar con el agente real, por escrito: `BUNKER_SESION=<cookie> node alba/conversar.mjs <dirección> <obra> "¿Cómo está mi obra?"`. Gasta cuota.

## Cómo funciona
- **Entender** (`pantalla/alba-guion.js`): primero reglas. Si no calzan, el modelo local elige una acción de una lista cerrada; no escribe lo que Alba dice.
- **Decir:** frases con las cifras que entregan las API. Las marcas `[[contratista]]` indican en qué palabra cambia la pantalla.
- **Mover:** usa los mismos controles que una persona. No toca Aprobar, Rechazar, Aceptaron ni No aceptaron.
- **Avisar sola:** si el caso cambia en la pantalla, lo cuenta sin que le pregunten.

## Voz
- **Voz local, de respaldo en la demo y la indicada con datos reales:** `voz_local.py`, con Piper (voz mexicana o argentina) o Kokoro. Corre en el procesador, sin llave, y ningún texto sale del servidor. Se elige con `BUNKER_VOZ_LOCAL`. Instalación: un entorno de Python 3.11 con `piper-tts kokoro-onnx fastapi uvicorn`, los modelos en `BUNKER_VOZ_MODELOS` y `uvicorn voz_local:app --uds <socket>`; el socket va en `BUNKER_VOZ_SOCKET`. Modelos: [piper-voices](https://huggingface.co/rhasspy/piper-voices) y [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx). Piper es GPL-3.0 y la voz argentina se entrenó con datos CC BY-SA 4.0: el repo no incluye ninguno.
- **ElevenLabs, la que se oye en la demo** (modelo `eleven_v4`; si falla, `eleven_multilingual_v2` y después la voz local)**:** `~/.config/hack/elevenlabs.env` (permisos 600) con `ELEVENLABS_API_KEY` y `ELEVENLABS_VOICE_ID`. Si está, se usa primero, y los textos que dice Alba, con los montos de la obra ficticia, se envían a ElevenLabs. Sin ese archivo, no se envía nada a ElevenLabs.
- Lo ya dicho queda en `.cache-voz/` y no se genera de nuevo.
- Sin llave, usa la voz del navegador. Si no hay, muestra subtítulos.

## Micrófono
Chrome reconoce la voz con un servicio de Google: el audio sale del computador. Además exige HTTPS o `localhost`. Desde otro computador, abre un túnel y entra por http://localhost:19008/mando.html:
```
ssh -N -L 19008:127.0.0.1:19008 USUARIO@SERVIDOR
```
Siempre se puede escribir en vez de hablar.

## Pruebas y límites
`node --test *.test.mjs` · `python -m unittest`. No escriben en la base.
- En vivo reconoce las frases del guion y otras parecidas, no cualquier forma de decirlo. El reconocimiento con micrófono real está por probar.
- Preguntar por un plazo nuevo crea una propuesta en esa obra, igual que el botón. Para ensayar usa `?obra=<copia>`.
- Si ya escribiste tu nombre o un motivo, o corregiste el mensaje, hablar no cambia la opción marcada ni el plazo.
- Si alguien decide desde otro computador, se entera al recargar o al preguntarle.

## Avatar 3D
`pantalla/avatar.js` dibuja a Alba como analista financiera sobre el centro de mando. Los labios siguen la letra que suena (`bocaDe`, en `alba-guion.js`) y se abren según el volumen. Mira lo que está mostrando, parpadea y ladea la cabeza cuando escucha.
- Hay cuatro figuras; parte la 3, de traje café. Se cambian con los botones junto al avatar o con `?figura=1` a `4`, y el navegador recuerda la elección.
- Cada figura pesa cerca de 4 MB; solo se descarga la que se usa. Si el equipo no llega a 40 cuadros por segundo, baja la nitidez y después los cuadros.
- Sin 3D, o si falla la carga, queda la esfera y todo lo demás funciona. Con «reducir movimiento» deja quietos el cuerpo y la cabeza; siguen los labios, el parpadeo y la mirada.
- Es una figura genérica, no una persona real. Modelo: Microsoft RocketBox (MIT), licencia en `pantalla/avatar/`.
