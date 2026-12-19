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
        for ejemplo in EJEMPLOS.values():
            for a in ejemplo["avisos"]:
                Aviso(**{k: a[k] for k in Aviso.model_fields if k in a})  # si falta uno obligatorio, el contrato lo rechaza
                self.assertEqual(a.keys() - Aviso.model_fields.keys(), {"estado", "actualizado", "huella", "decision", "canal_previsto", "plazo", "enviado"})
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

    def como(self, cargo):
        self.pg.select_option("#cargo", cargo)

    def test_cada_aviso_dice_cargo_urgencia_respaldo_y_que_hacer(self):
        self.pg.goto(self.url)
        self.ve("#lista h1", "1 aviso espera tu decisión")
        self.ve("#detalle", "Actuar a la brevedad", "Urgencia crítica", "$314.900.000", "Para: Gerente de finanzas", "es crítico: hay $314.900.000 en juego", "Acordar un calendario de pago", "con fechas fijas",
                "podrían faltar $66.600.000", "Otra fuente lo confirma", "Correo de la inmobiliaria", "Aprobar no envía nada", "Sin enviar", "Datos del 19 de diciembre")
        self.como("Encargado de compras")
        self.pg.click(f"#lista a[href='{CEMENTO}']")
        self.ve("#detalle", "Dos fuentes no calzan", "1.240", "1.180", "Revisa cuál es la correcta antes de aprobar")
        self.pg.click("#lista a:has-text('Fierro')")
        self.ve(".decidir", "Resuelto", "ya no apareció")
        self.como("Administrador de contrato")
        self.pg.click("#lista a:has-text('Multa')")
        self.ve(".respaldo", "Sin una segunda fuente", "Compruébalo antes de aprobar")
        expect(self.pg.locator(".respaldo")).to_have_css("opacity", "1")  # mando.css apaga la clase «falta» de los gráficos
        self.como("Administrador de obra")
        self.pg.click("#lista a:has-text('eléctrica')")
        self.ve(".decidir", "No hay nada que aprobar")
        expect(self.pg.locator("form.decidir")).to_have_count(0)
        for ancho in (1920, 1366, 390):
            self.pg.set_viewport_size({"width": ancho, "height": 800})
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.assertEqual(self.fallas, [])

    def test_decide_solo_el_cargo_indicado(self):
        self.pg.goto(self.url)
        self.pg.click(f"#lista a[href='{CEMENTO}']")
        self.ve(".decidir", "Esta decisión le toca a: Encargado de compras")
        expect(self.pg.locator("form.decidir")).to_have_count(0)
        self.como("Encargado de compras")
        self.pg.click(f"#lista a[href='{CEMENTO}']")
        self.ve("form.decidir", "Queda a nombre de: Encargado de compras")

    def test_decidir_no_envia_y_queda_en_el_historial(self):
        self.pg.goto(self.url)
        self.pg.click("form.decidir .pri")
        self.ve(".decidir", "Aprobado", "Decidió: Gerente de finanzas", "Bunker no envió nada")
        self.ve(".historial", "Gerente de finanzas lo aprobó", "Bunker lo avisó")
        self.ve("#lista h1", "Nada espera tu decisión")
        self.pg.click("#lista a:has-text('empeoran la falta de caja')")  # crítico, pero solo informa: no se cuenta ni se decide
        self.ve("#detalle", "Actuar a la brevedad", "Qué pasó", "Solo para saber")
        expect(self.pg.locator("form.decidir, .decidir button")).to_have_count(0)
        self.como("Administrador de contrato")
        self.ve(".titular", "retuvieron $21.493.600")
        self.ve(".historial", "lo rechazó: «Ya se pidió por teléfono»", "Bunker lo actualizó", "Qué decía entonces")
        self.pg.click("#rechazar")
        self.pg.click("form.decidir .pri")
        self.ve("#falta", "Escribe el motivo")
        self.pg.fill("#motivo", "Ya lo corrigieron")
        self.pg.click("form.decidir .pri")
        self.ve(".decidir", "Rechazado", "Ya lo corrigieron", "No se hará nada")
        self.pg.click("text=Ver el siguiente")
        self.ve(".titular", "Adicional 2")
        self.assertEqual({m for m, _ in self.pedidos}, {"GET"})  # la vista no está conectada: nada sale de la página
        self.assertEqual(self.fallas, [])

    def test_si_el_aviso_cambio_hay_que_leerlo_de_nuevo(self):
        self.pg.goto(f"{self.url}?ejemplo=cambia")
        self.ve(".titular", "$314.900.000")
        self.pg.click("form.decidir .pri")
        self.ve(".noticia", "Este aviso cambió, léelo de nuevo", "Tu decisión no se guardó")
        self.ve(".titular", "$338.200.000")
        self.ve("#lista h1", "1 aviso espera tu decisión")
        expect(self.pg.locator("form.decidir")).to_have_count(1)  # no se aprobó solo: hay que decidir otra vez

    def test_si_el_servicio_dice_que_no_la_decision_no_parece_guardada(self):
        for codigo, dice in ((403, "Esta decisión le toca a: Gerente de finanzas"), (500, "No se guardó tu decisión")):
            with self.subTest(codigo=codigo):
                falso = (RAIZ / "pantalla" / "avisos-datos.js").read_text(encoding="utf-8").replace(
                    "  if (todo.despues)", f"  no({codigo}, 'x');\n  if (todo.despues)")
                self.pg.route("**/avisos-datos.js", lambda r: r.fulfill(body=falso, content_type="text/javascript"))
                self.pg.goto("about:blank")
                self.pg.goto(self.url)
                self.pg.click("form.decidir .pri")
                self.ve("#falta", dice)
                expect(self.pg.locator("form.decidir .pri")).to_be_enabled()
                self.ve("#lista h1", "1 aviso espera tu decisión")

    def test_no_poder_revisar_no_parece_que_todo_esta_bien(self):
        for ejemplo, donde, dice in (("error", "#lista", "No significa que esté todo bien"), ("vacio", "#detalle", "Sin avisos por ahora"),
                                     ("parcial#edificio%2Fmeta%2Fsin_revisar", "#detalle", "No significa que esté todo bien")):
            with self.subTest(ejemplo=ejemplo):
                self.pg.goto("about:blank")
                self.pg.goto(f"{self.url}?ejemplo={ejemplo}")
                self.ve(donde, dice)

    def test_el_texto_de_un_aviso_no_se_ejecuta(self):
        malo = [{**EJEMPLOS["todos"]["avisos"][0], "titulo": "<img src=x onerror=alert(1)>", "para": "<b>x</b>", "texto": "<script>alert(1)</script>"}]
        self.pg.route("**/avisos-ejemplo.json", lambda r: r.fulfill(json={"todos": {"avisos": malo, "registro": []}}))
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
