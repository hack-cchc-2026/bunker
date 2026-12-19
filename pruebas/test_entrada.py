"""Entrar, ver solo lo de la empresa y salir, en el navegador y con los servicios de verdad (BUNKER_LOGIN=1)."""
import re
import unittest

from servicios import OBRA
from test_pantalla import CAPTURAS, expect
from un_origen import ANA, LOGIN, PEDRO, UnOrigen

OTRA, MARTA = "edificio-arrayan-constructora", "marta@rocanorte.example"


@unittest.skipUnless(LOGIN, "Falta el login en la API")
class Entrada(UnOrigen):
    def setUp(self):
        super().setUp()
        self.ventana = self.contexto()
        self.url = self.WEB
        self.errores, self.pedidos = [], []
        self.addCleanup(lambda: self.assertEqual(self.errores, [], "Errores de JavaScript"))
        # El navegador no habla con ningún otro puerto.
        self.addCleanup(lambda: self.assertEqual([u for u in self.pedidos if not u.startswith((self.url, "data:", "blob:"))], []))
        self.pg = self.pestana()

    def pestana(self):
        pg = self.ventana.new_page()
        pg.on("pageerror", lambda e: self.errores.append(str(e)))
        pg.on("request", lambda r: self.pedidos.append(r.url))
        pg.set_viewport_size({"width": 1366, "height": 768})
        return pg

    def foto(self, nombre):
        if CAPTURAS:
            self.pg.wait_for_timeout(1200)
            self.pg.screenshot(path=f"{CAPTURAS}/entrada-{nombre}.png")

    def escribir(self, correo=ANA, clave=None):
        pg = self.pg
        pg.fill("#correo", correo)
        pg.fill("#clave", clave or self.clave[correo])
        pg.click("button.pri")

    def test_entra_decide_y_firma_la_sesion(self):
        pg = self.pg
        pg.goto(f"{self.url}/mando.html")
        pg.wait_for_url("**/entrar.html*")
        self.foto("1-entrar")
        self.escribir(clave="otra-clave-mala")
        expect(pg.locator("#error")).to_have_text("El correo o la clave no coinciden.")
        self.assertEqual(pg.input_value("#clave"), "")
        self.escribir()
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator(".cuenta")).to_contain_text("Constructora Rocanorte")
        expect(pg.locator(".cuenta")).to_contain_text("Ana Rojas")
        self.assertEqual(pg.locator("#obra option").evaluate_all("x => x.map(o => o.value)"), [OBRA])
        expect(pg.locator("h1")).to_contain_text("La caja alcanza")
        self.foto("2-mando")
        self.assertNotIn("bunker_sesion", pg.evaluate("document.cookie"))
        pg.click("text=Prefiero escribir los días")
        pg.fill("#dias", "75")
        pg.click("#evento button")
        expect(pg.locator("h1")).to_contain_text("te faltan $315 millones")
        expect(pg.locator("#persona")).to_have_count(0)  # la persona sale de la sesión, no de un campo
        expect(pg.locator(".firma-de")).to_have_text("Queda a nombre de Ana Rojas")
        self.foto("3-caso")
        pg.check("input[value=linea]")
        pg.check("input[value=calendario]")
        pg.click("button[value=aprobar]")
        expect(pg.locator(".portada .bajada")).to_contain_text("Aprobó Ana Rojas")
        pg.click("nav a:has-text('Planilla')")
        expect(pg.locator("h1")).to_contain_text("Falta la respuesta")
        expect(pg.locator(".cuenta")).to_contain_text("Constructora Rocanorte")
        self.foto("4-planilla")
        pg.click("button[value=si]")
        expect(pg.locator("#hizo")).to_contain_text("Ana Rojas")
        expect(pg.locator("h1")).to_contain_text("Acuerdo aplicado")

    def test_la_raiz_abre_una_obra_de_la_empresa(self):
        pg = self.pg
        for correo in (ANA, PEDRO):
            pg.goto(f"{self.url}/")
            pg.wait_for_url("**/entrar.html*")
            self.escribir(correo)
            pg.wait_for_url("**/mando.html*")
            pg.goto(f"{self.url}/")  # con la sesión ya abierta, el link corto no puede caer en la obra de otro
            pg.wait_for_url("**/mando.html*")
            expect(pg.locator("h1")).to_contain_text("La caja alcanza")
            expect(pg.locator("#error")).to_be_hidden()
            pg.click("#salir")
            pg.wait_for_url("**/entrar.html*")

    def test_al_salir_no_queda_nada_de_la_otra_empresa(self):
        pg, segunda = self.pg, self.pestana()
        pg.goto(f"{self.url}/entrar.html")
        self.escribir()
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator("h1")).to_contain_text("La caja alcanza")
        pg.click("nav a:has-text('Planilla')")  # deja una página con datos detrás del botón Atrás
        expect(pg.locator("h1")).to_contain_text("La caja alcanza")
        segunda.goto(f"{self.url}/planilla.html?obra={OBRA}")
        expect(segunda.locator(".cuenta")).to_contain_text("Ana Rojas")
        pg.evaluate("localStorage.setItem('x', '1'); sessionStorage.setItem('x', '1'); addEventListener('bunker:salir', () => document.title = 'cortada')")
        pg.click("#salir")
        pg.wait_for_url("**/entrar.html*")
        segunda.wait_for_url("**/entrar.html*")  # la otra pestaña tampoco sigue abierta
        self.assertEqual(pg.evaluate("localStorage.length + sessionStorage.length"), 0)
        self.assertNotIn(OBRA, pg.url)
        self.assertEqual(pg.evaluate("fetch('/api/caja/proyectos').then(r => r.status)"), 401)
        pg.go_back()
        pg.wait_for_url("**/entrar.html*")
        self.escribir(PEDRO)
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator(".cuenta")).to_contain_text("Constructora Montelar")
        expect(pg.locator(".cuenta")).to_contain_text("Pedro Lagos")
        self.assertEqual(pg.locator("#obra option").evaluate_all("x => x.map(o => o.value)"), [OTRA])
        expect(pg.locator(".portada")).to_be_visible()
        for ajeno in ("Ana Rojas", "Constructora Rocanorte", "Edificio T3"):
            self.assertNotIn(ajeno, pg.locator("body").inner_text())
        self.foto("5-otra-empresa")
        # La obra de Ana, escrita a mano en la dirección: no se ve y no se confirma que exista.
        pg.goto(f"{self.url}/mando.html?obra={OBRA}")
        expect(pg.locator(".obra-ajena")).to_contain_text("no está entre las de tu empresa")
        self.assertNotIn("Edificio T3", pg.locator("body").inner_text())
        self.assertNotIn(OBRA, pg.url)
        self.assertEqual(pg.evaluate(f"fetch('/api/caja/proyectos/{OBRA}/caja').then(r => r.status)"), 403)

    def test_si_entra_otra_persona_la_pestana_vieja_cambia(self):
        pg = self.pg
        pg.goto(f"{self.url}/entrar.html")
        self.escribir()
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator(".cuenta")).to_contain_text("Ana Rojas")
        pg.evaluate("c => fetch('/api/caja/sesion', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({correo: c[0], clave: c[1]})})", [PEDRO, self.clave[PEDRO]])
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(pg.locator(".cuenta")).to_contain_text("Pedro Lagos")

    def test_sesion_vencida_y_rol_que_solo_mira(self):
        pg = self.pg
        pg.goto(f"{self.url}/entrar.html?volver=https://otro.example/")
        self.escribir(MARTA)
        pg.wait_for_url(re.compile(re.escape(self.url) + "/mando.html"))
        expect(pg.locator(".cuenta")).to_contain_text("Solo puede ver")
        pg.click("text=Prefiero escribir los días")
        pg.click("#evento button")
        expect(pg.locator("#error")).to_contain_text("Tu rol")
        self.ventana.clear_cookies()
        pg.click("#evento button")
        pg.wait_for_url("**/entrar.html*")
        expect(pg.locator("#nota")).to_have_text("Tu sesión terminó. Entra otra vez para seguir.")

    def test_el_grafico_llega_hasta_el_peor_mes(self):
        """La cifra del título y la marcada en el gráfico son la misma, en las dos empresas y en las dos pantallas."""
        for correo, sin_atraso, a_75, con_acuerdo, meses in ((ANA, "$419 M", "−$315 M", "$190 M", 9), (PEDRO, "$176 M", "−$76 M", "$21 M", 10)):
            with self.subTest(correo=correo):
                self.pg = pg = self.pestana()
                pg.goto(f"{self.url}/entrar.html")
                self.escribir(correo)
                pg.wait_for_url("**/mando.html*")
                expect(pg.locator(".bajada")).to_contain_text(sin_atraso)
                expect(pg.locator("[data-g=empresa] .mia text")).to_have_text(sin_atraso)
                self.foto(f"8-{correo[:3]}-mando")
                planilla, peor = f"{self.url}/planilla.html", lambda fila: pg.locator(f"[data-g=empresa] .fila.{fila} .peor")
                en_celda = lambda plata: plata.replace("$", "").replace(" M", "")
                pg.goto(planilla)
                expect(pg.locator(".bajada")).to_contain_text(sin_atraso)
                expect(peor("con")).to_have_text(en_celda(sin_atraso))
                pg.click("text=Prefiero escribir los días")
                pg.fill("#dias", "75")
                pg.click("#evento button")
                expect(peor("sin")).to_have_text(en_celda(a_75))
                expect(peor("antes")).to_have_text(en_celda(sin_atraso))
                expect(peor("con")).to_have_text(en_celda(con_acuerdo))
                self.assertEqual(pg.locator("[data-g=empresa] .cab>span").count(), meses)
                for fila in pg.locator("[data-g] .fila").all():  # todos los meses en la misma línea
                    self.assertEqual(fila.evaluate("f => new Set([...f.children].slice(1).map(x => Math.round(x.offsetLeft))).size"), meses)
                self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 1366)
                self.foto(f"8-{correo[:3]}-planilla-75")
                pg.set_viewport_size({"width": 390, "height": 844})
                self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
                self.foto(f"8-{correo[:3]}-planilla-celular")
                pg.set_viewport_size({"width": 1366, "height": 768})
                pg.goto(f"{self.url}/mando.html")
                expect(pg.locator("[data-g=empresa] .marca.sin text")).to_have_text(a_75)
                expect(pg.locator("[data-g=empresa] .mia text")).to_have_text(con_acuerdo)
                self.foto(f"8-{correo[:3]}-mando-75")
                pg.click("#salir")
                pg.wait_for_url("**/entrar.html*")

    def test_cabe_en_un_celular(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.pg.goto(f"{self.url}/entrar.html")
        self.foto("6-celular-entrar")
        self.escribir()
        self.pg.wait_for_url("**/mando.html*")
        for pagina in ("mando", "planilla", "cargar", "flujo"):
            self.pg.goto(f"{self.url}/{pagina}.html")
            expect(self.pg.locator("#salir")).to_be_visible()
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 390, pagina)
            self.foto(f"7-celular-{pagina}")
