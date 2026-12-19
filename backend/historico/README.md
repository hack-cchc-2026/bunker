# historico

Mira todas las versiones de una obra. Escribe solo en su tabla de eventos: no publica, no aprueba y no corrige. Sin IA.

- `POST /v1/registrar`: anota qué cambió, quién, cuándo y de qué versión a cuál. Abre y cierra alertas. Repetirlo no duplica.
- `GET /v1/linea`: el pronóstico versión por versión, los documentos, los eventos, las alertas, las versiones dañadas y si el pronóstico está al día.
- `GET /v1/traza?version_id=`: cada número, su fórmula y el documento exacto de donde salió.
- `GET /v1/exposicion`: la plata en riesgo de la empresa, en UF, sumada por RUT.

**Alertas:** dos documentos vigentes del mismo tipo, un anexo vigente de un contrato reemplazado, el mismo contenido con distinto nombre y una versión dañada. Las dos primeras frenan la publicación automática; las otras informan.

Lo llama el orquestador, con un permiso de cinco minutos. [Arquitectura del pronóstico](../../docs/arquitectura-pronostico.md).
