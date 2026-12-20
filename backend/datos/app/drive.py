"""Cliente mínimo de Google Drive: listar, leer y subir un archivo nuevo. No sabe borrar, mover, editar ni compartir.

Solo trabaja en una unidad y dentro de una carpeta base:
  BUNKER_DRIVE_LLAVE    ruta al archivo de la cuenta de servicio. Nunca se copia ni se muestra
  BUNKER_DRIVE_UNIDAD   id de la unidad compartida
  BUNKER_DRIVE_CARPETA  id de la carpeta base. Adentro: <empresa>/<obra>/entrada, con o sin carpetas por tema, y <empresa>/<obra>/originales
  BUNKER_DRIVE_MAX_MB   tamaño máximo de un archivo (10)

Lee con un permiso de solo lectura. Escribe con otro, `drive.file`, que solo alcanza los archivos que creó Bunker: ni por error toca los de una persona.
"""
import json
import os
import re
import threading
import time
import uuid

import httpx

from .almacen import MAXIMO, AlmacenCaido, MuyGrande

API, SUBIR = "https://www.googleapis.com/drive/v3/files", "https://www.googleapis.com/upload/drive/v3/files"
PERMISOS = {"leer": "https://www.googleapis.com/auth/drive.readonly", "escribir": "https://www.googleapis.com/auth/drive.file"}
CAMPOS = "id,name,mimeType,size,sha256Checksum,modifiedTime,trashed,parents,driveId"
ID = re.compile(r"[A-Za-z0-9_-]{5,120}")
ESPERA = httpx.Timeout(10, connect=5)  # segundos por pedido
TOPE_BAJADA = 60  # segundos en total para bajar un archivo, aunque siga goteando
NO_RESPONDE = "Google Drive no responde"


class Credenciales:
    """Pide los permisos cortos a Google con google-auth, sobre httpx."""

    def __init__(self, llave, web):
        from google.oauth2 import service_account  # solo hace falta si se usa Drive
        self._web, self._candado = web, threading.Lock()
        try:
            self._de = {k: service_account.Credentials.from_service_account_file(llave, scopes=[p]) for k, p in PERMISOS.items()}
        except (OSError, ValueError, TypeError, AttributeError, LookupError):  # también si el archivo es un JSON con otra forma
            raise AlmacenCaido("No se pudo leer la llave de Google Drive") from None  # sin la ruta ni el contenido

    def _transporte(self, url, method="GET", body=None, headers=None, timeout=None, **_):
        from google.auth import exceptions, transport
        try:
            r = self._web.request(method, url, content=body, headers=headers)
        except httpx.HTTPError:
            raise exceptions.TransportError("sin conexión") from None

        class Respuesta(transport.Response):
            status, headers, data = r.status_code, r.headers, r.content
        return Respuesta()

    def __call__(self, uso):
        from google.auth.exceptions import GoogleAuthError
        c = self._de[uso]
        with self._candado:
            if not c.valid:
                try:
                    c.refresh(self._transporte)
                except GoogleAuthError:
                    raise AlmacenCaido("Google no aceptó la llave o no responde") from None
            return c.token


class Drive:
    CARPETA = "application/vnd.google-apps.folder"

    def __init__(self, unidad, base, credenciales, web, maximo=MAXIMO):
        if not ID.fullmatch(unidad or "") or not ID.fullmatch(base or ""):
            raise AlmacenCaido("Falta decir qué unidad y qué carpeta de Google Drive se usan")
        self._unidad, self._base, self._credenciales, self._web, self.maximo = unidad, base, credenciales, web, maximo
        self._carpetas, self._candado = {}, threading.RLock()

    def _pedir(self, metodo, url, uso="leer", reintentos=1, **mas):
        """None si no existe. Solo se repite lo que lee: repetir una subida podría dejar dos archivos."""
        cabeceras = {"Authorization": f"Bearer {self._credenciales(uso)}", **mas.pop("headers", {})}
        for intento in range(reintentos + 1):
            try:
                r = self._web.request(metodo, url, headers=cabeceras, **mas)
            except httpx.HTTPError:
                r = None
            if r is not None and r.status_code == 404:
                return None
            if r is not None and r.status_code < 400:
                try:
                    return r.json()
                except ValueError:
                    raise AlmacenCaido("Google Drive respondió algo que no se entiende") from None
            if r is not None and r.status_code not in (429, 500, 502, 503, 504):
                raise AlmacenCaido(f"Google Drive rechazó el pedido ({r.status_code})")
            if intento < reintentos:
                time.sleep(0.3)
        raise AlmacenCaido(NO_RESPONDE)

    def es_de(self, f, carpeta):
        """Está en nuestra unidad y directamente en esa carpeta. Se mira siempre, aunque la consulta ya venga limitada."""
        return bool(f and carpeta) and f.get("driveId") == self._unidad and carpeta in f.get("parents", ())

    def _buscar(self, carpeta, filtro=""):
        encontrados, pagina = [], None
        while True:
            r = self._pedir("GET", API, params={"corpora": "drive", "driveId": self._unidad, "includeItemsFromAllDrives": "true", "supportsAllDrives": "true", "pageSize": 100, "orderBy": "createdTime",
                                                "q": f"'{carpeta}' in parents and trashed = false{filtro}", "fields": f"nextPageToken,files({CAMPOS})", **({"pageToken": pagina} if pagina else {})}) or {}
            encontrados += [f for f in r.get("files", []) if self.es_de(f, carpeta)]
            pagina = r.get("nextPageToken")
            if not pagina:
                return encontrados

    def listar(self, carpeta):
        return self._buscar(carpeta)

    def con_huella(self, carpeta, huella):
        return self._buscar(carpeta, f" and appProperties has {{ key='huella' and value='{huella}' }}") if carpeta else []

    def archivo(self, id):
        return self._pedir("GET", f"{API}/{id}", params={"supportsAllDrives": "true", "fields": CAMPOS}) if ID.fullmatch(id) else None

    def carpeta(self, *ruta, crear=False):
        """El id de una carpeta dentro de la base, o None. `ruta` son nombres simples: empresa, obra y entrada u originales."""
        with self._candado:
            if ruta in self._carpetas:
                return self._carpetas[ruta]
            if not ruta:
                base = self.archivo(self._base)
                if not base or base.get("driveId") != self._unidad or base["mimeType"] != self.CARPETA or base.get("trashed"):
                    raise AlmacenCaido("La carpeta base no está en la unidad configurada")
                id = base["id"]
            else:
                *padre, nombre = ruta
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", nombre):
                    raise ValueError("Nombre de carpeta no permitido")
                if (dentro := self.carpeta(*padre, crear=crear)) is None:
                    return None
                hay = self._buscar(dentro, f" and name = '{nombre}' and mimeType = '{self.CARPETA}'")
                if not hay and not crear:
                    return None
                id = hay[0]["id"] if hay else self._crear({"name": nombre, "parents": [dentro], "mimeType": self.CARPETA})["id"]
            self._carpetas[ruta] = id
            return id

    def _crear(self, metadatos):
        r = self._pedir("POST", API, "escribir", reintentos=0, params={"supportsAllDrives": "true", "fields": CAMPOS}, json=metadatos)
        if r is None:
            raise AlmacenCaido("Google Drive no encontró la carpeta donde guardar")
        return r

    def subir(self, carpeta, nombre, contenido, marcas=None):
        """Siempre un archivo nuevo."""
        if len(contenido) > self.maximo:
            raise MuyGrande("El archivo es demasiado grande")
        corte = uuid.uuid4().hex
        meta = json.dumps({"name": nombre, "parents": [carpeta], "appProperties": marcas or {}}, ensure_ascii=False).encode()
        cuerpo = b"".join((f"--{corte}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode(), meta, f"\r\n--{corte}\r\nContent-Type: application/octet-stream\r\n\r\n".encode(), contenido, f"\r\n--{corte}--".encode()))
        r = self._pedir("POST", SUBIR, "escribir", reintentos=0, params={"uploadType": "multipart", "supportsAllDrives": "true", "fields": CAMPOS}, content=cuerpo,
                        headers={"Content-Type": f"multipart/related; boundary={corte}"})
        if r is None:
            raise AlmacenCaido("Google Drive no encontró la carpeta donde guardar")
        return r

    def bajar(self, id):
        """Corta si pasa el tamaño o el tiempo, aunque Drive diga otra cosa."""
        partes, total, fin = [], 0, time.monotonic() + TOPE_BAJADA
        try:
            with self._web.stream("GET", f"{API}/{id}", params={"alt": "media", "supportsAllDrives": "true"}, headers={"Authorization": f"Bearer {self._credenciales('leer')}"}) as r:
                if r.status_code >= 400:
                    raise AlmacenCaido(f"Google Drive no entregó el archivo ({r.status_code})")
                for parte in r.iter_bytes():
                    total += len(parte)
                    if total > self.maximo:
                        raise MuyGrande("El archivo es demasiado grande")
                    if time.monotonic() > fin:
                        raise AlmacenCaido("Google Drive demoró demasiado en entregar el archivo")
                    partes.append(parte)
        except httpx.HTTPError:
            raise AlmacenCaido(NO_RESPONDE) from None
        return b"".join(partes)


def revisar_entorno():
    """True si Drive está configurado y False si no. A medias no se enciende: guardar en la carpeta local sin avisar sería peor."""
    faltan = [v for v in ("BUNKER_DRIVE_LLAVE", "BUNKER_DRIVE_UNIDAD", "BUNKER_DRIVE_CARPETA") if not os.environ.get(v)]
    if 0 < len(faltan) < 3:
        raise RuntimeError(f"Google Drive está configurado a medias. Falta {' y '.join(faltan)}")
    return not faltan


def desde_entorno():
    """None si no está configurado: entonces se usa la carpeta local."""
    if not revisar_entorno():
        return None
    llave = os.environ["BUNKER_DRIVE_LLAVE"]
    web = httpx.Client(timeout=ESPERA, trust_env=False)
    return Drive(os.environ.get("BUNKER_DRIVE_UNIDAD"), os.environ.get("BUNKER_DRIVE_CARPETA"), Credenciales(llave, web), web, round(float(os.environ.get("BUNKER_DRIVE_MAX_MB", 10)) * 1024 * 1024))
