"""La vista del gerente general. Es un diseño con datos inventados: aquí se cuida que las cifras calcen entre sí y que no prometa de más."""
import functools
import http.server
import json
import threading
import unittest

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

EJEMPLOS = json.loads((RAIZ / "pantalla" / "gerente-ejemplo.json").read_text(encoding="utf-8"))


class Cifras(unittest.TestCase):
    def test_el_factoring_calza(self):
        for nombre, d in EJEMPLOS.items():
            f = d["financiamiento"]
            if not f:
                continue
            with self.subTest(ejemplo=nombre):
                o = {x["id"]: x for x in f["opciones"]}
                self.assertEqual(o["factoring"]["recibe_hoy_clp"], f["monto_clp"] - o["factoring"]["costo_clp"])
                for x in o.values():
                    self.assertEqual(x["alcanza"], x["caja_minima_clp"] >= 0)
                # Antes del día de equilibrio cuesta menos la caja propia; después, el factoring.
                self.assertEqual(o["factoring"]["costo_clp"] < o["caja_propia"]["costo_clp"], f["dias_espera"] > f["equilibrio_dias"])
                if f["recomendada"]:
                    self.assertTrue(o[f["recomendada"]]["alcanza"])
                else:
                    self.assertFalse(any(x["alcanza"] for x in o.values()))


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
        cls.url = f"http://127.0.0.1:{web.server_port}/gerente.html"
        p = sync_playwright().start()
        cls.addClassCleanup(p.stop)
        cls.navegador = p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def abrir(self, ejemplo="todos", datos=None):
        self.pg = self.navegador.new_page(viewport={"width": 1366, "height": 768})
        self.addCleanup(self.pg.close)
        self.fallas = []
        self.pg.on("pageerror", lambda e: self.fallas.append(str(e)))
        if datos:
            self.pg.route("**/gerente-ejemplo.json", lambda r: r.fulfill(json={"todos": datos}))
        self.pg.goto(f"{self.url}?ejemplo={ejemplo}")

    def ve(self, donde, *textos):
        for t in textos:
            expect(self.pg.locator(donde)).to_contain_text(t)

    def test_el_semaforo_parte_por_lo_rojo_y_no_esconde_lo_que_no_se_reviso(self):
        self.abrir()
        self.ve(".obras h1", "2 obras están en rojo")
        self.assertEqual([x.get_attribute("data-luz") for x in self.pg.locator(".obras li").all()], ["rojo", "rojo", "amarillo", "sin_revisar", "verde"])
        self.ve(".obras [data-luz=sin_revisar]", "Sin revisar", "No llegaron los datos", "Últimos datos: 11 de diciembre")
        for ancho in (1920, 1366, 390):
            self.pg.set_viewport_size({"width": ancho, "height": 800})
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.assertEqual(self.fallas, [])

    def test_primero_lo_que_nadie_decidio(self):
        self.abrir()
        self.ve(".pide > :first-child", "2 avisos subieron a ti: nadie los decidió", "6 horas sin decidir", "Le tocaba a: Administrador de contrato", "2 días sin decidir")
        self.ve(".pide > :last-child", "¿factoring o caja propia?")

    def test_factoring_o_caja_propia(self):
        for ejemplo, textos in (("todos", ("Conviene: factoring", "$8.550.000", "$9.000.000", "$171.450.000", "−$28.000.000", "No alcanza", "Desde el día 60 cuesta menos: factoring", "75 días")),
                                ("propia", ("Conviene: caja propia", "$5.400.000", "Desde el día 60 cuesta menos: factoring", "45 días")),
                                ("ninguna", ("Ninguna alcanza por sí sola", "Con las dos salidas la caja queda en rojo"))):
            with self.subTest(ejemplo=ejemplo):
                self.abrir(ejemplo)
                self.ve(".plata", *textos, "Supuestos:", "Bunker no contrata el factoring")
                expect(self.pg.locator(".plata thead .elegida")).to_have_count(0 if ejemplo == "ninguna" else 1)

    def test_sin_datos_no_parece_que_todo_esta_bien(self):
        for ejemplo, donde, dice in (("error", "#gerente", "No significa que estén bien"), ("vacio", "#gerente", "Todavía no hay obras"), ("tranquilo", "#gerente", "Nada espera por ti")):
            with self.subTest(ejemplo=ejemplo):
                self.abrir(ejemplo)
                self.ve(donde, dice)

    def test_sin_equilibrio_y_con_texto_malicioso(self):
        d = json.loads(json.dumps(EJEMPLOS["todos"]))
        d["financiamiento"]["equilibrio_dias"] = None
        d["obras"][0]["razon"] = d["escalados"][0]["titulo"] = d["financiamiento"]["por_que"] = "<img src=x onerror=alert(1)>"
        self.abrir(datos=d)
        self.ve(".plata", "No hay un día en que cambie la salida más barata")
        expect(self.pg.locator("#gerente img")).to_have_count(0)
        self.assertEqual(self.fallas, [])


if __name__ == "__main__":
    unittest.main()
