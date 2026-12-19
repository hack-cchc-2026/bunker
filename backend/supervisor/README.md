# supervisor

Revisa el trabajo de otros agentes sin compartir su contexto: recibe solo la evidencia, no el título, la recomendación ni la confianza.

- `confirmada`: todas las citas calzan con una segunda fuente, con 2 % de tolerancia.
- `sin_contraste`: falta una segunda fuente.
- `contradicha`: dos fuentes dicen cosas distintas. Va siempre a una persona. La caja lo cuenta como duda y muestra también el resultado sin eso.
