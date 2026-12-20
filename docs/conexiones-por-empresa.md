# Cada empresa conecta su OpenAI y su Resend

Para el paso «Conecta tus cuentas» del onboarding asistido. Está apagado: sin las dos variables de abajo, las rutas responden 404.

| Variable | Qué es |
|---|---|
| `BUNKER_CONEXIONES` | Archivo donde quedan las conexiones, cifradas |
| `BUNKER_CONEXIONES_LLAVE_ARCHIVO` | Archivo con 32 bytes en base64, fuera del repositorio. Si se pierde, cada empresa conecta de nuevo |
| `BUNKER_PRUEBA_MENSAJES` | Mensajes que cada empresa puede usar con la cuenta de Bunker. 50 si no se indica |

## Lo que usa la pantalla
Todos los pedidos llevan `X-Bunker-Pantalla: 1`. Si algo no sirve, llega un 409 y `detail` trae la frase para mostrar.

| Pedido | Cuerpo | Respuesta |
|---|---|---|
| `GET /v1/conexiones` | | Qué está conectado. De la llave, solo los 4 últimos caracteres |
| `POST /v1/conexiones/openai/modelos` | `{llave}` | `{modelos: [...]}`. No guarda nada |
| `PUT /v1/conexiones/openai` | `{llave, modelo}` | Prueba el modelo y guarda |
| `PUT /v1/conexiones/resend` | `{llave, remitente, recibe_en, autorizados}` | Revisa los dominios y guarda. No manda correos |
| `DELETE /v1/conexiones/openai` o `/resend` | | Borra la conexión |

`recibe_en` es opcional: sin ella, Alba solo envía. Para recibir, la llave de Resend debe ser de acceso completo y el dominio, tener activada la recepción.

## La prueba
Cada empresa parte con 50 mensajes pagados por Bunker. Solo descuenta el mensaje en que Alba necesitó el modelo. `GET /v1/conexiones` trae `openai.prueba: {total, quedan}` para mostrarlo.
Al llegar a 0, Alba sigue contestando con sus reglas, pero entiende menos preguntas: ahí conviene pedir la llave propia. Con ella conectada no se descuenta nada.

## Qué cambia al conectar
- **OpenAI:** Alba entiende las preguntas con el modelo de la empresa. El modelo elige el tema; las cifras las sigue calculando el código. Los textos de los planos todavía se leen con el modelo de Bunker.
- **Resend:** los avisos aprobados salen desde la dirección de la empresa, y Bunker mira su casilla cada 20 segundos. Solo entran correos de direcciones autorizadas y con el remitente comprobado.

## Varias empresas en el sitio público
Con `BUNKER_CUENTAS_LLAVE` (32 caracteres o más), el sitio dice de qué empresa registrada es cada pedido con `X-Bunker-Cuenta` y `X-Bunker-Sello` (HMAC-SHA256). Cada una tiene su conversación, sus mensajes de prueba y su OpenAI. Miran la obra de ejemplo y no pueden aprobar ni rechazar.
La demo compartida no gasta mensajes de prueba ni acepta llaves.

## Lo que falta
Que cada empresa registrada conecte también su Resend, y que Alba le hable de sus propias obras.
