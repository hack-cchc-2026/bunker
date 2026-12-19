# Variables y actores de la caja (T3)

Viernes 18-12-2026. Investigado durante el evento. **46 variables, 17 básicas para partir.** Se genera con `scripts/generar_variables_actores.py`; los datos están en `datos/variables.json` y `datos/actores.json`.

Los valores con enlace vienen de esa fuente. **Los efectos en cada actor son razonamiento nuestro, sin validar con mentores.** Los pesos quedan vacíos (`peso: null`) para después.

## Lo que cambia la demo
- **El acero baja; cemento, hormigón y cables suben** (datos a junio). El ejemplo de «sube el fierro» no calza con el mercado. En nuestro edificio la obra gruesa ya está casi lista: conviene usar **cables o terminaciones**.
- **La TPM acaba de subir a 4,75 %.** Sirve como disparador real del vigía.
- **La exención de IVA favorece a lo ya terminado.** Un edificio en obra compite contra stock sin IVA y puede vender más lento.
- **La misma variable pega distinto.** A suma alzada, el alza del hormigón la paga la constructora y casi no toca a la inmobiliaria.

## 1. Flujo de caja (interno)

**★ = básica, para partir.**

| Variable | Hoy | Se revisa | Inmobiliaria | Constructora | Contratista |
|---|---|---|---|---|---|
| ★ Unidades vendidas contra el plan | Se carga por proyecto | semanal | Cobra más tarde y paga más meses de interés | Riesgo de que le paguen tarde (hipótesis) | Le llega el atraso al final de la cadena (hipótesis) |
| ★ Promesas que se caen | Se carga por proyecto | semanal | Pierde el saldo esperado y debe revender | Indirecto, igual que venta lenta | Indirecto |
| ★ Días reales entre cobrar y recibir la plata | Se carga por cliente | cada pago | Si paga tarde, alivia su caja pero arriesga la obra | Financia la obra con su caja | El más golpeado: paga sueldos antes de cobrar |
| ★ Avance real contra programado | Se carga por obra | mensual | Entrega y escritura más tarde | Cobra menos este mes y alarga gastos generales; posible multa | Cobra menos y su cuadrilla queda parada |
| ★ Costo real contra presupuesto, por partida | Se carga por obra | mensual | Casi nulo a suma alzada, salvo que la constructora falle | Se come su margen: el precio está cerrado | Se come su margen si también cerró precio |
| Obras adicionales hechas y sin aprobar | Se carga por obra | mensual | Posible costo que no está en su plan | Gastó y todavía no puede cobrar | Igual que la constructora, un nivel más abajo |
| Retenciones por cobrar y garantías vigentes | Se carga por contrato | mensual | Retiene: plata a favor hasta la recepción | Plata suya detenida hasta el final | Igual, y suele depender del cierre de toda la obra (por validar) |
| Anticipo que falta descontar | Se carga por contrato | mensual | Sale plata al inicio | Entra plata al inicio y luego cobra menos en cada estado de pago | Igual, si logra que se lo den |
| Línea de crédito que queda por girar | Se carga por empresa | mensual | Paga la obra con los giros | Cubre el desfase entre gasto y cobro | Suele tener poco acceso (por validar) |
| Parte de las ventas que depende de un cliente | Se calcula | mensual | Bajo: muchos compradores | Alto: pocos mandantes | Alto: pocas constructoras |
| Sueldos y cotizaciones al día (F30-1) | Se carga por empresa | mensual | Puede responder por deudas laborales ajenas | Le pueden retener pagos; responde por sus contratistas | Le pueden retener pagos |
| IVA por pagar o a favor del mes | Se calcula | mensual | IVA de la construcción sale antes de vender | Puede pagar IVA de facturas aún no cobradas | Igual que la constructora |

## 2. Microeconómicas: el sector

**★ = básica, para partir.**

| Variable | Hoy | Se revisa | Inmobiliaria | Constructora | Contratista |
|---|---|---|---|---|---|
| ★ Meses para vender el stock, Región Metropolitana | [27 meses; departamentos 28 (3T 2026)](https://www.cnnchile.com/pais/venta-de-viviendas-en-la-region-metropolitana-cae-10-anual-en-el-tercer-trimestre-de-2026-pero-sube-10-respecto-al-trimestre-anterior/) | trimestral | Directo: define cuántos meses tarda en vender | Menos obras nuevas | Menos trabajo y más competencia |
| Venta de viviendas nuevas, Región Metropolitana | [-10 % anual, +10 % trimestral (3T 2026)](https://www.cnnchile.com/pais/venta-de-viviendas-en-la-region-metropolitana-cae-10-anual-en-el-tercer-trimestre-de-2026-pero-sube-10-respecto-al-trimestre-anterior/) | trimestral | Directo | Indirecto | Indirecto |
| Precio de venta en la comuna | Sin dato verificado | trimestral | Mueve todo su ingreso | No cambia su contrato | No cambia su contrato |
| ★ Cemento, cal y yeso | [+13,1 % anual (jun 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf) | mensual | Casi nulo a suma alzada | Sube el costo de la obra gruesa | Solo si pone el material |
| ★ Hormigón premezclado | [+7,3 % anual (jun 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf) | mensual | Casi nulo a suma alzada | Sube el costo de la obra gruesa | Solo si pone el material |
| Productos de hierro y acero | [-3,4 % anual (jun 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf) | mensual | Casi nulo a suma alzada | Hoy ayuda: compra más barato | Ayuda al enfierrador que pone el material |
| Metales no ferrosos (cobre, aluminio) | [+28,9 % anual (jun 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf) | mensual | Casi nulo a suma alzada | Sube instalaciones y ventanas | Fuerte en electricidad, gasfitería y ventanas |
| ★ Cables y conductores eléctricos | [Se cotiza; referencia: metales no ferrosos, +28,9 % anual (jun 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf) | semanal | Casi nulo a suma alzada | Indirecto: riesgo de que el eléctrico abandone | El más golpeado si cerró su precio en pesos |
| Pinturas y barnices | [+11,4 % anual (jun 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf) | mensual | Casi nulo a suma alzada | Sube terminaciones, cerca del final | Fuerte para el pintor |
| ★ Remuneraciones de la construcción | [+11,1 % anual corregido; 6,7 % sin corregir (abr 2026)](https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/d810e4a9-5bfa-5584-8c64-054686a1af3d/indice-remuneraciones2026.pdf) | semestral | Encarece el próximo contrato | Sube mano de obra y subcontratos | El más golpeado: su costo es casi todo sueldos |
| Disposición de los bancos a prestar al sector | [30 % de los bancos más flexible con inmobiliarias; 90 % sin cambios en constructoras (3T 2026)](https://www.cnnchile.com/negocios/bancos-flexibilizan-creditos-vivienda-sector-inmobiliario-tercer-trimestre/) | trimestral | Define si parte la obra y cuánto capital pone | Define si puede tapar un atraso | Termina en factoring o crédito caro (por validar) |
| Salud financiera de quien te debe | Se evalúa por empresa | semanal | Riesgo de que la constructora abandone | Riesgo de no cobrar | Riesgo de no cobrar |
| Demora de permisos y recepción municipal | Sin dato verificado | por hito | Sin recepción final no escritura: no entra el saldo | Se atrasa la devolución de retenciones | Se atrasa la devolución de retenciones |

## 3. Macroeconómicas: el país

**★ = básica, para partir.**

| Variable | Hoy | Se revisa | Inmobiliaria | Constructora | Contratista |
|---|---|---|---|---|---|
| ★ Tasa del Banco Central (TPM) | [4,75 %; subió 0,25 puntos en diciembre de 2026](https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026) | cada reunión | Sube el interés del crédito de la obra | Sube el costo de su línea y del factoring | Sube el costo del factoring |
| ★ Tasa promedio de créditos de vivienda | [4,1 % (nov 2026)](https://mercadosinmobiliarios.cl/mercado/tasa-hipotecaria-se-estanca-en-4-1-en-noviembre-segun-el-banco-central-2026-12-09) | mensual | Menos compradores y más desistimientos si sube | Indirecto | Indirecto |
| ★ UF | [$41.574,08 (18-12-2026)](https://mindicador.cl/api/uf) | diaria | Vende en UF, pero también debe en UF: se compensa en parte | Protege si su contrato está en UF; no cubre alzas mayores a la inflación | Pierde si cobra en pesos y sus costos suben |
| Inflación (IPC) | [4,8 % en 12 meses (nov 2026)](https://www.ine.gob.cl/docs/default-source/%C3%ADndice-de-precios-al-consumidor/boletines/espa%C3%B1ol/2026/boletin-%C3%ADndice-de-precios-al-consumidor-noviembre-2026.pdf) | mensual | Llega por la UF | Sube costos en pesos | Presiona sueldos |
| ★ Dólar | [$1.012,70 (18-12-2026)](https://mindicador.cl/api/dolar) | diaria | Poco directo | Sube materiales importados y maquinaria | Sube sus materiales importados |
| Petróleo y diésel | [Sin dato verificado; el Banco Central reporta alza de combustibles](https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026) | semanal | Poco directo | Sube movimiento de tierra y fletes | Fuerte en excavación y transporte |
| Cobre | [US$ 5,25 la libra (18-12-2026)](https://mindicador.cl/api/libra_cobre) | diaria | Poco directo | Sube cables y cañerías | Fuerte en electricidad y gasfitería |
| Desempleo | [9,98 % (oct 2026)](https://mindicador.cl/api/tasa_desempleo) | mensual | Menos gente califica para un hipotecario | Más mano de obra disponible | Más mano de obra disponible |
| Crecimiento de la economía | [-0,5 % en 2026; 1,75 a 2,75 % en 2027 (proyección)](https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026) | trimestral | Menos demanda de viviendas | Menos obras nuevas | Menos trabajo |
| Inversión en construcción | [+0,8 % en 2026; +5,8 % en 2027 (proyección CChC)](https://www.cnnchile.com/negocios/cchc-inversion-construccion-crecera-08-2026-repunte-58-2027/) | semestral | Señal para partir un proyecto | Más obras, pero más competencia por mano de obra | Más trabajo y mejores precios |
| ★ IVA en viviendas nuevas (Ley 21.850) | [Exención por un año desde el 1-12-2026. Según análisis legales, solo con recepción anterior al 17-10-2026](https://www.sii.cl/noticias/2026/191026noti01pcr.htm) | cambio legal | Ayuda a vender lo terminado; un edificio en obra compite en desventaja | Indirecto | Indirecto |
| Crédito tributario a constructoras (CEEC) | [Termina el 31-12-2026; hay prórroga propuesta, sin confirmar](https://www.t13.cl/noticia/politica/ley-reajuste-gobierno-propone-prorrogar-por-ano-mas-credito-especial-empresas-2-12-2026) | cambio legal | Puede subir el precio de viviendas con subsidio | Pierde un beneficio en viviendas con subsidio | Indirecto |

## 4. Globales: lo que pasa afuera

**★ = básica, para partir.**

| Variable | Hoy | Se revisa | Inmobiliaria | Constructora | Contratista |
|---|---|---|---|---|---|
| ★ Conflictos que cortan el petróleo (Medio Oriente) | [Brent US$ 89,66 el 17-12-2026, con ataques en Ormuz](https://noticiassin.com/economia/2026/12/17/el-brent-sube-4-por-temores-de-suministro-en-ormuz-2190976/) | diaria | Llega por inflación y tasas | Sube diésel, asfalto, plásticos y fletes | Fuerte en excavación y transporte |
| ★ Aranceles de Estados Unidos | [12,5 % a Chile desde el 24-7-2026, con exenciones para metales](https://www.t13.cl/amp/noticia/negocios/alza-aranceles-eeuu-estos-son-productos-mas-afectados-chile-25-7-2026) | por anuncio | Llega por empleo, dólar y confianza | Indirecto: mueve el dólar, el cobre y la madera | Indirecto, por cables y metales |
| Sobretasa chilena al acero importado | [Investigación por alambrón chino abierta en agosto de 2026; sin resolución encontrada](https://komexchile.cl/noticia/chile-investigacion-antidumping-acero-china-41-2/) | por resolución | Casi nulo a suma alzada | Sube el fierro si se aplica | Golpea al enfierrador que pone el material |
| Flete marítimo desde Asia | [US$ 5.085 por contenedor de 20 pies, Shanghái a Manzanillo (27-11-2026)](https://www.solo-rep.com/blog/informe-semanal-logistica-fletes-maritimos-2026-12-01/) | semanal | Poco directo | Sube y atrasa cerámicas, ventanas y ascensores | Sube y atrasa equipos importados |
| Demanda y exceso de acero de China | Sin dato verificado | trimestral | Llega por el cobre y el empleo | Baja el acero, pero puede traer sobretasas | Mueve cables y metales |
| Atrasos en la cadena mundial de suministro (índice GSCPI) | Se publica cada mes; falta cargar el valor | mensual | Atrasa la entrega | Atrasa la obra si falta un equipo | Cuadrilla parada por falta de material |
| Tasa de la Reserva Federal | Sin dato verificado | cada reunión | Mueve tasas largas e hipotecarias | Llega por el dólar | Llega por el dólar |
| Terremotos, aluviones, lluvias y pandemias | No se predice: se detecta y se recalcula | por evento | Frena ventas y entregas | Para la obra y los gastos siguen | Cuadrilla parada y sin cobrar |
| Paros, elecciones y cambios de ley en Chile | No se predice: se detecta y se recalcula | por evento | Frena decisiones de compra | Atrasa permisos y despachos | Atrasa despachos |

## Cuidado con contar dos veces
Varias variables son la misma historia en distintos pasos. Al poner pesos, se cuenta solo el último paso que toca la caja.
- TPM e inflación → tasa hipotecaria → velocidad de venta y desistimientos → caja.
- IPC → UF → contratos y deudas en UF.
- Conflictos y aranceles → dólar, cobre, petróleo y flete → precio de materiales → costo contra presupuesto.

## Actores: quién le paga a quién
La flecha va de quien paga a quien recibe. En azul, los tres usuarios del sistema.

```mermaid
flowchart LR
  comprador["Comprador"]
  banco["Banco"]
  inmobiliaria["Inmobiliaria"]
  constructora["Constructora"]
  contratista["Contratista"]
  proveedor["Proveedor de materiales"]
  trabajadores["Trabajadores y cotizaciones"]
  factoring["Factoring"]
  sii["SII (IVA)"]
  comprador -->|"Pie"| inmobiliaria
  banco -->|"Saldo del precio, con el hipotecario del comprador"| inmobiliaria
  banco -->|"Giros del crédito de construcción"| inmobiliaria
  inmobiliaria -->|"Intereses y devolución del crédito"| banco
  inmobiliaria -->|"Anticipo, estados de pago y retención"| constructora
  constructora -->|"Estados de pago y retención"| contratista
  constructora -->|"Hormigón, cemento, acero y otros"| proveedor
  contratista -->|"Materiales de su especialidad"| proveedor
  constructora -->|"Sueldos y cotizaciones"| trabajadores
  contratista -->|"Sueldos y cotizaciones"| trabajadores
  factoring -->|"Adelanto de facturas"| constructora
  factoring -->|"Adelanto de facturas"| contratista
  inmobiliaria -->|"Factura que la constructora cedió"| factoring
  constructora -->|"Factura que el contratista cedió"| factoring
  constructora -->|"IVA del mes"| sii
  contratista -->|"IVA del mes"| sii
  classDef usuario fill:#1d4ed8,color:#fff
  class inmobiliaria,constructora,contratista usuario
```

| Paga | Recibe | Qué | Cuándo | Variables que lo mueven |
|---|---|---|---|---|
| Comprador | Inmobiliaria | Pie | En cuotas, desde la promesa | Unidades vendidas contra el plan, Promesas que se caen, Desempleo |
| Banco | Inmobiliaria | Saldo del precio, con el hipotecario del comprador | Al escriturar, después de la recepción | Tasa promedio de créditos de vivienda, Demora de permisos y recepción municipal, Promesas que se caen |
| Banco | Inmobiliaria | Giros del crédito de construcción | Cada mes, según avance | Línea de crédito que queda por girar, Avance real contra programado |
| Inmobiliaria | Banco | Intereses y devolución del crédito | Interés en el camino; capital al escriturar | Tasa del Banco Central (TPM), Unidades vendidas contra el plan |
| Inmobiliaria | Constructora | Anticipo, estados de pago y retención | Al inicio, cada mes y al final | Avance real contra programado, Días reales entre cobrar y recibir la plata, UF, Obras adicionales hechas y sin aprobar |
| Constructora | Contratista | Estados de pago y retención | Cada mes y al final | Avance real contra programado, Días reales entre cobrar y recibir la plata, Sueldos y cotizaciones al día (F30-1) |
| Constructora | Proveedor de materiales | Hormigón, cemento, acero y otros | Según plazo de la factura | Cemento, cal y yeso, Hormigón premezclado, Productos de hierro y acero, Dólar |
| Contratista | Proveedor de materiales | Materiales de su especialidad | Contado o plazo corto (por validar) | Cables y conductores eléctricos, Metales no ferrosos (cobre, aluminio), Pinturas y barnices, Dólar |
| Constructora | Trabajadores y cotizaciones | Sueldos y cotizaciones | Cada mes, sin atraso posible | Remuneraciones de la construcción |
| Contratista | Trabajadores y cotizaciones | Sueldos y cotizaciones | Cada mes, sin atraso posible | Remuneraciones de la construcción |
| Factoring | Constructora | Adelanto de facturas | Cuando vende la factura | Tasa del Banco Central (TPM), Salud financiera de quien te debe |
| Factoring | Contratista | Adelanto de facturas | Cuando vende la factura | Tasa del Banco Central (TPM), Salud financiera de quien te debe |
| Inmobiliaria | Factoring | Factura que la constructora cedió | Al vencer | Días reales entre cobrar y recibir la plata |
| Constructora | Factoring | Factura que el contratista cedió | Al vencer | Días reales entre cobrar y recibir la plata |
| Constructora | SII (IVA) | IVA del mes | Cada mes | IVA por pagar o a favor del mes |
| Contratista | SII (IVA) | IVA del mes | Cada mes | IVA por pagar o a favor del mes |

**Quién es cada usuario**
- **Inmobiliaria:** dueña del proyecto. Pone el terreno, toma el crédito, vende y contrata a la constructora. Cobra casi todo al final.
- **Constructora:** construye por un precio cerrado. Gasta cada mes y cobra después, según avance.
- **Contratista:** hace una especialidad (enfierradura, electricidad, pintura) para la constructora. Paga sueldos antes de cobrar y es el último de la fila.

## Reglas legales que mueven la caja
Leídas en LeyChile el 18-12-2026; no es asesoría legal.
- **Pago a 30 días** ([Ley 19.983](https://www.bcn.cl/leychile/navegar?idNorma=233421), artículos 2 a 2 ter): corre desde la recepción de la factura. El atraso genera interés y una comisión de 1 % del saldo. Una empresa grande no puede pactar un plazo mayor con una de menor tamaño.
- **Deudas laborales** ([Código del Trabajo](https://www.bcn.cl/leychile/navegar?idNorma=207436), 183-B a 183-D): la empresa principal responde por las de sus contratistas. Si no acreditan que están al día, puede retenerles pagos.
- **Pie en verde** ([Ley General de Urbanismo](https://www.bcn.cl/leychile/navegar?idNorma=13560), 138 bis): se garantiza con póliza o boleta. Si en cambio queda en ahorro o depósito, la inmobiliaria lo recibe recién al inscribir la venta.

## Preguntas para los mentores
1. ¿La inmobiliaria atrasa a la constructora cuando vende lento, o el crédito del banco lo evita?
2. ¿El contrato va en UF? ¿Y el del contratista?
3. ¿Cuánto es el anticipo y la retención, y cuándo se devuelve?
4. ¿Cuántos días pasan de verdad entre presentar y cobrar un estado de pago?
5. ¿Qué materiales pone el contratista y cuáles la constructora?
6. ¿Qué variable miran primero cuando se complica la caja?

## Qué falta
- Precio de vivienda por comuna, demora de recepciones y precio del diésel: sin dato verificado.
- Los precios de materiales son de junio y las remuneraciones de abril: son los últimos que encontramos.
- Texto de la Ley 21.850: el SII confirma la exención y su plazo; el requisito de recepción viene de [un análisis legal](https://bmi.cl/exencion-iva-vivienda-nueva-ley-21850/). Confirmarlo antes del pitch.
