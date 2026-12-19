"""El mismo guion, en el navegador: lo que ve y toca la persona en pantalla/consejo.html.

Necesita `pip install playwright` y Chrome; sin ellos se salta y lo dice. Parte del recorrido que armó el supervisor.
Con BUNKER_CAPTURAS=<carpeta> guarda una imagen de cada paso.
"""
import os
import shutil
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from servicios import RAIZ, ConServicios

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chrome"))), None)
CAPTURAS = os.environ.get("BUNKER_CAPTURAS")


class Archivos(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Pantalla(ConServicios):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        web = ThreadingHTTPServer(("127.0.0.1", 0), partial(Archivos, directory=RAIZ / "pantalla"))
        cls.addClassCleanup(web.server_close)
        cls.addClassCleanup(web.shutdown)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{web.server_port}/consejo.html"
        p = sync_playwright().start()
        cls.addClassCleanup(p.stop)
        cls.navegador = p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def abrir(self, ancho=1280, alto=900):
        pagina = self.navegador.new_page(viewport={"width": ancho, "height": alto})
        self.addCleanup(pagina.close)
        # La pantalla trae fijos los puertos del equipo: aquí se cambian por los de la prueba.
        js = (RAIZ / "pantalla" / "consejo.js").read_text(encoding="utf-8")
        for puerto, destino in ((":19005", self.API), (":19007", self.AGENTES)):
            self.assertIn(puerto, js)
            js = js.replace(puerto, ":" + destino.rsplit(":", 1)[1])
        pagina.route("**/consejo.js", lambda r: r.fulfill(body=js, content_type="text/javascript"))
        self.errores = []
        pagina.on("pageerror", lambda e: self.errores.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.errores, [], "Errores de JavaScript"))
        pagina.goto(self.url)
        return pagina

    def foto(self, pagina, nombre):
        self.assertFalse(pagina.locator("#error").is_visible(), pagina.locator("#error").inner_text())
        if CAPTURAS:
            pagina.screenshot(path=f"{CAPTURAS}/{nombre}.png", full_page=True)

    def ve(self, lugar, *textos):
        for t in textos:
            expect(lugar).to_contain_text(t)

    def test_el_guion_en_la_pantalla(self):
        pg = self.abrir()
        main, opcion = pg.locator("#consejo"), lambda id: pg.locator(".opcion", has=pg.locator(f"input[value={id}]"))
        self.ve(main, "la caja alcanza", "$419 M")
        self.foto(pg, "1-calma")

        pg.fill("#dias", "75")
        pg.click("#evento button")
        self.ve(pg.locator("h1"), "Falta caja desde enero de 2027")
        self.ve(main, "marzo de 2027", "$315 millones")
        self.ve(opcion("calendario"), "Recomendada", "45 días", "$190 M", "Sin costo financiero")
        self.ve(opcion("traspaso"), "$60 M", "−$36 M", "enero de 2027", "No la recomiendo")
        self.ve(opcion("compra"), "−$474 M", "No la recomiendo")
        self.ve(opcion("linea"), "Cuesta $29 M")
        self.foto(pg, "2-consejo")
        pg.check("input[value=traspaso]")
        expect(pg.locator("#curvas svg")).to_have_count(2)  # constructora y contratista
        self.foto(pg, "3-traspaso")
        pg.check("input[value=calendario]")

        pg.fill("#mensaje", pg.input_value("#mensaje") + " Quedamos atentos.")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        self.ve(pg.locator("h1"), "Esperando la respuesta")
        self.ve(pg.locator(".borrador"), "Quedamos atentos.")
        self.foto(pg, "4-aprobado")
        pg.reload()  # si alguien recarga en plena demo, sigue donde iba
        self.ve(pg.locator("h1"), "Esperando la respuesta")

        pg.fill("#persona", "Gerencia")
        pg.click("button[value=no]")
        self.ve(opcion("linea"), "Recomendada", "Cuesta $29 M")
        expect(opcion("calendario")).to_have_count(0)
        self.foto(pg, "5-linea")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        self.ve(pg.locator("h1"), "Esperando la respuesta")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=si]")
        self.ve(pg.locator("h1"), "Acuerdo aplicado")
        self.foto(pg, "6-aplicado")
        self.saldo(self.caja(), 0)

    def test_rechazar_exige_un_motivo(self):
        pg = self.abrir()
        pg.fill("#dias", "75")
        pg.click("#evento button")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=rechazar]")
        self.ve(pg.locator("#error"), "motivo")
        pg.fill("#motivo", "Prefiero hablarlo antes")
        pg.click("button[value=rechazar]")
        self.ve(pg.locator("#consejo"), "rechazó la última propuesta", "Prefiero hablarlo antes")
        self.saldo(self.caja(), 419)

    def test_en_el_celular_nada_se_sale(self):
        pg = self.abrir(390, 844)
        pg.fill("#dias", "75")
        pg.click("#evento button")
        self.ve(pg.locator("h1"), "Falta caja")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
        self.foto(pg, "celular")


if __name__ == "__main__":
    unittest.main()
