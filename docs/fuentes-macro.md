# De dónde salen los datos económicos

**Regla:** las cifras se toman de la fuente oficial; no se escanean informes ni las lee una IA. Cada dato pasa por control de calidad (`riesgo/curar.py`) y una persona aprueba antes de que cambie la caja. Ver el estado de todas, ahora: `cd riesgo && python curar.py`.

## Automáticas, probadas el 19-12-2026
| Dato | Fuente principal | Respaldo | Frecuencia | A quién mueve |
|---|---|---|---|---|
| Dólar | Banco Central | mindicador.cl | Diaria | Constructora y contratista |
| Cobre | Banco Central | mindicador.cl | Diaria | Contratista eléctrico: cables |
| Tasa de política monetaria | Banco Central | mindicador.cl | Diaria | Inmobiliaria: crédito de la obra |
| Inflación (IPC) | Banco Central | Calculada con la UF | Mensual | Todos |
| Petróleo Brent | Banco Central | No tiene | Mensual | Constructora: hormigón y fletes |
| Tasa hipotecaria | Banco Central | No tiene | Mensual | Inmobiliaria: ventas |
| Alza de sueldos, toda la economía | Banco Central | No tiene | Mensual, con rezago | Constructora y contratista |
| Sismos | Servicio Geológico de EE. UU. | No tiene | Diaria | La obra |

mindicador.cl republica datos del Banco Central: sirve si se cae la página, no como segunda opinión.

## Lo que esperan los expertos
Encuesta de Expectativas Económicas del Banco Central, diciembre de 2026, a 11 meses: inflación 3,3 %, tasa 4,5 % y dólar $950. Es una referencia para comparar escenarios. No entra sola al cálculo ni genera avisos.

## A mano
| Dato | De dónde | Por qué no es automático |
|---|---|---|
| Cable, hormigón y terminaciones | Cotización del proveedor. Referencia: informe de precios de materiales de la CChC | El informe se publica en PDF; no encontramos una planilla ni una API |
| Financiamiento del banco | Contrato de crédito | Es de cada empresa |
| Meses para vender el stock | Informes de la CChC | Se publica en informes |
| Cobros, avance, ventas y cotizaciones | La empresa | Son datos internos |

## Qué falta
1. **Usar la API oficial del Banco Central.** Es gratis, pero pide una cuenta y una clave que dura un año. Hoy leemos sus páginas públicas: si cambian, la lectura falla, se usa el respaldo o el último dato válido, y se avisa. [Cómo pedirla](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/acceso_api.html).
2. **Precio real de materiales.** Es lo que más pesa en una obra y hoy depende de cotizaciones. Los pesos de cada dato en el costo son supuestos por validar.
3. **Que la revisión diaria lea estas fuentes.** Está escrito en la rama `benjamin/riesgos-externos`, sin activar.
4. **Sueldos de la construcción.** Usamos el índice de toda la economía.

**Uso permitido:** el Banco Central deja reproducir y adaptar sus datos si se lo menciona como dueño. [Condiciones](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/terminos_condiciones.html).
