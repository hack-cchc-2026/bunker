# De dónde salen los datos económicos

**Regla:** las cifras se toman de la fuente oficial; no se escanean informes ni las lee una IA. Cada dato pasa por control de calidad (`riesgo/curar.py`) y una persona aprueba antes de que cambie la caja. Ver el estado de todas, ahora: `cd riesgo && python curar.py`.

**En la demo principal:** el dólar, el cobre y la tasa se leen cada hora. El dólar y el cobre se actualizan en Macroeconomía, en la oficina de los agentes y en las respuestas de Alba; si la tasa cambia, la noticia la escribe una persona. Nada de esto cambia la caja.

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

## Proyección a 11 meses: cuánto pesa cada fuente
El peso no es una opinión: es el que menos se equivocó al comparar la Encuesta de Expectativas Económicas del Banco Central con lo que pasó 11 meses después, desde 2010 (`riesgo/proyeccion.py`, resultados en `riesgo/pesos.json`).

| Dato | Error medio de los expertos | Error medio de «sigue igual» | Peso de los expertos |
|---|---|---|---|
| Inflación | 1,54 puntos | 2,02 puntos | 100 % |
| Tasa | 1,06 puntos | 1,70 puntos | 100 % |
| Dólar | 8,56 % | 8,63 % | 50 %, es un empate |

El rango bajo y alto deja afuera el 10 % de los errores más grandes hacia cada lado. Es un escenario para comparar: no guarda nada ni cambia la caja sola.

**Límites.** Los pesos se eligieron con la misma historia en que se miden. Los casos son mensuales y se traslapan, así que hay menos evidencia de la que sugiere el número. Entre 2018 y 2022 los expertos fallaron mucho más (2,6 puntos en inflación). Juntar los tres valores altos es un extremo, no lo más probable.

**Otras fuentes**
- Cochilco: cobre a US$ 5,95 la libra en promedio para 2027, del [30 de octubre de 2026](https://www.cochilco.cl/web/cochilco-eleva-proyeccion-del-precio-del-cobre-a-us595-para-2027/). Es referencia sin peso: falta medir sus aciertos.
- Informe de Política Monetaria del Banco Central: sirve para contexto. No tiene peso propio todavía.
- La prensa, como el Diario Financiero: sirve para enterarse. Si cita al Banco Central no se cuenta aparte, porque sería contar dos veces la misma proyección.

## A mano
| Dato | De dónde | Por qué no es automático |
|---|---|---|
| Cable, hormigón y terminaciones | Cotización del proveedor. Referencia: informe de precios de materiales de la CChC | El informe se publica en PDF; no encontramos una planilla ni una API |
| Financiamiento del banco | Contrato de crédito | Es de cada empresa |
| Meses para vender el stock | Informes de la CChC | Se publica en informes |
| Cobros, avance, ventas y cotizaciones | La empresa | Son datos internos |

## Cifras de la CChC, como contexto
`datos/macro-cchc.json` tiene siete cifras de los últimos informes de la CChC: materiales, sueldos, stock, ventas, viviendas terminadas sin vender e inversión. Cada una trae página, cita y la variable de Bunker que toca. El valor del año anterior o el promedio van solo si el informe los escribe.

Excepción a la regla de arriba: estos informes los leyó una IA durante el evento. Por eso un programa comprueba que cada cita esté en su página (`python3 scripts/test_macro_cchc.py --con-informes`) y **falta que una persona las apruebe**. No están conectadas al cálculo de la caja.

El archivo también anota lo que no se pudo comprobar. Lo principal: ningún informe dice cuántos días demoran en pagarle a una constructora.

## Qué falta
1. **Usar la API oficial del Banco Central.** Es gratis, pero pide una cuenta y una clave que dura un año. Hoy leemos sus páginas públicas: si cambian, la lectura falla, se usa el respaldo o el último dato válido, y se avisa. [Cómo pedirla](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/acceso_api.html).
2. **Precio real de materiales.** Es lo que más pesa en una obra y hoy depende de cotizaciones. Los pesos de cada dato en el costo son supuestos por validar.
3. **Que la revisión diaria lea estas fuentes.** Hoy alguien tiene que pedir la revisión.
4. **Sueldos de la construcción.** Usamos el índice de toda la economía.

**Uso permitido:** el Banco Central deja reproducir y adaptar sus datos si se lo menciona como dueño. [Condiciones](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/terminos_condiciones.html).

## Efecto en la obra de ejemplo, 19-12-2026
Peor caja de la constructora, en $ millones, si los tres datos se mueven juntos:

| Escenario | Inflación | Tasa | Dólar | Pago a 30 días | Pago a 75 días |
|---|---|---|---|---|---|
| Como hoy | 4,8 % | 4,75 % | $1.013 | 419 | −315 |
| Bajo | 2,2 % | 3,4 % | $903 | 441 | −302 |
| Esperado | 3,3 % | 4,5 % | $981 | 426 | −311 |
| Alto | 7,0 % | 7,2 % | $1.142 | 384 | −330 |

La economía mueve la peor caja de la constructora en unas decenas de millones; pasar de 30 a 75 días, en 734. Depende de los pesos de cada dato en el costo, que son supuestos por validar.
