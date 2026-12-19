"""La vista de avisos del backend por agentes. Es un diseño con avisos inventados: aquí se cuida que siga el formato del servicio y lo que promete."""
import functools
import http.server
import json
import re
import sys
import threading
import unittest

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

EJEMPLOS = json.loads((RAIZ / "pantalla" / "avisos-ejemplo.json").read_text(encoding="utf-8"))
CEMENTO = "#edificio%2Fmateriales%2Fcemento%2Fsobreconsumo"


class Formato(unittest.TestCase):
    def test_los_ejemplos_siguen_el_contrato_comun(self):
        ruta = str(RAIZ / "backend" / "bunker-shared")
        sys.path.insert(0, ruta)
        self.addCleanup(sys.path.remove, ruta)
        from bunker_shared.contratos import Aviso
        for lista in EJEMPLOS.values():
            for a in lista:
                Aviso(**{k: a[k] for k in Aviso.model_fields})
                self.assertEqual(a.keys() - Aviso.model_fields.keys(), {"estado", "actualizado", "canal_previsto", "plazo", "enviado"})
                self.assertFalse(a["enviado"])


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Vista(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Quieto(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *_):
                pass
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=str(RAIZ / "pantalla")))
        cls.addClassCleanup(web.server_close)
        cls.addClassCleanup(web.shutdown)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{web.server_port}/avisos.html"
        p = sync_playwright().start()
        cls.addClassCleanup(p.stop)
        cls.navegador = p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def setUp(self):
        self.pg = self.navegador.new_page(viewport={"width": 1366, "height": 768})
        self.addCleanup(self.pg.close)
        self.fallas, self.pedidos = [], []
        self.pg.on("pageerror", lambda e: self.fallas.append(str(e)))
        self.pg.on("request", lambda r: self.pedidos.append((r.method, r.url)))

    def ve(self, donde, *textos):
        for t in textos:
            expect(self.pg.locator(donde)).to_contain_text(t)

    def test_cada_aviso_dice_cargo_urgencia_respaldo_y_que_hacer(self):
        self.pg.goto(self.url)
        self.ve("#lista h1", "4 avisos esperan una decisión")
        self.ve("#detalle", "Actuar a la brevedad", "Urgencia crítica", "$314.900.000", "Para: Gerente de finanzas", "Acordar un calendario de pago", "45 días",
                "Otra fuente lo confirma", "Correo de la inmobiliaria", "Aprobar no envía nada", "Sin enviar")
        self.pg.click(f"#lista a[href='{CEMENTO}']")
        self.ve("#detalle", "Dos fuentes no calzan", "1.240", "1.180", "Revisa cuál es la correcta antes de aprobar")
        self.pg.click("#lista a:has-text('eléctrica')")
        self.ve(".respaldo", "Sin una segunda fuente", "Compruébalo antes de aprobar")
        expect(self.pg.locator(".respaldo")).to_have_css("opacity", "1")  # mando.css apaga la clase «falta» de los gráficos
        self.pg.click("#lista a:has-text('silicona')")
        self.ve(".decidir", "No hay nada que aprobar")
        expect(self.pg.locator("form.decidir")).to_have_count(0)
        for ancho in (1920, 1366, 390):
            self.pg.set_viewport_size({"width": ancho, "height": 800})
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.assertEqual(self.fallas, [])

    def test_decidir_pide_cargo_y_motivo_y_no_envia(self):
        self.pg.goto(self.url)
        self.pg.click("form.decidir .pri")
        self.ve("#falta", "Escribe tu cargo")
        self.pg.fill("#cargo", "Gerente de finanzas")
        self.pg.press("#cargo", "Enter")
        self.ve(".decidir", "Aprobado", "Gerente de finanzas", "Bunker no envió nada")
        self.ve("#lista h1", "3 avisos esperan una decisión")
        self.pg.click("text=Ver el siguiente")
        self.ve(".titular", "retuvieron $8.000.000")
        self.pg.click("#rechazar")
        self.pg.click("form.decidir .pri")
        self.ve("#falta", "Escribe el motivo")
        self.pg.fill("#motivo", "Ya se pidió")
        self.pg.click("form.decidir .pri")
        self.ve(".decidir", "Rechazado", "Ya se pidió", "No se hará nada")
        self.assertEqual({m for m, _ in self.pedidos}, {"GET"})  # la vista no está conectada: nada sale de la página
        self.assertEqual(self.fallas, [])

    def test_no_poder_revisar_no_parece_que_todo_esta_bien(self):
        for ejemplo, donde, dice in (("error", "#lista", "No significa que esté todo bien"), ("vacio", "#detalle", "Sin avisos por ahora"),
                                     ("parcial#edificio%2Fmeta%2Fsin_revisar", "#detalle", "No significa que esté todo bien")):
            with self.subTest(ejemplo=ejemplo):
                self.pg.goto("about:blank")
                self.pg.goto(f"{self.url}?ejemplo={ejemplo}")
                self.ve(donde, dice)

    def test_el_texto_de_un_aviso_no_se_ejecuta(self):
        malo = [{**EJEMPLOS["todos"][0], "titulo": "<img src=x onerror=alert(1)>", "para": "<b>x</b>", "texto": "<script>alert(1)</script>"}]
        self.pg.route("**/avisos-ejemplo.json", lambda r: r.fulfill(json={"todos": malo}))
        self.pg.goto(self.url)
        self.ve(".titular", "<img src=x onerror=alert(1)>")
        self.ve(".recomienda", "<script>alert(1)</script>")
        expect(self.pg.locator("#detalle img, #lista img, #detalle script")).to_have_count(0)

    def test_en_celular_se_ve_la_lista_o_un_aviso(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.pg.goto(self.url)
        expect(self.pg.locator("#detalle")).to_be_hidden()
        self.pg.click(f"#lista a[href='{CEMENTO}']")
        expect(self.pg.locator("#lista")).to_be_hidden()
        self.ve(".titular", "Cemento")
        self.pg.click(".atras")
        expect(self.pg.locator("#lista")).to_be_visible()
        expect(self.pg).to_have_url(re.compile("avisos.html#?$"))


if __name__ == "__main__":
    unittest.main()
