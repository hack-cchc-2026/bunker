# Casos ficticios: otras obras y otros problemas

Lo escribe `python casos/casos.py`. 100 comprobaciones, 100 pasan y 0 no. Montos en millones de pesos.

Las expectativas se guardaron en un commit (`a57ebb8`) antes de la primera corrida. Después rompimos el cálculo a propósito de cinco maneras: dos no se notaban, y por eso sumamos las filas de la multa, del plazo propuesto y de cuando no aceptan el calendario. Las obras son inventadas, salvo los montos mensuales de la pública, que vienen de dos ofertas reales sin nombre (`motor/cuartel.json`). Comprobar que el cálculo es coherente no prueba que acierte en una obra real.

«Hundir» es dejar sin caja al contratista o, si ya lo estaba, empeorarlo. En la obra chica parte sin caja: el Consejero no lo arregla, pero lo advierte.

## Obras

- **demo:** Edificio de la demo.
- **chica:** Obra chica, con la mitad de caja propia.
- **grande:** Edificio grande, con poco anticipo.
- **sana:** Obra sana, con caja de sobra.

| Obra | Actor | Situación | Qué se esperaba | Qué salió | ¿Pasó? |
|---|---|---|---|---|---|
| demo | inmobiliaria | Vende la mitad y se caen más promesas | Baja su peor mes | peor mes: 356 a 135 | Sí |
| demo | inmobiliaria | Vende la mitad y se caen más promesas | La caja de la constructora no cambia | peor mes: 419 a 419 | Sí |
| demo | inmobiliaria | El banco baja su financiamiento de 75 a 60 % | Baja su peor mes | peor mes: 356 a -163 | Sí |
| demo | inmobiliaria | La recepción se atrasa 4 meses | Termina 2027 con menos caja | diciembre de 2027: 1.306 a 636 | Sí |
| demo | constructora | Le pagan a 30, 45, 60, 90 y 120 días | Más atraso nunca mejora su peor mes | 419, 190, -67, -572, -1.052 | Sí |
| demo | constructora | Sin anticipo y con retención de 10 % | Aguanta menos días, o igual si ya no aguantaba | 56 a 32 días | Sí |
| demo | constructora | La obra se atrasa 3 meses, con multa | Baja su resultado | resultado: 565 a 177 | Sí |
| demo | contratista | El cable sube 25 % y 50 % | Cada alza baja su peor mes | 21, 11, -2 | Sí |
| demo | contratista | Le pagan 2, 4 y 6 semanas tarde | Cada atraso baja su peor mes | 21, -7, -36, -62 | Sí |
| demo | los tres | Pago a 75 días, dólar +15 % y 2 meses de atraso | Lo que paga uno lo recibe otro | diferencia 0,000000 | Sí |
| demo | constructora | Pago a 60 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -66,6, motor -66,6 | Sí |
| demo | constructora | Pago a 75 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -314,9, motor -314,9 | Sí |
| demo | constructora | Pago a 90 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -571,8, motor -571,8 | Sí |
| demo | Consejero | Le avisan pago a 60 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 21 a 21 | Sí |
| demo | Consejero | Le avisan pago a 75 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 21 a 21 | Sí |
| demo | Consejero | Le avisan pago a 120 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 21 a 21 | Sí |
| demo | constructora | La misma obra atrasada 3 meses, con y sin multa | La multa le quita 4,5 % del contrato | resultado: 472 a 177 | Sí |
| demo | Consejero | Le avisan pago a 75 días | El calendario que propone deja caja y es más corto que lo avisado | a 45 días, peor mes 190 | Sí |
| demo | Consejero | A 75 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | linea, costo 15; contratista en su peor mes: 21 a 21 | Sí |
| demo | Consejero | Le avisan pago a 120 días | El calendario que propone deja caja y es más corto que lo avisado | a 45 días, peor mes 190 | Sí |
| demo | Consejero | A 120 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | linea, costo 60; contratista en su peor mes: 21 a 21 | Sí |
| chica | inmobiliaria | Vende la mitad y se caen más promesas | Baja su peor mes | peor mes: 36 a 14 | Sí |
| chica | inmobiliaria | Vende la mitad y se caen más promesas | La caja de la constructora no cambia | peor mes: 36 a 36 | Sí |
| chica | inmobiliaria | El banco baja su financiamiento de 75 a 60 % | Baja su peor mes | peor mes: 36 a -16 | Sí |
| chica | inmobiliaria | La recepción se atrasa 4 meses | Termina 2027 con menos caja | diciembre de 2027: 131 a 64 | Sí |
| chica | constructora | Le pagan a 30, 45, 60, 90 y 120 días | Más atraso nunca mejora su peor mes | 36, 13, -13, -63, -111 | Sí |
| chica | constructora | Sin anticipo y con retención de 10 % | Aguanta menos días, o igual si ya no aguantaba | 52 a 0 días | Sí |
| chica | constructora | La obra se atrasa 3 meses, con multa | Baja su resultado | resultado: 56 a 18 | Sí |
| chica | contratista | El cable sube 25 % y 50 % | Cada alza baja su peor mes | -2, -3, -4 | Sí |
| chica | contratista | Le pagan 2, 4 y 6 semanas tarde | Cada atraso baja su peor mes | -2, -4, -7, -10 | Sí |
| chica | los tres | Pago a 75 días, dólar +15 % y 2 meses de atraso | Lo que paga uno lo recibe otro | diferencia 0,000000 | Sí |
| chica | constructora | Pago a 60 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -12,6, motor -12,6 | Sí |
| chica | constructora | Pago a 75 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -37,5, motor -37,5 | Sí |
| chica | constructora | Pago a 90 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -63,1, motor -63,1 | Sí |
| chica | Consejero | Le avisan pago a 60 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: -2 a -2 | Sí |
| chica | Consejero | Le avisan pago a 75 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: -2 a -2 | Sí |
| chica | Consejero | Le avisan pago a 120 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: -2 a -2 | Sí |
| chica | constructora | La misma obra atrasada 3 meses, con y sin multa | La multa le quita 4,5 % del contrato | resultado: 47 a 18 | Sí |
| chica | Consejero | Le avisan pago a 75 días | El calendario que propone deja caja y es más corto que lo avisado | a 45 días, peor mes 13 | Sí |
| chica | Consejero | A 75 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | linea, costo 2; contratista en su peor mes: -2 a -2 | Sí |
| chica | Consejero | Le avisan pago a 120 días | El calendario que propone deja caja y es más corto que lo avisado | a 45 días, peor mes 13 | Sí |
| chica | Consejero | A 120 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | linea, costo 6; contratista en su peor mes: -2 a -2 | Sí |
| grande | inmobiliaria | Vende la mitad y se caen más promesas | Baja su peor mes | peor mes: 1.107 a 444 | Sí |
| grande | inmobiliaria | Vende la mitad y se caen más promesas | La caja de la constructora no cambia | peor mes: 903 a 903 | Sí |
| grande | inmobiliaria | El banco baja su financiamiento de 75 a 60 % | Baja su peor mes | peor mes: 1.107 a -541 | Sí |
| grande | inmobiliaria | La recepción se atrasa 4 meses | Termina 2027 con menos caja | diciembre de 2027: 3.922 a 1.946 | Sí |
| grande | constructora | Le pagan a 30, 45, 60, 90 y 120 días | Más atraso nunca mejora su peor mes | 903, 145, -634, -2.163, -3.679 | Sí |
| grande | constructora | Sin anticipo y con retención de 10 % | Aguanta menos días, o igual si ya no aguantaba | 47 a 32 días | Sí |
| grande | constructora | La obra se atrasa 3 meses, con multa | Baja su resultado | resultado: 1.732 a 570 | Sí |
| grande | contratista | El cable sube 25 % y 50 % | Cada alza baja su peor mes | 64, 33, -7 | Sí |
| grande | contratista | Le pagan 2, 4 y 6 semanas tarde | Cada atraso baja su peor mes | 64, -21, -107, -187 | Sí |
| grande | los tres | Pago a 75 días, dólar +15 % y 2 meses de atraso | Lo que paga uno lo recibe otro | diferencia 0,000000 | Sí |
| grande | constructora | Pago a 60 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -633,7, motor -633,7 | Sí |
| grande | constructora | Pago a 75 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -1.391,8, motor -1.391,8 | Sí |
| grande | constructora | Pago a 90 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo -2.163,1, motor -2.163,1 | Sí |
| grande | Consejero | Le avisan pago a 60 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 64 a 64 | Sí |
| grande | Consejero | Le avisan pago a 75 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 64 a 64 | Sí |
| grande | Consejero | Le avisan pago a 120 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 64 a 64 | Sí |
| grande | constructora | La misma obra atrasada 3 meses, con y sin multa | La multa le quita 4,5 % del contrato | resultado: 1.456 a 570 | Sí |
| grande | Consejero | Le avisan pago a 75 días | El calendario que propone deja caja y es más corto que lo avisado | a 45 días, peor mes 145 | Sí |
| grande | Consejero | A 75 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | linea, costo 69; contratista en su peor mes: 64 a 64 | Sí |
| grande | Consejero | Le avisan pago a 120 días | El calendario que propone deja caja y es más corto que lo avisado | a 45 días, peor mes 145 | Sí |
| grande | Consejero | A 120 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | linea, costo 212; contratista en su peor mes: 64 a 64 | Sí |
| sana | inmobiliaria | Vende la mitad y se caen más promesas | Baja su peor mes | peor mes: 356 a 135 | Sí |
| sana | inmobiliaria | Vende la mitad y se caen más promesas | La caja de la constructora no cambia | peor mes: 1.494 a 1.494 | Sí |
| sana | inmobiliaria | El banco baja su financiamiento de 75 a 60 % | Baja su peor mes | peor mes: 356 a -163 | Sí |
| sana | inmobiliaria | La recepción se atrasa 4 meses | Termina 2027 con menos caja | diciembre de 2027: 1.306 a 636 | Sí |
| sana | constructora | Le pagan a 30, 45, 60, 90 y 120 días | Más atraso nunca mejora su peor mes | 1.494, 1.265, 1.008, 503, 23 | Sí |
| sana | constructora | Sin anticipo y con retención de 10 % | Aguanta menos días, o igual si ya no aguantaba | 121 a 96 días | Sí |
| sana | constructora | La obra se atrasa 3 meses, con multa | Baja su resultado | resultado: 565 a 177 | Sí |
| sana | contratista | El cable sube 25 % y 50 % | Cada alza baja su peor mes | 344, 333, 320 | Sí |
| sana | contratista | Le pagan 2, 4 y 6 semanas tarde | Cada atraso baja su peor mes | 344, 315, 287, 260 | Sí |
| sana | los tres | Pago a 75 días, dólar +15 % y 2 meses de atraso | Lo que paga uno lo recibe otro | diferencia 0,000000 | Sí |
| sana | constructora | Pago a 60 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo 1.007,9, motor 1.007,9 | Sí |
| sana | constructora | Pago a 75 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo 759,6, motor 759,6 | Sí |
| sana | constructora | Pago a 90 días, con los dos cálculos | El modelo y el motor difieren menos de 1 % del contrato mensual | modelo 502,7, motor 502,7 | Sí |
| sana | Consejero | Le avisan pago a 60 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 344 a 344 | Sí |
| sana | Consejero | Le avisan pago a 75 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 344 a 344 | Sí |
| sana | Consejero | Le avisan pago a 120 días | No deja sin caja a la constructora ni hunde al contratista | calendario, costo 0; contratista en su peor mes: 344 a 344 | Sí |
| sana | constructora | La misma obra atrasada 3 meses, con y sin multa | La multa le quita 4,5 % del contrato | resultado: 472 a 177 | Sí |
| sana | Consejero | Le avisan pago a 75 días | El calendario que propone deja caja y es más corto que lo avisado | a 60 días, peor mes 1.008 | Sí |
| sana | Consejero | A 75 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | traspaso, costo 0; contratista en su peor mes: 344 a 330 | Sí |
| sana | Consejero | Le avisan pago a 120 días | El calendario que propone deja caja y es más corto que lo avisado | a 105 días, peor mes 264 | Sí |
| sana | Consejero | A 120 días, y no aceptan el calendario | No deja sin caja a la constructora ni hunde al contratista | traspaso, costo 0; contratista en su peor mes: 344 a 330 | Sí |
| demo | contratista | El cable sube 50 % | Queda sin caja | peor mes -2 | Sí |
| demo | contratista | Pago a 75 días, traspasado completo | Le falta caja a él y no a la constructora | mes sin caja: {'constructora': None, 'contratista': 11} | Sí |
| sana | Consejero | Le avisan pago a 60 días | No avisa sin motivo: la caja alcanza | peor mes 1.008 | Sí |
| sana | Consejero | Le avisan pago a 75 días | No avisa sin motivo: la caja alcanza | peor mes 760 | Sí |
| chica | constructora | Con la mitad de caja propia | Aguanta menos días que la demo | 52 contra 56 días | Sí |
| grande | constructora | Con 5 % de anticipo | Aguanta menos días que la demo | 47 contra 56 días | Sí |
| pública A | constructora | El organismo paga a 45, 60, 90 y 120 días | Más atraso nunca mejora su peor mes | -158, -196, -333, -450 | Sí |
| pública A | Consejero | Le avisan pago a 60 días | No recomienda nada que deje sin caja a la constructora | linea, costo 7 | Sí |
| pública A | Consejero | Le avisan pago a 120 días | No recomienda nada que deje sin caja a la constructora | linea, costo 18 | Sí |
| pública B | constructora | El organismo paga a 45, 60, 90 y 120 días | Más atraso nunca mejora su peor mes | -64, -125, -220, -313 | Sí |
| pública B | Consejero | Le avisan pago a 60 días | No recomienda nada que deje sin caja a la constructora | linea, costo 4 | Sí |
| pública B | Consejero | Le avisan pago a 120 días | No recomienda nada que deje sin caja a la constructora | linea, costo 14 | Sí |
| demo | límite | Caja inicial cero | Calcula y no recomienda algo que deje sin caja | calendario, costo 0 | Sí |
| demo | límite | La obra ya terminó | Da un error, no una cifra | ValueError | Sí |
| demo | límite | Falta la caja inicial | Da un error, no una cifra | TypeError | Sí |
| demo | límite | Montos mil veces más grandes | Misma recomendación, montos por mil | calendario y calendario | Sí |
