"""La vista del gerente general: el semáforo y la conversación con Alba, con todos los servicios de verdad andando y datos inventados."""
import json
import re
import sys
import unittest
from datetime import datetime, timedelta, timezone

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

sys.path.insert(0, str(RAIZ / "backend"))
from levantar import OBRA, Backend  # noqa: E402

GRABADO = json.loads((RAIZ / "pantalla" / "gerente-ejemplo.json").read_text(encoding="utf-8"))


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Vista(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.navegador = cls.p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def setUp(self):
        self.b = Backend()
        self.b.__enter__()
        self.addCleanup(self.b.__exit__)
        self.b.revisar(obra=OBRA)
        self.b.revisar(obra="edificio-norte")
        self.b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))

    def abrir(self, ancho=1366, alto=768):
        self.pg = self.navegador.new_page(viewport={"width": ancho, "height": alto})
        self.addCleanup(self.pg.close)
        self.fallas = []
        self.pg.on("pageerror", lambda e: self.fallas.append(str(e)))
        return self.pg

    def ir(self, mas=""):
        self.pg.goto(f"{self.b.urls['puerta']}/gerente.html{mas}")

    def decir(self, texto):
        self.pg.fill("#texto", texto)
        self.pg.keyboard.press("Enter")

    def ultimo(self, *textos):
        for t in textos:
            expect(self.pg.locator("#hilo .alba:not(.pensando)").last).to_contain_text(t)

    def test_alba_habla_primero_compara_y_registra_solo_con_un_si(self):
        self.abrir()
        self.ir()
        expect(self.pg.locator(".obras h1")).to_have_text("Una obra está en rojo")
        self.assertEqual([x.get_attribute("data-luz") for x in self.pg.locator(".obras li").all()], ["rojo", "sin_revisar", "verde"])
        self.ultimo("Revisé Edificio T3 y la plata no va a alcanzar", "Día 56", "Pago, día 75")
        self.decir("¿Hago factoring o pongo caja propia?")
        self.ultimo("lo más barato que alcanza es combinar la línea del banco y factoring", "$35,7 millones", "$53,5 millones", "No alcanza")
        expect(self.pg.locator(".t-financiamiento .elegida").last).to_contain_text("Recomendada")
        self.decir("¿Y si me pagan a 60 días?")
        self.ultimo("Cambia la recomendación")
        self.decir("apruébalo")
        self.ultimo("Lo que probamos con el pago a 60 días no cambia el aviso", "¿Confirmas?")
        pendiente = lambda: next(a for a in self.b.avisos() if a["clave"].startswith("financiamiento/") and a["obra_id"] == OBRA)
        self.assertEqual(pendiente()["estado"], "por_decidir")
        self.pg.get_by_role("button", name="Sí, registrar").click()
        self.ultimo("Quedó aprobado y registrado", "No envié ni pagué nada")
        self.assertEqual((pendiente()["estado"], pendiente()["enviado"]), ("aprobado", False))
        expect(self.pg.get_by_role("button", name="Sí, registrar")).to_have_count(0)  # no se puede confirmar dos veces
        self.pg.reload()
        expect(self.pg.locator("#hilo article")).to_have_count(9)  # la conversación sigue donde quedó
        self.assertEqual(self.fallas, [])

    def test_dos_pestanas_no_se_confirman_una_a_la_otra(self):
        a = self.abrir()
        self.ir()
        self.decir("¿Hago factoring o pongo caja propia?")
        self.ultimo("lo más barato")
        self.decir("apruébalo")
        si = a.get_by_role("button", name="Sí, registrar")
        expect(si).to_be_visible()
        self.b.decir("recházalo")  # otra persona, en otra pantalla
        self.b.decir("el monto está malo")
        si.click()
        self.ultimo("No registré nada")
        self.assertEqual({x["estado"] for x in self.b.avisos() if x["clave"].startswith("financiamiento/")}, {"por_decidir"})

    def test_la_llave_no_llega_al_navegador(self):
        self.abrir()
        vistos = []
        self.pg.on("response", lambda r: vistos.append(str(r.request.headers) + str(r.headers)))
        self.ir()
        self.ultimo("Revisé")
        self.assertNotIn(self.b.llave("constructora-demo"), "".join(vistos) + self.pg.content())

    def test_si_se_cae_no_parece_que_todo_esta_bien(self):
        self.b.apagar("notificaciones")
        self.abrir()
        self.ir()
        expect(self.pg.locator(".obras")).to_contain_text("No significa que estén bien")
        self.ultimo("No pude ver los avisos de tus obras")
        self.b.apagar("asistente")
        self.decir("¿cómo van mis obras?")
        expect(self.pg.locator("#aviso")).to_contain_text("Tu mensaje no llegó")
        self.assertEqual(self.pg.input_value("#texto"), "¿cómo van mis obras?")

    def test_todo_texto_ajeno_se_muestra_como_texto(self):
        malo = "<img src=x onerror=alert(1)>"
        d = json.loads(json.dumps(GRABADO["todos"]))
        d["obras"][0]["nombre"] = d["obras"][0]["razon"] = malo
        d["mensajes"][-1]["texto"] = d["mensajes"][-1]["tarjeta"]["datos"]["supuestos"][0] = malo
        self.abrir()
        self.pg.route("**/gerente-ejemplo.json", lambda r: r.fulfill(json={"todos": d}))
        self.ir("?ejemplo=todos")
        expect(self.pg.locator(".obras li").first).to_contain_text("<img")
        self.ultimo("<img")
        expect(self.pg.locator("#gerente img")).to_have_count(0)

    def test_grabado_y_vacio(self):
        self.abrir()
        for ejemplo, donde, dice in (("todos", ".ejemplo", "Conversación grabada"), ("vacio", ".obras", "Todavía no hay obras"),
                                     ("tranquilo", "#hilo", "Nada urgente por ahora"), ("error", "#hilo", "No significa que tus obras estén bien")):
            with self.subTest(ejemplo=ejemplo):
                self.ir(f"?ejemplo={ejemplo}")
                expect(self.pg.locator(donde)).to_contain_text(dice)
        expect(self.pg.locator("#texto")).to_be_disabled()

    def test_cabe_en_cada_pantalla(self):
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                self.ir()
                expect(self.pg.locator("#hilo .alba").first).to_contain_text("Revisé")  # la conversación es una sola y sigue entre pantallas
                self.pg.get_by_role("button", name="¿Hago factoring o pongo caja propia?").click()
                self.ultimo("lo más barato")
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                expect(self.pg.locator("#hilo .alba .dice").last).to_be_in_viewport()
                expect(self.pg.locator(".t-financiamiento").last).to_contain_text(re.compile(r"Se necesitan \$[\d.,]+\smillones y el cupo es de \$[\d.,]+\smillones"))
                if ancho == 1920:  # en el proyector se ven todas las salidas sin bajar
                    expect(self.pg.locator(".t-financiamiento tbody tr").last).to_be_in_viewport(ratio=1)
                self.decir("apruébalo")  # «Sí» y «No» van lado a lado: el «No» nunca queda escondido
                self.ultimo("¿Confirmas?")
                self.assertEqual(self.pg.evaluate("new Set([...document.querySelectorAll('.decision button')].map(b => b.getBoundingClientRect().top)).size"), 1)
                self.decir("no")
                self.ultimo("no decidí nada")


if __name__ == "__main__":
    unittest.main()
