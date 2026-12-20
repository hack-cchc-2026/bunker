# De dónde sale cada dato

**La obra y sus documentos son inventados. Los datos de mercado son públicos y tienen enlace. Las cifras de caja las calcula el código.** La demo no usa datos de ninguna empresa real y no hemos hecho un piloto.

## Lo que usa la vista del gerente
| Dato | De dónde sale | ¿Real? | Dónde está |
|---|---|---|---|
| Caja, pagos y cobros del Edificio T3 | Los escribimos durante el evento | Inventado | `datos/edificio-api.json` |
| Contrato, estados de pago y retenciones | Igual. La página y la frase que se citan son del contrato inventado | Inventado | `contratos.json` |
| Materiales, guías y bodega | Igual | Inventado | `materiales.json` |
| Programa, avance e informe de inspección | Igual | Inventado | `planificacion.json` |
| Condiciones del banco y del factoring | Supuestos nuestros. No es una cotización | Inventado, por validar | `financiamiento.json` |
| Correo que avisa pago a 75 días | Texto fijo, escrito para la demo | Inventado | `backend/puerta/correo-ejemplo.json` |
| Obra de ejemplo con historia, en la oficina de los agentes | La escribimos durante el evento: cuatro mediciones, de octubre a diciembre, y un programa que no calza. Las aprobaciones pasadas también son de ejemplo | Inventado | `backend/puerta/historia-ejemplo.json` |
| $314,9 millones, 56 días, $39,4 millones | Los calcula el motor con los datos de arriba | Calculado | `motor/`, `backend/agente-caja`, `backend/agente-financiamiento` |
| Lo que Alba cuenta de la economía | Cuatro informes públicos de la CChC de 2026, con página y cita. Las cifras las extrajo una IA | Público | `datos/macro-cchc.json` |
| El alza de la TPM que explica Alba | Comunicado del Banco Central y serie de mindicador.cl. Cargada a mano el 19-12-2026 | Público | `datos/tpm.json` |
| Sala de Economía: dólar, cobre, TPM y cifras de la CChC | Copia de `datos/variables.json`, `datos/tpm.json` y `datos/macro-cchc.json`. Una prueba revisa que coincidan. No cambian la obra | Público | `pantalla/agentes-economia.json` |
| Sala de Economía: casas nuevas por comuna | NIQ-GfK, página 24, 1.er trimestre de 2025. Es referencia histórica, no la oferta de hoy. Verificado el 19-12-2026 | Público | `pantalla/agentes-economia.json` |
| Sala de Economía: jornada de 44 a 42 horas | Ley 21.561 en la Biblioteca del Congreso y fechas de la Dirección del Trabajo. Verificado el 19-12-2026 | Público | `pantalla/agentes-economia.json` |
| El escenario de ventas de vivienda que da Alba | Análisis hecho en el evento con series públicas de la CChC, contrastadas con el Banco Central. Solo los resultados, no la base | Público | `datos/tpm-ventas.json` |

Los cinco archivos por tema están en `backend/datos/ejemplos/constructora-piloto/edificio/`. Cada dato que cita un aviso tiene un respaldo, y el supervisor lo compara antes de avisar. En la demo ese respaldo también es inventado: prueba que el control funciona, no que el dato sea cierto.

## Otros datos del repositorio
- **Indicadores de mercado:** mindicador.cl, Banco Central, CChC y USGS. Enlaces en [variables y actores](variables-y-actores.md) y [fuentes de economía](fuentes-macro.md).
- **Una obra pública de los casos de prueba:** montos por mes de dos ofertas de Mercado Público, sin nombres (`motor/cuartel.json`). No es la obra de la demo.
- **`avance-obra/`:** las medidas de una sala salen de tres láminas de una licitación pública. Sus fotos son simuladas.
- **Investigación anterior al evento:** está en la [declaración](../DECLARACION.md). No alimenta las cifras de la demo.

## De la economía a la obra
| | Qué hace hoy |
|---|---|
| **Tasa del banco o del factoring** | El gerente dice la que le cotizaron y el agente de financiamiento recalcula. En la obra inventada, si el banco sube de 0,8 % a 1,5 % mensual, la salida más barata pasa de $39,4 a $42 millones en 10 meses |
| **Cifras de la CChC** | Alba las explica con el informe y la página enlazada. La cita textual está en el archivo, no en pantalla. No cambian la caja de ninguna obra. Las extrajo una IA y falta que una persona las apruebe |
| **Dólar, cobre y tasa del Banco Central** | Los agentes de `backend/` no los usan. La segunda demo los tiene por su API: propone y una persona aprueba. La UF queda fuera porque la proyección ya supone su alza, y sumarla la contaría dos veces |

Para que otra cifra de la economía cambie la caja hace falta un dato propio de la obra: cotizaciones por insumo, nómina o la cláusula de reajuste. Mientras no exista, no se calcula un efecto.

## En una empresa real
| Dato | De dónde vendría | Quién lo confirma |
|---|---|---|
| Caja y pagos por mes | Contabilidad, ERP o nuestra plantilla de Excel | Finanzas |
| Plazo, retención y multas | Contrato y anexos en PDF: la IA ubica la frase y el código comprueba la cifra | Administrador de contrato |
| Estados de pago | Carátulas, facturas y cartola | Finanzas |
| Materiales | Guías de despacho y conteo de bodega | Administrador de obra |
| Avance | Programa de obra e informe de la inspección técnica | Administrador de obra |
| Banco y factoring | Cotizaciones vigentes | Gerente de finanzas |

Hoy funcionan la plantilla de Excel y el lector de contratos, este último sin conectar y probado con un solo contrato inventado. Las demás conexiones faltan.

## Cómo llegan los documentos a cada agente
Cada agente debe leer los documentos de su tema y los contratos completos, con cita. Lo probamos con 40 documentos inventados y 45 preguntas: así llegó el documento correcto más veces que con una búsqueda sobre un índice común, que además mezcló secciones de otras obras. Midió si el documento llega, no si la respuesta es buena. La comparación está en [`backend/biblioteca`](../backend/biblioteca/README.md).
