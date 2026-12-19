"""Aprobar, rechazar y pasar al plan B, desde el centro de mando y desde la planilla (T36).

Cada paso se mira en las dos pantallas, recargadas: deben contar el mismo caso, con la misma alternativa y el mismo costo.
Que la inmobiliaria diga que no y que la empresa rechace son cosas distintas: solo lo primero trae un plan B.
"""
import unittest

from servicios import ELECTRICO, OBRA
from test_pantalla import CAPTURAS, expect
from un_origen import LOGIN, LUIS, UnOrigen

MANDO, PLANILLA = "mando.html", "planilla.html"
FALTA, SIGUE = "En marzo de 2027 te faltan $315 millones", "Si pagan a 75 días, te faltan $315 millones"
# Lo que se lee de una opción, sin el orden ni las palabras propias de cada pantalla.
CASO = """() => {
  const de = e => { const t = e.textContent; return [e.querySelector('input').value, e.querySelector('input').checked, t.includes('Recomendada'),
    (t.match(/[−]?\\$[\\d.]+ M/g) ?? []).sort()]; };
  return {titulo: document.querySelector('h1').textContent, opciones: [...document.querySelectorAll('label.opcion')].map(de),
    mensaje: document.querySelector('#mensaje')?.value ?? document.querySelector('.borrador')?.textContent ?? null};
}"""


class Decision(UnOrigen):
    def empezar(self):
        self.reiniciar()
        self.errores = []
        navegador = self.contexto()  # las dos pantallas comparten la sesión
        self.hojas = {}
        for pagina in (MANDO, PLANILLA):
            pg = self.hojas[pagina] = navegador.new_page()
            pg.on("pageerror", lambda e: self.errores.append(str(e)))
            if self.hojas.keys() == {MANDO}:
                self.entrar(pg)
            else:
                pg.goto(f"{self.WEB}/{pagina}")
            expect(pg.locator("h1")).to_be_visible()
        self.pg = self.hojas[MANDO]

    def desde_cada_pantalla(self, recorrido):
        """El mismo recorrido, partiendo de cero en cada pantalla."""
        for pagina in (MANDO, PLANILLA):
            with self.subTest(desde=pagina):
                self.empezar()
                recorrido(self.hojas[pagina])
                self.assertEqual(self.errores, [], "Errores de JavaScript")

    def caja_de(self, obra=OBRA):
        return self.api(self.pg, f"/api/caja/proyectos/{obra}/caja")

    def ve(self, pg, lugar, *textos):
        for t in textos:
            expect(pg.locator(lugar)).to_contain_text(t)

    def firmar(self, pg, valor, motivo=None):
        if not LOGIN:  # con sesión firma quien entró: no hay dónde escribir otro nombre
            pg.fill("#persona", "Ana Rojas")
        if motivo:
            pg.fill("#motivo", motivo)
        pg.click(f"button[value={valor}]")

    def pegar_correo(self, pg):
        pg.click("#ejemplo")
        pg.click("#correo button.pri")
        self.ve(pg, "h1", FALTA)

    def iguales(self, titulo, nombre=None):
        """Recarga las dos pantallas y comprueba que cuentan lo mismo. Devuelve lo que muestran."""
        vistas = []
        for pagina, pg in self.hojas.items():
            pg.reload()
            self.ve(pg, "h1", titulo)
            pg.wait_for_timeout(1100)  # las cifras del centro de mando llegan animadas
            self.assertFalse(pg.locator("#error").is_visible(), pg.locator("#error").inner_text())
            vistas.append(pg.evaluate(CASO))
            if CAPTURAS and nombre:
                pg.screenshot(path=f"{CAPTURAS}/{nombre}-{pagina.partition('.')[0]}.png", full_page=True)
        self.assertEqual(*vistas)
        return vistas[0]

    def casos(self):
        """Del más antiguo al más nuevo: (estado, seguimiento, opción)."""
        return [(a["estado"], a["propuesta"]["seguimiento"], a["propuesta"]["opcion"]) for a in reversed(self.consejos(self.pg))]

    def oficial(self, peor):
        """La caja que guarda la API, la de la obra. La del contratista no cambia en este caso."""
        self.saldo(self.caja_de(), peor)
        self.saldo(self.caja_de(ELECTRICO), 21)

    def test_aprobar_no_cambia_la_caja_y_el_no_trae_el_plan_b(self):
        def recorrido(pg):
            antes = self.caja_de()
            self.pegar_correo(pg)
            caso = self.iguales(FALTA, "1-aviso")
            self.assertEqual([o[:3] for o in caso["opciones"] if o[1]], [["calendario", True, True]])
            self.firmar(pg, "aprobar")
            self.ve(pg, "h1", "Falta la respuesta de la inmobiliaria")
            self.iguales("Falta la respuesta de la inmobiliaria", "2-aprobado")
            self.assertEqual(self.caja_de(), antes)  # ni un peso: aprobar solo deja listo el mensaje
            self.assertEqual(self.casos(), [("aprobado", "espera_respuesta", "calendario")])

            self.firmar(pg, "no")
            self.ve(pg, "h1", FALTA)
            caso = self.iguales(FALTA, "3-plan-b")
            elegida, = [o for o in caso["opciones"] if o[1]]
            self.assertEqual(elegida[:3], ["linea", True, True])
            self.assertEqual(elegida[3], ["$0 M", "$15 M", "$21 M", "$319 M"])
            self.assertNotIn("calendario", [o[0] for o in caso["opciones"]])
            for hoja in self.hojas.values():
                self.ve(hoja, ".bajada", "No aceptaron la propuesta anterior")
            self.assertEqual(self.caja_de(), antes)
            self.assertEqual(self.casos(), [("aprobado", "no_aceptado", "calendario"), ("pendiente", "espera_decision", "linea")])
            self.assertEqual(self.iguales(FALTA), caso)  # recargar otra vez no cambia ni duplica nada
            self.assertEqual(len(self.casos()), 2)

            self.firmar(pg, "aprobar")
            self.ve(pg, "h1", "Falta la respuesta del banco")
            self.iguales("Falta la respuesta del banco")
            self.assertEqual(self.caja_de(), antes)
            self.firmar(pg, "si")
            self.ve(pg, "h1", "Acuerdo aplicado a la caja")
            self.iguales("Acuerdo aplicado a la caja", "4-aplicado")
            self.oficial(0)  # recién ahora cambia
            self.assertEqual(len(self.casos()), 2)
        self.desde_cada_pantalla(recorrido)

    def test_rechazar_en_la_empresa_no_es_una_negativa_de_la_inmobiliaria(self):
        def recorrido(pg):
            antes = self.caja_de()
            self.pegar_correo(pg)
            self.firmar(pg, "rechazar", "Prefiero hablarlo antes")
            self.ve(pg, "h1", SIGUE)
            self.assertEqual(self.iguales(SIGUE, "5-rechazado")["opciones"], [])  # sin plan B: nadie de afuera dijo que no
            for hoja in self.hojas.values():
                self.ve(hoja, ".bajada", "Ana Rojas rechazó la última propuesta: «Prefiero hablarlo antes»")
                self.assertNotIn("No aceptaron", hoja.locator("body").inner_text())
            self.assertEqual(self.casos(), [("rechazado", "cerrado", "calendario")])
            self.assertEqual(self.caja_de(), antes)
        self.desde_cada_pantalla(recorrido)

    def test_rechazar_el_plan_b_deja_la_alerta(self):
        def recorrido(pg):
            antes = self.caja_de()
            self.pegar_correo(pg)
            self.firmar(pg, "aprobar")
            self.ve(pg, "h1", "Falta la respuesta de la inmobiliaria")
            self.firmar(pg, "no")
            expect(pg.locator("input[value=linea]")).to_be_checked()
            self.firmar(pg, "rechazar", "No quiero más deuda")
            self.ve(pg, "h1", SIGUE)
            self.iguales(SIGUE)
            for hoja in self.hojas.values():
                self.ve(hoja, ".bajada", "«No quiero más deuda»")
            self.assertEqual(self.casos(), [("aprobado", "no_aceptado", "calendario"), ("rechazado", "cerrado", "linea")])
            self.assertEqual(self.caja_de(), antes)
        self.desde_cada_pantalla(recorrido)

    def test_anotar_el_no_en_las_dos_pantallas_no_duplica_el_plan_b(self):
        def recorrido(pg):
            otra, = [h for h in self.hojas.values() if h is not pg]
            self.pegar_correo(pg)
            self.firmar(pg, "aprobar")
            self.ve(pg, "h1", "Falta la respuesta de la inmobiliaria")
            otra.reload()
            expect(otra.locator("#responder")).to_be_visible()
            self.firmar(pg, "no")
            expect(pg.locator("input[value=linea]")).to_be_checked()
            self.firmar(otra, "no")  # esta pestaña aún no sabe que ya se anotó
            self.ve(otra, "#error", "Otra persona ya decidió o cambió este caso")
            expect(otra.locator("input[value=linea]")).to_be_checked()
            self.iguales(FALTA)
            self.assertEqual([c[2] for c in self.casos()], ["calendario", "linea"])
        self.desde_cada_pantalla(recorrido)

    @unittest.skipUnless(LOGIN, "El servidor no tiene login")
    def test_queda_a_nombre_de_quien_entro_y_quien_propone_no_aprueba(self):
        self.empezar()
        self.pegar_correo(self.pg)
        luis = self.contexto().new_page()
        self.entrar(luis, LUIS)
        self.ve(luis, "h1", FALTA)
        aviso = self.consejos(self.pg)[0]["id"]
        self.api(luis, f"/api/agentes/avisos/{aviso}/decidir", {"estado": "aprobado", "persona": "Ana"}, espera=403)
        self.assertEqual(self.casos(), [("pendiente", "espera_decision", "calendario")])
        self.firmar(self.pg, "aprobar")
        self.ve(self.pg, "h1", "Falta la respuesta de la inmobiliaria")
        self.assertEqual(self.consejos(self.pg)[0]["decidido_por"], "Ana Rojas")


if __name__ == "__main__":
    unittest.main()
