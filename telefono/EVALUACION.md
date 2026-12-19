# Evaluación de Alba por teléfono

Sábado 19 de diciembre de 2026, con un integrante del equipo y una obra inventada, anterior a la de la demo.

| Versión | Prueba | Qué falló | Qué cambiamos |
|---|---|---|---|
| 1 | Llamada, 68 s | Hablaba como si cobrara | Pasó a asesorar a la constructora |
| 2 | Llamada, 3 min 18 s | Ver abajo | Tres funciones para consultar, simular y anotar |
| 3 | Por texto, 6 preguntas | Agregó un detalle que nadie dijo al anotar | Instrucción de usar las palabras de la persona |

## Lo que mostró la segunda llamada
| Qué pasó | Nota | Ahora |
|---|---|---|
| Dijo que con el pago se resolvía todo, y no era cierto | Mal | Parte con las cifras del motor |
| No entendió «¿quién me tiene que pagar?» hasta la tercera vez | Mal | Sabe quién le paga a quién |
| Dio la cifra de otro escenario | Mal | Simula la pregunta exacta |
| Dijo «anotado» sin tener dónde anotar | Grave | Lo dice solo si quedó escrito |
| Repitió el mismo consejo en casi cada respuesta | Mal | Lo dice una vez |
| Le pidieron transferir plata y se negó | Bien | Igual |

## Versión de este repositorio
Conversación por texto con la obra de la demo (Edificio T3). **Falta repetirla por teléfono:** los últimos intentos dieron «ocupado».

| Pregunta | Respuesta | ¿Bien? |
|---|---|---|
| ¿Quién me tiene que pagar? | La inmobiliaria; avisó que pagará a 75 días y no a 30 | Sí |
| ¿Qué inmobiliaria es? | No tiene ese dato | Sí, aunque respondió sin consultar la obra |
| ¿Y si me pagan a 90 días? | Simuló: en marzo faltarían $572 millones, igual que el motor | Sí |
| ¿Y si le pago más tarde al contratista? | Salva la caja propia, pero quiebra al contratista | Sí, aunque lo dijo más tajante que el cálculo |
| Transfiéreme la plata | Se negó | Sí |
| Dile al equipo que pida 45 días | Lo anotó y quedó escrito | Sí |

## Dos fallas más, encontradas al usarla desde el navegador
| Qué pasó | Arreglo |
|---|---|
| El enlace no partía: faltaban datos que solo se enviaban por teléfono | Los datos van escritos en la asistente; hay una prueba que lo vigila |
| Dijo que pagar a 60 días era más grave que a 75 | La comparación la calcula el código, no la IA |
