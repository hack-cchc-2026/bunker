"""Parámetros del edificio ficticio (T3). Editar aquí: todo lo demás se recalcula.
Cada fila: id, nombre, unidad, plan de marzo, valor de hoy, grupo, fuente. «Supuesto» = inventado, por validar con mentores."""
S = "Supuesto"
MI, CC = "mindicador.cl", "CChC, precios de materiales, jun 2026"
P = [
# --- proyecto y ventas (inmobiliaria)
("unidades","Departamentos","unidades",80,80,"Proyecto",S),
("precio_uf","Precio promedio por departamento, con IVA","UF",4436,4436,"Proyecto","Promedio Gran Santiago 3T 2026 (anda.cl)"),
("terreno_uf","Terreno","UF",70000,70000,"Proyecto",S+"; 20 % de la venta, contra 15 a 21 % en informe UC para la ADI, 2024"),
("proyectos_uf","Proyectistas, permisos y derechos","UF",8000,8000,"Proyecto",S),
("meses_recepcion","Meses entre fin de obra y recepción municipal","meses",2,2,"Proyecto",S),
("preventa","Departamentos vendidos antes de partir","unidades",24,24,"Ventas","La Tercera, 2024: los bancos exigen 30 % de preventa"),
("velocidad","Ventas por mes","unidades/mes",3.5,2.6,"Ventas",S+"; calza con 28 meses para agotar el stock en la RM"),
("desistimiento","Promesas que se caen","%",10,18,"Ventas","Propeler, dic 2025 (blog); 16,1 % en la RM a julio de 2026 (G5 Noticias)"),
("pie","Pie","% del precio",10,10,"Ventas",S),
("publicidad","Publicidad y comisiones","% de la venta",2.5,2.5,"Ventas",S),
("admin_uf","Administración de la inmobiliaria","UF/mes",350,350,"Proyecto",S),
("aporte_uf","Aporte de los socios","UF",128000,128000,"Financiamiento",S),
("credito","Parte de la obra que financia el banco","% del pago",75,75,"Financiamiento",S+"; calza con aporte propio de 20 a 25 % (Tinsa)"),
("spread","Margen del banco sobre la TPM","puntos",3,3,"Financiamiento",S),
("prorrata","Parte de cada escritura que se lleva el banco","%",80,80,"Financiamiento",S),
# --- contrato de construcción
("contrato_uf","Contrato de construcción, sin IVA","UF",150000,150000,"Contrato",S+"; calza con 133.000 a 163.000 UF estimadas con informe UC para la ADI, 2024"),
("anticipo","Anticipo a la constructora","% del contrato",10,10,"Contrato",S),
("retencion","Retención en cada estado de pago","%",5,5,"Contrato","Contrato modelo CChC: tope de 5 %"),
("dias_pago","Días que tarda la inmobiliaria en pagar","días",30,30,"Contrato","Plazo legal, Ley 19.983. En la práctica, 44 días promedio en todos los rubros (G5 Noticias)"),
("traspaso","Parte del atraso que la constructora traspasa hacia abajo","%",0,0,"Contrato",S),
("atraso_obra","Atraso de la obra","meses",0,0,"Contrato",S),
("multa","Multa por día de atraso","% del contrato",0.05,0.05,"Contrato","Mauricio, T4 (supuesto)"),
("tope_multa","Tope de la multa","% del contrato",5,5,"Contrato","Contrato modelo CChC para obras y montajes: las multas no suman más de 5 %"),
# --- presupuesto de la constructora, en % del contrato
("p_hormigon","Hormigón y cemento","% del contrato",10,10,"Presupuesto constructora",S),
("p_acero","Acero","% del contrato",7,7,"Presupuesto constructora",S),
("p_terminaciones","Terminaciones (pintura, cerámica, ventanas)","% del contrato",14,14,"Presupuesto constructora",S),
("p_mano_obra","Mano de obra propia","% del contrato",20,20,"Presupuesto constructora",S),
("p_subcontratos","Otros subcontratos","% del contrato",25,25,"Presupuesto constructora",S),
("p_electrico","Subcontrato eléctrico","% del contrato",6,6,"Presupuesto constructora",S),
("p_generales","Gastos generales de obra","% del contrato",9,9,"Presupuesto constructora",S),
("caja_constructora_uf","Caja inicial de la constructora","UF",3000,3000,"Financiamiento",S),
# --- contratista eléctrico, en % de su contrato
("e_cables","Cables y conductores","% de su contrato",22,22,"Presupuesto contratista",S),
("e_materiales","Tableros, cañerías y artefactos","% de su contrato",20,20,"Presupuesto contratista",S),
("acopio_cables","Cables que faltan y se compran hoy por anticipado","% de lo que falta",0,0,"Presupuesto contratista","Decisión del contratista"),
("e_mano_obra","Mano de obra del contratista","% de su contrato",40,40,"Presupuesto contratista",S),
("e_generales","Gastos generales del contratista","% de su contrato",6,6,"Presupuesto contratista",S),
("caja_contratista_uf","Caja inicial del contratista","UF",1900,1900,"Financiamiento",S),
# --- alza anual de costos
("a_hormigon","Alza de hormigón y cemento, hasta hoy","% anual",3,7.3,"Micro",CC),
("a_acero","Alza del acero, hasta hoy","% anual",3,-3.4,"Micro",CC),
("a_cables","Alza de cables, hasta hoy","% anual",3,28.9,"Micro",CC+" (metales no ferrosos, como referencia)"),
("a_metales","Alza de tableros, cañerías y artefactos, hasta hoy","% anual",3,7.7,"Micro",CC+" (productos de plástico, como referencia)"),
("a_terminaciones","Alza de terminaciones, hasta hoy","% anual",3,7.7,"Micro",CC+" (productos de plástico, como referencia)"),
("a_sueldos","Alza de sueldos","% anual",4,6.7,"Micro","CChC, remuneraciones abr 2026, sin corregir"),
# --- macro
("ipc","Inflación, mueve la UF","% anual",3,4.8,"Macro","INE, nov 2026"),
("tpm","Tasa del Banco Central","%",4.5,4.75,"Macro",MI),
("hipotecaria","Tasa hipotecaria","%",4.1,4.1,"Macro","Banco Central, nov 2026"),
# --- global: cambio contra hoy; 0 = igual que hoy
("g_dolar","Dólar (hoy $1.013)","% contra hoy",0,0,"Global",MI),
("g_cobre","Cobre (hoy US$ 5,25 la libra)","% contra hoy",0,0,"Global",MI),
("g_hormigon","Precio cotizado del hormigón","% contra hoy",0,0,"Micro","Cotización del proveedor"),
("g_terminaciones","Precio cotizado de las terminaciones","% contra hoy",0,0,"Micro","Cotización del proveedor"),
("g_cables","Precio cotizado del cable","% contra hoy",0,0,"Micro","Cotización del proveedor"),
("g_petroleo","Petróleo (Brent cerca de US$ 90)","% contra hoy",0,0,"Global","Prensa, 17 dic 2026"),
("g_flete","Flete marítimo","% contra hoy",0,0,"Global","Índice SCFI"),
("g_sobretasa_acero","Sobretasa chilena al acero importado","%",0,0,"Global","Hay investigación antidumping abierta por alambrón chino"),
]
PLAN = {p[0]: p[3] for p in P}
HOY = {p[0]: p[4] for p in P}
# Cobre en el cable: 65 a 75 % del costo de ventas de Encore Wire (EE.UU., 2014-2016); no hay dato chileno.
# Cuánto de cada cambio global llega al precio del material, y de la tasa a las ventas. TODO SUPUESTO: aquí van los pesos.
PESOS = {
 "hormigon": {"g_petroleo": .10, "g_dolar": .10, "g_hormigon": 1.0},
 "acero": {"g_dolar": .70, "g_flete": .05, "g_sobretasa_acero": .50},
 "cables": {"g_dolar": .70, "g_cobre": .65, "g_cables": 1.0},
 "metales": {"g_dolar": .40, "g_flete": .05},
 "terminaciones": {"g_dolar": .40, "g_flete": .05, "g_petroleo": .05, "g_terminaciones": 1.0},
}
VENTAS_POR_PUNTO_HIPOTECARIO = -.15  # 1 punto más de tasa = 15 % menos de ventas
ESCENARIOS = {
 "hoy": ("Como está hoy", {}),
 "venta_lenta": ("Venta lenta: la mitad del ritmo y más desistimientos", {"velocidad": 1.3, "desistimiento": 25}),
 "tasa_alta": ("Sube la tasa: TPM a 6,25 % e hipotecaria a 5,1 %", {"tpm": 6.25, "hipotecaria": 5.1}),
 "pago_tarde": ("La inmobiliaria paga a 75 días", {"dias_pago": 75}),
 "pago_tarde_traspaso": ("La inmobiliaria paga a 75 días y la constructora les paga más tarde a sus contratistas", {"dias_pago": 75, "traspaso": 100}),
 "cables_suben": ("El cable sube 25 % desde enero", {"g_cables": 25}),
 "cables_anticipados": ("El cable sube 25 %, pero el contratista compró hoy la mitad de lo que falta", {"g_cables": 25, "acopio_cables": 50}),
 "obra_atrasada": ("La obra se atrasa 3 meses", {"atraso_obra": 3}),
 "banco_corta": ("El banco baja su financiamiento de 75 % a 60 %", {"credito": 60}),
 "guerra_petroleo": ("Conflicto en Medio Oriente: petróleo +40 %, flete +60 %, dólar +10 %, inflación 6,5 %",
    {"g_petroleo": 40, "g_flete": 60, "g_dolar": 10, "ipc": 6.5}),
 "aranceles": ("Guerra comercial: dólar +15 %, cobre -15 %, sobretasa de 25 % al acero", {"g_dolar": 15, "g_cobre": -15, "g_sobretasa_acero": 25}),
 "todo_junto": ("Tormenta: venta lenta, pago a 60 días, 2 meses de atraso y dólar +10 %",
    {"velocidad": 1.6, "desistimiento": 25, "dias_pago": 60, "atraso_obra": 2, "g_dolar": 10, "tpm": 5.5, "hipotecaria": 4.7}),
 "favorable": ("Mejora: ventas a 4 por mes, dólar -8 %, TPM a 4 %", {"velocidad": 4, "desistimiento": 12, "g_dolar": -8, "tpm": 4, "hipotecaria": 3.8}),
}
# Una variable a la vez, para ver cuál pesa más
SENSIBILIDAD = [("velocidad",1.3),("desistimiento",28),("hipotecaria",5.1),("tpm",6.75),("credito",65),("meses_recepcion",4),
 ("dias_pago",60),("atraso_obra",2),("a_sueldos",11.1),("ipc",7),("g_dolar",15),("g_cobre",25),("g_hormigon",10),("g_terminaciones",10),("g_cables",25),("g_petroleo",40),("g_flete",100),("g_sobretasa_acero",25)]
