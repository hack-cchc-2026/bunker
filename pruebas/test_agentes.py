"""La oficina de los agentes: muestra lo que pasó de verdad, con todos los servicios andando y datos inventados."""
import re
import sys
import time
import unittest

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

sys.path.insert(0, str(RAIZ / "backend"))
from levantar import OBRA, Backend  # noqa: E402

CINCO = ("caja", "financiamiento", "contratos", "materiales", "planificacion")


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Oficina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.navegador = cls.p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def levantar(self):
        self.b = Backend(demo=True)
        self.b.__enter__()
        self.addCleanup(self.b.__exit__)

    def abrir(self, ancho=1366, alto=768, **mas):
        self.pg = self.navegador.new_page(viewport={"width": ancho, "height": alto}, **mas)
        self.addCleanup(self.pg.close)
        self.fallas = []
        self.pg.on("pageerror", lambda e: self.fallas.append(str(e)))
        self.pg.on("console", lambda m: m.type == "error" and self.fallas.append(m.text))
        self.pg.goto(f"{self.b.urls['puerta']}/agentes.html")
        expect(self.pg.locator("#ahora")).to_have_text("En vivo: esperando", timeout=20000)

    def contado(self, titulo):
        """Espera a que se reproduzca entera esa historia, sin la animación larga."""
        expect(self.pg.locator("#titulo")).to_have_text(titulo, timeout=15000)
        self.pg.get_by_role("button", name="Ir al final").click()
        expect(self.pg.get_by_role("button", name="Repetir lo último")).to_be_enabled(timeout=20000)

    def estados(self, quienes=CINCO):
        return {q: self.pg.locator(f"[data-quien={q}]").get_attribute("data-estado") for q in quienes}

    def test_correo_y_pregunta_en_cada_pantalla(self):
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.levantar()
                self.abrir(ancho, alto)
                self.assertEqual(self.pg.get_attribute("body", "data-lista"), "si")  # todos llegan caminando a donde tienen que ir
                expect(self.pg.locator("#relato")).to_contain_text("Todavía no ha pasado nada")
                expect(self.pg.get_by_role("button", name="Repetir lo último")).to_be_disabled()
                self.assertEqual(set(self.estados().values()), {"quieto"})

                self.b.correo("Pagaremos a 75 días.")
                self.contado("Llegó un correo")
                self.assertEqual(set(self.estados().values()), {"hecho"})
                relato = self.pg.locator("#relato")
                for a in self.b.avisos():  # el primero de cada agente, con su título real
                    if a["clave"] in ("caja/falta", "financiamiento/pago/salida"):
                        expect(relato).to_contain_text(a["titulo"][1:])
                expect(relato).to_contain_text(re.compile("El buzón leyó: pagarán a 75 días.*a los cinco a la vez.*segunda fuente.*línea roja.*Nada se envía", re.S))
                expect(self.pg.locator("#duracion")).to_have_text(re.compile(r"^Reproducido más lento\. Duración real: [\d,]+ s$"))

                self.b.decir("¿Hago factoring o pongo caja propia?")
                self.contado("Una pregunta a Alba")
                self.assertEqual(self.estados(), {q: "hecho" if q == "financiamiento" else "quieto" for q in CINCO})
                expect(relato).to_contain_text("Alba lo entendió con reglas")
                self.b.decir("¿Qué dice la Cámara?")
                expect(relato).to_contain_text("informe de la Cámara", timeout=15000)
                self.contado("Una pregunta a Alba")
                self.assertEqual(set(self.estados().values()), {"quieto"})
                expect(relato).to_contain_text("No consultó a ninguno de los cinco agentes")
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                if ancho > 980:  # el nombre de cada puesto se lee entero y ninguno tapa a otro
                    self.assertEqual(self.pg.evaluate("""() => { const c = document.querySelector('#oficina').getBoundingClientRect(), r = [...document.querySelectorAll('.etq')].map(e => [e.dataset.quien, e.getBoundingClientRect()]);
                        return r.flatMap(([a, x], i) => [...(x.left < c.left || x.right > c.right || x.top < c.top ? [a + ' se sale'] : []), ...r.slice(i + 1).filter(([, y]) => x.left < y.right && y.left < x.right && x.top < y.bottom && y.top < x.bottom).map(([b]) => a + ' tapa a ' + b)]); }"""), [])
                self.assertEqual(self.fallas, [])

    def test_aprobar_falla_y_repetir(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        self.abrir()
        expect(self.pg.locator("#relato")).to_contain_text("Puedes repetirlo")  # al recargar no se anima sola una historia vieja
        self.pg.get_by_role("button", name="Repetir lo último").click()
        self.contado("Llegó un correo")
        for frase in ("¿Hago factoring o pongo caja propia?", "apruébalo"):
            self.b.decir(frase)
            self.contado("Una pregunta a Alba")
        expect(self.pg.locator("#relato")).to_contain_text("Todavía no se decide nada")
        self.b.decir("sí")
        self.contado("El gerente decidió")
        expect(self.pg.locator("#relato")).to_contain_text(re.compile("quedó registrada. Nada se envía y nada se paga.*dejó 3 borradores para copiar. Nada se envía", re.S))
        self.b.apagar("materiales")
        self.b.revisar(obra=OBRA)
        self.contado("Revisión de una obra")
        self.assertEqual(self.estados(), {q: "falla" if q == "materiales" else "hecho" for q in CINCO})
        expect(self.pg.locator("#relato")).to_contain_text("Los demás siguieron")
        self.assertEqual(self.fallas, [])
        self.b.apagar("puerta")
        expect(self.pg.locator("#ahora")).to_have_text("Sin conexión con Bunker. Reintentando…", timeout=10000)

    def test_el_correo_cabe_en_veinte_segundos_y_una_pregunta_no_espera(self):
        self.levantar()
        self.abrir(1920, 1080)
        self.b.correo("Pagaremos a 75 días.")
        expect(self.pg.locator("body[data-reproduce]")).to_have_count(1, timeout=10000)
        parte = time.monotonic()
        expect(self.pg.locator("body[data-reproduce]")).to_have_count(0, timeout=40000)
        tardo = time.monotonic() - parte
        print(f"\nHistoria del correo: {tardo:.1f} s")
        self.assertLess(tardo, 20)
        self.pg.get_by_role("button", name="Repetir lo último").click()
        self.b.decir("¿Hago factoring o pongo caja propia?")
        expect(self.pg.locator("#titulo")).to_have_text("Una pregunta a Alba", timeout=5000)

    def test_sin_movimiento_el_relato_cuenta_lo_mismo(self):
        self.levantar()
        self.abrir(reduced_motion="reduce")
        self.b.correo("Pagaremos a 75 días.")
        self.contado("Llegó un correo")
        expect(self.pg.locator("#relato")).to_contain_text(re.compile("a los cinco a la vez.*segunda fuente.*Nada se envía", re.S))

    def test_todo_texto_ajeno_se_muestra_como_texto(self):
        self.levantar()
        self.b.revisar(obra=OBRA)
        self.abrir()
        malo = "<img src=x onerror=alert(1)>"

        def cambiar(r):
            d = r.fetch().json()
            for e in d["eventos"]:
                e["resumen"] = malo
            r.fulfill(json=d)
        self.pg.route("**/v1/eventos", cambiar)
        self.b.revisar(obra=OBRA)
        self.contado("Revisión de una obra")
        expect(self.pg.locator("#relato")).to_contain_text("<img")
        expect(self.pg.locator("img")).to_have_count(0)


if __name__ == "__main__":
    unittest.main()
