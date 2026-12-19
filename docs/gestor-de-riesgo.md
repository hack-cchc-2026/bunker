# Gestor de riesgo: tres vigilantes para la caja

Hecho en el evento, viernes 18-12-2026. Código en `riesgo/`. **El edificio y los datos de la obra son inventados; los de economía son reales.**

```
cd riesgo
python3 gestor.py             # informe con los datos del ejemplo
python3 gestor.py --en-vivo   # lee antes el Banco Central, mindicador.cl y USGS
python3 -m unittest
```

## Qué hace cada uno
| Vigilante | Mira | Cada cuánto debería correr |
|---|---|---|
| **Macro** | Dólar, cobre, petróleo, inflación, tasa del Banco Central, tasa hipotecaria, sismos | Todos los días, 7:00 |
| **Micro** | Precio del cable, hormigón y terminaciones, sueldos, financiamiento del banco, stock de viviendas | Cada semana y al llegar una cotización |
| **Local** | Días de pago, atraso de obra, ventas, desistimientos, sobrecosto, error de la proyección, cotizaciones | Todos los días y al cargar un dato |

Los tres entregan la misma señal: valor, calidad del dato, nivel, efecto en cada actor, acción y quién decide. Está pensada para el Vigía, que avisa, y el Consejero, que compara opciones. **Todavía no está conectada a ellos.** Hoy son reglas revisables, no un modelo de lenguaje.

**Hoy ninguno corre solo:** hay que ejecutar el comando de arriba.

## Cómo se fija el nivel
El límite no está en la variable, sino en la caja. La **holgura** es el peor saldo del año si todo sigue como hoy.

| Nivel | Cuándo | Decide | Plazo |
|---|---|---|---|
| Verde | Se pierde menos de 25 % de la holgura | Nadie: queda registrado | |
| Amarillo | Se pierde 25 % o más, o al cierre del año la deuda con el banco pasa a ser mayor que la caja | Jefe de finanzas | 5 días hábiles |
| Rojo | El actor queda sin caja | Gerente general | El mismo día |

El 25 % y los plazos son supuestos del equipo. Este nivel mide **cuánto empeora** la caja con un cambio. Es distinto del colchón de `modelo/edificio.py` y del aviso diario, que miran si el peor mes **cubre un mes de gastos**. Los indicadores que aún no mueven el modelo usan umbrales fijos, también supuestos.

## Hasta dónde aguanta cada uno
Se mueve una variable a la vez, en el edificio ficticio.

| Actor | Se queda sin caja si |
|---|---|
| Constructora | Le pagan después de **56 días** |
| Contratista eléctrico | El cable sube 46 %, el dólar llega a $1.469 o el cobre a US$ 8,96 la libra |
| Inmobiliaria | El banco baja su financiamiento de 75 % a menos de 65 %, o se cae 45 % de las promesas |

La inflación, la tasa del Banco Central, el petróleo y los sueldos no dejan a nadie sin caja por sí solos dentro del rango probado.

## Cómo se cuida el dato
1. **Revisar:** que sea un número posible, que no esté vencido, que no salte demasiado y que coincida con la segunda fuente, si hay.
2. **Cuarentena:** un dato dudoso no entra al cálculo. Se usa el último válido, con aviso, hasta que una persona lo acepte y diga por qué.
3. **Historia:** nada se borra. Se puede repetir una decisión con lo que se sabía ese día.
4. **Aprender:** `ajustar_peso` corrige los supuestos con compras reales. Con pocas compras manda el supuesto; con muchas, la evidencia.
5. **Contrastar:** `contraste` compara la caja proyectada con la real. Tres meses de error hacia el mismo lado, o más de 20 % de error, obligan a revisar.

## Fuentes
| Dato | Fuente | Segunda fuente | ¿Automático? |
|---|---|---|---|
| Dólar, cobre, tasa del Banco Central, inflación | Cuadros web del Banco Central | mindicador.cl (la inflación, por la UF) | Sí |
| Tasa hipotecaria, petróleo, sueldos | Cuadros web del Banco Central | No | Sí |
| Sismos | USGS | No | Sí |
| Cable, hormigón, terminaciones | Cotización del proveedor; referencia, índice de la CChC a junio de 2026 | No | No |
| Stock de viviendas | CChC | No | No |
| Datos de la obra | La empresa | No | No |

- Los cuadros del Banco Central no son una API: si cambia la página, la lectura falla, se avisa y se usa el último valor. En producción conviene su API, que es gratis y pide registro.
- mindicador.cl copia al Banco Central: la segunda lectura detecta errores de copia, no errores de origen. El detalle de cada dato está en [fuentes](fuentes-macro.md).
- No encontramos un índice chileno de precios de cables.

## Los supuestos del edificio contra fuentes públicas
Rangos obtenidos de documentos públicos, sin revisión de un mentor. Varios son estimaciones nuestras a partir de ellos.

| Supuesto | Usamos | Encontramos | Qué hicimos |
|---|---|---|---|
| Precio del departamento | 4.436 UF | [4.436 UF, RM, 3T 2026](https://g5noticias.cl/?p=938708) | Calza |
| Contrato de construcción | 150.000 UF | 133.000 a 163.000 UF, estimado con el [informe UC para la ADI, 2024](https://web.archive.org/web/2025id_/https://politicaspublicas.uc.cl/web/content/uploads/2024/09/2024-09-04-Segundo-Informe-ADI.pdf) | Calza |
| Terreno | 20 % de la venta | 15 a 21 %, mismo informe | Calza, parte alta |
| Días de pago | 30 | [44 en promedio, todos los rubros](https://g5noticias.cl/?p=907777) | Se mantiene el plazo legal |
| Preventa | 24 de 80 | [30 % exigido por bancos, 2024](https://www.latercera.com/pulso/noticia/suben-los-proyectos-inmobiliarios-con-venta-en-blanco-pero-en-transacciones-pierden-terreno-frente-a-entrega-inmediata/DM6A46Y4TJCP7BWQSEEL7GFINY/) | Subió de 20 a 24 |
| Tope de multas | 5 % | [5 %, contrato modelo CChC para obras y montajes](https://lawinsider.com/es/contracts/bJKFSnK3eqK) | Bajó de 10 % a 5 % |
| Retención | 5 % | Hasta 5 %, mismo contrato | Calza |
| Financiamiento del banco | 75 % | [Aporte propio de 20 a 25 %](https://www.tinsa.cl/como-financiar-un-proyecto-inmobiliario-en-chile/) | Calza |
| Desistimiento | 18 % | [16,1 %, RM, julio de 2026](https://g5noticias.cl/2026/09/04/mercado-inmobiliario-en-santiago-muestra-un-crecimiento-del-67-en-ventas-netas-de-departamentos-nuevos/) | Calza |
| Margen de la constructora | 9 % | [10,1 % bruto y 4,5 % final, Ingevec 2025](https://www.diarioestrategia.cl/texto-diario/mostrar/5797892/ingevec-cierra-2025-alza-526-utilidades-roe-207-gran-backlog-2026) | Calza solo como margen bruto |
| Cobre en el costo del cable | 65 % | [65 a 75 % del costo de ventas, Encore Wire, EE. UU.](https://www.sec.gov/Archives/edgar/data/0000850460/000085046017000006/wire-2016x12x31x10k.htm) | Subió de 60 a 65 % |
| Pie | 10 % | 15 a 20 %, fuentes antiguas | Se mantiene, por validar |

**Sin evidencia:** costos del contratista eléctrico, parte del contrato que se lleva, otros subcontratos, gastos generales, margen del banco sobre la tasa y cuánto del dólar llega a cada material.

## En qué se apoya
Son guías para bancos y grandes empresas. Las usamos como referencia; no certifican nada.
- [Basilea, riesgo operacional, 2021](https://www.bis.org/publications/202103-guidelines-revisions-principles-sound-management-operational-risk.pdf): límites, indicadores contra umbrales y escalamiento (principios 4 a 6 y 8).
- [Basilea, datos de riesgo](https://www.bis.org/publications/201301-guidelines-principles-effective-risk-data-aggregation-and-risk-reporting.pdf): conciliar fuentes, documentar lo manual y avisar excepciones (principios 3, 5 y 7).
- [CMF, RAN 1-13](https://www.cmfchile.cl/portal/normativa/624/articles-28898_doc_pdf.pdf): indicadores que alerten antes de la pérdida.

## Límites
- La historia se guarda en un archivo; falta llevarla a la base del equipo.
- Mide el efecto de cada caso, no su probabilidad.
- Quien acepta un dato escribe su nombre, pero no se verifica.
- Si a la inmobiliaria le falta caja, el modelo no atrasa solo sus pagos: eso se prueba con los días de pago.
