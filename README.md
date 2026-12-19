# Bunker

Agentes que cuidan la caja de un proyecto de construcción: avisan cuándo va a faltar plata, cuánto y por qué, y esperan la decisión de una persona.

| Carpeta | Qué hace |
|---|---|
| `api/` | Motor de caja, cierre de mes y API |
| `motor/` | Riesgos que mueven la caja y diagnóstico: cuándo falta, cuánto y por qué |
| `agentes/` | Vigía: avisa cuándo faltará caja. Consejero: compara opciones, recomienda una y sigue el caso hasta la respuesta |
| `pantalla/` | Aviso y decisión de la persona |
| `datos/`, `docs/` | Variables que mueven la caja y quién las sufre, con sus fuentes |

Cada carpeta tiene su guía. **Las obras de ejemplo son inventadas.** Las cifras de mercado llevan enlace a su fuente.

El cálculo lo hace código con reglas revisables, no la IA. Lo que existía antes del evento está en [DECLARACION.md](DECLARACION.md).

Pruebas: `python -m unittest` dentro de `api/`, `motor/` y `agentes/`. Las de `api/` y `agentes/` necesitan PostgreSQL.
