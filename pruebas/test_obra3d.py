"""La obra en 3D: lo que se ve sale del JSON de la simulación, y el edificio, la Gantt, la caja y las multas cuentan el mismo día.

Solo necesita la carpeta pantalla/: se sirve con las mismas reglas de seguridad que la puerta. Con BUNKER_CAPTURAS=<carpeta> guarda las fotos.
"""
import json
import os
import re
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

DATOS = json.loads((RAIZ / "pantalla" / "obra3d-datos.json").read_text(encoding="utf-8"))
REGLAS = re.search(r'^REGLAS = "(.+)"$', (RAIZ / "backend/puerta/app/main.py").read_text(encoding="utf-8"), re.M)[1]
CON_3D = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
SIN_DECIDIR, DECIDIO = "Sin decidir, la obra se frena", "Decidió a tiempo: la obra sigue"


def uf(n):
    return f"{round(n):,}".replace(",", ".")


class Servidor(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Content-Security-Policy", REGLAS)
        super().end_headers()


class Archivos(unittest.TestCase):
    def test_no_hay_cifras_del_caso_en_el_codigo(self):
        codigo = (RAIZ / "pantalla/obra3d.js").read_text(encoding="utf-8") + (RAIZ / "pantalla/obra3d.html").read_text(encoding="utf-8")
        r, p = DATOS["rescate"], DATOS["pago"]
        for n in (r["multa_sin_uf"], r["multa_con_uf"], uf(r["multa_sin_uf"]), r["costo_clp"], f'{p["avisado_dias"]} días', f'{p["pactado_dias"]} días', *DATOS["fechas"].values()):
            self.assertNotRegex(codigo, rf"(?<![\d.]){re.escape(str(n))}(?!\d)")

    def test_no_pide_nada_a_internet_y_trae_su_licencia(self):
        for nombre in ("obra3d.html", "obra3d.css", "obra3d.js", "obra3d-escena.js"):
            texto = (RAIZ / "pantalla" / nombre).read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
            self.assertNotRegex(texto, r"https?://|innerHTML|\beval\b", nombre)
        self.assertIn("MIT", (RAIZ / "pantalla/obra3d/LICENSE").read_text(encoding="utf-8"))


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Obra(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        web = ThreadingHTTPServer(("127.0.0.1", 0), partial(Servidor, directory=RAIZ / "pantalla"))
        threading.Thread(target=web.serve_forever, daemon=True).start()
        cls.addClassCleanup(web.server_close)
        cls.addClassCleanup(web.shutdown)
        cls.url = f"http://127.0.0.1:{web.server_port}/obra3d.html"
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.navegador = cls.p.chromium.launch(executable_path=CHROME, args=CON_3D)
        cls.addClassCleanup(cls.navegador.close)

    def abrir(self, mas="", ancho=1366, alto=768, listo=None, **otros):
        """Sin 3D salvo que se pida: en el servidor se dibuja sin tarjeta de video y demora."""
        self.pg = self.navegador.new_page(viewport={"width": ancho, "height": alto}, **otros)
        self.addCleanup(self.pg.close)
        self.fallas = []
        self.pg.on("pageerror", lambda e: self.fallas.append(str(e)))
        self.pg.on("console", lambda m: m.type == "error" and self.fallas.append(m.text))
        if listo != "3d" and "3d=no" not in mas:
            mas += ("&" if "?" in mas else "?") + "3d=no"
        self.pg.goto(self.url + mas)
        expect(self.pg.locator("body")).to_have_attribute("data-listo", listo or "plano", timeout=60000)
        return self.pg

    def asentar(self):
        """La pantalla se dibuja en el cuadro siguiente."""
        self.pg.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

    def texto(self, s):
        self.asentar()
        return self.pg.locator(s).inner_text().strip()

    def estado(self):
        return self.pg.evaluate("window.obra3d.estado()")

    def fecha(self, f):
        """Lleva la línea a una fecha con el teclado, desde el inicio."""
        from datetime import date
        self.pg.focus("#fecha")
        self.pg.keyboard.press("Home")
        dias = (date.fromisoformat(f) - date.fromisoformat(DATOS["dias"][0]["fecha"])).days
        for tecla, veces in (("PageUp", dias // 30), ("ArrowRight", dias % 30)):
            for _ in range(veces):
                self.pg.keyboard.press(tecla)

    def test_apertura_y_rescate_de_punta_a_punta_en_3d(self):
        self.abrir("?momento=sin-actuar", 1920, 1080, "3d")
        expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)
        expect(self.pg.locator("#senal")).to_have_text("Con multas")
        piezas = self.pg.evaluate("window.obra3d.escena().piezas()")
        self.assertEqual(piezas["silueta"], DATOS["pisos"])
        self.assertLess(self.pg.evaluate("window.obra3d.escena().info.render.calls"), 40)
        self.foto("sin-actuar-1920")
        self.pg.click("#rescatar")
        expect(self.pg.locator("#mensaje")).to_contain_text(DATOS["rescate"]["titulo"])
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO, timeout=90000)
        expect(self.pg.locator("#ver-carta")).to_be_visible(timeout=30000)
        expect(self.pg.locator("#rescatar")).to_have_text("Repetir el rescate", timeout=30000)
        self.assertEqual(self.texto("#multa b"), uf(DATOS["rescate"]["multa_con_uf"]))
        self.foto("rescate-1920")
        self.assertEqual(self.fallas, [])

    def test_las_cifras_son_las_del_json_en_cada_futuro(self):
        self.abrir("?momento=sin-actuar")
        for x in (DATOS["dias"][3], *(d for d in DATOS["dias"] if d["fecha"] in (DATOS["fechas"]["aviso"], DATOS["fechas"]["entrega_plan"], DATOS["fechas"]["entrega_sin_actuar"]))):
            with self.subTest(fecha=x["fecha"]):
                self.fecha(x["fecha"])
                s = x["sin_actuar"]
                self.assertEqual(self.texto("#multa b"), uf(s["multa_uf"]))
                self.assertEqual(self.texto("#atraso b"), uf(s["atraso_dias"]))
                v = self.pg.evaluate("window.obra3d.vista()")
                self.assertEqual(v["real"], s["avance"])
                self.assertEqual(v["plan"], x["plan"])
                self.assertAlmostEqual(v["caja"], s["caja_clp"], delta=1)
                self.assertEqual("No está pagando" in self.texto("#pago"), s["flujo"] < .05)

    def test_la_apertura_dice_los_dias_de_pago_y_corta_la_plata(self):
        self.abrir("?segundo=3")
        expect(self.pg.locator("#senal")).to_have_text("Al día")
        self.abrir("?segundo=7")
        p = DATOS["pago"]
        expect(self.pg.locator("#frase")).to_have_text(f'Pagarán a {p["avisado_dias"]} días, no a {p["pactado_dias"]}')
        expect(self.pg.locator("#pago")).to_have_text("No está pagando")

    def test_la_multa_baja_solo_si_aceptan(self):
        self.abrir("?momento=rescate&segundo=8.8")  # ya decidió, pero el aumento de plazo no está aceptado
        self.assertEqual(self.texto("#multa b"), uf(DATOS["rescate"]["multa_sin_uf"]))
        expect(self.pg.locator("#condicion")).to_be_hidden()
        self.abrir("?momento=rescate")
        self.assertEqual(self.texto("#multa b"), uf(DATOS["rescate"]["multa_con_uf"]))
        expect(self.pg.locator("#condicion")).to_contain_text("Si aceptan el aumento de plazo")
        expect(self.pg.locator("#condicion")).to_contain_text(uf(DATOS["rescate"]["multa_sin_uf"]))

    def test_edificio_y_gantt_se_mueven_juntos(self):
        self.abrir("?momento=sin-actuar")
        caja = self.pg.locator("#cancha").bounding_box()
        self.pg.mouse.click(caja["x"] + caja["width"] * .5, caja["y"] + 8)  # en los meses: mueve la fecha
        antes = self.estado()["t"]
        self.asentar()
        linea = self.pg.locator("#fecha").bounding_box()
        self.assertAlmostEqual(linea["x"] + linea["width"] / 2, caja["x"] + caja["width"] * .5, delta=3)
        self.pg.keyboard.press("ArrowRight")
        self.assertEqual(self.estado()["t"], antes + 1)
        self.asentar()
        x = self.pg.locator("#fecha").bounding_box()
        self.pg.mouse.move(x["x"] + x["width"] / 2, x["y"] + 8)
        self.pg.mouse.down()
        self.pg.mouse.move(caja["x"] + caja["width"] * .8, caja["y"] + 8, steps=4)
        self.pg.mouse.up()
        self.assertGreater(self.estado()["t"], antes + 60)
        self.assertFalse(self.estado()["seq"])

    def test_tocar_una_barra_ilumina_su_tarea_y_no_mueve_la_fecha(self):
        self.abrir("?momento=sin-actuar")
        antes = self.estado()["t"]
        for t in DATOS["tareas"]:
            with self.subTest(tarea=t["id"]):
                b = self.pg.locator(f'.b-toque[data-id="{t["id"]}"]')
                c = b.bounding_box()
                self.pg.mouse.click(c["x"] + c["width"] * .4, c["y"] + c["height"] * .25)
                expect(b).to_have_attribute("aria-pressed", "true")
                expect(self.pg.locator("#frase")).to_have_text(t["nombre"])
                self.assertEqual(self.estado()["t"], antes)
        self.pg.keyboard.press("Escape")
        expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)

    def test_teclas_para_quien_presenta(self):
        self.abrir("?momento=rescate")
        self.pg.keyboard.press("r")  # desde cero
        self.assertLess(self.estado()["t"], self.estado()["parada"] - 300)
        self.assertEqual((self.estado()["r"], self.estado()["seq"]), (0, True))
        self.pg.keyboard.press("Space")
        self.assertTrue(self.estado()["pausa"])
        self.pg.keyboard.press("f")
        expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)
        self.pg.click("#rescatar")
        self.pg.click("#final")
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO)

    def test_mover_la_fecha_en_medio_del_rescate_no_deja_un_futuro_a_medias(self):
        self.abrir("?momento=rescate&segundo=6")
        self.pg.focus("#fecha")
        self.pg.keyboard.press("ArrowLeft")
        self.assertEqual((self.estado()["r"], self.estado()["a"]), (1, 1))

    def test_la_carta_es_un_borrador_que_se_copia_y_no_se_envia(self):
        self.abrir("?momento=rescate")
        pedidos = []
        self.pg.on("request", lambda r: pedidos.append(r.url))
        self.pg.click("#ver-carta")
        expect(self.pg.locator("#carta")).to_contain_text("BORRADOR")
        self.pg.evaluate("void (navigator.clipboard.writeText = () => Promise.reject())")  # como en la red del equipo, sin https
        self.pg.evaluate("document.addEventListener('copy', () => { window.copiado = getSelection().toString() || document.activeElement.value; })")
        self.pg.click("#copiar")
        expect(self.pg.locator("#copiado")).to_have_text("Copiada")
        self.assertIn(DATOS["carta"]["texto"], self.pg.evaluate("window.copiado"))
        self.assertEqual([b.inner_text() for b in self.pg.locator("#carta button").all()], ["Copiar", "Cerrar"])
        self.pg.keyboard.press("Escape")
        expect(self.pg.locator("#carta")).to_be_hidden()
        self.assertEqual(pedidos, [])

    def test_simulacion_a_la_vista_y_supuestos(self):
        for momento in ("inicio", "sin-actuar", "rescate"):
            self.abrir(f"?momento={momento}")
            expect(self.pg.locator("#rotulo")).to_have_text(DATOS["rotulo"])
            expect(self.pg.locator("#rotulo")).to_be_in_viewport()
        self.pg.click("#ver-supuestos")
        self.assertGreaterEqual(self.pg.locator("#supuestos li").count(), len(DATOS["supuestos"]))

    def test_con_menos_movimiento_queda_quieta_y_se_entiende(self):
        self.abrir("", reduced_motion="reduce", listo="3d")
        expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)
        self.pg.click("#rescatar")
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO)

    def test_sin_3d_queda_el_edificio_de_frente(self):
        self.abrir("?momento=sin-actuar&3d=no", 1920, 1080)
        expect(self.pg.locator("#plano")).to_be_visible()
        self.assertGreater(self.pg.locator("#plano rect").count(), DATOS["pisos"] * 3)
        self.foto("sin-3d-1920")

    def test_todo_texto_ajeno_se_muestra_como_texto(self):
        malo = "<img src=x onerror=alert(1)>"
        d = json.loads(json.dumps(DATOS))
        d["obra"] = d["rotulo"] = d["rescate"]["titulo"] = d["carta"]["texto"] = d["supuestos"][0] = d["tareas"][0]["nombre"] = d["textos"]["multa"] = malo
        pg = self.navegador.new_page()
        self.addCleanup(pg.close)
        pg.route("**/obra3d-datos.json", lambda r: r.fulfill(json=d))
        pg.goto(self.url + "?momento=rescate&3d=no")
        expect(pg.locator("#obra")).to_have_text(malo)
        expect(pg.locator("img")).to_have_count(0)

    def test_si_faltan_los_datos_lo_dice(self):
        pg = self.navegador.new_page()
        self.addCleanup(pg.close)
        pg.route("**/obra3d-datos.json", lambda r: r.fulfill(status=404))
        pg.goto(self.url)
        expect(pg.locator("#falla")).to_be_visible()

    def test_cabe_y_se_lee_en_cada_pantalla(self):
        for ancho, alto in ((1920, 1080), (1920, 1200), (1366, 768), (390, 844)):
            for momento in ("sin-actuar", "rescate"):
                with self.subTest(ancho=ancho, momento=momento):
                    self.abrir(f"?momento={momento}&3d=no", ancho, alto)
                    self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth"), ancho)
                    fuera = self.pg.evaluate("""w => [...document.querySelectorAll('main :is(b,small,p,span,button,output)')].filter(e => { const c = e.getBoundingClientRect(); return c.width && (c.left < -1 || c.right > w + 1); }).map(e => e.id || e.textContent)""", ancho)
                    self.assertEqual(fuera, [])
                    if ancho == 1920:
                        chico = self.pg.evaluate("""[...document.querySelectorAll('main *')].filter(e => e.offsetWidth > 1 && [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && !e.closest('.oculto') && parseFloat(getComputedStyle(e).fontSize) < 23.9).map(e => e.id || e.textContent)""")
                        self.assertEqual(chico, [])
                    self.assertEqual(self.fallas, [])

    def foto(self, nombre):
        if os.environ.get("BUNKER_CAPTURAS"):
            self.pg.screenshot(path=f'{os.environ["BUNKER_CAPTURAS"]}/obra3d-{nombre}.png')


if __name__ == "__main__":
    unittest.main()
