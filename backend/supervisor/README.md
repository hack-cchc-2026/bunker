# supervisor

Revisa el trabajo de otros agentes sin compartir su contexto: recibe solo la evidencia, no el título, la recomendación ni la confianza.

- `confirmada`: todas las citas calzan con una segunda fuente, con 2 % de tolerancia.
- `sin_contraste`: falta una segunda fuente.
- `contradicha`: dos fuentes dicen cosas distintas. Va siempre a una persona. La caja lo cuenta como duda y muestra también el resultado sin eso.

## Obras versionadas
Es el único que escribe versiones. Ningún pronóstico se publica solo: siempre lo aprueba una persona. Lo prepara en tres pasos separados:

1. `app/estimar_desvio.py` calcula. Es una función pura: no sabe si sus datos están confirmados.
2. `contrastar`, la misma de arriba, compara los datos con otro documento. No ve el resultado. Aquí `confirmada` se muestra como `coincide`: no se sabe quién cargó cada documento.
3. `app/pronostico.py` arma los `motivos`: qué debería mirar esa persona. No cambia ninguna cifra.

- `POST /v1/documentos`: revisa la lista y la guarda completa, o no guarda nada. Un cambio de configuración o de contrato espera a una persona antes de regir.
- `POST /v1/entrada`: registra los archivos nuevos de la carpeta de entrada. `app/entrada.py` lee fichas JSON; lo demás espera a una persona.
- `POST /v1/pronostico`: calcula, comprueba y deja la versión esperando. Repetirlo sin novedades no crea versiones.
- `POST /v1/decision`: una persona aprueba o rechaza. Pide su llave, que se comprueba aquí y otra vez en `datos`.

[Arquitectura del pronóstico](../../docs/arquitectura-pronostico.md).
