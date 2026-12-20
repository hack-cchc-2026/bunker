# De dónde vienen estos dibujos

**Son anteriores al evento y no los hicimos nosotros.**

- Proyecto: [Luckystrike561/terrarium](https://github.com/Luckystrike561/terrarium), commit `b38349dd54e1cd99a41e1a423719c1be88f04e0e`, derivado de [pixel-agents-hq/pixel-agents](https://github.com/pixel-agents-hq/pixel-agents).
- Licencia: MIT, Copyright (c) 2026 Pablo De Lucca. Está en `LICENSE`, sin cambios.
- Pixel Agents indica que su arte se basa en MetroCity, de JIK-A-4 (CC0).

## Qué se tomó
Todos los PNG de esta carpeta, salvo los `extra_*`, sin cambios, desde `webview-ui/public/assets/`:
- `char_0` a `char_10`, de `characters/`;
- `floor_1` y `floor_4`, de `floors/`;
- los muebles, de `furniture/`.

`../agentes-oficina.js` adapta tres ideas de su código: la proyección isométrica (`iso.ts`, `projection.ts`), el orden de profundidad (`isoSort.ts`) y los cuadros de cada movimiento (`characters.ts`). No se copió su aplicación, su tipografía ni ninguna biblioteca.

## Qué hicimos en el evento
- `extra_1` a `extra_11`: personajes de adorno. Los dibuja `scripts/dibujar_extras.py` a partir de `char_0`, `char_1`, `char_2`, `char_9` y `char_10`, con otro pelo, otra ropa y accesorios. Siguen bajo la misma licencia MIT.
- Las salas, los vidrios, los muros y la ciudad del fondo.
- Los objetos de cada oficio: caja fuerte, monedas, pallet, buzón, casillero, papeles y teléfono.
- Las caminatas, los papeles que viajan y las etiquetas.
- La puerta entre las dos salas y la cámara que sigue el trabajo.
- La sala de Economía parte del trabajo de Benjamín Figueroa (rama `benjamin/sala-economia`, commit `949012d`, 19-dic): la planta, los cuatro analistas, los monitores en la pared y la forma de pasarle una sala al motor.
- El registro de eventos del backend, la conexión con los agentes y el relato.
