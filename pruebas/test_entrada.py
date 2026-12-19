"""Entrar, ver solo lo de la empresa y salir, en el navegador y con los servicios de verdad (BUNKER_LOGIN=1)."""
import os
import re
import subprocess
import sys
import unittest

from servicios import OBRA, RAIZ, ConServicios, puerto_libre
from test_pantalla import CAPTURAS, CHROME, expect, sync_playwright

CLAVE = "clave-solo-de-prueba"
OTRA = "edificio-constructora"
# Dos empresas inventadas, cada una con su obra. La base es la temporal de la prueba.
EMPRESAS = f"""
import datos, sesiones as s
with datos.conectar() as con:
    datos.crear_tablas(con)
    for id, nombre, correo, persona in (("a", "Constructora A", "ana@a.example", "Ana Rojas"), ("b", "Constructora B", "pedro@b.example", "Pedro Lagos")):
        s.crear_empresa(con, id, nombre)
        s.crear_usuario(con, correo, "{CLAVE}", persona, "aprueba", id)
    s.crear_usuario(con, "marta@a.example", "{CLAVE}", "Marta Soto", "ve", "a")
    con.execute("update bunker.proyectos set empresa = null")
    for obra, e in (("{OBRA}", "a"), ("{OBRA.replace('constructora', 'contratista')}", "a"), ("{OTRA}", "b")):
        s.asignar(con, obra, e)
"""


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
@unittest.skipUnless((RAIZ / "api/sesiones.py").exists(), "Falta el login en la API")
class Entrada(ConServicios):
    @classmethod
    def setUpClass(cls):
        os.environ["BUNKER_LOGIN"] = "1"
        cls.addClassCleanup(os.environ.pop, "BUNKER_LOGIN")
        super().setUpClass()
        web = puerto_libre()
        cls.entorno.update({"BUNKER_CAJA_URL": cls.API, "BUNKER_VOZ_ENV": "/dev/null", "BUNKER_VOZ_SOCKET": f"{cls.carpeta}/no-hay"})
        cls.servicio("alba", "servidor:app", web)
        cls.url = f"http://127.0.0.1:{web}"
        p = sync_playwright().start()
        cls.addClassCleanup(p.stop)
        cls.navegador = p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def setUp(self):
        super().setUp()
        subprocess.run([sys.executable, "-c", EMPRESAS], cwd=RAIZ / "api", env=self.entorno, check=True)
        self.contexto = self.navegador.new_context(viewport={"width": 1366, "height": 768})
        self.addCleanup(self.contexto.close)
        self.errores, self.pedidos = [], []
        self.addCleanup(lambda: self.assertEqual(self.errores, [], "Errores de JavaScript"))
        # El navegador no habla con ningún otro puerto.
        self.addCleanup(lambda: self.assertEqual([u for u in self.pedidos if not u.startswith((self.url, "data:", "blob:"))], []))
        self.pg = self.pestana()

    def pestana(self):
        pg = self.contexto.new_page()
        pg.on("pageerror", lambda e: self.errores.append(str(e)))
        pg.on("request", lambda r: self.pedidos.append(r.url))
        return pg

    def foto(self, nombre):
        if CAPTURAS:
            self.pg.wait_for_timeout(1200)
            self.pg.screenshot(path=f"{CAPTURAS}/entrada-{nombre}.png")

    def entrar(self, correo="ana@a.example", clave=CLAVE, pg=None):
        pg = pg or self.pg
        pg.fill("#correo", correo)
        pg.fill("#clave", clave)
        pg.click("button.pri")

    def test_entra_decide_y_firma_la_sesion(self):
        pg = self.pg
        pg.goto(f"{self.url}/mando.html")
        pg.wait_for_url("**/entrar.html*")
        self.foto("1-entrar")
        self.entrar(clave="otra-clave-mala")
        expect(pg.locator("#error")).to_have_text("El correo o la clave no coinciden.")
        self.assertEqual(pg.input_value("#clave"), "")
        self.entrar()
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator(".cuenta")).to_contain_text("Constructora A")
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
        expect(pg.locator(".cuenta")).to_contain_text("Constructora A")
        self.foto("4-planilla")
        pg.click("button[value=si]")
        expect(pg.locator("#hizo")).to_contain_text("Ana Rojas")
        expect(pg.locator("h1")).to_contain_text("Acuerdo aplicado")

    def test_al_salir_no_queda_nada_de_la_otra_empresa(self):
        pg, segunda = self.pg, self.pestana()
        pg.goto(f"{self.url}/entrar.html")
        self.entrar()
        pg.wait_for_url("**/mando.html*")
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
        self.entrar("pedro@b.example")
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator(".cuenta")).to_contain_text("Constructora B")
        expect(pg.locator(".cuenta")).to_contain_text("Pedro Lagos")
        self.assertEqual(pg.locator("#obra option").evaluate_all("x => x.map(o => o.value)"), [OTRA])
        expect(pg.locator(".portada")).to_be_visible()
        for ajeno in ("Ana Rojas", "Constructora A", "Edificio T3"):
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
        self.entrar()
        pg.wait_for_url("**/mando.html*")
        expect(pg.locator(".cuenta")).to_contain_text("Ana Rojas")
        pg.evaluate("c => fetch('/api/caja/sesion', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({correo: 'pedro@b.example', clave: c})})", CLAVE)
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(pg.locator(".cuenta")).to_contain_text("Pedro Lagos")

    def test_sesion_vencida_y_rol_que_solo_mira(self):
        pg = self.pg
        pg.goto(f"{self.url}/entrar.html?volver=https://otro.example/")
        self.entrar("marta@a.example")
        pg.wait_for_url(re.compile(re.escape(self.url) + "/mando.html"))
        expect(pg.locator(".cuenta")).to_contain_text("Solo puede ver")
        pg.click("text=Prefiero escribir los días")
        pg.click("#evento button")
        expect(pg.locator("#error")).to_contain_text("Tu rol")
        self.contexto.clear_cookies()
        pg.click("#evento button")
        pg.wait_for_url("**/entrar.html*")
        expect(pg.locator("#nota")).to_have_text("Tu sesión terminó. Entra otra vez para seguir.")

    def test_cabe_en_un_celular(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.pg.goto(f"{self.url}/entrar.html")
        self.foto("6-celular-entrar")
        self.entrar()
        self.pg.wait_for_url("**/mando.html*")
        for pagina in ("mando", "planilla", "cargar", "flujo"):
            self.pg.goto(f"{self.url}/{pagina}.html")
            expect(self.pg.locator("#salir")).to_be_visible()
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 390, pagina)
            self.foto(f"7-celular-{pagina}")
