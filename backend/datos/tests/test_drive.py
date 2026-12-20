"""Google Drive de mentira: responde lo mismo que el real a los pedidos que hace Bunker, sin red ni llaves."""
import json
import re
import tempfile
import unittest
from unittest.mock import patch

import httpx
from app import drive, main
from app.almacen import AlmacenCaido, AlmacenDrive, ContenidoMalo, EntradaDrive, MuyGrande, huella_de
from app.drive import API, SUBIR, Drive
from app.pronostico import conectar
from fastapi import FastAPI
from tests.test_versiones import EMPRESA, LLAVES, OBRA, ConRegistro, nueva

UNIDAD, OTRA, BASE = "unidad-nuestra", "unidad-ajena", "carpeta-base"
NATIVO = "application/vnd.google-apps."


class DriveFalso:
    def __init__(self):
        self.archivos, self.pedidos, self.caido = {}, [], False
        self.poner("Bunker: documentos de ejemplo", UNIDAD, id=BASE, mimeType=Drive.CARPETA)

    def poner(self, nombre, carpeta, contenido=None, id=None, unidad=UNIDAD, **mas):
        id = id or f"archivo-{len(self.archivos)}"
        self.archivos[id] = {"id": id, "name": nombre, "mimeType": "application/octet-stream", "parents": [carpeta], "driveId": unidad, "trashed": False, "modifiedTime": "2026-12-19T10:00:00Z", "appProperties": {}, "contenido": contenido, **mas}
        return id

    def ver(self, f):
        r = {k: v for k, v in f.items() if k not in ("contenido", "appProperties")}
        return r | ({"sha256Checksum": huella_de(f["contenido"]), "size": str(len(f["contenido"]))} if f["contenido"] is not None else {})

    def __call__(self, r):
        self.pedidos.append(r)
        if self.caido:
            raise httpx.ConnectTimeout("sin red")
        url, p = str(r.url).split("?")[0], dict(r.url.params)
        if r.method == "POST" and url == SUBIR:
            meta, contenido = re.search(rb"\r\n\r\n(\{.*?\})\r\n--.*?\r\n\r\n(.*)\r\n--[0-9a-f]{32}--$", r.content, re.S).groups()
            meta = json.loads(meta)
            return httpx.Response(200, json=self.ver(self.archivos[self.poner(meta["name"], meta["parents"][0], contenido, appProperties=meta["appProperties"])]))
        if r.method == "POST":
            meta = json.loads(r.content)
            return httpx.Response(200, json=self.ver(self.archivos[self.poner(meta["name"], meta["parents"][0], mimeType=meta["mimeType"])]))
        if url == API:
            return httpx.Response(200, json={"files": [self.ver(f) for f in self.archivos.values() if self.calza(f, p["q"])]})
        f = self.archivos.get(url.rsplit("/", 1)[1])
        if f is None:
            return httpx.Response(404, json={})
        return httpx.Response(200, content=f["contenido"]) if p.get("alt") == "media" else httpx.Response(200, json=self.ver(f))

    @staticmethod
    def calza(f, q):
        pide = lambda patron: (m := re.search(patron, q)) and m[1]
        return (pide(r"'([^']+)' in parents") in f["parents"] and not f["trashed"] and pide(r"name = '([^']+)'") in (None, f["name"]) and pide(r"mimeType = '([^']+)'") in (None, f["mimeType"])
                and pide(r"key='huella' and value='([^']+)'") in (None, f["appProperties"].get("huella")))


class ConDrive(unittest.TestCase):
    def setUp(self):
        self.falso = DriveFalso()
        self.enterContext(patch.object(drive.time, "sleep"))
        self.web = httpx.Client(transport=httpx.MockTransport(self.falso))
        self.drive = Drive(UNIDAD, BASE, lambda uso: f"permiso-{uso}", self.web, maximo=1000)
        self.almacen, self.entrada = AlmacenDrive(self.drive, "empresa", "obra"), EntradaDrive(self.drive, "empresa", "obra")

    def carpeta(self, nombre):
        return self.drive.carpeta("empresa", "obra", nombre, crear=True)

    def uno(self, contenido=b"hola"):
        h = self.almacen.guardar(contenido, "Contrato.pdf")
        return h, self.almacen.donde(h), self.almacen.donde(h).removeprefix("drive:")


class Originales(ConDrive):
    def test_guardar_y_leer_por_huella(self):
        h, donde, id = self.uno()
        self.assertEqual((h, self.almacen.leer(h, donde), self.almacen.leer(h), self.falso.archivos[id]["name"]), (huella_de(b"hola"), b"hola", b"hola", "Contrato.pdf"))

    def test_repetir_no_sube_dos_veces(self):
        _, donde, _ = self.uno()
        self.assertEqual(self.uno()[1], donde)
        self.assertEqual(sum(str(r.url).startswith(SUBIR) for r in self.falso.pedidos), 1)

    def test_si_alguien_cambio_el_archivo_se_rechaza(self):
        h, donde, id = self.uno()
        self.falso.archivos[id]["contenido"] = b"otra cosa"
        for hacer in (self.almacen.leer, self.almacen.comprobar):
            with self.assertRaisesRegex(ContenidoMalo, "cambió después de registrarlo en Google Drive"):
                hacer(h, donde)
        # Guardar de nuevo el bueno no toca el cambiado: crea otro
        nuevo = self.uno()[2]
        self.assertNotEqual(nuevo, id)
        self.assertEqual((self.falso.archivos[id]["contenido"], self.falso.archivos[nuevo]["contenido"]), (b"otra cosa", b"hola"))

    def test_si_google_no_da_la_huella_se_calcula_aqui(self):
        h, donde, id = self.uno()
        ver = self.falso.ver
        with patch.object(self.falso, "ver", lambda f: {k: v for k, v in ver(f).items() if k != "sha256Checksum"}):
            self.almacen.comprobar(h, donde)
            self.falso.archivos[id]["contenido"] = b"x"
            with self.assertRaises(ContenidoMalo):
                self.almacen.comprobar(h, donde)

    def test_borrado_o_en_la_papelera(self):
        h, donde, id = self.uno()
        self.falso.archivos[id]["trashed"] = True
        with self.assertRaisesRegex(ContenidoMalo, "ya no está"):
            self.almacen.comprobar(h, donde)
        del self.falso.archivos[id]
        with self.assertRaisesRegex(ContenidoMalo, "ya no está"):
            self.almacen.comprobar(h, donde)

    def test_un_archivo_de_otra_carpeta_u_otra_unidad_no_sirve(self):
        self.carpeta("originales")
        for caso, id in {"otra carpeta": self.falso.poner("x", "carpeta-ajena", b"hola"), "otra obra": self.falso.poner("x", self.drive.carpeta("empresa", "otra", "originales", crear=True), b"hola"),
                         "otra unidad": self.falso.poner("x", self.carpeta("originales"), b"hola", unidad=OTRA)}.items():
            with self.subTest(caso), self.assertRaisesRegex(ContenidoMalo, "no está en la carpeta de esta obra"):
                self.almacen.leer(huella_de(b"hola"), f"drive:{id}")

    def test_caido(self):
        h, donde, _ = self.uno()
        self.falso.caido, antes = True, len(self.falso.pedidos)
        with self.assertRaisesRegex(AlmacenCaido, "Google Drive no responde"):
            self.almacen.comprobar(h, donde)
        self.assertEqual(len(self.falso.pedidos) - antes, 2)  # leer se intenta dos veces
        with self.assertRaises(AlmacenCaido):
            self.drive.subir("x", "x", b"x")
        self.assertEqual(len(self.falso.pedidos) - antes, 3)  # subir, una: repetir podría dejar dos archivos

    def test_limite_de_tamano(self):
        with self.assertRaises(MuyGrande):
            self.almacen.guardar(b"x" * 1001)
        id = self.falso.poner("grande", self.carpeta("entrada"), b"x" * 1001)
        self.assertEqual(self.entrada.listar()[0]["problema"], "es demasiado grande")
        with self.assertRaises(MuyGrande):  # aunque la ficha de Drive dijera otro tamaño, se corta al bajar
            self.entrada.traer(id)


class Entrada(ConDrive):
    def test_no_sigue_accesos_directos_ni_documentos_de_google(self):
        for tipo in ("shortcut", "document"):
            self.falso.poner(tipo, self.carpeta("entrada"), mimeType=NATIVO + tipo)
        self.assertEqual({a["problema"] for a in self.entrada.listar()}, {"es un documento de Google o un acceso directo, no un archivo"})

    def test_si_drive_devuelve_algo_ajeno_se_descarta(self):
        carpeta = self.carpeta("entrada")
        self.falso.poner("ajeno", carpeta, b"x", unidad=OTRA)
        fuera = self.falso.poner("fuera", "carpeta-ajena", b"x")
        self.assertEqual(self.entrada.listar(), [])
        with self.assertRaises(LookupError):
            self.entrada.traer(fuera)

    def test_sin_carpeta_de_entrada_no_hay_nada_y_no_se_crea(self):
        self.assertEqual(self.entrada.listar(), [])
        self.assertEqual({r.method for r in self.falso.pedidos}, {"GET"})


class Limites(ConDrive):
    def test_toda_consulta_va_limitada_y_nada_se_borra_ni_se_edita(self):
        self.uno()
        self.falso.poner("a.json", self.carpeta("entrada"), b"{}")
        [self.entrada.traer(a["id"]) for a in self.entrada.listar()]
        for r in self.falso.pedidos:
            self.assertIn(r.method, ("GET", "POST"))
            self.assertEqual(r.headers["authorization"], "Bearer permiso-leer" if r.method == "GET" else "Bearer permiso-escribir")
            if r.method == "GET" and str(r.url).split("?")[0] == API:
                self.assertEqual((r.url.params["corpora"], r.url.params["driveId"]), ("drive", UNIDAD))
                self.assertRegex(r.url.params["q"], r"^'[^']+' in parents and trashed = false")

    def test_la_base_tiene_que_estar_en_la_unidad(self):
        self.falso.archivos[BASE]["driveId"] = OTRA
        with self.assertRaisesRegex(AlmacenCaido, "no está en la unidad"):
            self.almacen.guardar(b"x")
        self.assertEqual({r.method for r in self.falso.pedidos}, {"GET"})

    def test_un_nombre_raro_no_llega_a_la_consulta(self):
        with self.assertRaises(ValueError):
            self.drive.carpeta("x' or name != '", crear=True)

    def test_una_llave_mala_no_muestra_la_ruta(self):
        with self.assertRaises(AlmacenCaido) as e:
            drive.Credenciales("/no/existe/secreta.json", self.web)
        self.assertNotIn("secreta", str(e.exception))


class Configuracion(unittest.TestCase):
    TODO = {"BUNKER_DRIVE_LLAVE": "/x.json", "BUNKER_DRIVE_UNIDAD": UNIDAD, "BUNKER_DRIVE_CARPETA": BASE}

    def test_una_llave_con_otra_forma_da_un_error_claro_y_no_se_muestra(self):
        for contenido in ('["secreto-inventado"]', '"secreto-inventado"', "7", "null", '{"private_key": ["secreto-inventado"], "client_email": "x", "token_uri": "x"}', "secreto-inventado"):
            with self.subTest(contenido), tempfile.NamedTemporaryFile("w", suffix=".json") as f:
                f.write(contenido)
                f.flush()
                with self.assertRaisesRegex(AlmacenCaido, "No se pudo leer la llave") as e:
                    drive.Credenciales(f.name, None)
                self.assertNotIn("secreto", str(e.exception))

    def test_a_medias_no_enciende_y_dice_que_falta(self):
        for falta in self.TODO:
            with self.subTest(falta), patch.dict("os.environ", {k: v for k, v in self.TODO.items() if k != falta}), self.assertRaisesRegex(RuntimeError, f"Falta {falta}$"):
                conectar(FastAPI(), None, None)

    def test_sin_nada_o_con_todo_parte(self):
        for entorno in ({}, self.TODO):
            with patch.dict("os.environ", entorno):
                conectar(FastAPI(), None, None)


class PorLaApi(ConRegistro):
    """El servicio `datos` con Drive puesto: qué ve cada uno cuando algo falla."""

    def setUp(self):
        super().setUp()
        self.falso = DriveFalso()
        self.enterContext(patch.object(drive.time, "sleep"))
        d = Drive(UNIDAD, BASE, lambda uso: "p", httpx.Client(transport=httpx.MockTransport(self.falso)))
        self.enterContext(patch.object(main.registro, "drive", d))
        self.id = self.falso.poner("Gantt.json", d.carpeta(EMPRESA, OBRA, "entrada", crear=True), b"{}")

    def traer(self):
        return self.pedir("supervisor", "POST", f"/v1/entrada/{self.id}/original")

    def pendientes(self):
        return [a["id"] for a in self.pedir("supervisor", "GET", "/v1/entrada").json()["archivos"]]

    def registrar(self, **mas):
        marca = self.pedir("supervisor", "GET", "/v1/entrada").json()["archivos"][0]["marca"]
        return self.publicar(nueva(original=self.traer().json()["original"], entrada={"archivo": self.id, "marca": marca}, **mas))

    def test_cada_archivo_se_procesa_una_vez_y_la_fila_guarda_su_id(self):
        self.assertEqual(self.pendientes(), [self.id])
        v = self.registrar().json()["version"]
        id = v["original"]["donde"].removeprefix("drive:")
        self.assertEqual((self.falso.archivos[id]["contenido"], v["original"]["nombre"], self.pendientes()), (b"{}", "Gantt.json", []))
        self.assertNotEqual(id, self.id)  # se guarda una copia: la carpeta de entrada es de las personas
        self.falso.archivos[self.id]["contenido"] = b'{"a":1}'  # si lo cambian, es otro y vuelve a aparecer
        self.assertEqual(self.pendientes(), [self.id])

    def test_dos_a_la_vez_lo_registran_una_sola_vez(self):
        marca = self.pedir("supervisor", "GET", "/v1/entrada").json()["archivos"][0]["marca"]
        n = nueva(entrada={"archivo": self.id, "marca": marca})
        self.assertEqual(self.publicar(n).status_code, 201)
        self.assertEqual(self.publicar(n | {"nombre": "otro"}).status_code, 409)

    def test_un_original_cambiado_se_informa_y_el_agente_no_lo_recibe(self):
        v = self.registrar().json()["version"]
        ver = lambda: self.pedir("supervisor", "GET", "/v1/vigentes?comprobar=true").json()["originales_malos"]
        self.assertEqual((ver(), self.usar("planificacion", "tema")), ([], 200))
        self.falso.archivos[v["original"]["donde"].removeprefix("drive:")]["contenido"] = b"cambiado"
        self.assertEqual(ver(), [{"nombre": "Gantt.json", "problema": "cambió después de registrarlo en Google Drive"}])
        self.assertEqual(self.usar("planificacion", "tema"), 503)
        # Volver a traer el bueno lo repone como versión nueva, aunque diga lo mismo
        r = self.publicar(nueva(original=self.traer().json()["original"], sobre=v["id"])).json()
        self.assertEqual((r["nueva"], r["version"]["version"], ver()), (True, 2, []))

    def test_si_drive_se_cae_no_queda_nada_a_medias(self):
        original = self.traer().json()["original"]
        self.falso.caido = True
        self.assertEqual(self.publicar(nueva(original=original)).status_code, 504)
        self.assertEqual(self.pedir("historico", "GET", "/v1/versiones").json()["versiones"], [])
        r = self.pedir("supervisor", "GET", "/v1/entrada")
        self.assertEqual((r.status_code, r.json()["detail"]), (504, "Google Drive no responde"))

    def test_no_se_anota_un_original_ajeno(self):
        ajeno = {"nombre": "x", "huella": huella_de(b"x"), "donde": f"drive:{self.falso.poner('x', 'carpeta-ajena', b'x')}"}
        self.assertEqual(self.publicar(nueva(original=ajeno)).status_code, 422)

    def test_solo_el_supervisor_mira_la_entrada(self):
        for quien in LLAVES.keys() - {"supervisor", "economia"}:
            for metodo, ruta in (("GET", "/v1/entrada"), ("POST", f"/v1/entrada/{self.id}/original")):
                self.assertEqual(self.pedir(quien, metodo, ruta).status_code, 403, quien)

    def test_lo_que_no_se_leyo_no_puede_quedar_vigente(self):
        n = nueva("sin_leer", "plano.dwg")
        self.assertEqual(self.publicar(n).status_code, 422)
        self.assertEqual(self.publicar(n | {"estado": "a_revisar"}).status_code, 201)


if __name__ == "__main__":
    unittest.main()
