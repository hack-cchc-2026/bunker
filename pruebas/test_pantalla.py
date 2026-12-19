"""El mismo guion, en el navegador: lo que ve y toca la persona en pantalla/consejo.html.

Necesita `pip install playwright` y Chrome; sin ellos se salta y lo dice. Parte del recorrido que armó el supervisor.
Con BUNKER_CAPTURAS=<carpeta> guarda una imagen de cada paso.
"""
import os
import shutil
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from servicios import (CORREO, MENSAJE_BANCO, MENSAJE_INMOBILIARIA, ORIGEN, RAIZ, ConServicios,
                       ModeloSimulado)

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:
    sync_playwright = None
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chrome"))), None)
CAPTURAS = os.environ.get("BUNKER_CAPTURAS")
MESES = "nov dic ene feb mar abr may jun jul".split()
GRIS, ROJO, VERDE = "#6b7a75", "#c2410c", "#008066"
A_30 = [460, 449, 441, 447, 440, 431, 435, 436, 419]
A_75 = [460, 10, -256, -305, -315, -289, -281, -229, -132]
TRASPASO = [460, 317, 86, 70, 60, 61, 77, 93, 124]
ELECTRICO_TRASPASO = [47, 7, -16, -32, -36, -32, -21, 0, 26]
FALTA = "En marzo de 2027 te faltan $315 millones"
COMPRA = [460, -271, -474, -428, -311, -285, -277, -225, -128]
A_LINEA = [460, 10, 0, 0, 0, 0, 0, 0, 0]
A_45 = [460, 230, 202, 190, 191, 195, 195, 223, 250]
# Lee un gráfico como el ojo: la altura de cada punto contra los montos del eje, y su color contra la leyenda.
LEER = """s => {
  const n = t => Number(t.replace('−', '-').replace(/[$.M ]/g, '')), eje = [...s.querySelectorAll('text.eje')];
  const y = eje.filter(t => t.textContent.includes('$')).map(t => [+t.getAttribute('y') - 5, n(t.textContent)]);
  const [[y0, v0], [y1, v1]] = [y[0], y.at(-1)], curvas = {}, tabla = {};
  const saldos = p => p.getAttribute('d').slice(1).split('L').map(q => v0 + (+q.split(' ')[1] - y0) * (v1 - v0) / (y1 - y0));
  for (const p of s.querySelectorAll('path.quieta')) curvas[p.getAttribute('stroke')] = saldos(p);
  // La curva que se mueve va dos veces: verde recortada sobre cero y roja recortada bajo cero.
  const con = [...s.querySelectorAll('path.con')], cero = +s.querySelector('line.cero').getAttribute('y1');
  const corte = p => { const r = s.querySelector(p.getAttribute('clip-path').slice(4, -1)).firstElementChild; return +r.getAttribute('y') + (p === con[0] ? +r.getAttribute('height') : 0); };
  if (con.length) curvas[con[0].getAttribute('stroke')] = saldos(con[0]);
  const tramos = !con.length || (con.length === 2 && con[0].getAttribute('d') === con[1].getAttribute('d') && con[1].getAttribute('stroke') === '#c2410c'
    && con.every(p => Math.abs(corte(p) - cero) < 0.1));
  const marca = s.querySelector('.mia text')?.textContent;
  const hex = c => '#' + c.match(/\\d+/g).slice(0, 3).map(x => (+x).toString(16).padStart(2, '0')).join('');
  const leyenda = Object.fromEntries([...s.querySelectorAll('.leyenda span')].map(l => [l.textContent, hex(l.querySelector('i').style.borderTopColor)]));
  const filas = [...s.querySelectorAll('table tr')].map(f => [...f.children].map(c => c.textContent));
  filas[0].slice(1).forEach((k, i) => tabla[k] = filas.slice(1).map(f => n(f[i + 1])));
  return {titulo: s.querySelector('h2').textContent, meses: eje.filter(t => !t.textContent.includes('$')).map(t => t.textContent), curvas, leyenda, tabla, tramos, marca};
}"""


class Archivos(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Pantalla(ConServicios):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        web = ThreadingHTTPServer(("127.0.0.1", 0), partial(Archivos, directory=RAIZ / "pantalla"))
        cls.addClassCleanup(web.server_close)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        cls.addClassCleanup(web.shutdown)
        cls.url = f"http://127.0.0.1:{web.server_port}/consejo.html"
        p = sync_playwright().start()
        cls.addClassCleanup(p.stop)
        cls.navegador = p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def abrir(self, ancho=1280, alto=900):
        pagina = self.navegador.new_page(viewport={"width": ancho, "height": alto})
        self.addCleanup(pagina.close)
        # La pantalla trae fijos los puertos del equipo: aquí se cambian por los de la prueba.
        js = (RAIZ / "pantalla" / "consejo.js").read_text(encoding="utf-8")
        for puerto, destino in ((":19005", self.API), (":19007", self.AGENTES)):
            self.assertIn(puerto, js)
            js = js.replace(puerto, ":" + destino.rsplit(":", 1)[1])
        pagina.route("**/consejo.js", lambda r: r.fulfill(body=js, content_type="text/javascript"))
        self.errores = []
        pagina.on("pageerror", lambda e: self.errores.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.errores, [], "Errores de JavaScript"))
        pagina.goto(self.url)
        return pagina

    def foto(self, pagina, nombre):
        self.assertFalse(pagina.locator("#error").is_visible(), pagina.locator("#error").inner_text())
        if CAPTURAS:
            pagina.screenshot(path=f"{CAPTURAS}/{nombre}.png", full_page=True)

    def ve(self, lugar, *textos):
        for t in textos:
            expect(lugar).to_contain_text(t)

    def curvas(self, pagina, titulo, **esperadas):
        """esperadas: color -> (nombre en la leyenda, saldo de cada mes). Admite 1 millón por redondeo."""
        pagina.wait_for_timeout(1100)  # la curva llega animada a su lugar
        g = pagina.locator("#consejo section", has=pagina.get_by_role("heading", name=titulo, exact=True)).evaluate(LEER)
        self.assertEqual(g["meses"], MESES)
        self.assertEqual(g["leyenda"], {nombre: globals()[color] for color, (nombre, _) in esperadas.items()})
        self.assertEqual(len(g["curvas"]), len(esperadas))
        self.assertTrue(g["tramos"], f"{titulo}: la curva debe ser verde sobre cero y roja bajo cero")
        if "VERDE" in esperadas:  # el primer mes ya está cerrado: la marca señala el peor de los que vienen
            self.assertEqual(g["marca"], f"{min(esperadas['VERDE'][1][1:]):+d}".replace("+", "$").replace("-", "−$") + " M")
        for color, (nombre, saldos) in esperadas.items():
            for donde, v in (("curva", g["curvas"][globals()[color]]), ("tabla", g["tabla"][nombre])):
                self.assertEqual(len(v), len(saldos))
                for mes, obtenido, esperado in zip(MESES, v, saldos):
                    self.assertAlmostEqual(obtenido, esperado, delta=1.1, msg=f"{titulo}, {nombre}, {donde}, {mes}")

    def dias_a_mano(self, pagina, dias="75"):
        pagina.click("text=Prefiero escribir los días")
        pagina.fill("#dias", dias)
        pagina.click("#evento button")

    def test_el_guion_en_la_pantalla(self):
        pg = self.abrir()
        main, opcion = pg.locator("#consejo"), lambda id: pg.locator(".opcion", has=pg.locator(f"input[value={id}]"))
        self.ve(main, "La caja alcanza", "$419 M")
        self.curvas(pg, "La caja de tu empresa", VERDE=("Proyección vigente", A_30))
        self.foto(pg, "1-calma")

        pg.click("#ejemplo")
        self.assertEqual(pg.input_value("#texto"), CORREO)
        pg.click("#correo button.pri")
        self.ve(pg.locator("h1"), FALTA)
        self.ve(pg.locator(".bajada"), "La inmobiliaria avisó que pagará a 75 días en vez de 30. Tu caja queda en rojo desde enero de 2027.")
        origen, cita = ORIGEN.split(" Su correo dice: «")
        self.ve(pg.locator(".leido"), cita.rstrip("». "), origen)
        self.ve(pg.locator(".leido"), "los pagos que vienen se atrasan igual. Si se atrasa solo este, en el peor mes quedan $2 millones")
        self.ve(pg.locator("aside"), "Acordar un calendario de pago con la inmobiliaria", "Pago a 45 días como máximo. Sin costo financiero.", "−$315 M", "$190 M")
        self.ve(pg.locator("#veredicto"), "A fin de mes, tu caja no baja de $190 millones y tu contratista tampoco queda en rojo.")
        fijas = {"GRIS": ("Pago a 30 días", A_30), "ROJO": ("Pago a 75 días, sin actuar", A_75)}
        electrico = {"GRIS": ("Como estaba", [47, 36, 25, 21, 21, 25, 32, 45, 55])}
        self.curvas(pg, "La caja de tu empresa", **fijas, VERDE=("Con esta opción", A_45))
        self.curvas(pg, "La caja de tu contratista", **electrico, VERDE=("Con esta opción", electrico["GRIS"][1]))
        self.ve(opcion("calendario"), "Recomendada", "Acordar un calendario de pago con la inmobiliaria", "45 días", "$190 M", "Sin costo financiero")
        self.ve(opcion("traspaso"), "Pagar más tarde a contratistas y proveedores", "$60 M", "−$36 M", "enero de 2027", "No la recomiendo")
        self.ve(opcion("compra"), "−$474 M", "No la recomiendo")
        self.ve(opcion("linea"), "Cuesta $15 M")
        self.foto(pg, "2-consejo")
        pg.check("input[value=traspaso]")
        # «Miren los dos gráficos. La constructora se salva. Pero el contratista eléctrico queda sin caja en enero.»
        self.curvas(pg, "La caja de tu empresa", **fijas, VERDE=("Con esta opción", TRASPASO))
        self.curvas(pg, "La caja de tu contratista", **electrico, VERDE=("Con esta opción", ELECTRICO_TRASPASO))
        self.ve(pg.locator("#veredicto"), "A fin de mes, tu caja no baja de $60 millones, pero tu contratista queda sin caja en enero de 2027.")
        self.foto(pg, "3-traspaso")
        pg.check("input[value=compra]")  # aquí la curva de la empresa sí baja de cero
        self.ve(pg.locator("#veredicto"), "Tu empresa queda sin caja en diciembre de 2026")
        self.curvas(pg, "La caja de tu empresa", **fijas, VERDE=("Con esta opción", COMPRA))
        pg.check("input[value=calendario]")

        self.assertEqual(pg.input_value("#mensaje"), MENSAJE_INMOBILIARIA)
        self.ve(pg.locator("footer"), "Bunker no envía mensajes: los envía una persona")
        pg.fill("#mensaje", pg.input_value("#mensaje") + " Quedamos atentos.")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        self.ve(pg.locator("h1"), "Falta la respuesta de la inmobiliaria")
        self.ve(pg.locator(".borrador"), "Quedamos atentos.")
        self.foto(pg, "4-aprobado")
        pg.reload()  # si alguien recarga en plena demo, sigue donde iba
        self.ve(pg.locator("h1"), "Falta la respuesta de la inmobiliaria")

        pg.fill("#persona", "Gerencia")
        pg.click("button[value=no]")
        self.ve(opcion("linea"), "Recomendada", "Cuesta $15 M")
        expect(opcion("calendario")).to_have_count(0)
        self.ve(pg.locator("h1"), FALTA)
        self.ve(pg.locator(".bajada"), "No aceptaron la propuesta anterior")
        self.ve(pg.locator("#veredicto"), "Tu caja llega justo a cero")
        self.assertEqual(pg.input_value("#mensaje"), MENSAJE_BANCO)
        self.curvas(pg, "La caja de tu empresa", **fijas, VERDE=("Con esta opción", A_LINEA))
        self.foto(pg, "5-linea")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        self.ve(pg.locator("h1"), "Falta la respuesta del banco")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=si]")
        self.ve(pg.locator("h1"), "Acuerdo aplicado a la caja")
        self.curvas(pg, "La caja de tu empresa", **fijas, VERDE=("Con lo acordado", A_LINEA))
        self.foto(pg, "6-aplicado")
        self.saldo(self.caja(), 0)

    def test_si_el_modelo_se_cae_se_sigue_a_mano(self):
        ModeloSimulado.caido = True
        pg = self.abrir()
        pg.click("#ejemplo")
        pg.click("#correo button.pri")
        self.ve(pg.locator("#error"), "Escribe los días a mano")
        self.dias_a_mano(pg)
        self.ve(pg.locator("h1"), FALTA)
        expect(pg.locator(".leido")).to_have_count(0)  # sin correo leído, no hay cita que mostrar

    def test_rechazar_exige_un_motivo(self):
        pg = self.abrir()
        self.dias_a_mano(pg)
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=rechazar]")
        self.ve(pg.locator("#error"), "motivo")
        pg.fill("#motivo", "Prefiero hablarlo antes")
        pg.click("button[value=rechazar]")
        self.ve(pg.locator("#consejo"), "rechazó la última propuesta", "Prefiero hablarlo antes")
        self.ve(pg.locator("h1"), "Si pagan a 75 días, te faltan $315 millones")  # rechazar no borra el atraso
        self.curvas(pg, "La caja de tu empresa", ROJO=("Pago a 75 días, sin actuar", A_75), VERDE=("Proyección vigente", A_30))
        self.saldo(self.caja(), 419)

    def test_corregir_el_plazo_no_traba_la_pantalla(self):
        pg = self.abrir()
        for aprobada in (False, True):  # con la propuesta sin decidir, y aprobada y con la caja cambiada
            self.dias_a_mano(pg)
            self.ve(pg.locator("h1"), "En marzo de 2027 te faltan $315 millones")
            if aprobada:
                pg.fill("#persona", "Gerencia")
                pg.click("button[value=aprobar]")
                self.ve(pg.locator("h1"), "Falta la respuesta")
                self.cerrar_mes()
                pg.reload()
            else:
                pg.click("text=Calcular de nuevo >> nth=0")
            pg.fill("#dias", "40")
            pg.click("#evento button")
            for _ in range(2):
                self.ve(pg.locator("h1"), "La caja alcanza")
                expect(pg.locator("#responder, #decidir")).to_have_count(0)
                expect(pg.locator("#correo")).to_be_visible()  # se puede seguir
                if not _:
                    self.ve(pg.locator("#error"), "Con pago a 40 días la caja igual alcanza")
                pg.reload()

    def test_si_la_caja_cambio_no_deja_aprobar_ni_aplicar(self):
        pg = self.abrir()
        self.dias_a_mano(pg)
        pg.fill("#mensaje", pg.input_value("#mensaje") + " Quedamos atentos.")
        pg.fill("#persona", "Gerencia")
        self.cerrar_mes()  # otra persona cierra diciembre mientras esta mira la propuesta
        pg.click("button[value=aprobar]")
        self.ve(pg.locator("#error"), "La caja cambió")
        self.assertIn("Quedamos atentos.", pg.input_value("#mensaje"))  # lo escrito no se pierde
        self.assertEqual(pg.input_value("#persona"), "Gerencia")
        for _ in range(2):
            self.ve(pg.locator("#decidir"), "La caja cambió después de esta propuesta")
            expect(pg.locator("button[value=aprobar]")).to_be_disabled()
            pg.check("input[value=linea]")  # cambiar de opción no lo habilita
            expect(pg.locator("button[value=aprobar]")).to_be_disabled()
            pg.reload()  # y tampoco recargar
        pg.click("#evento button")
        expect(pg.locator("button[value=aprobar]")).to_be_enabled()
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        expect(pg.locator("button[value=si]")).to_be_enabled()
        self.cerrar_mes()
        pg.reload()
        self.ve(pg.locator("#responder"), "La caja cambió después de esta propuesta")
        expect(pg.locator("button[value=si]")).to_be_disabled()
        expect(pg.locator("button[value=no]")).to_be_enabled()
        expect(pg.locator("#evento button")).to_be_visible()

    def test_una_pestana_vieja_no_anula_el_acuerdo(self):
        pg = self.abrir()
        self.dias_a_mano(pg)
        expect(pg.locator("#decidir")).to_be_visible()
        otra = self.abrir()
        expect(otra.locator("#decidir")).to_be_visible()
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        expect(pg.locator("#responder")).to_be_visible()
        otra.click("text=Calcular de nuevo >> nth=0")
        otra.fill("#dias", "40")
        otra.click("#evento button")
        self.ve(otra.locator("#error"), "Otra persona ya decidió o cambió este caso")
        expect(otra.locator("#responder")).to_be_visible()
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=si]")
        self.ve(pg.locator("h1"), "Acuerdo aplicado")

    def test_un_no_aceptaron_a_medias_se_puede_reintentar(self):
        pg = self.abrir()
        self.dias_a_mano(pg)
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=aprobar]")
        self.ve(pg.locator("h1"), "Falta la respuesta")

        def a_medias(ruta):  # como si el agente se hubiera caído después de anotar el «no»
            r = ruta.fetch()
            avisos = r.json()
            avisos[0]["propuesta"]["seguimiento"], avisos[0]["vigente"] = "no_aceptado", None
            ruta.fulfill(response=r, json=avisos)
        pg.route("**/avisos?*", a_medias)
        pg.reload()
        self.ve(pg.locator("#responder"), "falta la propuesta que sigue")
        expect(pg.locator("button[value=si]")).to_be_disabled()
        expect(pg.locator("#evento button")).to_be_visible()
        pg.unroute("**/avisos?*")
        pg.fill("#persona", "Gerencia")
        pg.click("button[value=no]")
        self.ve(pg.locator("#consejo"), "No aceptaron la propuesta anterior", "línea de crédito", "$319 M")

    def rechazar(self):
        pg = self.abrir()
        self.dias_a_mano(pg)
        pg.fill("#persona", "Gerencia")
        pg.fill("#motivo", "Prefiero hablarlo antes")
        pg.click("button[value=rechazar]")
        self.ve(pg.locator("h1"), "Si pagan a 75 días, te faltan $315 millones")
        return pg

    def test_tras_rechazar_si_la_caja_cambio_no_muestra_cifras_viejas(self):
        pg = self.rechazar()
        self.cerrar_mes(menos=20)
        pg.reload()
        self.ve(pg.locator("h1"), "La caja cambió: hay que calcular de nuevo")
        self.ve(pg.locator(".bajada"), "75 días", "Prefiero hablarlo antes")
        self.assertNotIn("315", pg.locator("#consejo").inner_text())
        self.assertEqual(pg.input_value("#dias"), "75")
        pg.click("#evento button")
        expect(pg.locator("button[value=aprobar]")).to_be_enabled()

    def test_tras_rechazar_si_con_otro_plazo_alcanza_deja_de_alertar(self):
        pg = self.rechazar()
        self.dias_a_mano(pg, "40")
        self.ve(pg.locator("#error"), "Con pago a 40 días la caja igual alcanza")
        for _ in range(2):
            self.ve(pg.locator("h1"), "La caja alcanza")
            self.assertNotIn("rechazó", pg.locator("#consejo").inner_text())
            pg.reload()

    def test_preguntar_por_otro_plazo_no_apaga_un_atraso_anunciado(self):
        self.correo()
        pg = self.abrir()
        pg.click("text=Calcular de nuevo >> nth=0")  # primero con la propuesta sin decidir
        pg.fill("#dias", "40")
        pg.click("#evento button")
        self.ve(pg.locator("#error"), "La alerta sigue", "rechaza esta propuesta")
        pg.fill("#dias", "60")  # un plazo intermedio se responde, pero no rebaja la alerta
        pg.click("#evento button")
        self.ve(pg.locator("#error"), "Con pago a 60 días faltarían $67 millones en febrero de 2027", "La alerta sigue")
        self.ve(pg.locator("h1"), "En marzo de 2027 te faltan $315 millones")
        pg.fill("#persona", "Gerencia")
        pg.fill("#motivo", "Prefiero hablarlo antes")
        pg.click("button[value=rechazar]")
        self.ve(pg.locator("h1"), "Si pagan a 75 días, te faltan $315 millones")
        self.dias_a_mano(pg, "40")
        self.ve(pg.locator("#error"), "La alerta sigue")
        self.ve(pg.locator("h1"), "Si pagan a 75 días, te faltan $315 millones")
        self.cerrar_mes(menos=20)
        pg.reload()
        self.ve(pg.locator("h1"), "La caja cambió: hay que calcular de nuevo")
        expect(pg.locator("#texto")).to_be_visible()  # aquí también se puede pegar el correo nuevo
        self.foto(pg, "caja-cambiada-tras-rechazar")

    def test_en_el_celular_nada_se_sale(self):
        pg = self.abrir(390, 844)
        self.dias_a_mano(pg)
        self.ve(pg.locator("h1"), FALTA)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
        self.foto(pg, "celular")


if __name__ == "__main__":
    unittest.main()
