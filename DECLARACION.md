# Declaración del estado inicial

Equipo Bunker, HACK 2026 CChC, track 3: agentes para la cadena de valor.

## Qué existía antes del viernes 18 de diciembre de 2026
Investigación propia del 11 y 12 de diciembre, en un repositorio privado del equipo. Ahí no había código de la solución.
- Base de empresas de la construcción, con datos públicos del SII y de Mercado Público, y los scripts para armarla.
- Estudio de 30 casos públicos de quiebra de constructoras, sus causas y tres expedientes concursales.
- Búsqueda de contactos para entrevistas.
- Documentos de la postulación.

Esa investigación orientó el problema que elegimos. No está en este repositorio, porque incluye datos de contacto de terceros. Está disponible para la organización y el jurado si la piden.

## Qué se construyó durante el evento
Todo el código de este repositorio: motor de caja, riesgos, API, agente Vigía y pantalla. Los datos de ejemplo son inventados.

El trabajo del viernes partió en el repositorio privado. Al crear este, pasamos esos commits con su autor, fecha y contenido; solo cambiamos los correos personales.

## Datos externos, bajados durante el evento
- Mercado Público: montos por mes de dos ofertas públicas por un cuartel de bomberos, sin nombres (`motor/cuartel.json`).
- mindicador.cl: UF, dólar, cobre y tasa.
- Las fuentes de las variables de mercado están enlazadas en `docs/variables-y-actores.md`.

## Componentes de terceros
Python, PostgreSQL, FastAPI, psycopg, LangGraph y la tipografía Barlow. Usamos Claude Code como asistente de programación.
