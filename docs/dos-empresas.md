# Dos empresas para la prueba con login

Empresas, personas y obras **inventadas**. Cada persona ve solo las obras de su empresa.

Lo genera `python api/empresas_demo.py --cifras` desde el motor. Una prueba avisa si queda viejo.

| | Constructora Rocanorte | Constructora Montelar |
|---|---|---|
| Obra | Edificio T3 | Edificio Arrayán |
| Peor mes si pagan a 30 días | $419 millones, julio de 2027 | $176 millones, agosto de 2027 |
| Peor mes si pagan a 45 días | $190 millones, febrero de 2027 | $116 millones, julio de 2027 |
| Peor mes si pagan a 60 días | −$67 millones, febrero de 2027 | $21 millones, mayo de 2027 |
| Peor mes si pagan a 75 días | −$315 millones, marzo de 2027 | −$76 millones, mayo de 2027 |
| Peor mes si pagan a 90 días | −$572 millones, marzo de 2027 | −$182 millones, marzo de 2027 |
| A 75 días, sin caja desde | enero de 2027 | enero de 2027 |
| Salida que recomienda a 75 días | Acordar un calendario de pago con la inmobiliaria, a 45 días como máximo | Acordar un calendario de pago con la inmobiliaria, a 60 días como máximo |
| Peor mes con esa salida | $190 millones | $21 millones |
| Línea de crédito que haría falta | $319 millones, con un costo de $15 millones | $77 millones, con un costo de $3 millones |
| Estado de pago 10, pendiente | $439 millones | $192 millones |

Millones de pesos, saldo a fin de mes. La misma pregunta tiene respuestas distintas: a 60 días, a Rocanorte le falta caja y a Montelar le alcanza.

## Quién entra

| Empresa | Persona | Correo | Puede |
|---|---|---|---|
| Constructora Rocanorte | Ana Rojas | ana@rocanorte.example | Aprobar |
| Constructora Rocanorte | Luis Vera | luis@rocanorte.example | Proponer |
| Constructora Rocanorte | Marta Soto | marta@rocanorte.example | Ver |
| Constructora Montelar | Pedro Lagos | pedro@montelar.example | Aprobar |
| Constructora Montelar | Carla Muñoz | carla@montelar.example | Proponer |
| Constructora Montelar | Jorge Díaz | jorge@montelar.example | Ver |

Las claves se crean al azar la primera vez y quedan fuera del repo, en el archivo que dice `BUNKER_USUARIOS`.

## Dejar todo como al inicio

```bash
cd api && BUNKER_DB="dbname=bunker_empresas" BUNKER_USUARIOS="$HOME/bunker-usuarios.json" python empresas_demo.py
```
Usa la misma base y el mismo archivo de claves que al instalar: con otro archivo se crean claves nuevas. Se puede repetir. Borra los avisos, cobros y casos de esas cuatro obras, conserva las claves y no toca otras obras.
Montelar sale de `modelo/edificio.py`, con los parámetros que están en `api/empresas_demo.py`. No es una obra real ni un caso validado.
