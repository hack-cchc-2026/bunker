"""Levanta los servicios en este computador, cada uno en su proceso y con su propia llave.

  python backend/levantar.py              levanta, revisa la obra de ejemplo, muestra el resultado y se apaga
  python backend/levantar.py --quedar     además queda andando; Ctrl+C lo apaga
  python backend/levantar.py --pantalla   revisa las tres obras de ejemplo y queda andando con la vista del gerente
                                          (BUNKER_PANTALLA=dirección:puerto para abrirla en otra parte)
  python backend/levantar.py --demo       como --pantalla, con otra empresa inventada (constructora-piloto): su Edificio T3 parte con pago
                                          a 30 días y se puede hacer llegar el correo de ejemplo. Para volver al inicio, se escribe !clear en el chat de Alba.
                                          Con BUNKER_GUARDAR=carpeta, la conversación, los avisos y el plazo avisado siguen ahí al volver a partir; !clear los borra

Con BUNKER_EMPRESA=constructora-estatal, --demo atiende a la empresa de las cinco obras del Estado.

Escucha solo en 127.0.0.1, en puertos libres, salvo la pantalla si se pide otra dirección. BUNKER_AGENTES_LEEN=1 hace que Contratos cite el documento de cada condición; viene apagado. BUNKER_CORREO=1 deja que el gerente mande por correo un aviso que aprobó (notificaciones/README.md); viene apagado. No tiene ingreso con clave. Las llaves se crean al partir y no se guardan. Los datos son inventados.
Un agente entra cuando existe su app/main.py: no hay que editar este archivo.
"""
import json
import os
import secrets
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "bunker-shared"))
import httpx  # noqa: E402
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402

DEMO, PILOTO, OBRA = "constructora-demo", "constructora-piloto", "edificio"
ESTATAL = "constructora-estatal"  # cinco obras del Estado: monto, plazo y mandante de Mercado Público; lo demás, supuesto (scripts/obras_cargadas.py)
HISTORIA = json.loads((AQUI / "puerta" / "historia-ejemplo.json").read_text(encoding="utf-8"))  # la obra con historia de la demo, en su propia empresa
OPCIONALES = {"biblioteca": "Alba sigue sin mostrar documentos", "historico": "La oficina sigue sin la obra con historia", "economia": "La obra con historia no puede calcular"}


def _reservar(donde=("127.0.0.1", 0)):
    """Un puerto libre, tomado desde ya. Si se soltara antes de partir el servicio, otro programa podría ocuparlo."""
    s = socket.socket()
    if donde[1]:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # volver a partir sin esperar al sistema
    s.bind(donde)
    return s


MEMORIA = {"notificaciones": ("BUNKER_BANDEJA", "bandeja.sqlite"), "asistente": ("BUNKER_CONVERSACION", "conversacion.sqlite"), "datos": ("BUNKER_PLAZOS", "plazos.json")}


def preparar_memoria():
    """{servicio: {variable: ruta}} de lo que sobrevive a un reinicio. Los tres van juntos: si Alba recordara una aprobación que la bandeja olvidó, mentiría."""
    if not (carpeta := os.environ.get("BUNKER_GUARDAR")):
        return {}
    carpeta = Path(carpeta)
    carpeta.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (bandeja := carpeta / MEMORIA["notificaciones"][1]).exists():  # la obra con historia se vuelve a contar entera en cada partida
        with sqlite3.connect(bandeja) as con:
            for tabla in ("avisos", "registro", "obras", "envios"):
                con.execute(f"delete from {tabla} where tenant_id = ?", (HISTORIA["empresa"],))
        con.close()
    return {n: {variable: str(carpeta / archivo)} for n, (variable, archivo) in MEMORIA.items()}


def olvidar():
    if carpeta := os.environ.get("BUNKER_GUARDAR"):
        for _, archivo in MEMORIA.values():
            (Path(carpeta) / archivo).unlink(missing_ok=True)


class Backend:
    """with Backend() as b: b.urls, b.llave(empresa), b.apagar(servicio)"""

    def __init__(self, sin=(), empresas=None, silencio=True, pantalla=("127.0.0.1", 0), demo=False, pronostico=None, reinicia=False):
        catalogo = json.loads((AQUI / "orquestador" / "agentes.json").read_text(encoding="utf-8"))
        self.carpetas = {"datos": "datos", "supervisor": "supervisor", "notificaciones": "notificaciones", "orquestador": "orquestador", "asistente": "asistente", "buzon": "buzon", "puerta": "puerta",
                         "biblioteca": "biblioteca"}
        self.carpetas |= {a["nombre"]: f"agente-{a['nombre']}" for a in catalogo}
        self._temporal = None
        if demo and not pronostico and not {"historico", "economia"} & set(sin):  # se borra al apagar: cada demo parte igual. Sin Drive
            self._temporal = tempfile.TemporaryDirectory(prefix="bunker-demo-", ignore_cleanup_errors=True)
            pronostico = Path(self._temporal.name) / "versiones.sqlite"
        if pronostico:  # ruta del registro. Suma dos servicios para las obras que guardan versiones. Sin esto, todo parte igual que siempre
            self.carpetas |= {"historico": "historico", "economia": "economia"}
            faltan = [v for v in ("BUNKER_DRIVE_LLAVE", "BUNKER_DRIVE_UNIDAD", "BUNKER_DRIVE_CARPETA") if not os.environ.get(v)]
            if 0 < len(faltan) < 3 and not self._temporal:  # `datos` tampoco partiría; aquí se alcanza a leer por qué
                raise RuntimeError(f"Google Drive está configurado a medias. Falta {' y '.join(faltan)}")
        self._versiones = pronostico
        self.carpetas = {n: c for n, c in self.carpetas.items() if n not in sin and (AQUI / c / "app" / "main.py").exists()}
        self._puertos = {n: _reservar(pantalla) if n == "puerta" else _reservar() for n in self.carpetas}
        self.urls = {n: "http://{}:{}".format(*s.getsockname()) for n, s in self._puertos.items()}
        self._servicio = {n: secrets.token_urlsafe(32) for n in self.carpetas}
        empresas = empresas or (PILOTO if demo else DEMO, "constructora-dos")
        if self._temporal and HISTORIA["empresa"] not in empresas:
            empresas = (*empresas, HISTORIA["empresa"])
        self.empresa = empresas[0]  # la que ve la pantalla y la que se usa si no se dice otra
        self._empresa = {e: secrets.token_urlsafe(32) for e in empresas}
        # Con estas llaves `datos` sabe quién llama. Cada uno conoce solo la suya.
        self._hacia_datos = {n: secrets.token_urlsafe(32) for n in self.carpetas if n in ("buzon", "supervisor", "historico") or self.carpetas[n].startswith("agente-")}
        self._lectura = {e: secrets.token_urlsafe(32) for e in empresas}  # de Alba hacia la biblioteca: solo lee documentos de esa empresa
        # Con BUNKER_AGENTES_LEEN=1, Contratos abre los documentos que respaldan sus avisos. Su llave hacia la biblioteca no es la de `datos`.
        self._hacia_biblioteca = {n: secrets.token_urlsafe(32) for n in ("contratos",) if os.environ.get("BUNKER_AGENTES_LEEN") == "1" and {n, "biblioteca"} <= self.carpetas.keys()}
        if self._hacia_biblioteca:
            self._hacia_datos["biblioteca"] = secrets.token_urlsafe(32)  # solo para preguntar de quién es un permiso
        self._persona = {e: secrets.token_urlsafe(32) for e in empresas}  # con la que una persona aprueba una versión. La comprueban el supervisor y `datos`
        self._demo, self._reinicia = demo, demo and reinicia
        self._guardar = preparar_memoria() if self._reinicia else {}
        self._salida = subprocess.DEVNULL if silencio else None
        self._procesos = {}

    def llave(self, empresa=None):
        return self._empresa[empresa or self.empresa]

    def _entorno(self, nombre):
        """De Bunker, cada proceso recibe solo las llaves y direcciones que usa. Un agente no conoce a los otros agentes."""
        e = {k: v for k, v in os.environ.items() if not k.startswith("BUNKER_")}
        e["PYTHONPATH"] = str(AQUI / "bunker-shared")
        e["PYTHONDONTWRITEBYTECODE"] = "1"
        if nombre != "buzon":  # al buzón no lo llama ningún servicio: atiende con la llave de la empresa
            e["BUNKER_LLAVES"] = f"orquestador:{self._servicio[nombre]}"
        almacenamiento = {"asistente":"BUNKER_CONVERSACION", "notificaciones":"BUNKER_BANDEJA"}.get(nombre)
        if almacenamiento and os.environ.get(almacenamiento):
            e[almacenamiento] = os.environ[almacenamiento]
        if nombre == "datos":
            e["BUNKER_LLAVES"] += "".join(f",{n}:{s}" for n, s in self._hacia_datos.items())
        if nombre not in ("datos", "notificaciones", "asistente", "puerta", "biblioteca", "economia"):
            e["BUNKER_DATOS_URL"] = self.urls["datos"]
        if nombre in self._hacia_datos:
            e["BUNKER_DATOS_LLAVE"] = self._hacia_datos[nombre]
        if nombre in ("orquestador", "notificaciones", "asistente", "buzon"):
            e["BUNKER_LLAVES_EMPRESA"] = ",".join(f"{t}:{s}" for t, s in self._empresa.items())
        if nombre in ("asistente", "notificaciones", "buzon"):  # las cuentas propias de cada empresa; apagado por defecto
            e |= {k: os.environ[k] for k in ("BUNKER_CONEXIONES", "BUNKER_CONEXIONES_LLAVE_ARCHIVO") if k in os.environ}
        if nombre == "asistente":
            e |= {"BUNKER_CON_CUENTAS": "1"} if os.environ.get("BUNKER_CUENTAS_LLAVE") else {}
            e |= {k: os.environ[k] for k in ("BUNKER_PRUEBA_MENSAJES",) if k in os.environ}
        if nombre == "puerta":  # con esta llave el sitio público dice de qué empresa registrada es cada pedido
            e |= {k: os.environ[k] for k in ("BUNKER_CUENTAS_LLAVE",) if k in os.environ}
        if nombre == "orquestador":
            for n in self.carpetas:
                if n not in ("orquestador", "asistente", "puerta", "buzon", "biblioteca", "economia"):
                    e[f"BUNKER_{n.upper()}_URL"], e[f"BUNKER_{n.upper()}_LLAVE"] = self.urls[n], self._servicio[n]
        if nombre == "asistente":  # sin llaves de servicio: usa la de la empresa que le pregunta
            e["BUNKER_ORQUESTADOR_URL"], e["BUNKER_NOTIFICACIONES_URL"] = self.urls["orquestador"], self.urls["notificaciones"]
            if "buzon" in self.urls:
                e["BUNKER_BUZON_URL"] = self.urls["buzon"]
            e |= {k: v for k, v in os.environ.items() if k.startswith("BUNKER_LLM_")}
            if self._reinicia and "BUNKER_LLM_URL" not in e:
                e["BUNKER_LLM_URL"] = "http://127.0.0.1:11434/v1"
                e.setdefault("BUNKER_LLM_MODELO", "qwen3.6:27b")
            if "biblioteca" in self.urls:
                e["BUNKER_BIBLIOTECA_URL"] = self.urls["biblioteca"]
                e["BUNKER_BIBLIOTECA_LLAVES"] = ",".join(f"{t}:{s}" for t, s in self._lectura.items())
        if nombre == "biblioteca":  # sin agentes que lean, solo conoce las llaves de lectura, que no sirven en otro servicio
            e["BUNKER_LLAVES_LECTURA"] = ",".join(f"{t}:{s}" for t, s in self._lectura.items())
            del e["BUNKER_LLAVES"]
            if self._hacia_biblioteca:
                e["BUNKER_LLAVES"], e["BUNKER_DATOS_URL"] = ",".join(f"{n}:{s}" for n, s in self._hacia_biblioteca.items()), self.urls["datos"]
        if nombre in self._hacia_biblioteca:
            e["BUNKER_BIBLIOTECA_URL"], e["BUNKER_BIBLIOTECA_LLAVE"] = self.urls["biblioteca"], self._hacia_biblioteca[nombre]
        if nombre == "buzon":
            e["BUNKER_ORQUESTADOR_URL"] = self.urls["orquestador"]
        if nombre == "puerta":  # atiende a una sola empresa: la de ejemplo
            e |= {k: v for k, v in os.environ.items() if k.startswith("BUNKER_LLM_")}  # lee los textos de los planos que suben
            e["BUNKER_ASISTENTE_URL"], e["BUNKER_NOTIFICACIONES_URL"], e["BUNKER_LLAVE_EMPRESA"] = self.urls["asistente"], self.urls["notificaciones"], self.llave()
            e["BUNKER_PUERTA_NOMBRES"] = urlsplit(self.urls["puerta"]).hostname
            e["BUNKER_ORQUESTADOR_URL"] = self.urls["orquestador"]  # solo para leer el registro de eventos
            e["BUNKER_BUZON_URL"], e["BUNKER_DEMO"] = self.urls["buzon"], "1" if self._demo else "0"
            e |= {k: os.environ[k] for k in ("BUNKER_ENTRANTE_LLAVE",) if k in os.environ}  # los correos reales que le llegan a Alba; apagado por defecto
            if self.empresa == ESTATAL:
                e["BUNKER_ESTATAL"] = "1"
            if self._reinicia:  # a quién avisarle que la demo parte de nuevo
                e["BUNKER_REINICIO"] = str(os.getpid())
            if self._temporal:  # solo sirve para la empresa de ejemplo. La llave de la persona no llega aquí
                e["BUNKER_LLAVE_HISTORIA"] = self.llave(HISTORIA["empresa"])
        if self._versiones:
            if nombre == "datos":
                e["BUNKER_VERSIONES"] = str(self._versiones)
                e |= {k: v for k, v in os.environ.items() if k.startswith("BUNKER_DRIVE_") and not self._temporal}  # solo `datos` sabe dónde está la llave de Drive
            if nombre == "economia":  # fuente externa: la lee solo el supervisor, y no conoce a nadie
                e["BUNKER_LLAVES"] = f"supervisor:{self._servicio['economia']}"
            if nombre in ("supervisor", "datos"):
                e["BUNKER_LLAVES_PERSONA"] = ",".join(f"{t}:{s}" for t, s in self._persona.items())
            if nombre == "supervisor":
                e["BUNKER_ECONOMIA_URL"], e["BUNKER_ECONOMIA_LLAVE"] = self.urls["economia"], self._servicio["economia"]
                e["BUNKER_DATOS_VIGENTES_DIAS"] = "36500"
        if nombre == "notificaciones":  # el único que puede mandar un correo. Lee la llave del archivo: aquí va la ruta, no la llave
            e |= {k: os.environ[k] for k in ("BUNKER_CORREO", "BUNKER_CORREO_LLAVE_ARCHIVO", "BUNKER_CORREO_DESTINOS") if k in os.environ}
            e["BUNKER_DATOS_INVENTADOS"] = "1"
        e |= self._guardar.get(nombre, {})
        if self._reinicia and nombre in ("puerta", "asistente"):
            e["BUNKER_MERCADO"] = "1"  # solo la demo de verdad lee dólar, cobre y tasa: las pruebas no salen a internet
        if nombre in ("notificaciones", "asistente"):
            e["BUNKER_DATOS_VIGENTES_DIAS"] = "36500"  # los ejemplos tienen una fecha fija: no envejecen
        return e

    def __enter__(self):
        try:
            for n, carpeta in self.carpetas.items():
                puerto = self._puertos[n]
                self._procesos[n] = subprocess.Popen(
                    [sys.executable, "-m", "uvicorn", "app.main:app", "--fd", str(puerto.fileno()), "--log-level", "warning"],
                    cwd=AQUI / carpeta, env=self._entorno(n), stdout=self._salida, stderr=self._salida, pass_fds=[puerto.fileno()])
                puerto.close()  # desde aquí es solo del servicio
            for n in self.carpetas:
                try:
                    self._esperar(n)
                except RuntimeError as falla:
                    if n not in OPCIONALES or (n != "biblioteca" and not self._temporal):
                        raise
                    print(f"Ojo: {falla}. {OPCIONALES[n]}.", file=sys.stderr)
            if self._temporal:
                try:
                    self._contar_el_pasado()
                except (FallaVecino, httpx.HTTPError, TypeError) as falla:
                    print(f"Ojo: {falla}. {OPCIONALES['historico']} completa.", file=sys.stderr)
        except BaseException:
            self.__exit__()
            raise
        return self

    def _contar_el_pasado(self):
        """Las versiones pasadas de la obra de ejemplo, por el ciclo de verdad. Su aprobación es parte de los datos inventados: no es una decisión de nadie."""
        empresa, obra = HISTORIA["empresa"], HISTORIA["obra_id"]
        for p in HISTORIA["pasadas"]:
            c = self.pronostico("POST", "/documentos", empresa, cuerpo={"obra_id": obra, "documentos": p["documentos"]})["ciclo"]
            if c["por_revisar"]:
                self.decidir_version(obra, c["por_revisar"]["id"], "aprobar", p["aprueba"]["cargo"], p["aprueba"]["motivo"], empresa=empresa)

    def _esperar(self, nombre, segundos=30):
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            if self._procesos[nombre].poll() is not None:
                raise RuntimeError(f"{nombre} no partió. Pruébalo con --ver para leer su error")
            try:
                if llamar("GET", self.urls[nombre] + "/health", nombre, espera=1)["estado"] == "ok":
                    return
            except FallaVecino:
                time.sleep(0.1)
        raise RuntimeError(f"{nombre} no respondió en {segundos} segundos")

    def apagar(self, nombre):
        p = self._procesos[nombre]
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()

    def __exit__(self, *_):
        for n in self._procesos:
            self.apagar(n)
        if self._temporal:
            self._temporal.cleanup()

    def revisar(self, empresa=None, obra=OBRA, **mas):
        return llamar("POST", self.urls["orquestador"] + "/v1/revisar", "orquestador", cuerpo={"obra_id": obra, **mas}, llave=self.llave(empresa), espera=60)

    def pronostico(self, metodo, ruta="", empresa=None, **mas):
        """Las rutas de las obras versionadas, en el orquestador."""
        return llamar(metodo, self.urls["orquestador"] + "/v1/pronostico" + ruta, "orquestador", llave=self.llave(empresa), espera=90, **mas)

    def primera_version(self, obra, documentos, cargo="Gerente general"):
        """Entran los documentos del inicio y una persona aprueba la primera versión. Devuelve el ciclo que sigue."""
        c = self.pronostico("POST", "/documentos", cuerpo={"obra_id": obra, "documentos": documentos})["ciclo"]
        return self.decidir_version(obra, c["por_revisar"]["id"], "aprobar", cargo, "Programa, contrato y umbrales revisados")["ciclo"]

    def decidir_version(self, obra, version_id, decision, cargo, motivo="", persona=None, empresa=None):
        """Como una persona, con su propia llave."""
        r = httpx.post(self.urls["orquestador"] + "/v1/pronostico/decision", json={"obra_id": obra, "version_id": version_id, "decision": decision, "cargo": cargo, "motivo": motivo}, timeout=90, trust_env=False,
                       headers={"X-Bunker-Llave": self.llave(empresa), "X-Bunker-Persona": persona or self._persona[empresa or self.empresa]})
        if r.status_code >= 400:
            raise FallaVecino("orquestador", f"respondió {r.status_code}", r.status_code, r.json().get("detail"))
        return r.json()

    def avisos(self, empresa=None):
        return llamar("GET", self.urls["notificaciones"] + "/v1/avisos", "notificaciones", llave=self.llave(empresa))

    def conversacion(self, empresa=None):
        return llamar("GET", self.urls["asistente"] + "/v1/conversacion", "asistente", llave=self.llave(empresa), espera=30)["mensajes"]

    def decir(self, texto, empresa=None):
        return llamar("POST", self.urls["asistente"] + "/v1/mensajes", "asistente", llave=self.llave(empresa), cuerpo={"texto": texto}, espera=60)

    def correo(self, texto, empresa=None, obra=OBRA, asunto="Pagos", de="Inmobiliaria"):
        return llamar("POST", self.urls["buzon"] + "/v1/correos", "buzon", llave=self.llave(empresa), espera=90,
                      cuerpo={"obra_id": obra, "de": de, "asunto": asunto, "texto": texto})

    def correos(self, empresa=None):
        return llamar("GET", self.urls["buzon"] + "/v1/correos", "buzon", llave=self.llave(empresa))

    def semaforo(self, empresa=None):
        return llamar("GET", self.urls["notificaciones"] + "/v1/semaforo", "notificaciones", llave=self.llave(empresa))

    def escalar(self, ahora, empresa=None):
        """Como si fuera esa hora: sirve para mostrar el escalamiento sin esperar."""
        return llamar("POST", self.urls["notificaciones"] + "/v1/avisos/escalar", "notificaciones", llave=self._servicio["notificaciones"],
                      cuerpo={"tenant_id": empresa or self.empresa, "ahora": ahora.isoformat()})["escalados"]


OBRAS_PANTALLA = (OBRA, "edificio-norte", "mall-poniente")


def intervalo_revision(demo=False):
    por_defecto = "300" if os.environ.get("BUNKER_EMPRESA") == ESTATAL else "60"
    segundos = int(os.environ.get("BUNKER_REVISION_SEGUNDOS", por_defecto if demo else "0"))
    if segundos != 0 and not 60 <= segundos <= 86400:
        raise ValueError("BUNKER_REVISION_SEGUNDOS debe ser 0 o entre 60 y 86400")
    return segundos


def revisar_cartera(backend, obras=OBRAS_PANTALLA):
    # El orquestador actualiza los avisos y escala vencimientos con la hora real.
    for obra in obras:
        try:
            r = backend.revisar(obra=obra, disparador="diario")
        except FallaVecino as error:
            print(f"Revisión fallida en {obra}: {error}. Se reintentará en el próximo ciclo.", file=sys.stderr, flush=True)
            continue
        pendientes = len(r["sin_revisar"]) + len(r["sin_conectar"])
        pendientes += sum(a["estado"] == "no_entregado" for a in r["avisos"])
        print(f"Revisión de {obra}: {pendientes} pendientes, {len(r['escalados'])} escalados", flush=True)

    # Procesar la bandeja una vez por ciclo, incluso con el navegador cerrado.
    try:
        backend.conversacion()
    except FallaVecino as error:
        print(f"Alba no pudo revisar la bandeja: {error}. Se reintentará.", file=sys.stderr, flush=True)


def quedar(backend=None, intervalo=0, obras=OBRAS_PANTALLA):
    try:
        while True:
            time.sleep(intervalo or 3600)
            if intervalo:
                revisar_cartera(backend, obras)
    except KeyboardInterrupt:
        pass


class Reinicio(BaseException):
    """Alguien escribió !clear en la demo: se apaga todo, se borra lo temporal y parte de nuevo."""


def reiniciar(*_):
    signal.signal(signal.SIGHUP, signal.SIG_IGN)  # pedirlo dos veces reinicia una sola
    raise Reinicio


def con_pantalla(demo=False):
    intervalo = intervalo_revision(demo)
    direccion, _, puerto = os.environ.get("BUNKER_PANTALLA", "127.0.0.1:0").rpartition(":")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # al detenerlo, apaga también los servicios
    if demo:
        signal.signal(signal.SIGHUP, reiniciar)
    estatal = demo and os.environ.get("BUNKER_EMPRESA") == ESTATAL
    obras = sorted(x.name for x in (AQUI / "datos" / "ejemplos" / ESTATAL).iterdir() if x.is_dir()) if estatal else OBRAS_PANTALLA
    with Backend(pantalla=(direccion, int(puerto)), demo=demo, reinicia=demo, empresas=(ESTATAL, "constructora-dos") if estatal else None) as b:
        if intervalo:
            revisar_cartera(b, obras)
        else:
            for obra in obras:
                b.revisar(obra=obra)
        if not demo and not intervalo:  # en la demo no se simulan horas: lo grave recién llega con el correo
            b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))
        print(f"Vista del gerente: {b.urls['puerta']}/home", flush=True)
        quedar(b, intervalo, obras)


def main():
    if "--pantalla" in sys.argv or "--demo" in sys.argv:
        try:
            return con_pantalla(demo="--demo" in sys.argv)
        except Reinicio:
            olvidar()
            os.execv(sys.executable, [sys.executable, "-B", *sys.argv])
    with Backend(silencio="--ver" not in sys.argv) as b:
        r = b.revisar()
        print("Obra inventada. Agentes:", ", ".join(f"{k} {v}" for k, v in r["agentes"].items()))
        if r["sin_conectar"]:
            print("Todavía sin construir:", ", ".join(r["sin_conectar"]))
        for a in b.avisos():
            print(f"\n[{a['severidad']}] {a['titulo']}\n  Para: {a['para']} · {a['plazo']} · {a['estado']} · sin enviar\n  {a['texto']}" + "".join(f"\n  {n}: {a[c]}" for n, c in (("Por qué te llega", "motivo"), ("Respaldo", "respaldo")) if a[c]))
        cuando = datetime.now(timezone.utc) + timedelta(hours=5)
        b.escalar(cuando)
        print("\nComo si hubieran pasado 5 horas sin decidir, sube al gerente general (sin enviar):")
        for a in b.avisos():
            if a["escalado_a"]:
                print(f"  - {a['titulo']} (le tocaba a: {a['para']})")
        for obra in ("edificio-norte", "mall-poniente"):
            b.revisar(obra=obra)
        print("\nSemáforo del gerente general:")
        for o in b.semaforo():
            print(f"  {o['color']:<11} {o['nombre']}: {o['razon']}")
        print("\nConversación con el gerente:")
        print("  Alba:", b.conversacion()[-1]["texto"])
        for frase in ("¿Hago factoring o pongo caja propia?", "¿Y si el banco me cobra 2 %?", "¿Y si me pagan a 60 días?", "¿Qué dice la Cámara?"):
            print(f"  Gerente: {frase}\n  Alba: {b.decir(frase)['texto']}")
        if "--quedar" in sys.argv:
            print("\nServicios:", json.dumps(b.urls, indent=2), "\nLlave de la empresa de ejemplo (dura hasta apagar):", b.llave())
            quedar()


if __name__ == "__main__":
    main()
