"""La caja como planilla (pantalla/planilla.html), con Alba al lado: el camino de la demo y los casos que antes la trababan."""
import unittest

import test_pantalla
from test_pantalla import expect


class Planilla(unittest.TestCase):
    """Usa los servicios de Pantalla sin repetir sus pruebas."""

    @classmethod
    def setUpClass(cls):
        cls.base = test_pantalla.Pantalla
        cls.base.setUpClass()
        cls.addClassCleanup(cls.base.doClassCleanups)

    def setUp(self):
        self.p = self.base("test_el_guion_en_la_pantalla")
        self.p.setUp()
        self.pg = self.base.navegador.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(self.pg.close)
        self.errores = []
        self.pg.on("pageerror", lambda e: self.errores.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.errores, []))
        self.pg.goto(self.base.url.replace("consejo.html", "planilla.html"))

    def ve(self, lugar, *textos):
        for t in textos:
            expect(self.pg.locator(lugar)).to_contain_text(t)

    def firmar(self, valor):
        self.pg.fill("#persona", "Gerencia")
        self.pg.click(f"button[value={valor}]")

    def fila(self, caja):
        return self.pg.locator(f".{caja} .fila.con span").all_inner_texts()

    def test_del_correo_al_acuerdo(self):
        self.ve("h1", "La caja alcanza")
        self.pg.click("#ejemplo")
        self.pg.click("#correo button.pri")
        self.ve("h1", "En marzo de 2027 te faltan $315 millones")
        self.ve("#hizo li:last-child", "Tu decisión")
        self.assertIn("190", self.fila("empresa"))
        self.pg.check("input[value=traspaso]")
        self.ve("#veredicto", "tu contratista queda sin caja en enero de 2027")
        self.assertIn("60", self.fila("empresa"))
        self.assertIn("−36", self.fila("contratista"))
        self.pg.check("input[value=calendario]")
        self.firmar("aprobar")
        self.ve("h1", "Falta la respuesta de la inmobiliaria")
        self.firmar("no")
        self.ve("#consejo", "No aceptaron la propuesta anterior", "Hasta $319 M", "$15 M")
        self.firmar("aprobar")
        self.ve("h1", "Falta la respuesta del banco")
        self.firmar("si")
        self.ve("h1", "Acuerdo aplicado a la caja")

    def test_corregir_el_plazo_no_la_traba(self):
        self.p.dias_a_mano(self.pg)
        self.ve("h1", "te faltan $315 millones")
        self.pg.click("summary:has-text('Calcular de nuevo')")
        self.pg.fill("#dias", "40")
        self.pg.click("#evento button")
        self.ve("h1", "La caja alcanza")
        expect(self.pg.locator("#decidir, #responder")).to_have_count(0)

    def test_si_la_caja_cambio_no_deja_aplicar(self):
        self.p.dias_a_mano(self.pg)
        self.firmar("aprobar")
        self.ve("h1", "Falta la respuesta")
        self.p.cerrar_mes()
        self.pg.reload()
        self.ve("#responder", "La caja cambió después de esta propuesta")
        expect(self.pg.locator("button[value=si]")).to_be_disabled()
        expect(self.pg.locator("#evento button")).to_be_visible()

    def test_un_caso_sigue_en_la_otra_pantalla(self):
        """Parte en la planilla, sigue en el centro de mando y vuelve, siempre en la misma obra."""
        self.p.dias_a_mano(self.pg)
        self.ve("h1", "te faltan $315 millones")
        obra = self.pg.url.partition("?")[2]
        self.pg.click("nav a:has-text('Atraso de pago')")
        self.ve("h1", "te faltan $315 millones")
        self.assertIn("mando.html", self.pg.url)
        self.assertEqual(self.pg.url.partition("?")[2], obra)
        self.firmar("aprobar")
        self.ve("h1", "Falta la respuesta de la inmobiliaria")
        self.pg.click("nav a:has-text('Planilla')")
        self.assertIn("planilla.html", self.pg.url)
        self.ve("h1", "Falta la respuesta de la inmobiliaria")

    def test_si_la_caja_cambio_no_deja_aprobar(self):
        self.p.dias_a_mano(self.pg)
        expect(self.pg.locator("#decidir")).to_be_visible()
        self.p.cerrar_mes()
        self.firmar("aprobar")   # la pestaña aún no sabe que la caja cambió
        expect(self.pg.locator("#error")).to_be_visible()
        expect(self.pg.locator("button[value=aprobar]")).to_be_disabled()
        expect(self.pg.locator("#responder")).to_have_count(0)

    def test_despues_de_rechazar_se_calcula_de_nuevo(self):
        self.p.dias_a_mano(self.pg)
        self.pg.fill("#motivo", "Prefiero negociar")
        self.firmar("rechazar")
        expect(self.pg.locator("#decidir")).to_have_count(0)
        self.p.dias_a_mano(self.pg)
        expect(self.pg.locator("#decidir")).to_be_visible()

    def test_rechazar_y_preguntar_otro_plazo_no_apaga_el_atraso(self):
        self.p.correo()
        self.pg.reload()
        self.pg.click("summary:has-text('Calcular de nuevo')")  # primero con la propuesta sin decidir
        self.pg.fill("#dias", "40")
        self.pg.click("#evento button")
        self.ve("#error", "La alerta sigue", "rechaza esta propuesta")
        self.ve("h1", "te faltan $315 millones")
        expect(self.pg.locator("#decidir")).to_be_visible()
        self.pg.fill("#motivo", "Prefiero hablarlo antes")
        self.firmar("rechazar")
        self.ve("h1", "Si pagan a 75 días, te faltan $315 millones")
        self.p.dias_a_mano(self.pg, "40")
        self.ve("#error", "La alerta sigue")
        self.ve("h1", "Si pagan a 75 días, te faltan $315 millones")
        self.p.cerrar_mes(menos=20)
        self.pg.reload()
        self.ve("h1", "La caja cambió: hay que calcular de nuevo")
        self.ve(".bajada", "75 días", "Prefiero hablarlo antes")
        self.assertNotIn("315", self.pg.locator("#consejo").inner_text())
        expect(self.pg.locator(".espera")).to_have_count(1)  # una sola cosa por hacer
        expect(self.pg.locator("#texto")).to_be_visible()  # y se puede pegar un correo nuevo
        self.assertEqual(self.pg.input_value("#dias"), "75")
        self.pg.click("#evento button")
        expect(self.pg.locator("button[value=aprobar]")).to_be_enabled()

    def test_una_pestana_vieja_no_anula_el_acuerdo(self):
        self.p.dias_a_mano(self.pg)
        expect(self.pg.locator("#decidir")).to_be_visible()
        otra = self.p.abrir()   # la otra pantalla, sobre el mismo caso
        expect(otra.locator("#decidir")).to_be_visible()
        otra.fill("#persona", "Gerencia")
        otra.click("button[value=aprobar]")
        expect(otra.locator("#responder")).to_be_visible()
        self.pg.click("summary:has-text('Calcular de nuevo')")
        self.pg.fill("#dias", "40")
        self.pg.click("#evento button")
        self.ve("#error", "Otra persona ya decidió o cambió este caso")
        self.firmar("si")
        self.ve("h1", "Acuerdo aplicado a la caja")

    def test_la_decision_completa_se_ve_sin_bajar(self):
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.p.correo()
        self.pg.reload()
        self.ve(".portada", "marzo de 2027 te faltan $315 millones", "14 de febrero", "enero de 2027", "Acordar un calendario de pago", "$190 M", "Sin costo financiero", "Gerente de finanzas", "Aprobar no envía nada")
        fondo = "e => e.getBoundingClientRect().bottom"
        self.assertLess(self.pg.locator("#revisar").evaluate(fondo), 900)
        self.pg.click("#revisar")
        expect(self.pg.locator("input[name=opcion]:checked")).to_be_focused()
        expect(self.pg.locator(".opciones")).to_be_in_viewport()

    def test_sin_costo_es_solo_para_cero(self):
        """Un costo chico no se redondea a gratis, y uno que falta se dice. Se cambia solo lo que responde el servicio."""
        self.p.correo()

        def con_costos(ruta):
            r = ruta.fetch()
            avisos = r.json()
            for a in avisos:
                for o in (a.get("propuesta") or {}).get("opciones", []):
                    o["costo"] = {"calendario": .396, "traspaso": 0, "compra": None, "linea": 15}[o["id"]]
            ruta.fulfill(response=r, json=avisos)
        self.pg.route("**/avisos?*", con_costos)
        opcion = lambda id: f"label:has(input[value={id}])"
        self.pg.reload()
        self.ve(".salida", "Menos de $1 millón")
        for id, dice in (("calendario", "Menos de $1 millón"), ("traspaso", "Sin costo"), ("compra", "Costo sin calcular"), ("linea", "$15 M")):
            self.ve(opcion(id), dice)
        self.pg.goto(self.base.url)
        self.ve(".consejo", "Cuesta menos de $1 millón")
        for id, dice in (("calendario", "Cuesta menos de $1 millón"), ("traspaso", "Sin costo financiero"), ("compra", "Costo sin calcular"), ("linea", "Cuesta $15 M")):
            self.ve(opcion(id), dice)

    def test_la_opcion_elegida_muestra_el_limite_y_la_ley(self):
        """Los 190 millones son de fin de mes y la ley tiene algo que decir: se lee junto al resultado, en las dos pantallas."""
        fechas, ley = "hay que fijar la fecha de cada pago", "La ley da 30 días desde que se recibe la factura"
        self.p.correo()
        for pagina in ("planilla", "mando"):
            for ancho in (1366, 1920, 390):
                with self.subTest(pagina=pagina, ancho=ancho):
                    self.pg.set_viewport_size({"width": ancho, "height": 800})
                    self.pg.goto(self.base.url.replace("consejo.html", f"{pagina}.html"))
                    self.ve("#veredicto", "no baja de $190 millones", fechas, "Si llega entero en el segundo, podrían faltar $67 millones en febrero de 2027", ley, "No es asesoría legal")
                    self.pg.check("input[value=traspaso]")
                    self.ve("#veredicto", "la ley no permite acordar un pago a más de 30 días")
                    expect(self.pg.locator("#veredicto")).not_to_contain_text(fechas)
                    self.pg.check("input[value=linea]")
                    expect(self.pg.locator("#veredicto .salvedad")).to_have_count(1)  # solo la del cupo: ni fechas ni ley
                    self.ve("#veredicto .salvedad", "Supone que el banco presta todo el monto")
                    self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)

    def test_en_el_celular_las_dos_tablas_muestran_los_mismos_meses(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.p.dias_a_mano(self.pg)
        expect(self.pg.locator("#decidir")).to_be_visible()
        lugar = "[...document.querySelectorAll('.grafico')].map(g => Math.round(g.scrollLeft))"
        a, b = self.pg.evaluate(lugar)
        self.assertGreater(a, 0)   # parte en el peor mes, no en noviembre
        self.assertEqual(a, b)
        for tabla, x in (("contratista", 40), ("empresa", 200)):   # al mover una, la otra la sigue
            self.pg.evaluate(f"document.querySelector('.grafico.{tabla}').scrollLeft = {x}")
            self.pg.wait_for_function(f"{lugar}.every(v => v === {x})")
        self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)


if __name__ == "__main__":
    unittest.main()
