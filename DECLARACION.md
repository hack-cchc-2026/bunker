# Declaración del estado inicial

Equipo Bunker, HACK 2026 CChC, track 3: agentes para la cadena de valor.

## Qué existía antes del viernes 18 de diciembre de 2026
Investigación propia del 11 al 17 de diciembre, en un repositorio privado y en archivos del equipo. Ahí no había código de la solución.
- Base de empresas de la construcción, con datos públicos del SII y de Mercado Público, y los scripts para armarla.
- Estudio de 30 casos públicos de quiebra de constructoras, sus causas y tres expedientes concursales.
- Descarga de datos públicos: estados financieros de 10 constructoras grandes (CMF, 2015 a 2025), contratos y pagos del MOP, Poder Judicial, ChileCompra y licitaciones de construcción de Mercado Público con algunos de sus anexos. **No los usa el código ni la demo, con una excepción:** las medidas de la sala de `avance-obra/` salen de tres láminas de una de esas licitaciones. Las láminas no están en el repositorio. Para la presentación, durante el evento armamos una lámina aparte que compara los supuestos de la demo con los estados financieros de la CMF y los contratos de obra del MOP. Los datos vienen de esa descarga; la lámina y sus cálculos son del evento. No está en el repositorio ni cambia las cifras de la demo.
- Búsqueda de contactos para entrevistas, con sus scripts.
- Documentos de la postulación.

Alba por teléfono: la idea, la experiencia y la línea telefónica vienen de un trabajo anterior de Francisco Ponce, ajeno a este proyecto. Durante el evento hicimos una primera versión que reutilizaba material de ese trabajo. La descartamos y no es parte de esta entrega. Quedó visible en el pull request #14, que cerramos sin unir.

Además, este repositorio tiene un commit del jueves 17 de diciembre (`11c6276`): un README de 5 líneas con el nombre del equipo y el track, sin código.

En la presentación pueden aparecer dos datos de esa investigación: el caso de Demotron, que sale de su expediente, y el número de constructoras medianas y grandes, que sale de nuestra base.

La investigación orientó el problema que elegimos. No está en este repositorio, porque incluye datos de contacto de terceros. Está disponible para la organización y el jurado si la piden.

## Qué se construyó durante el evento
Todo el código de este repositorio: motor de caja, riesgos, modelo del edificio, gestor de riesgo, API, permisos y registro de acciones, los agentes Vigía y Consejero, la lectura del correo, la detección de cobros atrasados, el seguimiento de promesas de pago, la lectura de contratos escaneados, la proyección económica y los cinco agentes separados de `backend/`, con la asistente del gerente general, su vista (`pantalla/gerente.html`) y la obra en 3D, que son la demo principal, la pantalla de la segunda demo, Alba, la voz que la explica, y `avance-obra/`, la vista en 3D con la caja y la comparación de fotos. Para esa vista seguimos una guía propia, anterior al evento, sobre cómo armar recorridos en 3D; no reutilizamos su código. Las obras, los contratos y las cartolas de ejemplo son inventados.

El trabajo del viernes partió en el repositorio privado. Al crear este, pasamos esos commits con su autor, fecha y contenido; solo cambiamos los correos personales.

## Datos externos, bajados durante el evento
- Mercado Público: montos por mes de dos ofertas públicas por un cuartel de bomberos, sin nombres (`motor/cuartel.json`).
- mindicador.cl: UF, dólar, cobre y tasa.
- Banco Central de Chile, CChC y USGS: indicadores del gestor de riesgo (`riesgo/indicadores.json`, con enlaces). Del Banco Central usamos también la Encuesta de Expectativas Económicas, para la proyección a 11 meses (`docs/fuentes-macro.md`).
- CChC: siete cifras de cuatro informes públicos de 2026, bajados el 19 de diciembre, con página y cita (`datos/macro-cchc.json`). Las extrajo una IA. Los PDF no están en el repositorio.
- Banco Central y mindicador.cl: el alza de la TPM de 4,50 % a 4,75 %, vigente desde el 16 de diciembre de 2026 (`datos/tpm.json`, con enlaces). Se cargó a mano durante el evento; no se actualiza sola.
- Las fuentes de las variables de mercado están enlazadas en `docs/variables-y-actores.md`.

## Componentes de terceros
- Repositorios públicos de Bastian Landskron, mentor del evento: KronLearn (MIT), KronFlow (Apache 2.0) y KronDocs (MIT). Leímos parte de su código el 19 de diciembre como referencia para ordenar `backend/` en servicios separados, con un contrato común y un evaluador aparte. No copiamos código.
- Programas y bibliotecas: Python, PostgreSQL, FastAPI, Uvicorn, Pydantic, psycopg, LangGraph, openpyxl, httpx (llamadas entre los servicios de `backend/`), httpx2 (solo en las pruebas) y el cliente de OpenAI, que aquí solo se conecta al modelo local. Para leer contratos escaneados, dos programas externos que se instalan aparte: Tesseract (Apache 2.0) y poppler-utils (GPL). Tipografías Barlow, Outfit y Roboto (las tres OFL).
- Modelo de IA del producto: Qwen 3.6 de 27B, abierto, en un servidor propio con Ollama. Lee el correo de la inmobiliaria, ubica cláusulas en un contrato y redacta; no calcula ni elige. Alba, cuando conversa por voz, usa Claude Haiku 5.5 a través de ElevenLabs: elige qué dato pedir y cómo decirlo; las cifras salen del motor. Si un atraso deja sin caja, guarda una propuesta pendiente; no puede aprobarla, enviarla ni pagar.
- En nuestro servidor, la demo del evento corre con Gemma 3 de 27B, de Google, bajo sus [términos de uso](https://ai.google.dev/gemma/terms), también con Ollama; el modelo se elige por configuración. En la vista del gerente solo elige el tema de una pregunta que las reglas no entendieron: no recibe ni entrega cifras. Los documentos que cita Alba se buscan con reglas. También probamos que el modelo eligiera la frase, sobre documentos inventados, y quedó apagado: en 10 preguntas que no se usaron para ajustar citó 2 veces algo equivocado sin advertirlo; las reglas, ninguna.
- Para comparar formas de buscar documentos (`backend/biblioteca/evaluar.py`): el modelo [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT), con ONNX Runtime y Tokenizers, bajados durante el evento. Solo se usó en esa prueba: no viene en el repositorio ni lo usa el producto. Los documentos y las preguntas son inventados y los escribió una IA.
- Avatar de Alba: figuras 3D `Business_Female_01` a `04` de [Microsoft RocketBox](https://github.com/microsoft/Microsoft-Rocketbox) (MIT), que redujimos para la web, y [three.js](https://threejs.org) r180 (MIT) para dibujarla. Vienen en `pantalla/avatar/`, bajados durante el evento. El movimiento de labios, ojos y cabeza es código nuestro.
- Obra en 3D (`pantalla/obra3d.html`): usa la misma versión de [three.js](https://threejs.org) r180 (MIT), bajada durante el evento del paquete oficial de npm, sin cambios, con su licencia en `pantalla/obra3d/`. El edificio, la carta Gantt, la simulación (`scripts/simular_obra.py`) y sus datos son nuestros e inventados.
- En `avance-obra/`: Blender 5.3 (GPL), que se instala aparte, para dibujar la sala y las fotos simuladas; OpenCV (Apache 2.0) y NumPy (BSD) para comparar, y Gemma 3 de 27B, un modelo abierto de Google, en un servidor propio con Ollama, para mirar las fotos. La persona que camina es la misma figura de RocketBox.
- Oficina de los agentes (`pantalla/agentes.html`): los dibujos de la oficina (personajes, muebles y pisos) son anteriores al evento. Vienen de [Luckystrike561/terrarium](https://github.com/Luckystrike561/terrarium), derivado de pixel-agents-hq/pixel-agents, licencia MIT. Pixel Agents indica que su arte se basa en MetroCity, de JIK-A-4 (CC0). La escena y su conexión con los agentes se hicieron en el evento. Archivos, commit y trozos de código adaptados: `pantalla/oficina/ORIGEN.md`.
- Foto de la portada de la planilla (`pantalla/obra.jpg`): obra en Santiago, de Oreo Priest, dominio público, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Costanera_Center_dec_24_2007.JPG). Bajada durante el evento, recortada y sin marcas. Solo ilustra.
- Voz de Alba, opcional: **ElevenLabs**, un servicio externo, es la que usamos en la demo. De respaldo, en nuestro servidor: Piper (GPL-3.0) o Kokoro, con voces ya entrenadas por terceros. Los servicios y las voces no vienen en este repositorio. Sí vienen, en `pantalla/voz/`, el cliente de ElevenLabs para el navegador (MIT, incluye livekit-client, Apache 2.0) y libsamplerate (MIT, con código original BSD de 2 cláusulas), bajados durante el evento; sus licencias están en `LICENCIAS.txt`. En la conversación por voz, el audio del micrófono y los datos de la obra que Alba consulta van a ElevenLabs. Fuera de esa conversación, el micrófono usa el reconocimiento de voz del navegador, que en Chrome es de Google.
- Asistentes usados durante el evento: Claude Code para programar y Codex para revisar los modelos de cálculo. Codex también escribió algunas pruebas, la revisión de promesas de pago (`agentes/seguimiento.py`) y el cálculo del retorno de un piloto (`scripts/piloto.py`). Además programó modelos financieros y un enlace de prueba, en ramas aparte que no son parte de esta versión.
