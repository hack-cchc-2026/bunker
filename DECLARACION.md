# Declaración del estado inicial

Equipo Bunker, HACK 2026 CChC, track 3: agentes para la cadena de valor.

## Qué existía antes del viernes 18 de diciembre de 2026
Investigación propia del 11 al 17 de diciembre, en un repositorio privado y en archivos del equipo. Ahí no había código de la solución.
- Base de empresas de la construcción, con datos públicos del SII y de Mercado Público, y los scripts para armarla.
- Estudio de 30 casos públicos de quiebra de constructoras, sus causas y tres expedientes concursales.
- Descarga de datos públicos: estados financieros de 10 constructoras grandes (CMF, 2015 a 2025), contratos y pagos del MOP, Poder Judicial, ChileCompra y licitaciones de construcción de Mercado Público con algunos de sus anexos. **No los usa el código ni la demo.**
- Búsqueda de contactos para entrevistas, con sus scripts.
- Documentos de la postulación.

Además, este repositorio tiene un commit del jueves 17 de diciembre (`11c6276`): un README de 5 líneas con el nombre del equipo y el track, sin código.

En la presentación pueden aparecer dos datos de esa investigación: el caso de Demotron, que sale de su expediente, y el número de constructoras medianas y grandes, que sale de nuestra base.

La investigación orientó el problema que elegimos. No está en este repositorio, porque incluye datos de contacto de terceros. Está disponible para la organización y el jurado si la piden.

## Qué se construyó durante el evento
Todo el código de este repositorio: motor de caja, riesgos, modelo del edificio, gestor de riesgo, API, permisos y registro de acciones, los agentes Vigía y Consejero, la lectura del correo, la detección de cobros atrasados, la pantalla, Alba, la voz que la explica, y Alba por teléfono. Las obras de ejemplo son inventadas.

El trabajo del viernes partió en el repositorio privado. Al crear este, pasamos esos commits con su autor, fecha y contenido; solo cambiamos los correos personales.

## Datos externos, bajados durante el evento
- Mercado Público: montos por mes de dos ofertas públicas por un cuartel de bomberos, sin nombres (`motor/cuartel.json`).
- mindicador.cl: UF, dólar, cobre y tasa.
- Banco Central de Chile, CChC y USGS: indicadores del gestor de riesgo (`riesgo/indicadores.json`, con enlaces).
- Las fuentes de las variables de mercado están enlazadas en `docs/variables-y-actores.md`.

## Componentes de terceros
- Programas y bibliotecas: Python, PostgreSQL, FastAPI, Uvicorn, Pydantic, psycopg, LangGraph, openpyxl, httpx2 (solo en las pruebas) y el cliente de OpenAI, que aquí solo se conecta al modelo local. Tipografías Barlow, Outfit y Roboto (las tres OFL).
- Modelo de IA del producto: Qwen 3.6 de 27B, abierto, en un servidor propio con Ollama. Lee el correo de la inmobiliaria y redacta; no calcula ni elige.
- Avatar de Alba: figuras 3D `Business_Female_01` a `04` de [Microsoft RocketBox](https://github.com/microsoft/Microsoft-Rocketbox) (MIT), que redujimos para la web, y [three.js](https://threejs.org) r180 (MIT) para dibujarla. Vienen en `pantalla/avatar/`, bajados durante el evento. El movimiento de labios, ojos y cabeza es código nuestro.
- Foto de la portada de la planilla (`pantalla/obra.jpg`): obra en Santiago, de Oreo Priest, dominio público, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Costanera_Center_dec_24_2007.JPG). Bajada durante el evento, recortada y sin marcas. Solo ilustra.
- Voz de Alba, opcional: **ElevenLabs**, un servicio externo, es la que usamos en la demo. De respaldo, en nuestro servidor: Piper (GPL-3.0) o Kokoro, con voces ya entrenadas por terceros. Ninguno viene en este repositorio. El micrófono usa el reconocimiento de voz del navegador, que en Chrome es de Google.
- Alba por teléfono (`telefono/`), opcional: **ElevenLabs** escucha, conversa y habla, con el modelo Claude Haiku 4.5 de Anthropic; **Twilio** hace la llamada y **Cloudflare** publica la puerta de consulta. Son servicios externos. Un integrante ya había hecho, antes del evento y para un cliente, un asistente telefónico con ElevenLabs y Twilio. De ahí viene la experiencia de cómo conectarlos y la línea telefónica usada en las pruebas. Ese código no está aquí: el de esta carpeta se escribió durante el evento.
- Asistentes usados durante el evento: Claude Code para programar y Codex para revisar los modelos de cálculo. Codex también programó modelos financieros y un enlace de prueba, en ramas aparte que no son parte de esta versión.
