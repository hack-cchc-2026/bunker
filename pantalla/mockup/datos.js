// Lo genera scripts/datos_mockup.py
export default {
 "obras": {
  "edificio": {
   "nombre": "Edificio T3",
   "tipo": "vivienda",
   "avisos": [
    {
     "agente": "caja",
     "id": "caja/falta",
     "causa": "caja",
     "partida": "estados_de_pago",
     "fecha": "2026-12-19",
     "fecha_impacto": "2027-01-01",
     "titulo": "Faltará caja: en el peor mes faltan $314.900.000",
     "impacto_clp": 314900000,
     "severidad": "critica",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "caja/pago/dias_avisados",
       "valor": 75.0,
       "fecha": "2026-12-19",
       "pagina": null,
       "cita": null,
       "documento": "Correo de la inmobiliaria del 19-12-2026 (inventado)"
      }
     ],
     "accion_recomendada": "Acordar un calendario de pago con la inmobiliaria: que los estados de pago se paguen a 45 días, con fechas fijas. Si un pago llega entero en el segundo mes, podrían faltar $66.600.000",
     "decide": "Gerente de finanzas",
     "deriva_por": [
      "pago"
     ],
     "confianza": 0.9,
     "efecto_caja": {
      "costo_clp": 0,
      "dias_atraso_min": 0,
      "dias_atraso_max": 0
     }
    },
    {
     "agente": "financiamiento",
     "id": "financiamiento/pago/salida",
     "causa": "financiamiento",
     "partida": "estados_de_pago",
     "fecha": "2026-12-19",
     "fecha_impacto": null,
     "titulo": "¿Factoring o caja propia? Tu caja aguanta hasta 56 días y avisan 75",
     "impacto_clp": 39381782,
     "severidad": "media",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "financiamiento/pago/dias_avisados",
       "valor": 75.0,
       "fecha": "2026-12-19",
       "pagina": null,
       "cita": null,
       "documento": "Correo de la inmobiliaria del 19-12-2026 (inventado)"
      },
      {
       "tipo": "documento",
       "ref": "financiamiento/factoring/descuento_mensual_pct",
       "valor": 1.5,
       "fecha": "2026-12-18",
       "pagina": null,
       "cita": null,
       "documento": "Cotización de factoring del 18-12-2026 (inventada)"
      }
     ],
     "accion_recomendada": "Si no aceptan un calendario de pago, combinar la línea del banco y factoring, cediendo 2 estados de pago. Cuesta $39.381.782 en 10 meses. Pedir la cotización por escrito antes de decidir. Si el cliente no paga, hay que devolver el adelanto",
     "decide": "Gerente general",
     "deriva_por": [
      "pago"
     ],
     "confianza": 0.8,
     "efecto_caja": {
      "costo_clp": 0,
      "dias_atraso_min": 0,
      "dias_atraso_max": 0
     }
    },
    {
     "agente": "contratos",
     "id": "contratos/multa/sin_confirmar",
     "causa": "contratos",
     "partida": "contrato",
     "fecha": "2026-12-19",
     "fecha_impacto": null,
     "titulo": "Multa por día de atraso: se leyó 0,05 % del contrato y nadie lo ha confirmado",
     "impacto_clp": null,
     "severidad": "baja",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "contratos/condiciones/multa",
       "valor": 0.05,
       "fecha": "2026-03-02",
       "pagina": 3,
       "cita": "Por cada día de atraso en la entrega de la obra, la Constructora pagará una multa equivalente al 0,05% del precio del contrato.",
       "documento": null
      }
     ],
     "accion_recomendada": "Revisar la página 3 del contrato y confirmar o corregir el dato",
     "decide": "Administrador de contrato",
     "deriva_por": [
      "contrato"
     ],
     "confianza": 0.5,
     "efecto_caja": {
      "costo_clp": null,
      "dias_atraso_min": null,
      "dias_atraso_max": null
     }
    },
    {
     "agente": "contratos",
     "id": "contratos/adicional-2/vencido",
     "causa": "contratos",
     "partida": "estados_de_pago/adicional-2",
     "fecha": "2026-12-19",
     "fecha_impacto": "2026-11-14",
     "titulo": "Adicional 2: pago vencido hace 35 días, faltan $13.680.000",
     "impacto_clp": 13680000,
     "severidad": "media",
     "evidencia": [
      {
       "tipo": "fila",
       "ref": "contratos/adicional-2/pagado_clp",
       "valor": 0.0,
       "fecha": "2026-12-18",
       "pagina": null,
       "cita": null,
       "documento": "Cartola al 18-12-2026 (inventada)"
      },
      {
       "tipo": "fila",
       "ref": "contratos/adicional-2/presentado",
       "valor": "2026-10-15",
       "fecha": "2026-10-15",
       "pagina": null,
       "cita": null,
       "documento": "Carátula con timbre del mandante (inventada)"
      },
      {
       "tipo": "fila",
       "ref": "contratos/adicional-2/total_clp",
       "valor": 14280000.0,
       "fecha": "2026-10-15",
       "pagina": null,
       "cita": null,
       "documento": "Factura del adicional 2 (inventada)"
      },
      {
       "tipo": "documento",
       "ref": "contratos/condiciones/dias_pago",
       "valor": 30.0,
       "fecha": "2026-03-02",
       "pagina": 2,
       "cita": "El Mandante pagará cada estado de pago a los 30 (treinta) días corridos contados desde su presentación.",
       "documento": "Acta de adjudicación (inventada)"
      },
      {
       "tipo": "fila",
       "ref": "contratos/adicional-2/retenido_clp",
       "valor": 600000.0,
       "fecha": "2026-10-30",
       "pagina": null,
       "cita": null,
       "documento": "Liquidación del mandante (inventada)"
      }
     ],
     "accion_recomendada": "Cobrar por escrito al mandante y citar el plazo de 30 días (página 2 del contrato)",
     "decide": "Administrador de contrato",
     "deriva_por": [
      "pago",
      "contrato"
     ],
     "confianza": 0.9,
     "efecto_caja": {
      "costo_clp": 0,
      "dias_atraso_min": 0,
      "dias_atraso_max": 0
     }
    },
    {
     "agente": "materiales",
     "id": "materiales/porcelanato/sobreconsumo",
     "causa": "materiales",
     "partida": "pavimentos",
     "fecha": "2026-12-19",
     "fecha_impacto": null,
     "titulo": "Porcelanato: falta explicar 550 m², $6.600.000",
     "impacto_clp": 6600000,
     "severidad": "media",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "materiales/porcelanato/despachado",
       "valor": 2400.0,
       "fecha": "2026-12-19",
       "pagina": null,
       "cita": null,
       "documento": "Suma de las guías de despacho de porcelanato (inventadas)"
      },
      {
       "tipo": "documento",
       "ref": "materiales/porcelanato/en_bodega",
       "valor": 350.0,
       "fecha": "2026-12-19",
       "pagina": null,
       "cita": null,
       "documento": "Conteo de bodega del 18-12-2026 (inventado)"
      },
      {
       "tipo": "documento",
       "ref": "materiales/porcelanato/avance",
       "valor": 0.25,
       "fecha": "2026-12-19",
       "pagina": null,
       "cita": null,
       "documento": "Avance de pavimentos en el libro de obra (inventado)"
      }
     ],
     "accion_recomendada": "Salieron de bodega 2.050 m² y al avance le corresponden 1.500. Antes de reponer, contar lo que queda en terreno y revisar cubicación, pérdidas y trabajos rehechos",
     "decide": "Administrador de obra",
     "deriva_por": [],
     "confianza": 0.8,
     "efecto_caja": {
      "costo_clp": 6600000,
      "dias_atraso_min": 0,
      "dias_atraso_max": 0
     }
    },
    {
     "agente": "planificacion",
     "id": "planificacion/obra_gruesa/atraso",
     "causa": "planificacion",
     "partida": "obra_gruesa",
     "fecha": "2026-12-19",
     "fecha_impacto": "2027-01-29",
     "titulo": "Obra gruesa, pisos 9 al 14: entre 7 y 13 días de atraso",
     "impacto_clp": 13520000,
     "severidad": "media",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "planificacion/obra_gruesa/avance_pct",
       "valor": 58.0,
       "fecha": "2026-12-18",
       "pagina": null,
       "cita": null,
       "documento": "Informe de la inspección técnica del 18-12-2026 (inventado)"
      }
     ],
     "accion_recomendada": "Acordar cómo recuperar los días de obra gruesa, pisos 9 al 14 y confirmar la fecha de término de la obra",
     "decide": "Administrador de obra",
     "deriva_por": [],
     "confianza": 0.8,
     "efecto_caja": {
      "costo_clp": 0,
      "dias_atraso_min": 7,
      "dias_atraso_max": 13
     }
    },
    {
     "agente": "planificacion",
     "id": "planificacion/instalacion_electrica/atraso",
     "causa": "planificacion",
     "partida": "instalacion_electrica",
     "fecha": "2026-12-19",
     "fecha_impacto": "2027-03-31",
     "titulo": "Instalación eléctrica, pisos 1 al 8: entre 6 y 22 días de atraso. El programa no la marca como crítica",
     "impacto_clp": null,
     "severidad": "baja",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "planificacion/instalacion_electrica/avance_pct",
       "valor": 28.0,
       "fecha": "2026-12-18",
       "pagina": null,
       "cita": null,
       "documento": "Informe de la inspección técnica del 18-12-2026 (inventado)"
      }
     ],
     "accion_recomendada": "Revisar el avance de instalación eléctrica, pisos 1 al 8 en la próxima reunión de obra",
     "decide": "Administrador de obra",
     "deriva_por": [],
     "confianza": 0.8,
     "efecto_caja": {
      "costo_clp": 0,
      "dias_atraso_min": 0,
      "dias_atraso_max": 0
     }
    }
   ],
   "partidas": [
    {
     "id": "obra_gruesa",
     "nombre": "Obra gruesa, pisos 9 al 14",
     "inicio": "2026-10-05",
     "termino": "2027-01-29",
     "avance_programado_pct": 64,
     "avance_pct": 58,
     "critica": true
    },
    {
     "id": "tabiques",
     "nombre": "Tabiques, pisos 1 al 8",
     "inicio": "2026-11-16",
     "termino": "2027-03-15",
     "avance_programado_pct": 27,
     "avance_pct": 29,
     "critica": true
    },
    {
     "id": "instalacion_electrica",
     "nombre": "Instalación eléctrica, pisos 1 al 8",
     "inicio": "2026-11-02",
     "termino": "2027-03-31",
     "avance_programado_pct": 32,
     "avance_pct": 28,
     "critica": false
    },
    {
     "id": "terminaciones",
     "nombre": "Terminaciones, pisos 1 al 8",
     "inicio": "2027-02-01",
     "termino": "2027-07-30",
     "avance_programado_pct": 0,
     "avance_pct": 0,
     "critica": true
    }
   ],
   "materiales": [
    {
     "id": "porcelanato",
     "nombre": "Porcelanato",
     "unidad": "m²",
     "partida": "pavimentos",
     "avance": 0.25,
     "presupuesto_total": 6000,
     "despachado": 2400,
     "en_bodega": 350,
     "precio_clp": 12000,
     "consumo_diario": 40,
     "plazo_entrega_dias": 10,
     "pedido_llega": "2026-12-24"
    },
    {
     "id": "silicona",
     "nombre": "Silicona",
     "unidad": "tubos",
     "partida": "sellos",
     "avance": 0.25,
     "presupuesto_total": 1600,
     "despachado": 450,
     "en_bodega": 45,
     "precio_clp": 4000,
     "consumo_diario": 15,
     "plazo_entrega_dias": 5,
     "pedido_llega": "2026-12-21"
    },
    {
     "id": "yeso_carton",
     "nombre": "Yeso cartón",
     "unidad": "planchas",
     "partida": "tabiques",
     "avance": 0.4,
     "presupuesto_total": 9000,
     "despachado": 4600,
     "en_bodega": 1000,
     "precio_clp": 7000,
     "consumo_diario": 50,
     "plazo_entrega_dias": 7,
     "pedido_llega": null
    }
   ],
   "contrato": {
    "fecha": "2026-12-19",
    "condiciones": {
     "dias_pago": {
      "valor": 30,
      "pagina": 2,
      "frase": "El Mandante pagará cada estado de pago a los 30 (treinta) días corridos contados desde su presentación.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     },
     "retencion": {
      "valor": 5,
      "pagina": 2,
      "frase": "De cada estado de pago se retendrá un 5% (cinco por ciento) como garantía de la correcta ejecución.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     },
     "multa": {
      "valor": 0.05,
      "pagina": 3,
      "frase": "Por cada día de atraso en la entrega de la obra, la Constructora pagará una multa equivalente al 0,05% del precio del contrato.",
      "fecha": "2026-03-02",
      "confirmada_por": null
     }
    },
    "estados_de_pago": [
     {
      "id": "adicional-2",
      "nombre": "Adicional 2",
      "presentado": "2026-10-15",
      "base_retencion_clp": 12000000,
      "total_clp": 14280000,
      "retenido_clp": 600000,
      "retenido_al": "2026-10-30",
      "pagado_clp": 0,
      "pagado_al": "2026-12-18"
     },
     {
      "id": "ep-10",
      "nombre": "Estado de pago 10",
      "presentado": "2026-12-01",
      "base_retencion_clp": 429872000,
      "total_clp": 460393000,
      "retenido_clp": 21493600,
      "retenido_al": "2026-12-15",
      "pagado_clp": 0,
      "pagado_al": "2026-12-18"
     }
    ]
   },
   "pago": {
    "fecha_aviso": "2026-12-19",
    "dias_pactados": 30,
    "dias_avisados": 75
   },
   "meta": {
    "cumple": false,
    "linea_roja_clp": 0,
    "horizonte_meses": 6,
    "cruza_en": "2027-01-01",
    "peor_mes": "2027-03-01",
    "peor_saldo_clp": -314900000
   },
   "salidas": {
    "dias_pactados": 30,
    "dias_avisados": 75,
    "equilibrio_dias": 56,
    "horizonte_meses": 10,
    "opciones": [
     {
      "id": "caja_propia",
      "nombre": "Poner caja propia",
      "costo_clp": 0,
      "recibe_clp": 0,
      "caja_minima_clp": -314900000,
      "alcanza": false
     },
     {
      "id": "linea",
      "nombre": "Usar la línea del banco",
      "costo_clp": 14949361,
      "recibe_clp": 319428110,
      "deuda_final_clp": 0,
      "caja_minima_clp": 0,
      "alcanza": false,
      "por_que_no": "Se necesitan $319.428.110 y el cupo es de $200.000.000"
     },
     {
      "id": "factoring",
      "nombre": "Hacer factoring",
      "caja_minima_clp": 7500000,
      "alcanza": true,
      "costo_clp": 56891205,
      "recibe_clp": 1393254000,
      "facturas": 4,
      "ceder": [
       {
        "partida": "estados_de_pago_in",
        "nombre": "Estados de pago",
        "mes": "2027-02-01",
        "monto_clp": 513700000,
        "adelanto_clp": 462330000,
        "presentacion": "2027-01-01",
        "presentada": false
       },
       {
        "partida": "estados_de_pago_in",
        "nombre": "Estados de pago",
        "mes": "2027-04-01",
        "monto_clp": 471380000,
        "adelanto_clp": 424242000,
        "presentacion": "2027-03-01",
        "presentada": false
       },
       {
        "partida": "estados_de_pago_in",
        "nombre": "Estados de pago",
        "mes": "2027-06-01",
        "monto_clp": 425190000,
        "adelanto_clp": 382671000,
        "presentacion": "2027-05-01",
        "presentada": false
       },
       {
        "partida": "estados_de_pago_in",
        "nombre": "Estados de pago",
        "mes": "2027-09-01",
        "monto_clp": 137790000,
        "adelanto_clp": 124011000,
        "presentacion": "2027-08-01",
        "presentada": false
       }
      ]
     },
     {
      "id": "mixta",
      "nombre": "Combinar la línea del banco y factoring",
      "deuda_clp": 169743580,
      "deuda_final_clp": 0,
      "caja_minima_clp": 0,
      "alcanza": true,
      "costo_clp": 39381782,
      "recibe_clp": 1063650580,
      "facturas": 2,
      "ceder": [
       {
        "partida": "estados_de_pago_in",
        "nombre": "Estados de pago",
        "mes": "2027-02-01",
        "monto_clp": 513700000,
        "adelanto_clp": 462330000,
        "presentacion": "2027-01-01",
        "presentada": false
       },
       {
        "partida": "estados_de_pago_in",
        "nombre": "Estados de pago",
        "mes": "2027-05-01",
        "monto_clp": 479530000,
        "adelanto_clp": 431577000,
        "presentacion": "2027-04-01",
        "presentada": false
       }
      ]
     }
    ],
    "recomendada": "mixta",
    "tasa_equilibrio_pct": 2.8,
    "tasa_linea_pct": 0.8,
    "por_que": "La caja propia aguanta hasta 56 días y avisan 75. Combinar la línea del banco y factoring cuesta $39.381.782 y alcanza; usar la línea del banco no alcanza: se necesitan $319.428.110 y el cupo es de $200.000.000; hacer factoring cuesta $56.891.205.",
    "con_responsabilidad": true,
    "supuestos": [
     "Factoring: adelanta 90 % de cada factura, cobra 1,5 % mensual y 0,3 % de comisión",
     "Factoring con responsabilidad: si el cliente no paga, hay que devolver el adelanto",
     "Línea del banco: 0,8 % mensual, con cupo de $200.000.000",
     "Todos los estados de pago llegan a 75 días. Se comparan 10 meses",
     "La cuenta es por mes y reparte cada pago entre dos meses. Si llega entero en el segundo, falta más plata y hay que recalcular",
     "Falta leer el contrato de la línea: podría limitar la cesión de facturas",
     "Poner caja propia no incluye lo que esa plata rendiría en otra parte"
    ]
   }
  },
  "mall-poniente": {
   "nombre": "Mall Poniente",
   "tipo": "mall",
   "avisos": [
    {
     "agente": "contratos",
     "id": "contratos/multa/sin_confirmar",
     "causa": "contratos",
     "partida": "contrato",
     "fecha": "2026-12-19",
     "fecha_impacto": null,
     "titulo": "Multa por día de atraso: se leyó 0,05 % del contrato y nadie lo ha confirmado",
     "impacto_clp": null,
     "severidad": "baja",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "contratos/condiciones/multa",
       "valor": 0.05,
       "fecha": "2026-03-02",
       "pagina": 3,
       "cita": "Por cada día de atraso en la entrega de la obra, la Constructora pagará una multa equivalente al 0,05% del precio del contrato.",
       "documento": null
      }
     ],
     "accion_recomendada": "Revisar la página 3 del contrato y confirmar o corregir el dato",
     "decide": "Administrador de contrato",
     "deriva_por": [
      "contrato"
     ],
     "confianza": 0.5,
     "efecto_caja": {
      "costo_clp": null,
      "dias_atraso_min": null,
      "dias_atraso_max": null
     }
    },
    {
     "agente": "planificacion",
     "id": "planificacion/instalacion_electrica/atraso",
     "causa": "planificacion",
     "partida": "instalacion_electrica",
     "fecha": "2026-12-19",
     "fecha_impacto": "2027-03-31",
     "titulo": "Instalación eléctrica, pisos 1 al 8: entre 6 y 22 días de atraso. El programa no la marca como crítica",
     "impacto_clp": null,
     "severidad": "baja",
     "evidencia": [
      {
       "tipo": "documento",
       "ref": "planificacion/instalacion_electrica/avance_pct",
       "valor": 28.0,
       "fecha": "2026-12-18",
       "pagina": null,
       "cita": null,
       "documento": "Informe de la inspección técnica del 18-12-2026 (inventado)"
      }
     ],
     "accion_recomendada": "Revisar el avance de instalación eléctrica, pisos 1 al 8 en la próxima reunión de obra",
     "decide": "Administrador de obra",
     "deriva_por": [],
     "confianza": 0.8,
     "efecto_caja": {
      "costo_clp": 0,
      "dias_atraso_min": 0,
      "dias_atraso_max": 0
     }
    }
   ],
   "partidas": [
    {
     "id": "obra_gruesa",
     "nombre": "Obra gruesa, pisos 9 al 14",
     "inicio": "2026-10-05",
     "termino": "2027-01-29",
     "avance_programado_pct": 64,
     "avance_pct": 65,
     "critica": true
    },
    {
     "id": "tabiques",
     "nombre": "Tabiques, pisos 1 al 8",
     "inicio": "2026-11-16",
     "termino": "2027-03-15",
     "avance_programado_pct": 27,
     "avance_pct": 29,
     "critica": true
    },
    {
     "id": "instalacion_electrica",
     "nombre": "Instalación eléctrica, pisos 1 al 8",
     "inicio": "2026-11-02",
     "termino": "2027-03-31",
     "avance_programado_pct": 32,
     "avance_pct": 28,
     "critica": false
    },
    {
     "id": "terminaciones",
     "nombre": "Terminaciones, pisos 1 al 8",
     "inicio": "2027-02-01",
     "termino": "2027-07-30",
     "avance_programado_pct": 0,
     "avance_pct": 0,
     "critica": true
    }
   ],
   "materiales": [
    {
     "id": "yeso_carton",
     "nombre": "Yeso cartón",
     "unidad": "planchas",
     "partida": "tabiques",
     "avance": 0.4,
     "presupuesto_total": 9000,
     "despachado": 4600,
     "en_bodega": 1000,
     "precio_clp": 7000,
     "consumo_diario": 50,
     "plazo_entrega_dias": 7,
     "pedido_llega": null
    }
   ],
   "contrato": {
    "fecha": "2026-12-19",
    "condiciones": {
     "dias_pago": {
      "valor": 30,
      "pagina": 2,
      "frase": "El Mandante pagará cada estado de pago a los 30 (treinta) días corridos contados desde su presentación.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     },
     "retencion": {
      "valor": 5,
      "pagina": 2,
      "frase": "De cada estado de pago se retendrá un 5% (cinco por ciento) como garantía de la correcta ejecución.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     },
     "multa": {
      "valor": 0.05,
      "pagina": 3,
      "frase": "Por cada día de atraso en la entrega de la obra, la Constructora pagará una multa equivalente al 0,05% del precio del contrato.",
      "fecha": "2026-03-02",
      "confirmada_por": null
     }
    },
    "estados_de_pago": [
     {
      "id": "ep-10",
      "nombre": "Estado de pago 10",
      "presentado": "2026-12-01",
      "base_retencion_clp": 429872000,
      "total_clp": 460393000,
      "retenido_clp": 21493600,
      "retenido_al": "2026-12-15",
      "pagado_clp": 0,
      "pagado_al": "2026-12-18"
     }
    ]
   },
   "pago": {
    "fecha_aviso": "2026-12-18",
    "dias_pactados": 30,
    "dias_avisados": 30
   },
   "meta": {
    "cumple": true,
    "linea_roja_clp": 0,
    "horizonte_meses": 6,
    "cruza_en": null,
    "peor_mes": "2027-04-01",
    "peor_saldo_clp": 430900000
   }
  },
  "edificio-norte": {
   "nombre": "Edificio Norte",
   "tipo": "vivienda",
   "avisos": [],
   "partidas": [
    {
     "id": "obra_gruesa",
     "nombre": "Obra gruesa, pisos 9 al 14",
     "inicio": "2026-10-05",
     "termino": "2027-01-29",
     "avance_programado_pct": 64,
     "avance_pct": 65,
     "critica": true
    },
    {
     "id": "tabiques",
     "nombre": "Tabiques, pisos 1 al 8",
     "inicio": "2026-11-16",
     "termino": "2027-03-15",
     "avance_programado_pct": 27,
     "avance_pct": 29,
     "critica": true
    },
    {
     "id": "instalacion_electrica",
     "nombre": "Instalación eléctrica, pisos 1 al 8",
     "inicio": "2026-11-02",
     "termino": "2027-03-31",
     "avance_programado_pct": 32,
     "avance_pct": 33,
     "critica": false
    },
    {
     "id": "terminaciones",
     "nombre": "Terminaciones, pisos 1 al 8",
     "inicio": "2027-02-01",
     "termino": "2027-07-30",
     "avance_programado_pct": 0,
     "avance_pct": 0,
     "critica": true
    }
   ],
   "materiales": [
    {
     "id": "yeso_carton",
     "nombre": "Yeso cartón",
     "unidad": "planchas",
     "partida": "tabiques",
     "avance": 0.4,
     "presupuesto_total": 9000,
     "despachado": 4600,
     "en_bodega": 1000,
     "precio_clp": 7000,
     "consumo_diario": 50,
     "plazo_entrega_dias": 7,
     "pedido_llega": null
    }
   ],
   "contrato": {
    "fecha": "2026-12-19",
    "condiciones": {
     "dias_pago": {
      "valor": 30,
      "pagina": 2,
      "frase": "El Mandante pagará cada estado de pago a los 30 (treinta) días corridos contados desde su presentación.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     },
     "retencion": {
      "valor": 5,
      "pagina": 2,
      "frase": "De cada estado de pago se retendrá un 5% (cinco por ciento) como garantía de la correcta ejecución.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     },
     "multa": {
      "valor": 0.05,
      "pagina": 3,
      "frase": "Por cada día de atraso en la entrega de la obra, la Constructora pagará una multa equivalente al 0,05% del precio del contrato.",
      "fecha": "2026-03-02",
      "confirmada_por": "Administrador de contrato"
     }
    },
    "estados_de_pago": [
     {
      "id": "ep-10",
      "nombre": "Estado de pago 10",
      "presentado": "2026-12-01",
      "base_retencion_clp": 429872000,
      "total_clp": 460393000,
      "retenido_clp": 21493600,
      "retenido_al": "2026-12-15",
      "pagado_clp": 0,
      "pagado_al": "2026-12-18"
     }
    ]
   },
   "pago": {
    "fecha_aviso": "2026-12-18",
    "dias_pactados": 30,
    "dias_avisados": 30
   },
   "meta": {
    "cumple": true,
    "linea_roja_clp": 0,
    "horizonte_meses": 6,
    "cruza_en": null,
    "peor_mes": "2027-04-01",
    "peor_saldo_clp": 430900000
   }
  }
 },
 "caja": {
  "30": [
   {
    "mes": "2026-12-01",
    "saldo": 449000000
   },
   {
    "mes": "2027-01-01",
    "saldo": 440900000
   },
   {
    "mes": "2027-02-01",
    "saldo": 447100000
   },
   {
    "mes": "2027-03-01",
    "saldo": 439600000
   },
   {
    "mes": "2027-04-01",
    "saldo": 430900000
   },
   {
    "mes": "2027-05-01",
    "saldo": 434700000
   },
   {
    "mes": "2027-06-01",
    "saldo": 435700000
   },
   {
    "mes": "2027-07-01",
    "saldo": 419200000
   },
   {
    "mes": "2027-08-01",
    "saldo": 423700000
   },
   {
    "mes": "2027-09-01",
    "saldo": 455400000
   },
   {
    "mes": "2027-10-01",
    "saldo": 455400000
   },
   {
    "mes": "2027-11-01",
    "saldo": 683900000
   }
  ],
  "45": [
   {
    "mes": "2026-12-01",
    "saldo": 229600000
   },
   {
    "mes": "2027-01-01",
    "saldo": 202100000
   },
   {
    "mes": "2027-02-01",
    "saldo": 190200000
   },
   {
    "mes": "2027-03-01",
    "saldo": 190800000
   },
   {
    "mes": "2027-04-01",
    "saldo": 195200000
   },
   {
    "mes": "2027-05-01",
    "saldo": 194900000
   },
   {
    "mes": "2027-06-01",
    "saldo": 223100000
   },
   {
    "mes": "2027-07-01",
    "saldo": 249900000
   },
   {
    "mes": "2027-08-01",
    "saldo": 297600000
   },
   {
    "mes": "2027-09-01",
    "saldo": 386500000
   },
   {
    "mes": "2027-10-01",
    "saldo": 455400000
   },
   {
    "mes": "2027-11-01",
    "saldo": 521800000
   },
   {
    "mes": "2027-12-01",
    "saldo": 683900000
   }
  ],
  "75": [
   {
    "mes": "2026-12-01",
    "saldo": 10100000
   },
   {
    "mes": "2027-01-01",
    "saldo": -256100000
   },
   {
    "mes": "2027-02-01",
    "saldo": -305400000
   },
   {
    "mes": "2027-03-01",
    "saldo": -314900000
   },
   {
    "mes": "2027-04-01",
    "saldo": -289300000
   },
   {
    "mes": "2027-05-01",
    "saldo": -280500000
   },
   {
    "mes": "2027-06-01",
    "saldo": -229300000
   },
   {
    "mes": "2027-07-01",
    "saldo": -132000000
   },
   {
    "mes": "2027-08-01",
    "saldo": 2200000
   },
   {
    "mes": "2027-09-01",
    "saldo": 191600000
   },
   {
    "mes": "2027-10-01",
    "saldo": 386500000
   },
   {
    "mes": "2027-11-01",
    "saldo": 359700000
   },
   {
    "mes": "2027-12-01",
    "saldo": 521800000
   },
   {
    "mes": "2028-01-01",
    "saldo": 683900000
   }
  ]
 },
 "escenarios": {
  "hoy": {
   "nombre": "Como está hoy",
   "peor": 419,
   "mes": "jul 2027"
  },
  "venta_lenta": {
   "nombre": "Venta lenta: la mitad del ritmo y más desistimientos",
   "peor": 419,
   "mes": "jul 2027"
  },
  "tasa_alta": {
   "nombre": "Sube la tasa: TPM a 6,25 % e hipotecaria a 5,1 %",
   "peor": 419,
   "mes": "jul 2027"
  },
  "pago_tarde": {
   "nombre": "La inmobiliaria paga a 75 días",
   "peor": -315,
   "mes": "mar 2027"
  },
  "pago_tarde_traspaso": {
   "nombre": "La inmobiliaria paga a 75 días y la constructora les paga más tarde a sus contratistas",
   "peor": 241,
   "mes": "feb 2027"
  },
  "cables_suben": {
   "nombre": "El cable sube 25 % desde enero",
   "peor": 419,
   "mes": "jul 2027"
  },
  "cables_anticipados": {
   "nombre": "El cable sube 25 %, pero el contratista compró hoy la mitad de lo que falta",
   "peor": 419,
   "mes": "jul 2027"
  },
  "obra_atrasada": {
   "nombre": "La obra se atrasa 3 meses",
   "peor": 336,
   "mes": "nov 2027"
  },
  "banco_corta": {
   "nombre": "El banco baja su financiamiento de 75 % a 60 %",
   "peor": 419,
   "mes": "jul 2027"
  },
  "guerra_petroleo": {
   "nombre": "Conflicto en Medio Oriente: petróleo +40 %, flete +60 %, dólar +10 %, inflación 6,5 %",
   "peor": 350,
   "mes": "ago 2027"
  },
  "aranceles": {
   "nombre": "Guerra comercial: dólar +15 %, cobre -15 %, sobretasa de 25 % al acero",
   "peor": 371,
   "mes": "jul 2027"
  },
  "todo_junto": {
   "nombre": "Tormenta: venta lenta, pago a 60 días, 2 meses de atraso y dólar +10 %",
   "peor": -19,
   "mes": "ene 2027"
  },
  "favorable": {
   "nombre": "Mejora: ventas a 4 por mes, dólar -8 %, TPM a 4 %",
   "peor": 441,
   "mes": "ene 2027"
  }
 },
 "variables": {
  "meses_stock": {
   "nombre": "Meses para vender el stock, Región Metropolitana",
   "valor_hoy": "27 meses; departamentos 28 (3T 2026)",
   "fuente": "https://www.cnnchile.com/pais/venta-de-viviendas-en-la-region-metropolitana-cae-10-anual-en-el-tercer-trimestre-de-2026-pero-sube-10-respecto-al-trimestre-anterior/",
   "inmobiliaria": "Directo: define cuántos meses tarda en vender",
   "constructora": "Menos obras nuevas",
   "contratista": "Menos trabajo y más competencia"
  },
  "ventas_sector": {
   "nombre": "Venta de viviendas nuevas, Región Metropolitana",
   "valor_hoy": "-10 % anual, +10 % trimestral (3T 2026)",
   "fuente": "https://www.cnnchile.com/pais/venta-de-viviendas-en-la-region-metropolitana-cae-10-anual-en-el-tercer-trimestre-de-2026-pero-sube-10-respecto-al-trimestre-anterior/",
   "inmobiliaria": "Directo",
   "constructora": "Indirecto",
   "contratista": "Indirecto"
  },
  "precio_vivienda": {
   "nombre": "Precio de venta en la comuna",
   "valor_hoy": "Sin dato verificado",
   "fuente": null,
   "inmobiliaria": "Mueve todo su ingreso",
   "constructora": "No cambia su contrato",
   "contratista": "No cambia su contrato"
  },
  "cemento": {
   "nombre": "Cemento, cal y yeso",
   "valor_hoy": "+13,1 % anual (jun 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Sube el costo de la obra gruesa",
   "contratista": "Solo si pone el material"
  },
  "hormigon": {
   "nombre": "Hormigón premezclado",
   "valor_hoy": "+7,3 % anual (jun 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Sube el costo de la obra gruesa",
   "contratista": "Solo si pone el material"
  },
  "acero": {
   "nombre": "Productos de hierro y acero",
   "valor_hoy": "-3,4 % anual (jun 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Hoy ayuda: compra más barato",
   "contratista": "Ayuda al enfierrador que pone el material"
  },
  "metales_no_ferrosos": {
   "nombre": "Metales no ferrosos (cobre, aluminio)",
   "valor_hoy": "+28,9 % anual (jun 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Sube instalaciones y ventanas",
   "contratista": "Fuerte en electricidad, gasfitería y ventanas"
  },
  "cables": {
   "nombre": "Cables y conductores eléctricos",
   "valor_hoy": "Se cotiza; referencia: metales no ferrosos, +28,9 % anual (jun 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Indirecto: riesgo de que el eléctrico abandone",
   "contratista": "El más golpeado si cerró su precio en pesos"
  },
  "pinturas": {
   "nombre": "Pinturas y barnices",
   "valor_hoy": "+11,4 % anual (jun 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/f2dbb441-5233-5bdc-b042-ba2bc71fdcf1/precio-materiales-junio-2026.pdf",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Sube terminaciones, cerca del final",
   "contratista": "Fuerte para el pintor"
  },
  "remuneraciones": {
   "nombre": "Remuneraciones de la construcción",
   "valor_hoy": "+11,1 % anual corregido; 6,7 % sin corregir (abr 2026)",
   "fuente": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/d810e4a9-5bfa-5584-8c64-054686a1af3d/indice-remuneraciones2026.pdf",
   "inmobiliaria": "Encarece el próximo contrato",
   "constructora": "Sube mano de obra y subcontratos",
   "contratista": "El más golpeado: su costo es casi todo sueldos"
  },
  "credito_inmobiliarias": {
   "nombre": "Disposición de los bancos a prestar al sector",
   "valor_hoy": "30 % de los bancos más flexible con inmobiliarias; 90 % sin cambios en constructoras (3T 2026)",
   "fuente": "https://www.cnnchile.com/negocios/bancos-flexibilizan-creditos-vivienda-sector-inmobiliario-tercer-trimestre/",
   "inmobiliaria": "Define si parte la obra y cuánto capital pone",
   "constructora": "Define si puede tapar un atraso",
   "contratista": "Termina en factoring o crédito caro (por validar)"
  },
  "solidez_contraparte": {
   "nombre": "Salud financiera de quien te debe",
   "valor_hoy": "Se evalúa por empresa",
   "fuente": "Boletín Concursal y morosidad",
   "inmobiliaria": "Riesgo de que la constructora abandone",
   "constructora": "Riesgo de no cobrar",
   "contratista": "Riesgo de no cobrar"
  },
  "permisos_recepcion": {
   "nombre": "Demora de permisos y recepción municipal",
   "valor_hoy": "Sin dato verificado",
   "fuente": null,
   "inmobiliaria": "Sin recepción final no escritura: no entra el saldo",
   "constructora": "Se atrasa la devolución de retenciones",
   "contratista": "Se atrasa la devolución de retenciones"
  },
  "tpm": {
   "nombre": "Tasa del Banco Central (TPM)",
   "valor_hoy": "4,75 %; subió 0,25 puntos en diciembre de 2026",
   "fuente": "https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026",
   "inmobiliaria": "Sube el interés del crédito de la obra",
   "constructora": "Sube el costo de su línea y del factoring",
   "contratista": "Sube el costo del factoring"
  },
  "tasa_hipotecaria": {
   "nombre": "Tasa promedio de créditos de vivienda",
   "valor_hoy": "4,1 % (nov 2026)",
   "fuente": "https://mercadosinmobiliarios.cl/mercado/tasa-hipotecaria-se-estanca-en-4-1-en-noviembre-segun-el-banco-central-2026-12-09",
   "inmobiliaria": "Menos compradores y más desistimientos si sube",
   "constructora": "Indirecto",
   "contratista": "Indirecto"
  },
  "uf": {
   "nombre": "UF",
   "valor_hoy": "$41.574,08 (18-12-2026)",
   "fuente": "https://mindicador.cl/api/uf",
   "inmobiliaria": "Vende en UF, pero también debe en UF: se compensa en parte",
   "constructora": "Protege si su contrato está en UF; no cubre alzas mayores a la inflación",
   "contratista": "Pierde si cobra en pesos y sus costos suben"
  },
  "ipc": {
   "nombre": "Inflación (IPC)",
   "valor_hoy": "4,8 % en 12 meses (nov 2026)",
   "fuente": "https://www.ine.gob.cl/docs/default-source/%C3%ADndice-de-precios-al-consumidor/boletines/espa%C3%B1ol/2026/boletin-%C3%ADndice-de-precios-al-consumidor-noviembre-2026.pdf",
   "inmobiliaria": "Llega por la UF",
   "constructora": "Sube costos en pesos",
   "contratista": "Presiona sueldos"
  },
  "dolar": {
   "nombre": "Dólar",
   "valor_hoy": "$1.012,70 (18-12-2026)",
   "fuente": "https://mindicador.cl/api/dolar",
   "inmobiliaria": "Poco directo",
   "constructora": "Sube materiales importados y maquinaria",
   "contratista": "Sube sus materiales importados"
  },
  "petroleo": {
   "nombre": "Petróleo y diésel",
   "valor_hoy": "Sin dato verificado; el Banco Central reporta alza de combustibles",
   "fuente": "https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026",
   "inmobiliaria": "Poco directo",
   "constructora": "Sube movimiento de tierra y fletes",
   "contratista": "Fuerte en excavación y transporte"
  },
  "cobre": {
   "nombre": "Cobre",
   "valor_hoy": "US$ 5,25 la libra (18-12-2026)",
   "fuente": "https://mindicador.cl/api/libra_cobre",
   "inmobiliaria": "Poco directo",
   "constructora": "Sube cables y cañerías",
   "contratista": "Fuerte en electricidad y gasfitería"
  },
  "desempleo": {
   "nombre": "Desempleo",
   "valor_hoy": "9,98 % (oct 2026)",
   "fuente": "https://mindicador.cl/api/tasa_desempleo",
   "inmobiliaria": "Menos gente califica para un hipotecario",
   "constructora": "Más mano de obra disponible",
   "contratista": "Más mano de obra disponible"
  },
  "pib": {
   "nombre": "Crecimiento de la economía",
   "valor_hoy": "-0,5 % en 2026; 1,75 a 2,75 % en 2027 (proyección)",
   "fuente": "https://www.bcentral.cl/resumen-ipom/-/detalle/resumen-ipom-diciembre-2026",
   "inmobiliaria": "Menos demanda de viviendas",
   "constructora": "Menos obras nuevas",
   "contratista": "Menos trabajo"
  },
  "inversion_construccion": {
   "nombre": "Inversión en construcción",
   "valor_hoy": "+0,8 % en 2026; +5,8 % en 2027 (proyección CChC)",
   "fuente": "https://www.cnnchile.com/negocios/cchc-inversion-construccion-crecera-08-2026-repunte-58-2027/",
   "inmobiliaria": "Señal para partir un proyecto",
   "constructora": "Más obras, pero más competencia por mano de obra",
   "contratista": "Más trabajo y mejores precios"
  },
  "iva_viviendas": {
   "nombre": "IVA en viviendas nuevas (Ley 21.850)",
   "valor_hoy": "Exención por un año desde el 1-12-2026. Según análisis legales, solo con recepción anterior al 17-10-2026",
   "fuente": "https://www.sii.cl/noticias/2026/191026noti01pcr.htm",
   "inmobiliaria": "Ayuda a vender lo terminado; un edificio en obra compite en desventaja",
   "constructora": "Indirecto",
   "contratista": "Indirecto"
  },
  "ceec": {
   "nombre": "Crédito tributario a constructoras (CEEC)",
   "valor_hoy": "Termina el 31-12-2026; hay prórroga propuesta, sin confirmar",
   "fuente": "https://www.t13.cl/noticia/politica/ley-reajuste-gobierno-propone-prorrogar-por-ano-mas-credito-especial-empresas-2-12-2026",
   "inmobiliaria": "Puede subir el precio de viviendas con subsidio",
   "constructora": "Pierde un beneficio en viviendas con subsidio",
   "contratista": "Indirecto"
  },
  "conflictos": {
   "nombre": "Conflictos que cortan el petróleo (Medio Oriente)",
   "valor_hoy": "Brent US$ 89,66 el 17-12-2026, con ataques en Ormuz",
   "fuente": "https://noticiassin.com/economia/2026/12/17/el-brent-sube-4-por-temores-de-suministro-en-ormuz-2190976/",
   "inmobiliaria": "Llega por inflación y tasas",
   "constructora": "Sube diésel, asfalto, plásticos y fletes",
   "contratista": "Fuerte en excavación y transporte"
  },
  "aranceles_eeuu": {
   "nombre": "Aranceles de Estados Unidos",
   "valor_hoy": "12,5 % a Chile desde el 24-7-2026, con exenciones para metales",
   "fuente": "https://www.t13.cl/amp/noticia/negocios/alza-aranceles-eeuu-estos-son-productos-mas-afectados-chile-25-7-2026",
   "inmobiliaria": "Llega por empleo, dólar y confianza",
   "constructora": "Indirecto: mueve el dólar, el cobre y la madera",
   "contratista": "Indirecto, por cables y metales"
  },
  "sobretasa_acero": {
   "nombre": "Sobretasa chilena al acero importado",
   "valor_hoy": "Investigación por alambrón chino abierta en agosto de 2026; sin resolución encontrada",
   "fuente": "https://komexchile.cl/noticia/chile-investigacion-antidumping-acero-china-41-2/",
   "inmobiliaria": "Casi nulo a suma alzada",
   "constructora": "Sube el fierro si se aplica",
   "contratista": "Golpea al enfierrador que pone el material"
  },
  "flete_maritimo": {
   "nombre": "Flete marítimo desde Asia",
   "valor_hoy": "US$ 5.085 por contenedor de 20 pies, Shanghái a Manzanillo (27-11-2026)",
   "fuente": "https://www.solo-rep.com/blog/informe-semanal-logistica-fletes-maritimos-2026-12-01/",
   "inmobiliaria": "Poco directo",
   "constructora": "Sube y atrasa cerámicas, ventanas y ascensores",
   "contratista": "Sube y atrasa equipos importados"
  },
  "demanda_china": {
   "nombre": "Demanda y exceso de acero de China",
   "valor_hoy": "Sin dato verificado",
   "fuente": null,
   "inmobiliaria": "Llega por el cobre y el empleo",
   "constructora": "Baja el acero, pero puede traer sobretasas",
   "contratista": "Mueve cables y metales"
  },
  "cadena_suministro": {
   "nombre": "Atrasos en la cadena mundial de suministro (índice GSCPI)",
   "valor_hoy": "Se publica cada mes; falta cargar el valor",
   "fuente": null,
   "inmobiliaria": "Atrasa la entrega",
   "constructora": "Atrasa la obra si falta un equipo",
   "contratista": "Cuadrilla parada por falta de material"
  },
  "tasas_eeuu": {
   "nombre": "Tasa de la Reserva Federal",
   "valor_hoy": "Sin dato verificado",
   "fuente": null,
   "inmobiliaria": "Mueve tasas largas e hipotecarias",
   "constructora": "Llega por el dólar",
   "contratista": "Llega por el dólar"
  },
  "desastres": {
   "nombre": "Terremotos, aluviones, lluvias y pandemias",
   "valor_hoy": "No se predice: se detecta y se recalcula",
   "fuente": null,
   "inmobiliaria": "Frena ventas y entregas",
   "constructora": "Para la obra y los gastos siguen",
   "contratista": "Cuadrilla parada y sin cobrar"
  },
  "politica_local": {
   "nombre": "Paros, elecciones y cambios de ley en Chile",
   "valor_hoy": "No se predice: se detecta y se recalcula",
   "fuente": null,
   "inmobiliaria": "Frena decisiones de compra",
   "constructora": "Atrasa permisos y despachos",
   "contratista": "Atrasa despachos"
  }
 },
 "macro": {
  "fecha": "2026-12-19",
  "fuente": "Cámara Chilena de la Construcción. Citamos cifras puntuales, con su fuente y página.",
  "regla": "Son contexto. Ninguna cambia la caja sola: una persona decide si la usa como supuesto. null significa que el informe no trae el dato.",
  "informes": {
   "mach70_act": {
    "titulo": "Actualización de proyecciones MACh 70",
    "publicado": "2026-11-16",
    "datos_hasta": "2026-10-09",
    "paginas": 11,
    "url": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/indice-actividad-construccion-empleo/bd3a7ab6-142b-4961-baf4-68e8382a6505/actualizacion-mach-70.pdf"
   },
   "mach70_pres": {
    "titulo": "Presentación Actualización MACh 70",
    "publicado": "2026-11-16",
    "datos_hasta": null,
    "paginas": 24,
    "url": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/indice-actividad-construccion-empleo/6e660b20-78d9-4b29-8827-6a6bf88bfcda/presentacion-actualizacion-mach-70.pdf"
   },
   "mach70": {
    "titulo": "Informe MACh 70",
    "publicado": "2026-08-13",
    "datos_hasta": null,
    "paginas": 58,
    "url": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/sin-categoria/c7d0edaf-1c17-532e-963c-624c3b0fc0cd/informe-mach70.pdf"
   },
   "ini_3t": {
    "titulo": "Informe Nacional Inmobiliario, tercer trimestre 2026",
    "publicado": null,
    "datos_hasta": "2026-09-30",
    "paginas": 16,
    "url": "https://contenido-api.cchc.cl/api/portal/files/centro-de-informacion/informe-ventas-inmobiliarias/1246df4d-d872-4c85-9551-082df7d76ceb/presentacion-informe-nacional-inmobiliario-ini-3er-trimestre-2026.pdf"
   }
  },
  "cifras": [
   {
    "id": "materiales_vs_uf",
    "nombre": "Alza anual de los materiales de construcción",
    "unidad": "% anual",
    "tipo": "observado",
    "hoy": {
     "valor": 5.0,
     "periodo": "promedio julio-agosto 2026",
     "informe": "mach70_act",
     "pagina": 7,
     "cita": "registró un aumento promedio de 5% anual"
    },
    "anterior": null,
    "promedio": null,
    "variables_bunker": [
     "costo_vs_presupuesto",
     "uf"
    ],
    "parametro_motor": "alza_costos",
    "efecto_en_caja": "La UF subió 4 % en el mismo período. Un contrato reajustado por UF deja sin cubrir cerca de 1 punto del alza de materiales.",
    "nota": "La diferencia de 1 punto es un cálculo nuestro. No hay valor de hace un año comparable en el informe."
   },
   {
    "id": "sueldos_reales",
    "nombre": "Alza de los sueldos reales de la construcción",
    "unidad": "% anual real",
    "tipo": "observado",
    "hoy": {
     "valor": 3.3,
     "periodo": "segundo trimestre 2026, parcial",
     "informe": "mach70",
     "pagina": 39,
     "cita": "registraron un crecimiento de 3,3%"
    },
    "anterior": null,
    "promedio": null,
    "variables_bunker": [
     "remuneraciones"
    ],
    "parametro_motor": "alza_costos",
    "efecto_en_caja": "Es alza por sobre la inflación: un reajuste por UF no la cubre.",
    "nota": "El total del país subió 2,4 %. El promedio 2010-2024 solo aparece dibujado en un gráfico, sin número."
   },
   {
    "id": "meses_stock_pais",
    "nombre": "Meses para vender las viviendas en oferta, país",
    "unidad": "meses",
    "tipo": "observado",
    "hoy": {
     "valor": 25,
     "periodo": "tercer trimestre 2026",
     "informe": "ini_3t",
     "pagina": 12,
     "cita": "haciéndose necesarios 25 meses para agotar la oferta"
    },
    "anterior": null,
    "promedio": {
     "valor": 19,
     "periodo": "antes de la pandemia",
     "informe": "mach70",
     "pagina": 29,
     "cita": "cuando se requerían 19 meses para agotar la oferta total"
    },
    "variables_bunker": [
     "meses_stock",
     "velocidad_venta"
    ],
    "parametro_motor": "venta_lenta",
    "efecto_en_caja": "La inmobiliaria recupera la plata más tarde. Si además paga más tarde, el atraso llega a la constructora.",
    "nota": "Bunker ya usa 27 meses, que es la Región Metropolitana. No mezclar."
   },
   {
    "id": "ventas_pais",
    "nombre": "Viviendas nuevas vendidas en el año, país",
    "unidad": "viviendas",
    "tipo": "proyección",
    "hoy": {
     "valor": 46653,
     "periodo": "2026",
     "informe": "mach70_pres",
     "pagina": 10,
     "cita": "46.653"
    },
    "anterior": null,
    "promedio": {
     "valor": 43027,
     "periodo": "2022-2025",
     "informe": "mach70_pres",
     "pagina": 10,
     "cita": "43.027"
    },
    "variables_bunker": [
     "ventas_sector",
     "velocidad_venta"
    ],
    "parametro_motor": "venta_lenta",
    "efecto_en_caja": "Se vende algo más que en los últimos cuatro años, pero lejos de lo normal: entra menos plata por escrituras.",
    "nota": "La CChC estima 2 % más que en 2025, sin escribir el total de 2025. Promedio 2004-2021: 58.793. En agosto proyectaba 48.000. Para 2027 proyecta 56.111."
   },
   {
    "id": "terminadas_sin_vender",
    "nombre": "Parte de la oferta que está terminada y sin vender",
    "unidad": "% de la oferta",
    "tipo": "observado",
    "hoy": {
     "valor": 36,
     "periodo": "tercer trimestre 2026",
     "informe": "ini_3t",
     "pagina": 10,
     "cita": "participación de 36%"
    },
    "anterior": null,
    "promedio": {
     "valor": 18,
     "periodo": "2015-2021",
     "informe": "mach70",
     "pagina": 26,
     "cita": "promedio de 18% registrado entre 2015 y 2021"
    },
    "variables_bunker": [
     "meses_stock",
     "velocidad_venta"
    ],
    "parametro_motor": "venta_lenta",
    "efecto_en_caja": "Son 36.000 viviendas con el costo ya gastado y sin ingreso. Es el doble de lo normal.",
    "nota": "En el primer trimestre de 2026 era 41 %: viene bajando."
   },
   {
    "id": "inversion_vivienda_privada",
    "nombre": "Inversión en vivienda privada",
    "unidad": "% anual real",
    "tipo": "proyección",
    "hoy": {
     "valor": -3.8,
     "periodo": "2026",
     "informe": "mach70_act",
     "pagina": 10,
     "cita": "Privada 6,915 6,653 6,952 -2.8 -3.8 4.5"
    },
    "anterior": {
     "valor": -2.8,
     "periodo": "2025",
     "informe": "mach70_act",
     "pagina": 10,
     "cita": "Privada 6,915 6,653 6,952 -2.8 -3.8 4.5"
    },
    "promedio": null,
    "variables_bunker": [
     "inversion_construccion"
    ],
    "parametro_motor": null,
    "efecto_en_caja": "Menos obra privada nueva en 2026.",
    "nota": "Para 2027 proyecta +4,5 %."
   },
   {
    "id": "inversion_total",
    "nombre": "Inversión total en construcción",
    "unidad": "% anual real, punto medio",
    "tipo": "proyección",
    "hoy": {
     "valor": 0.8,
     "periodo": "2026",
     "informe": "mach70_act",
     "pagina": 10,
     "cita": "TOTAL CONSTRUCCIÓN 31,375 31,626 33,460 1.3 -0.2 / 1.8 4.8 / 6.8"
    },
    "anterior": {
     "valor": 1.3,
     "periodo": "2025",
     "informe": "mach70_act",
     "pagina": 10,
     "cita": "TOTAL CONSTRUCCIÓN 31,375 31,626 33,460 1.3 -0.2 / 1.8 4.8 / 6.8"
    },
    "promedio": null,
    "variables_bunker": [
     "inversion_construccion"
    ],
    "parametro_motor": null,
    "efecto_en_caja": "Año casi plano. La obra nueva no va a tapar el hoyo de caja de la anterior.",
    "nota": "El informe da un rango de -0,2 % a 1,8 %; 0,8 es el punto medio y calza con los montos. En agosto el rango era de 2,5 % a 4,5 %. Para 2027: de 4,8 % a 6,8 %."
   }
  ],
  "no_comprobado": [
   {
    "dato": "Días que demoran en pagarle a una constructora o contratista",
    "motivo": "Ningún informe trae un número. La presentación (p. 23) solo pide que se paguen a tiempo las obras realizadas. Es la variable que más mueve la caja: debe salir de la empresa."
   },
   {
    "dato": "Comparación con el gobierno anterior",
    "motivo": "Los informes no la hacen. Lo más cercano es el promedio de ventas 2022-2025, que calza por años y no por fecha exacta de gobierno."
   },
   {
    "dato": "Quiebras, deuda o morosidad de constructoras",
    "motivo": "No aparecen con número en el texto de estos informes."
   },
   {
    "dato": "Promedio histórico del alza de materiales y de sueldos",
    "motivo": "Solo está dibujado en gráficos. No leímos valores a ojo."
   },
   {
    "dato": "Precio por material después de junio de 2026",
    "motivo": "El último informe de precios que encontramos llega a junio; Bunker ya lo usa."
   }
  ]
 }
};
