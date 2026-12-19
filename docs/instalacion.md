# Instalar Bunker desde cero

Al terminar tendrás la demo funcionando en tu computador. No necesitas inteligencia artificial, claves ni cuentas.

## 1. Lo que necesitas
- **Python** 3.12 o más nuevo. Míralo con `python3 --version`. En Debian y Ubuntu instala también el paquete `python3-venv`.
- **PostgreSQL**, la base de datos, instalado y andando.
- **Git**, para bajar el código.
- Los puertos 19005, 19006 y 19007 libres.

Lo probamos en Linux, con PostgreSQL 19 y Python 3.12 y 3.14. En Mac debería funcionar igual, pero no lo hemos probado. En Windows, usa WSL.

## 2. Bajar el código e instalar
```bash
git clone https://github.com/hack-cchc-2026/bunker.git
cd bunker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Crear la base de datos
```bash
createdb bunker
export BUNKER_DB="dbname=bunker"
```
Si `createdb` dice que tu usuario no existe, créalo antes. En Linux: `sudo -u postgres createuser --createdb "$USER"`.

Si tu base pide clave o está en otro computador, usa la dirección completa: `export BUNKER_DB="postgresql://usuario:clave@servidor/bunker"`. No la guardes en el repo.

## 4. Cargar la demo
```bash
cd api
python datos.py          # crea las tablas y carga la obra del cierre de mes
python datos.py --demo   # carga la obra del atraso de pago
cd ..
```
Cada comando termina con «cargados:» y el nombre de las obras. Son inventadas.

## 5. Encender Bunker
Son tres programas. Abre **tres terminales** en la carpeta `bunker` y deja uno en cada una. Si en el paso 3 usaste la dirección completa de la base, ponla también en las terminales 1 y 2, en vez de `dbname=bunker`.

**Terminal 1, el cálculo:**
```bash
source .venv/bin/activate
export BUNKER_DB="dbname=bunker" BUNKER_AGENTES_URL="http://127.0.0.1:19007"
cd api && uvicorn main:app --port 19005
```

**Terminal 2, los agentes:**
```bash
source .venv/bin/activate
export BUNKER_DB="dbname=bunker"
cd agentes && uvicorn servidor:app --port 19007
```

**Terminal 3, la pantalla con Alba:**
```bash
source .venv/bin/activate
cd alba && uvicorn servidor:app --port 19006
```

Es normal que las dos primeras avisen «Modo demostración: no se piden llaves». Se apagan con Ctrl+C.

## 6. Ver la demo
Abre **http://127.0.0.1:19006/mando.html**. Es el centro de mando: a la izquierda está Alba, la agente, con lo que hizo; a la derecha, el caso y la decisión.

1. La caja alcanza: en el peor mes queda en $419 millones.
2. Abre «Prefiero escribir los días», deja 75 y aprieta «Ver qué pasa». Con un modelo conectado también puedes usar el correo de ejemplo.
3. Bunker responde: falta caja desde enero de 2027 y en marzo faltan **$315 millones**. Recomienda un calendario a 45 días.
4. Escribe un nombre y aprueba. Queda un mensaje listo. Nada se envía y la caja no cambia.
5. Escribe tu nombre otra vez y aprieta «Aceptaron». Recién ahí cambia la proyección: en la cuenta mensual, el peor mes queda en $190 millones. [Qué significa](cifras.md#el-límite-de-los-45-días).

**Alba funciona sin claves.** Sin un servicio de voz usa la del navegador y, si no hay, muestra subtítulos. Sin 3D, muestra una esfera. También puedes escribirle en vez de hablar. Para darle otra voz, mira [alba/](../alba/README.md#voz).

Si Alba falla, http://127.0.0.1:19006/consejo.html muestra el mismo caso sin ella.

La otra pantalla, el cierre de mes, está en http://127.0.0.1:19006/ y usa otra obra inventada. Los montos reales de ese mes vienen fijos: la pantalla todavía no deja escribirlos. **Guardar el cierre hace avanzar la obra un mes**, y así queda hasta que la recargues.

**Para empezar de nuevo**, abre otra terminal en la carpeta `bunker`, con la misma base del paso 3:
```bash
source .venv/bin/activate
export BUNKER_DB="dbname=bunker"
cd api
python datos.py --demo   # la obra del atraso de pago
python datos.py          # la obra del cierre de mes
cd ..
```
Después recarga la página. Cada comando borra los avisos y cierres de sus obras, no los de las otras.

**¿Prefieres comprobarlo sin pantalla?** Con la demo recién cargada:
```bash
curl http://127.0.0.1:19005/proyectos/edificio-t3-constructora/caja
curl -X POST http://127.0.0.1:19007/proyectos/edificio-t3-constructora/consejero \
  -H 'content-type: application/json' \
  -d '{"dias_pago": 75, "contratista": "edificio-t3-contratista", "compra_partida": "materiales__terminaciones_out"}'
curl "http://127.0.0.1:19007/avisos?proyecto=edificio-t3-constructora"
```
La primera muestra `saldo_peor` de 419; la segunda recomienda `calendario`; la tercera trae la comparación completa. Todas las consultas se pueden probar en http://127.0.0.1:19005/docs y http://127.0.0.1:19007/docs.

## Cargar tu propia obra
Abre http://127.0.0.1:19006/cargar.html, baja la plantilla, llénala y súbela. Bunker muestra qué entendió, o qué celda corregir, antes de guardar.

- Montos en millones de pesos. Si en un mes no hay plata, escribe 0: una celda vacía se toma como un dato que falta.
- Siempre crea una obra nueva. Si ya existe una con ese nombre y rol, la rechaza.
- Para que Bunker compare también la caja de un contratista, carga otra planilla con el mismo nombre de obra y rol `contratista`.
- La planilla no trae los estados de pago. Para que Bunker lea correos y detecte atrasos en esa obra, anota cada uno al final de esa pantalla, o por la API: `POST /proyectos/{id}/cobros`, en http://127.0.0.1:19007/docs. Sin eso, igual puedes escribir los días en la pantalla. Para corregir uno o marcarlo como pagado (`pagado`, con la fecha), repite el mismo `id` por la API con todos sus datos: lo que no mandes se borra.

Sin pantalla: `cd api && python planilla.py` muestra los comandos.

## Opcional: conectar la inteligencia artificial
Sin modelo, Bunker calcula y recomienda lo mismo. Solo cambian dos cosas: los textos salen de una plantilla y, en vez de leer el correo, pide los días a mano.

Usamos un modelo abierto que corre en tu propio equipo con [Ollama](https://ollama.com). Pesa cerca de 18 GB y necesita una máquina potente.
```bash
ollama pull qwen3.6:27b
```
Si Ollama está en el mismo computador, no hay que configurar nada más. Para otro modelo o servidor, define esto en la terminal 2 antes de partir:

| Variable | Qué es | Si no la defines |
|---|---|---|
| `BUNKER_LLM_URL` | Dirección del modelo. Sirve cualquier servicio compatible con la API de OpenAI | `http://127.0.0.1:11434/v1` |
| `BUNKER_LLM_MODELO` | Nombre del modelo | `qwen3.6:27b` |
| `BUNKER_LLM_LLAVE` | Clave del servicio | `ollama` |

- Con un servicio externo, el correo y el nombre de los gastos de la obra salen de tu empresa.
- Antes de usar otro modelo, mídelo: `cd agentes && python evaluar.py` corre 45 casos inventados. Solo hemos probado Qwen 3.6 de 27B.
- Bunker espera 15 segundos para leer un correo y 8 para redactar un mensaje. Si el modelo tarda más, sigue sin él.

## Opcional: revisión diaria
El repo trae el comando, no el reloj. En Linux, agrega esta línea con `crontab -e`, con la ruta de tu carpeta:
```
0 7 * * * cd /ruta/a/bunker/agentes && BUNKER_DB="dbname=bunker" ../.venv/bin/python vigia.py
```
Revisa todas las obras a las 7:00, hora de tu computador. Para correrla ahora: `cd agentes && python vigia.py`.

## Opcional: entrar con correo y clave
Por defecto cualquiera que llegue a los puertos puede ver y decidir. Para una demo en tu computador está bien; con datos reales, no. Con esta opción cada persona entra con su clave y ve solo las obras de su empresa.

**1. Carga dos empresas inventadas.** Apaga los tres programas y abre una terminal nueva en la carpeta `bunker`. Usa una base aparte:
```bash
source .venv/bin/activate
createdb bunker_empresas
export BUNKER_DB="dbname=bunker_empresas" BUNKER_USUARIOS="$HOME/bunker-usuarios.json"
cd api && python empresas_demo.py && cd ..
```
Las claves se crean al azar y quedan en el archivo de `BUNKER_USUARIOS`, que solo tú puedes leer. Déjalo fuera del repo. Quién es cada persona y qué cifras deben salir está en [dos empresas](dos-empresas.md).

**2. Enciende los tres programas** como en el paso 5, en terminales nuevas abiertas en la carpeta `bunker`, con dos cambios: `BUNKER_DB="dbname=bunker_empresas"` en las terminales 1 y 2, y `export BUNKER_LOGIN=1` **en las tres**.

**3. Abre http://127.0.0.1:19006/mando.html.** Te lleva a la pantalla de entrada. Usa un correo y una clave del archivo. Con `ana@rocanorte.example` ves el Edificio T3; con `pedro@montelar.example`, el Edificio Arrayán.

Para tus propias empresas y personas: `cd api && python sesiones.py` muestra los comandos. Cómo se protege y qué le falta: [api/README.md](../api/README.md#entrar-con-correo-y-clave-y-empresas).

## Opcional: conversar con Alba por voz
Necesita la opción anterior y una cuenta de ElevenLabs, que cobra por minuto. **El audio y las respuestas, con montos, salen a ese servicio:** [detalle](arquitectura.md#qué-sale-del-servidor).

1. Guarda tu llave fuera del repo, en `~/.config/hack/elevenlabs.env`, con permisos 600: `ELEVENLABS_API_KEY=...`
2. Crea el agente una vez, desde la carpeta `bunker`: `python alba/agente_voz.py`. Con `--revisar` muestra lo que enviaría, sin enviarlo.
3. Reinicia la terminal 3. Al entrar aparece «Conversar con Alba».

El micrófono necesita `localhost` o HTTPS.

## Opcional: pedir una llave a cada persona
Es para usar las consultas directas, sin pantalla. Con `BUNKER_LOGIN=1` no rige.

Los permisos se explican en [api/README.md](../api/README.md#permisos). Define `BUNKER_LLAVES` igual en las terminales 1 y 2. **La pantalla no envía la llave:** si las activas, deja de funcionar. Para usar la pantalla con personas identificadas, entra con correo y clave.

## Opcional: probar lo que todavía no está conectado
Estas piezas no aparecen en la pantalla ni cambian la demo. Córrelas en una terminal, desde la carpeta `bunker`, con `source .venv/bin/activate`. Los datos de ejemplo son inventados; los de economía son reales.

**El cobrador** sigue una promesa de pago. Guarda en su propio esquema, así que usa una base aparte:
```bash
createdb bunker_cobrador
(cd agentes && BUNKER_DB="dbname=bunker_cobrador" python cobrador.py ejemplos/cartola --ejemplo --ensayo-desde 2027-01-28)
```
Avisa que un cliente prometió pagar ese día y faltan $22 millones, y recomienda una salida. No envía nada.

**Los cinco agentes separados**, con su supervisor y su orquestador, revisan una obra inventada, muestran los avisos y se apagan. No usan Postgres:
```bash
python backend/levantar.py
```
Encuentran diez avisos y no envían ninguno. Con `--demo` queda encendida la demo principal, y la terminal muestra la dirección para abrirla. Más en [`backend/`](../backend/README.md).

**La proyección económica** lee el Banco Central, así que necesita internet. No guarda nada:
```bash
(cd riesgo && python proyeccion.py)
```

**El lector de contratos** necesita `tesseract` con español, `poppler-utils` y [el modelo conectado](#opcional-conectar-la-inteligencia-artificial). En Debian y Ubuntu: `sudo apt install tesseract-ocr tesseract-ocr-spa poppler-utils`.
```bash
(cd agentes && python contrato.py ejemplos/contrato-ejemplo.pdf)
```
El contrato de ejemplo dice dos plazos distintos a propósito: debe pedir que una persona lo revise.

**La combinación de medidas** busca qué juntar cuando una sola no alcanza o no la aceptan. Usa el edificio de la demo:
```bash
python agentes/combinar.py
```

**El retorno de un piloto** compara el tiempo y los costos antes y después. Necesita un CSV con tus datos, porque no trae uno de ejemplo. Columnas: `periodo`, `segmento`, `precio`, `implementacion`, `minutos_base`, `minutos_piloto`, `valor_hora`, `costo_base`, `costo_real` y `respaldo`. Separa con comas, no con punto y coma, y escribe los montos en pesos, sin puntos ni decimales.
```bash
python scripts/piloto.py mis-datos.csv
```

Límites de cada una: [agentes/](../agentes/README.md) y [datos económicos](fuentes-macro.md). El gestor de riesgo tiene [su propia guía](gestor-de-riesgo.md).

## Correr las pruebas
Usa una base aparte, porque las pruebas escriben en ella. Si falta `BUNKER_DB` o está vacía, las pruebas que requieren Postgres se omiten (`skipped`). Si ya está definida, verifica que apunte a la base de pruebas antes de correrlas.
```bash
createdb bunker_pruebas
export BUNKER_DB="dbname=bunker_pruebas"
for carpeta in api motor agentes modelo riesgo alba scripts casos; do (cd $carpeta && python -m unittest); done
```
Cada carpeta termina en `OK`. No llaman a la inteligencia artificial. Sin `tesseract` y `poppler-utils`, la lectura del contrato escaneado se salta (`skipped`).

**El guion completo de la demo, con cada cifra**, se prueba aparte, desde la carpeta `bunker`. Levanta su propia base y sus servicios, y los borra al terminar:
```bash
pip install playwright
python -m unittest discover -s pruebas
```
Necesita Chrome y los programas `initdb` y `pg_ctl` de PostgreSQL. Si falta algo, esa parte se salta y lo dice (`skipped`). Detalle en [pruebas/](../pruebas/README.md).

## Si algo falla
| Qué ves | Qué hacer |
|---|---|
| `database "..." does not exist` | Falta `createdb`, o definir `BUNKER_DB` en esa terminal |
| `connection refused` o `No such file or directory` al conectar | PostgreSQL está apagado |
| `address already in use` | Otro programa usa el puerto. Ciérralo, o cambia el puerto y dilo en la terminal 3 con `BUNKER_CAJA_URL` y `BUNKER_AGENTES_URL`. Si mueves los agentes, cambia también `BUNKER_AGENTES_URL` en la terminal 1 |
| «No hay conexión con Bunker» en la pantalla | Revisa las terminales 1 y 2 |
| La pantalla no pide clave, o vuelve a pedirla siempre | `BUNKER_LOGIN=1` tiene que estar en las tres terminales |
| «No pude leer el correo en este momento» | No hay modelo conectado. Escribe los días a mano |
| Al cerrar un mes: «el Vigía no confirmó la revisión» | El cierre quedó guardado. Revisa la terminal 2 y `BUNKER_AGENTES_URL` |

**Para usarlo desde otro computador de tu red**, agrega `--host` con la IP del equipo **solo en la terminal 3**. Las otras dos quedan en 127.0.0.1: la pantalla les habla a través de ella. Activa antes el ingreso con clave. Va sin cifrar: no lo publiques en internet.
