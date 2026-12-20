# Portal público de Bunker

Es lo que atiende https://bunker.techforce.cl delante de la aplicación: portada, ingreso, inscripciones, correo con código, «Mis agentes», archivos y búsqueda, Atlas de obras y visor del puente Cau Cau. Vive en un servidor de Amazon y se publica aparte de `main`: cambiar esta carpeta no cambia el sitio.

- `proxy.py`: entrada, sesiones, portada y paso hacia la aplicación.
- `landing.html`, `estatico/`: la portada y la obra en 3D.
- `agentes.py`, `agentes_api.py`, `mis-agentes.html`: módulo de agentes y su API.
- `archivos.py`, `rag.py`, `semantica.py`, `panel.html`: archivos, búsqueda y claves de acceso.
- `alba_portada.py`, `alba.html`: Alba en la portada.
- `atlas.html`, `obras.html`, `catalogo.json`, `planos/`: obras públicas de Mercado Público y visor de planos.

**No están aquí, a propósito:** claves, bases de datos, inscripciones, configuración del túnel, el índice de búsqueda y los documentos de los que se armó, y la compilación de la app móvil. Sin esos archivos el portal no parte completo.

Las fotos conservan su autor y licencia en `fotos/mapa.json` y en la portada.
