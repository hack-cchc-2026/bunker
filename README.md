# Bunker

Agentes que cuidan la caja de un proyecto de construcción: avisan cuándo va a faltar plata, cuánto y por qué, y esperan la decisión de una persona.

| Carpeta | Qué hace |
|---|---|
| `api/` | Motor de caja, cierre de mes y API |
| `motor/` | Riesgos que mueven la caja y diagnóstico: cuándo falta, cuánto y por qué |
| `agentes/` | Vigía: revisa la obra, avisa y pausa hasta que alguien decide |
| `pantalla/` | Aviso y decisión de la persona |

Cada carpeta tiene su guía. **Todos los datos de ejemplo son inventados.**

El cálculo lo hace código con reglas revisables, no la IA. Lo que existía antes del evento está en [DECLARACION.md](DECLARACION.md).

Pruebas: `cd api && python -m unittest` y `cd motor && python -m unittest`.
