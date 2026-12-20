"""El gerente arrastra su carta Gantt en Excel a Alba, ve qué problemas tiene y descarga la mejorada. Servicios de verdad y datos inventados."""
import base64
import io
import os
import sys
import unittest
from pathlib import Path

from openpyxl import load_workbook
from servicios import RAIZ
from test_archivos import SOLTAR
from test_pantalla import CHROME, expect, sync_playwright

sys.path[:0] = [str(RAIZ / "backend"), str(RAIZ / "backend" / "puerta")]
from ejemplos.crear_gantt import CARTAS, excel  # noqa: E402
from levantar import OBRA, Backend  # noqa: E402

CAPTURAS = os.environ.get("BUNKER_CAPTURAS")
ESPERADO = {"Edificio": ("38 días", "24 de julio de 2027"), "Hospital": ("35 días", "19 de septiembre de 2027"), "Puente": ("48 días", "28 de mayo de 2027")}


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Gantt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.navegador = cls.p.chromium.launch(executable_path=CHROME, args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        cls.addClassCleanup(cls.navegador.close)
        cls.b = Backend(demo=True).__enter__()
        cls.addClassCleanup(cls.b.__exit__, None, None, None)
        for obra in (OBRA, "edificio-norte", "mall-poniente"):
            cls.b.revisar(obra=obra)

    def recorrer(self, ancho, alto):
        pg = self.navegador.new_page(viewport={"width": ancho, "height": alto}, reduced_motion="reduce" if ancho == 390 else "no-preference", accept_downloads=True)
        self.addCleanup(pg.close)
        pg.set_default_timeout(60_000)
        fallas = []
        pg.on("pageerror", lambda e: fallas.append(str(e)))
        pg.on("console", lambda m: fallas.append(m.text) if "Content Security" in m.text else None)
        pg.goto(f"{self.b.urls['puerta']}/alba-nueva.html")
        expect(pg.locator(".obras li")).to_have_count(3)
        estado = lambda: (self.b.correos(), self.b.conversacion(), self.b.semaforo(), self.b.avisos())
        antes, ultima = estado(), pg.locator(".archivo").last

        def foto(nombre):
            if not CAPTURAS:
                return
            pg.wait_for_timeout(1300)
            pg.screenshot(path=str(Path(CAPTURAS) / f"{nombre}-{ancho}.png"))
            pg.set_viewport_size({"width": ancho, "height": 3000})  # la tarjeta entera
            pg.wait_for_timeout(300)
            ultima.screenshot(path=str(Path(CAPTURAS) / f"{nombre}-tarjeta-{ancho}.png"))
            pg.set_viewport_size({"width": ancho, "height": alto})

        for nombre, carta in CARTAS.items():
            clave = next(k for k in ESPERADO if k in nombre)
            pg.evaluate(SOLTAR, [nombre, base64.b64encode(excel(carta)).decode(), ["dragenter", "dragover", "drop"]])
            expect(ultima.locator("h3")).to_contain_text(ESPERADO[clave][0])
            expect(ultima.locator(".mejor")).to_contain_text(ESPERADO[clave][1])
            expect(ultima.locator(".g-problemas li")).to_have_count(3)
            foto(clave)
            ultima.locator("summary").click()
            expect(ultima.locator(".g-entendi")).to_contain_text("Carta Gantt")
            self.assertEqual(ultima.locator(".cadena li").count(), 2)  # el Escritor recién aparece cuando la persona pide el archivo
            ultima.get_by_role("button", name="Abrir archivo mejorado").click()
            ventana = pg.locator("dialog.excel")
            expect(ventana.locator(".x-hojas button")).to_have_count(3)
            with pg.expect_download() as baja:
                ventana.get_by_role("button", name="Descargar Excel").click()
            vista, marcadas = ventana.locator("tr").nth(7).inner_text(), ventana.locator("tr:has(.cambio)").count()
            foto(f"ventana-{clave}")
            ventana.get_by_role("button", name="Cerrar").click()
            expect(ventana).to_have_count(0)
            expect(ultima.locator(".cadena li")).to_have_count(3)
            if not CAPTURAS:  # sacar la foto cambia el alto de la página
                expect(ultima.get_by_role("button", name="Abrir archivo mejorado")).to_be_in_viewport()  # al cerrar, sigue donde estaba
            self.assertEqual(baja.value.suggested_filename, nombre.replace(".xlsx", " - mejorada.xlsx"))
            datos = Path(baja.value.path()).read_bytes()
            if CAPTURAS:
                (Path(CAPTURAS) / baja.value.suggested_filename).write_bytes(datos)
            self.assertEqual(load_workbook(io.BytesIO(datos)).sheetnames, ["Programa mejorado", "Qué cambió", "Resumen"])
            h = load_workbook(io.BytesIO(datos)).worksheets[0]  # la ventana muestra lo mismo que se descarga
            self.assertIn(h.cell(8, 2).value, vista)
            self.assertEqual(marcadas, sum((h.cell(n, 5).value, h.cell(n, 6).value) != (h.cell(n, 7).value, h.cell(n, 8).value) for n in range(8, h.max_row + 1)))
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        mala = {"obra": "<img src=x onerror=alert(1)>", "titulos": CARTAS[nombre]["titulos"], "partidas": [("<img src=x onerror=alert(1)>", "2026-11-01", "2027-02-01", 10, "", 5, None), ("=1+1", "2027-03-01", "2027-03-20", 0, "1", 5, None), ("Sin orden", "2027-03-01", "2027-02-20", 0, "1", 5, None)]}
        pg.set_input_files("#archivo", {"name": "mala.xlsx", "mimeType": "application/octet-stream", "buffer": excel(mala)})
        expect(ultima).to_contain_text("«Sin orden» termina antes de empezar")
        expect(ultima.locator(".duda")).to_contain_text("la fila 7 no dice el nombre")  # su nombre es una fórmula: no se calcula
        expect(ultima.locator(".g-barras")).to_contain_text("<img src=x onerror=alert(1)>")
        self.assertEqual(ultima.locator("img").count(), 0)
        foto("mala")
        self.assertEqual((fallas, estado()), ([], antes))  # es un análisis: nada cambió en Bunker

    def test_la_carta_de_la_obra_en_3d(self):
        for ancho, alto, cual, fin in ((1366, 768, "t3", "Edificio T3, pago a 75 días"), (390, 844, "puente&dias=60", "Puente de acceso a un loteo, pago a 60 días"), (1920, 1080, "t3&dias=90", "Edificio T3, pago a 90 días")):
            pg = self.navegador.new_page(viewport={"width": ancho, "height": alto}, reduced_motion="reduce", accept_downloads=True)
            self.addCleanup(pg.close)
            pg.goto(f"{self.b.urls['puerta']}/obra3d.html?proyecto={cual}")
            boton = pg.locator("#bajar-gantt")
            expect(pg.locator("#programa")).to_be_visible(timeout=60_000)
            expect(boton).to_be_hidden()  # la página del pitch queda igual hasta que se abre el programa
            pg.click("#programa")
            expect(boton).to_be_visible()
            if CAPTURAS:
                pg.wait_for_timeout(1000)
                boton.scroll_into_view_if_needed()
                pg.screenshot(path=str(Path(CAPTURAS) / f"3d-{ancho}.png"))
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
            with pg.expect_download() as baja:
                boton.click()
            self.assertEqual(baja.value.suggested_filename, f"Carta Gantt {fin} - simulación.xlsx")
            self.assertEqual(load_workbook(io.BytesIO(Path(baja.value.path()).read_bytes())).sheetnames, ["Carta Gantt", "Barras", "Supuestos"])
            pg.click("#abrir-gantt")
            expect(pg.locator("dialog.excel .x-hojas button")).to_have_count(3)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
            pg.locator("dialog.excel").get_by_role("button", name="Cerrar").click()
            if CAPTURAS:
                (Path(CAPTURAS) / "3d.xlsx").write_bytes(Path(baja.value.path()).read_bytes())

    def test_a_1366(self):
        self.recorrer(1366, 768)

    def test_a_390(self):
        self.recorrer(390, 844)

    def test_a_1920(self):
        self.recorrer(1920, 1080)


if __name__ == "__main__":
    unittest.main()
