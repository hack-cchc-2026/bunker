# Avance de obra y caja

Un edificio en 3D que se construye mes a mes, al lado de la caja de quien lo construye y de quien lo vende. Sirve para ver de un vistazo cuánta obra está hecha, cuánta está cobrada y qué pasa con la caja si algo cambia.

**El edificio, las ventas y los efectos de cada evento son inventados.** Es el mismo Edificio T3 de la demo: las cifras salen de [`modelo/`](../modelo/README.md), sin cambiarlo. No participa en las decisiones de los agentes.

## Qué se puede hacer
- **Obra, Caja o Ambas**, con la misma línea de tiempo. Azul oscuro: hecho y cobrado. Celeste: hecho sin cobrar. Terracota: atrasado.
- **Constructora o inmobiliaria.** La inmobiliaria muestra departamentos vendidos en verde y entregados, deuda bancaria e intereses contra lo cobrado a compradores.
- **Planilla** del flujo de caja, con un mes por columna.
- **Simular.** 15 controles (combustible, cemento, dólar, tasas, ventas, crédito, plazo de pago y otros) y cinco eventos que se combinan. Todo se recalcula al moverlos.
- **Caminar** por la obra, piso por piso, con las medidas del espacio.
- **Foto de avance.** Compara una foto con el plano y dice qué está terminado, qué falta y qué debe confirmar una persona.

## Cómo correrlo
Desde esta carpeta, con Python 3.12 o más nuevo:
```
pip install -r requirements.txt
uvicorn servidor:app --port 19410
```
Abre http://localhost:19410. La foto necesita además [Blender](https://www.blender.org) 5.3 en el `PATH` y [Ollama](https://ollama.com) con `gemma3:27b`. Sin ellos funciona todo lo demás. Se pueden cambiar con `AVANCE_OLLAMA` y `AVANCE_MODELO`.

No tiene ingreso con clave: córrelo solo en una red propia.

## Cómo se compara una foto
1. La persona marca las 4 esquinas de arriba. Con eso se calcula desde dónde se tomó.
2. Blender dibuja cada parte de la sala en sus cuatro etapas, desde ese mismo punto.
3. Una medida de color y bordes elige la etapa más parecida. Aparte, la IA mira la foto y elige otra.
4. Si coinciden, se acepta. Si no, queda **por confirmar** y no suma plata.

La foto no se guarda.

## Límites
- **La foto todavía no mueve el edificio.** Funciona con una sala chica, hecha con las medidas de un plano de una licitación pública. El avance del edificio sale del modelo de caja.
- **Solo se probó con fotos simuladas, no con una obra real.** En 8 fotos acertó 67 de 80 etapas (84 %). Demora unos 35 segundos por foto.
- Cuánto sube cada material con el combustible o el dólar, y cuánto atrasa la lluvia, son supuestos del equipo sin validar.
- El modelo reparte el atraso por lluvia desde enero de 2027, aunque en pantalla llueve de junio a agosto.
- El orden en que se construye cada piso y en que se vende cada departamento es inventado. El total de cada mes sí es el del modelo.

## Pruebas
`python -m unittest`, en esta carpeta, no necesita instalar nada. Comprueba las cifras de la demo, que la caja cuadre mes a mes y que 300 mezclas al azar de los controles calcen con los pagos del modelo.

`python probar.py` repite la prueba de las fotos. Necesita Blender y Ollama, y antes `python generar.py --prueba 8`.
