"""Los plazos que se le escriben a Alba, en el navegador y sin micrófono (T31).

Preguntar por otro plazo es solo una pregunta: no reemplaza la alerta que anunció la inmobiliaria.
"""
import unittest

from servicios import CORREO, OBRA
from test_pantalla import CAPTURAS, expect
from un_origen import UnOrigen

SIN_MICROFONO = "navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('no', 'NotAllowedError'); }"


class Plazos(UnOrigen):
    def setUp(self):
        super().setUp()
        self.errores = []
        contexto = self.contexto()
        contexto.add_init_script(SIN_MICROFONO)
        self.pg = contexto.new_page()
        self.pg.on("pageerror", lambda e: self.errores.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.errores, [], "Errores de JavaScript"))
        self.entrar(self.pg)
        self.abrir_teclado()

    def abrir_teclado(self):
        """Como le pasa a la persona: intenta conversar, no hay micrófono ni voz, y sigue por escrito donde le dicen."""
        self.pg.locator("#alba-llamada button:visible").first.click()
        expect(self.pg.locator(".llamada-error")).to_contain_text("Sigue con Alba por texto")
        expect(self.pg.locator("#alba-texto")).to_be_visible()  # ahí mismo, sin apretar otro botón
        if CAPTURAS:
            self.pg.screenshot(path=f"{CAPTURAS}/plazos-sin-voz.png")

    def escribir(self, frase):
        self.pg.fill("#alba-texto", frase)
        self.pg.press("#alba-texto", "Enter")
        expect(self.pg.locator("#alba-oido")).to_contain_text(frase)

    def vigente(self):
        a = self.consejos(self.pg)[0]
        return a["id"], a["estado"], a["propuesta"]["evento"]["dias_pago"]

    def test_cada_plazo_da_su_cifra_por_teclado(self):
        for frase, dias, falta in (("¿Y si me pagan a sesenta días?", 60, 67), ("¿Y si me pagan a setenta y cinco?", 75, 315),
                                   ("No son 75 días, son 60", 60, 67)):
            with self.subTest(frase=frase):
                self.escribir(frase)
                expect(self.pg.locator(".bajada")).to_contain_text(f"a {dias} días")  # el título sube desde 0 y puede pasar por la otra cifra
                expect(self.pg.locator("h1")).to_contain_text(f"te faltan ${falta} millones")
                self.assertEqual(self.vigente()[2], dias)
        self.escribir("¿Y si me pagan a noventa días?")
        expect(self.pg.locator(".bajada")).to_contain_text("a 90 días")
        self.assertEqual(self.vigente()[2], 90)
        self.assertIn("Edificio T3", self.pg.locator("#consejo").inner_text())  # la misma obra de siempre
        self.saldo(self.api(self.pg, f"/api/caja/proyectos/{OBRA}/caja"), 419)

    def test_preguntar_no_pisa_lo_que_anuncio_la_inmobiliaria(self):
        self.pg.click("#ejemplo")
        self.assertEqual(self.pg.input_value("#texto"), CORREO)
        self.pg.click("#correo button.pri")
        expect(self.pg.locator("h1")).to_contain_text("te faltan $315 millones")
        antes = self.vigente()
        self.escribir("¿Y si me pagan a sesenta días?")
        self.pg.wait_for_timeout(6000)
        self.assertEqual(self.vigente(), antes)
        self.pg.reload()
        expect(self.pg.locator("h1")).to_contain_text("te faltan $315 millones")
        if CAPTURAS:
            self.pg.screenshot(path=f"{CAPTURAS}/plazos-alerta-sigue.png")

    def test_si_no_entiende_lo_dice_y_se_puede_seguir(self):
        self.escribir("a mil días")
        expect(self.pg.locator("#alba-linea")).to_contain_text("No")
        self.assertEqual(self.consejos(self.pg), [])  # ante la duda no inventa un plazo
        self.escribir("¿Y si me pagan a setenta y cinco días?")
        expect(self.pg.locator("h1")).to_contain_text("te faltan $315 millones")

    def test_con_dos_plazos_pregunta_y_entiende_la_respuesta(self):
        self.escribir("Nos pagan a 60 o 75 días")
        expect(self.pg.locator("#alba-linea")).to_contain_text("¿A cuántos días te van a pagar?")
        self.pg.wait_for_timeout(2000)
        self.assertEqual(self.consejos(self.pg), [])
        self.escribir("a 75")
        expect(self.pg.locator("h1")).to_contain_text("te faltan $315 millones")

    def test_otro_plazo_mientras_calcula_no_se_pierde(self):
        """La cifra en pantalla tiene que ser la de la última pregunta."""
        frenados = []
        self.pg.route("**/consejero", lambda r: r.continue_() if frenados else frenados.append(r))
        self.escribir("¿Y si me pagan a 75 días?")
        expect(self.pg.locator("#consejo")).to_have_js_property("inert", True)
        self.escribir("¿Y si me pagan a 60 días?")
        expect(self.pg.locator("#alba-linea")).to_contain_text("estoy calculando")  # no se queda callada
        self.pg.wait_for_timeout(500)
        frenados[0].continue_()
        expect(self.pg.locator(".bajada")).to_contain_text("a 60 días")  # el título sube desde 0 y, camino a 315, puede pasar por 67
        expect(self.pg.locator("h1")).to_contain_text("te faltan $67 millones")
        self.assertEqual(self.vigente()[2], 60)

    def test_la_respuesta_tardia_no_tapa_a_la_nueva(self):
        self.escribir("¿Y si me pagan a 75 días?")
        expect(self.pg.locator("h1")).to_contain_text("te faltan $315 millones")
        frenados = []
        self.pg.route("**/api/entender", frenados.append)
        self.escribir("ornitorrinco")  # no calza con ninguna regla: se le pregunta al modelo
        self.pg.wait_for_timeout(500)
        self.assertEqual(len(frenados), 1)
        self.escribir("compara las opciones")
        expect(self.pg.locator("#alba-linea")).to_contain_text("Comparé")
        frenados[0].fulfill(json={"accion": "ayuda"})
        self.pg.wait_for_timeout(1500)
        expect(self.pg.locator("#alba-linea")).to_contain_text("Comparé")


if __name__ == "__main__":
    unittest.main()
