"""Genera datos/variables.json, datos/actores.json y docs/variables-y-actores.md (T3). Hecho en el evento.
Editar aquí y volver a correr: python3 scripts/generar_variables_actores.py"""
import json
from pathlib import Path
R = Path(__file__).resolve().parent.parent
MI = "https://mindicador.cl/"
MAT = "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf"
REM = "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/d810e4a9-5bfa-5584-8c64-054686a1af3d/indice-remuneraciones2026.pdf"
VEN = "https://www.cnnchile.com/pais/venta-de-viviendas-en-la-region-metropolitana-cae-10-anual-en-el-tercer-trimestre-de-2026-pero-sube-10-respecto-al-trimestre-anterior/"
CRE = "https://www.cnnchile.com/negocios/bancos-flexibilizan-creditos-vivienda-sector-inmobiliario-tercer-trimestre/"
HIP = "https://mercadosinmobiliarios.cl/mercado/tasa-hipotecaria-se-estanca-en-4-1-en-noviembre-segun-el-banco-central-2026-12-09"
IPOM = "https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026"
INE = "https://www.ine.gob.cl/docs/default-source/%C3%ADndice-de-precios-al-consumidor/boletines/espa%C3%B1ol/2026/boletin-%C3%ADndice-de-precios-al-consumidor-noviembre-2026.pdf"
SII = "https://www.sii.cl/noticias/2026/191026noti01pcr.htm"
CEEC = "https://www.t13.cl/noticia/politica/ley-reajuste-gobierno-propone-prorrogar-por-ano-mas-credito-especial-empresas-2-12-2026"
MACH = "https://www.cnnchile.com/negocios/cchc-inversion-construccion-crecera-08-2026-repunte-58-2027/"
OBRA = "Dato de la empresa"
# id, nombre, hoy, fuente, frecuencia, básica, inmobiliaria, constructora, contratista
V = {
"interno": [
("velocidad_venta","Unidades vendidas contra el plan","Se carga por proyecto",OBRA,"semanal",1,"Cobra más tarde y paga más meses de interés","Riesgo de que le paguen tarde (hipótesis)","Le llega el atraso al final de la cadena (hipótesis)"),
("desistimientos","Promesas que se caen","Se carga por proyecto",OBRA,"semanal",1,"Pierde el saldo esperado y debe revender","Indirecto, igual que venta lenta","Indirecto"),
("dias_pago","Días reales entre cobrar y recibir la plata","Se carga por cliente",OBRA,"cada pago",1,"Si paga tarde, alivia su caja pero arriesga la obra","Financia la obra con su caja","El más golpeado: paga sueldos antes de cobrar"),
("avance_fisico","Avance real contra programado","Se carga por obra",OBRA,"mensual",1,"Entrega y escritura más tarde","Cobra menos este mes y alarga gastos generales; posible multa","Cobra menos y su cuadrilla queda parada"),
("costo_vs_presupuesto","Costo real contra presupuesto, por partida","Se carga por obra",OBRA,"mensual",1,"Casi nulo a suma alzada, salvo que la constructora falle","Se come su margen: el precio está cerrado","Se come su margen si también cerró precio"),
("adicionales","Obras adicionales hechas y sin aprobar","Se carga por obra",OBRA,"mensual",0,"Posible costo que no está en su plan","Gastó y todavía no puede cobrar","Igual que la constructora, un nivel más abajo"),
("retenciones_garantias","Retenciones por cobrar y garantías vigentes","Se carga por contrato",OBRA,"mensual",0,"Retiene: plata a favor hasta la recepción","Plata suya detenida hasta el final","Igual, y suele depender del cierre de toda la obra (por validar)"),
("anticipo","Anticipo que falta descontar","Se carga por contrato",OBRA,"mensual",0,"Sale plata al inicio","Entra plata al inicio y luego cobra menos en cada estado de pago","Igual, si logra que se lo den"),
("credito_disponible","Línea de crédito que queda por girar","Se carga por empresa",OBRA,"mensual",0,"Paga la obra con los giros","Cubre el desfase entre gasto y cobro","Suele tener poco acceso (por validar)"),
("concentracion","Parte de las ventas que depende de un cliente","Se calcula",OBRA,"mensual",0,"Bajo: muchos compradores","Alto: pocos mandantes","Alto: pocas constructoras"),
("cotizaciones_al_dia","Sueldos y cotizaciones al día (F30-1)","Se carga por empresa",OBRA,"mensual",0,"Puede responder por deudas laborales ajenas","Le pueden retener pagos; responde por sus contratistas","Le pueden retener pagos"),
("iva_mes","IVA por pagar o a favor del mes","Se calcula",OBRA,"mensual",0,"IVA de la construcción sale antes de vender","Puede pagar IVA de facturas aún no cobradas","Igual que la constructora")],
"microeconomico": [
("meses_stock","Meses para vender el stock, Región Metropolitana","27 meses; departamentos 28 (3T 2026)",VEN,"trimestral",1,"Directo: define cuántos meses tarda en vender","Menos obras nuevas","Menos trabajo y más competencia"),
("ventas_sector","Venta de viviendas nuevas, Región Metropolitana","-10 % anual, +10 % trimestral (3T 2026)",VEN,"trimestral",0,"Directo","Indirecto","Indirecto"),
("precio_vivienda","Precio de venta en la comuna","Sin dato verificado",None,"trimestral",0,"Mueve todo su ingreso","No cambia su contrato","No cambia su contrato"),
("cemento","Cemento, cal y yeso","+13,1 % anual (jun 2026)",MAT,"mensual",1,"Casi nulo a suma alzada","Sube el costo de la obra gruesa","Solo si pone el material"),
("hormigon","Hormigón premezclado","+7,3 % anual (jun 2026)",MAT,"mensual",1,"Casi nulo a suma alzada","Sube el costo de la obra gruesa","Solo si pone el material"),
("acero","Productos de hierro y acero","-3,4 % anual (jun 2026)",MAT,"mensual",0,"Casi nulo a suma alzada","Hoy ayuda: compra más barato","Ayuda al enfierrador que pone el material"),
("metales_no_ferrosos","Metales no ferrosos (cobre, aluminio)","+28,9 % anual (jun 2026)",MAT,"mensual",0,"Casi nulo a suma alzada","Sube instalaciones y ventanas","Fuerte en electricidad, gasfitería y ventanas"),
("cables","Cables y conductores eléctricos","Se cotiza; referencia: metales no ferrosos, +28,9 % anual (jun 2026)",MAT,"semanal",1,"Casi nulo a suma alzada","Indirecto: riesgo de que el eléctrico abandone","El más golpeado si cerró su precio en pesos"),
("pinturas","Pinturas y barnices","+11,4 % anual (jun 2026)",MAT,"mensual",0,"Casi nulo a suma alzada","Sube terminaciones, cerca del final","Fuerte para el pintor"),
("remuneraciones","Remuneraciones de la construcción","+11,1 % anual corregido; 6,7 % sin corregir (abr 2026)",REM,"semestral",1,"Encarece el próximo contrato","Sube mano de obra y subcontratos","El más golpeado: su costo es casi todo sueldos"),
("credito_inmobiliarias","Disposición de los bancos a prestar al sector","30 % de los bancos más flexible con inmobiliarias; 90 % sin cambios en constructoras (3T 2026)",CRE,"trimestral",0,"Define si parte la obra y cuánto capital pone","Define si puede tapar un atraso","Termina en factoring o crédito caro (por validar)"),
("solidez_contraparte","Salud financiera de quien te debe","Se evalúa por empresa","Boletín Concursal y morosidad","semanal",0,"Riesgo de que la constructora abandone","Riesgo de no cobrar","Riesgo de no cobrar"),
("permisos_recepcion","Demora de permisos y recepción municipal","Sin dato verificado",None,"por hito",0,"Sin recepción final no escritura: no entra el saldo","Se atrasa la devolución de retenciones","Se atrasa la devolución de retenciones")],
"macroeconomico": [
("tpm","Tasa del Banco Central (TPM)","4,75 %; subió 0,25 puntos en diciembre de 2026",IPOM,"cada reunión",1,"Sube el interés del crédito de la obra","Sube el costo de su línea y del factoring","Sube el costo del factoring"),
("tasa_hipotecaria","Tasa promedio de créditos de vivienda","4,1 % (nov 2026)",HIP,"mensual",1,"Menos compradores y más desistimientos si sube","Indirecto","Indirecto"),
("uf","UF","$41.574,08 (18-12-2026)",MI+"api/uf","diaria",1,"Vende en UF, pero también debe en UF: se compensa en parte","Protege si su contrato está en UF; no cubre alzas mayores a la inflación","Pierde si cobra en pesos y sus costos suben"),
("ipc","Inflación (IPC)","4,8 % en 12 meses (nov 2026)",INE,"mensual",0,"Llega por la UF","Sube costos en pesos","Presiona sueldos"),
("dolar","Dólar","$1.012,70 (18-12-2026)",MI+"api/dolar","diaria",1,"Poco directo","Sube materiales importados y maquinaria","Sube sus materiales importados"),
("petroleo","Petróleo y diésel","Sin dato verificado; el Banco Central reporta alza de combustibles",IPOM,"semanal",0,"Poco directo","Sube movimiento de tierra y fletes","Fuerte en excavación y transporte"),
("cobre","Cobre","US$ 5,25 la libra (18-12-2026)",MI+"api/libra_cobre","diaria",0,"Poco directo","Sube cables y cañerías","Fuerte en electricidad y gasfitería"),
("desempleo","Desempleo","9,98 % (oct 2026)",MI+"api/tasa_desempleo","mensual",0,"Menos gente califica para un hipotecario","Más mano de obra disponible","Más mano de obra disponible"),
("pib","Crecimiento de la economía","-0,5 % en 2026; 1,75 a 2,75 % en 2027 (proyección)",IPOM,"trimestral",0,"Menos demanda de viviendas","Menos obras nuevas","Menos trabajo"),
("inversion_construccion","Inversión en construcción","+0,8 % en 2026; +5,8 % en 2027 (proyección CChC)",MACH,"semestral",0,"Señal para partir un proyecto","Más obras, pero más competencia por mano de obra","Más trabajo y mejores precios"),
("iva_viviendas","IVA en viviendas nuevas (Ley 21.850)","Exención por un año desde el 1-12-2026. Según análisis legales, solo con recepción anterior al 17-10-2026",SII,"cambio legal",1,"Ayuda a vender lo terminado; un edificio en obra compite en desventaja","Indirecto","Indirecto"),
("ceec","Crédito tributario a constructoras (CEEC)","Termina el 31-12-2026; hay prórroga propuesta, sin confirmar",CEEC,"cambio legal",0,"Puede subir el precio de viviendas con subsidio","Pierde un beneficio en viviendas con subsidio","Indirecto")],
"global": [
("conflictos","Conflictos que cortan el petróleo (Medio Oriente)","Brent US$ 89,66 el 17-12-2026, con ataques en Ormuz","https://noticiassin.com/economia/2026/12/17/el-brent-sube-4-por-temores-de-suministro-en-ormuz-2190976/","diaria",1,"Llega por inflación y tasas","Sube diésel, asfalto, plásticos y fletes","Fuerte en excavación y transporte"),
("aranceles_eeuu","Aranceles de Estados Unidos","12,5 % a Chile desde el 24-7-2026, con exenciones para metales","https://www.t13.cl/amp/noticia/negocios/alza-aranceles-eeuu-estos-son-productos-mas-afectados-chile-25-7-2026","por anuncio",1,"Llega por empleo, dólar y confianza","Indirecto: mueve el dólar, el cobre y la madera","Indirecto, por cables y metales"),
("sobretasa_acero","Sobretasa chilena al acero importado","Investigación por alambrón chino abierta en agosto de 2026; sin resolución encontrada","https://komexchile.cl/noticia/chile-investigacion-antidumping-acero-china-41-2/","por resolución",0,"Casi nulo a suma alzada","Sube el fierro si se aplica","Golpea al enfierrador que pone el material"),
("flete_maritimo","Flete marítimo desde Asia","US$ 5.085 por contenedor de 20 pies, Shanghái a Manzanillo (27-11-2026)","https://www.solo-rep.com/blog/informe-semanal-logistica-fletes-maritimos-2026-12-01/","semanal",0,"Poco directo","Sube y atrasa cerámicas, ventanas y ascensores","Sube y atrasa equipos importados"),
("demanda_china","Demanda y exceso de acero de China","Sin dato verificado",None,"trimestral",0,"Llega por el cobre y el empleo","Baja el acero, pero puede traer sobretasas","Mueve cables y metales"),
("cadena_suministro","Atrasos en la cadena mundial de suministro (índice GSCPI)","Se publica cada mes; falta cargar el valor",None,"mensual",0,"Atrasa la entrega","Atrasa la obra si falta un equipo","Cuadrilla parada por falta de material"),
("tasas_eeuu","Tasa de la Reserva Federal","Sin dato verificado",None,"cada reunión",0,"Mueve tasas largas e hipotecarias","Llega por el dólar","Llega por el dólar"),
("desastres","Terremotos, aluviones, lluvias y pandemias","No se predice: se detecta y se recalcula",None,"por evento",0,"Frena ventas y entregas","Para la obra y los gastos siguen","Cuadrilla parada y sin cobrar"),
("politica_local","Paros, elecciones y cambios de ley en Chile","No se predice: se detecta y se recalcula",None,"por evento",0,"Frena decisiones de compra","Atrasa permisos y despachos","Atrasa despachos")],
}
A = [("comprador","Comprador","externo"),("banco","Banco","externo"),("inmobiliaria","Inmobiliaria","usuario"),("constructora","Constructora","usuario"),("contratista","Contratista","usuario"),("proveedor","Proveedor de materiales","externo"),("trabajadores","Trabajadores y cotizaciones","externo"),("factoring","Factoring","externo"),("sii","SII (IVA)","externo")]
# paga, recibe, concepto, cuándo, variables que lo mueven
F = [
("comprador","inmobiliaria","Pie","En cuotas, desde la promesa",["velocidad_venta","desistimientos","desempleo"]),
("banco","inmobiliaria","Saldo del precio, con el hipotecario del comprador","Al escriturar, después de la recepción",["tasa_hipotecaria","permisos_recepcion","desistimientos"]),
("banco","inmobiliaria","Giros del crédito de construcción","Cada mes, según avance",["credito_disponible","avance_fisico"]),
("inmobiliaria","banco","Intereses y devolución del crédito","Interés en el camino; capital al escriturar",["tpm","velocidad_venta"]),
("inmobiliaria","constructora","Anticipo, estados de pago y retención","Al inicio, cada mes y al final",["avance_fisico","dias_pago","uf","adicionales"]),
("constructora","contratista","Estados de pago y retención","Cada mes y al final",["avance_fisico","dias_pago","cotizaciones_al_dia"]),
("constructora","proveedor","Hormigón, cemento, acero y otros","Según plazo de la factura",["cemento","hormigon","acero","dolar"]),
("contratista","proveedor","Materiales de su especialidad","Contado o plazo corto (por validar)",["cables","metales_no_ferrosos","pinturas","dolar"]),
("constructora","trabajadores","Sueldos y cotizaciones","Cada mes, sin atraso posible",["remuneraciones"]),
("contratista","trabajadores","Sueldos y cotizaciones","Cada mes, sin atraso posible",["remuneraciones"]),
("factoring","constructora","Adelanto de facturas","Cuando vende la factura",["tpm","solidez_contraparte"]),
("factoring","contratista","Adelanto de facturas","Cuando vende la factura",["tpm","solidez_contraparte"]),
("inmobiliaria","factoring","Factura que la constructora cedió","Al vencer",["dias_pago"]),
("constructora","factoring","Factura que el contratista cedió","Al vencer",["dias_pago"]),
("constructora","sii","IVA del mes","Cada mes",["iva_mes"]),
("contratista","sii","IVA del mes","Cada mes",["iva_mes"]),
]
ids = [v[0] for g in V.values() for v in g]; act = [a[0] for a in A]
assert len(ids) == len(set(ids)) and len(act) == len(set(act))
for p, r, *_ , vs in F: assert p in act and r in act and set(vs) <= set(ids), (p, r, vs)
K = ("id","nombre","valor_hoy","fuente","frecuencia","basica","inmobiliaria","constructora","contratista")
js = [dict(zip(K, v), grupo=g, basica=bool(v[5]), peso=None) for g, vs in V.items() for v in vs]
(R/"datos/variables.json").write_text(json.dumps({"fecha":"2026-12-18","nota":"Efectos por actor: razonamiento del equipo, sin validar con mentores. peso se define después.","variables":js}, ensure_ascii=False, indent=1)+"\n")
(R/"datos/actores.json").write_text(json.dumps({"nota":"La flecha va de quien paga a quien recibe. Esquema propuesto, sin validar con mentores.","nodos":[dict(zip(("id","nombre","tipo"),a)) for a in A],"pagos":[dict(zip(("paga","recibe","concepto","cuando","variables"),f)) for f in F]}, ensure_ascii=False, indent=1)+"\n")
T = {"interno":"1. Flujo de caja (interno)","microeconomico":"2. Microeconómicas: el sector","macroeconomico":"3. Macroeconómicas: el país","global":"4. Globales: lo que pasa afuera"}
n = sum(v[5] for g in V.values() for v in g); nom = dict((a[0],a[1]) for a in A); nv = {v[0]:v[1] for g in V.values() for v in g}
o = [f"""# Variables y actores de la caja (T3)

Viernes 18-12-2026. Investigado durante el evento. **{len(ids)} variables, {n} básicas para partir.** Se genera con `scripts/generar_variables_actores.py`; los datos están en `datos/variables.json` y `datos/actores.json`.

Los valores con enlace vienen de esa fuente. **Los efectos en cada actor son razonamiento nuestro, sin validar con mentores.** Los pesos quedan vacíos (`peso: null`) para después.

## Lo que cambia la demo
- **El acero baja; cemento, hormigón y cables suben** (datos a junio). El ejemplo de «sube el fierro» no calza con el mercado. En nuestro edificio la obra gruesa ya está casi lista: conviene usar **cables o terminaciones**.
- **La TPM acaba de subir a 4,75 %.** Sirve como disparador real del vigía.
- **La exención de IVA favorece a lo ya terminado.** Un edificio en obra compite contra stock sin IVA y puede vender más lento.
- **La misma variable pega distinto.** A suma alzada, el alza del hormigón la paga la constructora y casi no toca a la inmobiliaria.
"""]
for g, vs in V.items():
    o += [f"## {T[g]}\n", "**★ = básica, para partir.**\n", "| Variable | Hoy | Se revisa | Inmobiliaria | Constructora | Contratista |", "|---|---|---|---|---|---|"]
    for v in vs:
        h = f"[{v[2]}]({v[3]})" if (v[3] or "").startswith("http") else v[2]
        o.append(f"| {'★ ' if v[5] else ''}{v[1]} | {h} | {v[4]} | {v[6]} | {v[7]} | {v[8]} |")
    o.append("")
o += ["""## Cuidado con contar dos veces
Varias variables son la misma historia en distintos pasos. Al poner pesos, se cuenta solo el último paso que toca la caja.
- TPM e inflación → tasa hipotecaria → velocidad de venta y desistimientos → caja.
- IPC → UF → contratos y deudas en UF.
- Conflictos y aranceles → dólar, cobre, petróleo y flete → precio de materiales → costo contra presupuesto.

## Actores: quién le paga a quién
La flecha va de quien paga a quien recibe. En azul, los tres usuarios del sistema.

```mermaid
flowchart LR"""]
o += [f'  {i}["{x}"]' for i, x, _ in A] + [f'  {p} -->|"{c}"| {r}' for p, r, c, *_ in F]
o += ["  classDef usuario fill:#1d4ed8,color:#fff", "  class inmobiliaria,constructora,contratista usuario", "```\n", "| Paga | Recibe | Qué | Cuándo | Variables que lo mueven |", "|---|---|---|---|---|"]
o += [f"| {nom[p]} | {nom[r]} | {c} | {q} | {', '.join(nv[v] for v in vs)} |" for p, r, c, q, vs in F]
o += ["""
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
"""]
(R/"docs/variables-y-actores.md").write_text("\n".join(o))
print(len(ids), "variables,", n, "básicas,", len(A), "actores,", len(F), "pagos")
