"""La entrada ordenada por tema. Cada regla se prueba igual en una carpeta local y en el Drive de mentira."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from app import drive, main
from app.drive import Drive
from tests.test_drive import BASE, NATIVO, OTRA, UNIDAD, DriveFalso
from tests.test_versiones import EMPRESA, OBRA, ConRegistro, nueva

TIPOS = {"1-contratos": ["contrato", "anexo", "configuracion", "respaldo"], "2-pagos-y-caja": ["flujo_caja", "presupuesto", "respaldo"], "3-materiales": ["respaldo"], "4-programa": ["gantt", "respaldo"], "5-por-clasificar": []}
SUELTO = None


class Reglas:
    """`poner`, `mover`, `borrar` y `carpeta` los hace una persona. Lo demás pasa por la API, como lo pide el supervisor."""

    def mirar(self):
        r = self.pedir("supervisor", "GET", "/v1/entrada")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def pendientes(self):
        return [(a["carpeta"], a["nombre"]) for a in self.mirar()["archivos"]]

    def registrar(self, a, tipo="gantt", **mas):
        original = self.pedir("supervisor", "POST", f"/v1/entrada/{a['id'].replace('/', '%2F')}/original").json()["original"]
        espera = {"estado": "a_revisar", "contenido": {"por_carpeta": mas.pop("por_carpeta", False)}} if tipo == "sin_leer" else {}
        return self.publicar(nueva(tipo, mas.pop("como", a["nombre"].lower()), original=original, entrada={"archivo": a["id"], "marca": a["marca"]}, **espera | mas))

    def test_lee_las_cinco_y_anota_de_que_tema_salio_cada_uno(self):
        for c in TIPOS:
            self.poner(c, f"{c}.json", c.encode())
        archivos = self.mirar()["archivos"]
        self.assertEqual({a["carpeta"]: a["tipos"] for a in archivos}, TIPOS)
        v = self.registrar(next(a for a in archivos if a["carpeta"] == "4-programa")).json()["version"]
        self.assertEqual((v["original"]["nombre"], v["original"]["carpeta"]), ("4-programa.json", "4-programa"))
        self.assertNotIn(("4-programa", "4-programa.json"), self.pendientes())

    def test_la_plana_sigue_igual_tambien_lo_ya_registrado(self):
        self.poner(SUELTO, "Gantt.json", b"{}")
        a = self.mirar()["archivos"][0]
        self.assertNotIn("/", a["id"] + a["marca"])  # los mismos nombres que ya están en la tabla
        self.assertEqual((a["carpeta"], a["tipos"], a["duda"], len(a["marca"])), (None, None, None, 64))
        self.assertEqual(self.registrar(a).json()["version"]["original"]["carpeta"], None)
        self.carpeta("4-programa")
        self.assertEqual(self.pendientes(), [])

    def test_solo_los_nombres_exactos_y_un_nivel(self):
        for c in ("4-Programa", "programa", "00-empresa", "4-programa/borradores", "4-programa/4-programa"):
            self.poner(c, "Gantt.json", b"{}")
        r = self.mirar()
        self.assertEqual((r["archivos"], sorted(r["ignoradas"])), ([], ["00-empresa", "4-Programa", "4-programa/4-programa", "4-programa/borradores", "programa"]))

    def test_no_entra_dos_veces_aunque_lo_muevan(self):
        for de, a in ((SUELTO, "4-programa"), ("1-contratos", "4-programa"), ("4-programa", SUELTO), ("4-programa", "5-por-clasificar")):
            with self.subTest(de=de, a=a):
                nombre = f"{de}-{a}.json"
                x = self.poner(de, nombre, nombre.encode())
                uno = self.mirar()["archivos"][0]
                self.assertEqual(self.registrar(uno, "respaldo", contenido={"respaldos": {"a": nombre}}).status_code, 201)
                self.mover(x, a)
                self.assertEqual(self.pendientes(), [])

    def test_no_entra_dos_veces_aunque_lo_copien(self):
        self.poner("3-materiales", "a.json", b"1")
        self.poner("4-programa", "a.json", b"1")
        self.assertEqual(self.pendientes(), [("3-materiales", "a.json")])
        self.registrar(self.mirar()["archivos"][0], "respaldo")
        self.assertEqual(self.pendientes(), [])

    def test_si_cambia_despues_de_moverlo_es_otro(self):
        x = self.poner("1-contratos", "a.json", b"1")
        self.registrar(self.mirar()["archivos"][0], "respaldo")
        self.borrar(x)
        self.poner("4-programa", "a.json", b"2")
        self.assertEqual(self.pendientes(), [("4-programa", "a.json")])

    def test_al_clasificarlo_se_vuelve_a_mirar(self):
        x = self.poner("5-por-clasificar", "a.json", b"1")
        a = self.mirar()["archivos"][0]
        self.assertIn("Una persona tiene que moverlo", a["duda"])
        self.assertEqual(self.registrar(a).status_code, 422)  # lo exige `datos`, aunque el supervisor se equivoque
        self.assertEqual(self.registrar(a, "sin_leer", por_carpeta=True).status_code, 201)
        self.assertEqual(self.pendientes(), [])
        x = self.mover(x, "4-programa")
        a = self.mirar()["archivos"][0]
        self.assertEqual((a["carpeta"], a["duda"], self.registrar(a).status_code), ("4-programa", None, 201))
        self.mover(x, "5-por-clasificar")
        self.assertEqual(self.pendientes(), [])

    def test_lo_que_no_se_supo_leer_no_se_repite_al_moverlo(self):
        x = self.poner("1-contratos", "a.pdf", b"1")
        self.registrar(self.mirar()["archivos"][0], "sin_leer")
        self.mover(x, "2-pagos-y-caja")
        self.assertEqual(self.pendientes(), [])

    def test_otro_tipo_de_documento_no_entra_directo(self):
        self.poner("3-materiales", "a.json", b"1")
        r = self.registrar(self.mirar()["archivos"][0])
        self.assertEqual(r.status_code, 422)
        self.assertIn("lo revisa una persona", r.json()["detail"])

    def test_mismo_nombre_y_distinto_contenido_esperan_los_dos(self):
        for una, otra in (("1-contratos", "4-programa"), (SUELTO, "4-programa")):
            with self.subTest(una):
                x, y = self.poner(una, "Informe 1.json", b"1%r" % una), self.poner(otra, "informe-1.JSON", b"2%r" % una)
                dos = self.mirar()["archivos"]
                self.assertEqual([a["carpeta"] for a in dos], [una, otra])
                self.assertIn("distinto contenido en 4-programa", dos[0]["duda"])
                self.assertIn(f"distinto contenido en {una or 'entrada'}", dos[1]["duda"])
                for i, a in enumerate(dos):
                    self.assertEqual(self.registrar(a, "respaldo").status_code, 422)
                    self.registrar(a, "sin_leer", por_carpeta=True, como=f"{una}-{i}.json".lower())
                self.assertEqual(self.pendientes(), [])
                self.borrar(y)  # la persona deja el que vale: recién ahí entra
                a, = self.mirar()["archivos"]
                self.assertEqual((a["carpeta"], a["duda"]), (una, None))
                self.borrar(x)

    def test_el_que_ya_entro_no_se_vuelve_a_tomar_si_llega_otro_con_su_nombre(self):
        self.poner("1-contratos", "a.json", b"1")
        self.registrar(self.mirar()["archivos"][0], "respaldo")
        self.poner("4-programa", "a.json", b"2")
        a, = self.mirar()["archivos"]
        self.assertEqual((a["carpeta"], bool(a["duda"])), ("4-programa", True))

    def test_el_tope_de_tamano_vale_en_cada_carpeta(self):
        x = self.poner("1-contratos", "grande.json", b"x" * (10 * 1024 * 1024 + 1))
        a, = self.mirar()["archivos"]
        self.assertEqual(a["problema"], "es demasiado grande")
        self.assertEqual(self.pedir("supervisor", "POST", f"/v1/entrada/{a['id'].replace('/', '%2F')}/original").status_code, 413)
        self.borrar(x)

    def test_un_nombre_muy_largo_no_traba_la_entrada(self):
        self.poner("5-por-clasificar", "a" * 250 + ".json", b"1")
        self.assertEqual(self.registrar(self.mirar()["archivos"][0], "sin_leer", como="largo").status_code, 201)


class EnLocal(Reglas, ConRegistro):
    def carpeta(self, ruta):
        c = Path(f"{self.ruta}.archivos") / EMPRESA / OBRA / "entrada" / (ruta or "")
        c.mkdir(parents=True, exist_ok=True)
        return c

    def poner(self, carpeta, nombre, contenido):
        (a := self.carpeta(carpeta) / nombre).write_bytes(contenido)
        return a

    def mover(self, a, carpeta):
        return a.rename(self.carpeta(carpeta) / a.name)

    def borrar(self, a):
        a.unlink()

    def test_no_sigue_enlaces_ni_sale_de_la_carpeta(self):
        fuera = Path(self.ruta).parent / "fuera"
        fuera.mkdir()
        (fuera / "secreto.json").write_bytes(b"{}")
        os.symlink(fuera, self.carpeta(None) / "1-contratos")
        os.symlink(fuera / "secreto.json", self.carpeta("4-programa") / "secreto.json")
        self.assertEqual(self.mirar(), {"archivos": [], "ignoradas": ["1-contratos"]})
        for id in ("1-contratos/secreto.json", "4-programa/secreto.json", "4-programa/../../../../../fuera/secreto.json"):
            self.assertEqual(self.pedir("supervisor", "POST", f"/v1/entrada/{id.replace('/', '%2F')}/original").status_code, 404, id)


class EnDrive(Reglas, ConRegistro):
    def setUp(self):
        super().setUp()
        self.falso = DriveFalso()
        self.enterContext(patch.object(drive.time, "sleep"))
        self.drive = Drive(UNIDAD, BASE, lambda uso: "p", httpx.Client(transport=httpx.MockTransport(self.falso)))
        self.enterContext(patch.object(main.registro, "drive", self.drive))
        self.entrada = self.drive.carpeta(EMPRESA, OBRA, "entrada", crear=True)

    def carpeta(self, ruta):
        en = self.entrada
        for nombre in (ruta or "").split("/"):
            if nombre:
                en = next((i for i, f in self.falso.archivos.items() if f["name"] == nombre and f["parents"] == [en]), None) or self.falso.poner(nombre, en, mimeType=Drive.CARPETA)
        return en

    def poner(self, carpeta, nombre, contenido):
        return self.falso.poner(nombre, self.carpeta(carpeta), contenido)

    def mover(self, id, carpeta):
        self.falso.archivos[id]["parents"] = [self.carpeta(carpeta)]
        return id

    def borrar(self, id):
        self.falso.archivos[id]["trashed"] = True

    def test_no_sigue_accesos_directos_ni_carpetas_de_otra_unidad(self):
        fuera = self.falso.poner("fuera", "carpeta-ajena", mimeType=Drive.CARPETA)
        secreto = self.falso.poner("secreto.json", fuera, b"{}")
        self.falso.poner("1-contratos", self.entrada, mimeType=NATIVO + "shortcut", shortcutDetails={"targetId": fuera})
        ajena = self.falso.poner("2-pagos-y-caja", self.entrada, mimeType=Drive.CARPETA, unidad=OTRA)
        dentro = self.falso.poner("ajeno.json", ajena, b"{}")
        otro = self.falso.poner("ajeno.json", self.carpeta("4-programa"), b"{}", unidad=OTRA)
        nieto = self.poner("4-programa/borradores", "nieto.json", b"{}")
        a, = self.mirar()["archivos"]
        self.assertEqual((a["nombre"], a["problema"]), ("1-contratos", "es un documento de Google o un acceso directo, no un archivo"))
        for id in (secreto, dentro, otro, nieto):
            self.assertEqual(self.pedir("supervisor", "POST", f"/v1/entrada/{id}/original").status_code, 404, id)
        self.assertFalse([r for r in self.falso.pedidos if fuera in str(r.url)])

    def test_dos_carpetas_del_mismo_tema_se_avisa(self):
        self.poner("4-programa", "a.json", b"1")
        self.falso.poner("b.json", self.falso.poner("4-programa", self.entrada, mimeType=Drive.CARPETA), b"2")
        r = self.mirar()
        self.assertEqual(([a["nombre"] for a in r["archivos"]], r["ignoradas"]), (["a.json"], ["4-programa"]))

    def test_mirar_y_copiar_no_toca_la_entrada(self):
        ids = [self.poner(c, f"{c}.json", c.encode()) for c in TIPOS]
        antes, n = {i: dict(self.falso.archivos[i]) for i in ids}, len(self.falso.pedidos)
        [self.pedir("supervisor", "POST", f"/v1/entrada/{a['id']}/original") for a in self.mirar()["archivos"]]
        self.assertEqual({i: self.falso.archivos[i] for i in ids}, antes)
        for r in self.falso.pedidos[n:]:
            self.assertIn(r.method, ("GET", "POST"))
            if str(r.url).split("?")[0] == drive.API and r.method == "GET":
                self.assertEqual((r.url.params["corpora"], r.url.params["driveId"]), ("drive", UNIDAD))

    def test_si_drive_se_cae_se_dice(self):
        self.poner("4-programa", "a.json", b"1")
        self.falso.caido = True
        self.assertEqual(self.pedir("supervisor", "GET", "/v1/entrada").status_code, 504)


if __name__ == "__main__":
    unittest.main()
