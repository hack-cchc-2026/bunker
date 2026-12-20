"""La oficina de los agentes: muestra lo que pasó de verdad, con todos los servicios andando y datos inventados."""
import json
import re
import sys
import time
import unittest

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

sys.path.insert(0, str(RAIZ / "backend"))
from levantar import OBRA, Backend  # noqa: E402

CINCO = ("caja", "financiamiento", "contratos", "materiales", "planificacion")


class Publicos(unittest.TestCase):
    def test_las_cifras_de_economia_son_las_del_repositorio(self):
        def leer(ruta):
            return json.loads((RAIZ / ruta).read_text(encoding="utf-8"))
        eco, tpm, macro = leer("pantalla/agentes-economia.json"), leer("datos/tpm.json"), leer("datos/macro-cchc.json")
        variables = {v["id"]: v for v in leer("datos/variables.json")["variables"]}
        self.assertEqual(eco["chile"]["tpm"], {"antes_pct": tpm["antes_pct"], "ahora_pct": tpm["ahora_pct"], "fecha": tpm["desde"]})
        for cifra, clave in zip(eco["mundo"]["cifras"], ("dolar", "cobre"), strict=True):
            self.assertTrue(variables[clave]["valor_hoy"].startswith(cifra["valor"]))
            self.assertIn(cifra["fecha"][-10:], variables[clave]["valor_hoy"])
        camara = {c["id"]: c["hoy"] for c in macro["cifras"]}
        for c in eco["chile"]["cifras"][1:]:
            numero = float(re.match(r"−?[\d.,]+", c["valor"])[0].replace("−", "-").replace(".", "").replace(",", "."))
            self.assertEqual(numero, camara[c["id"]]["valor"])
            self.assertTrue(c["fuente"].endswith(f"página {camara[c['id']]['pagina']}"))
            self.assertTrue(c["url"].startswith(macro["informes"][camara[c["id"]]["informe"]]["url"]))
        for sala in ("mundo", "chile", "comuna", "normas"):
            for c in eco[sala]["cifras"]:
                self.assertTrue(c["fecha"] and c["fuente"] and c["url"].startswith("https://"), c)

    def test_alba_no_se_disfraza(self):
        extras = re.search(r"const EXTRAS = \[(.*?)\]", (RAIZ / "pantalla/agentes.js").read_text(encoding="utf-8"))[1]
        self.assertNotIn("alba", extras)
        self.assertEqual(len(extras.split(",")), len(list((RAIZ / "pantalla/oficina").glob("extra_*.png"))))


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class Oficina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = sync_playwright().start()
        cls.addClassCleanup(cls.p.stop)
        cls.navegador = cls.p.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.navegador.close)

    def levantar(self, demo=True):
        self.b = Backend(demo=demo)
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
        expect(self.pg.get_by_role("button", name="Ver de nuevo")).to_be_enabled(timeout=20000)

    def estados(self, quienes=CINCO):
        return {q: self.pg.locator(f"[data-quien={q}]").get_attribute("data-estado") for q in quienes}

    def test_correo_y_pregunta_en_cada_pantalla(self):
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.levantar()
                self.abrir(ancho, alto)
                self.assertEqual(self.pg.get_attribute("body", "data-lista"), "si")  # todos llegan caminando a donde tienen que ir
                expect(self.pg.locator("#relato")).to_contain_text("Todavía no ha pasado nada")
                expect(self.pg.get_by_role("button", name="Ver de nuevo")).to_be_disabled()
                self.assertEqual(set(self.estados().values()), {"quieto"})

                self.b.correo("Pagaremos a 75 días.")
                self.contado("Llegó un correo")
                self.assertEqual(set(self.estados().values()), {"hecho"})
                if ancho > 980:
                    self.assertEqual(self.tapadas(), [])
                relato = self.pg.locator("#relato")
                for a in self.b.avisos():  # el primero de cada agente, con su título real
                    if a["clave"] in ("caja/falta", "financiamiento/pago/salida"):
                        expect(relato).to_contain_text(a["titulo"][1:])
                expect(relato).to_contain_text(re.compile("El buzón leyó: pagarán a 75\\sdías.*a los cinco a la vez.*segunda fuente.*línea roja.*Nada se envía", re.S))
                expect(self.pg.locator("#duracion")).to_have_text(re.compile(r"^Reproducido más lento\. Duración real: [\d,]+\ss$"))

                self.b.decir("¿Hago factoring o pongo caja propia?")
                self.contado("Una pregunta a Alba")
                self.assertEqual(self.estados(), {q: "hecho" if q == "financiamiento" else "quieto" for q in CINCO})
                expect(relato).to_contain_text("Alba lo entendió con reglas")
                self.b.decir("¿Qué dice la Cámara?")
                expect(relato).to_contain_text("informe de la Cámara", timeout=15000)
                self.contado("Una pregunta a Alba")
                self.assertEqual(set(self.estados().values()), {"quieto"})
                expect(relato).to_contain_text("No consultó a ninguno de los cinco agentes")
                self.b.decir("¿Dónde dice el contrato que son 30 días?")
                self.contado("Una pregunta a Alba")
                expect(relato).to_contain_text(re.compile("Alba abrió los documentos de la obra.*citó el documento", re.S))
                self.assertEqual(set(self.estados().values()), {"quieto"})
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                if ancho > 980:  # el nombre de cada puesto se lee entero y ninguno tapa a otro
                    self.assertEqual(self.tapadas(), [])
                self.assertEqual(self.fallas, [])

    def tapadas(self):
        return self.pg.evaluate("""() => { const c = document.querySelector('#oficina').getBoundingClientRect(), r = [...document.querySelectorAll('.sala:not([inert]) :is(.etq:not(.fuera), .puerta span), #salas')].map(e => [e.dataset.quien || e.id || 'puerta', e.getBoundingClientRect()]).filter(([, x]) => x.width);
                        return r.flatMap(([a, x], i) => [...(x.left < c.left || x.right > c.right || x.top < c.top ? [a + ' se sale'] : []), ...r.slice(i + 1).filter(([, y]) => x.left < y.right && y.left < x.right && x.top < y.bottom && y.top < x.bottom).map(([b]) => a + ' tapa a ' + b)]); }""")

    def test_aprobar_falla_y_repetir(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        self.abrir()
        expect(self.pg.locator("#relato")).to_contain_text("Puedes repetirlo")  # al recargar no se anima sola una historia vieja
        gerente = self.pg.locator("[data-quien=gerente] span")
        expect(gerente).to_have_text("Espera el aviso de Alba")  # es una persona que decide: no descansa como un agente
        self.pg.get_by_role("button", name="Ver de nuevo").click()
        self.contado("Llegó un correo")
        for frase in ("¿Hago factoring o pongo caja propia?", "apruébalo"):
            self.b.decir(frase)
            self.contado("Una pregunta a Alba")
        expect(gerente).to_have_text("Decide")  # Alba pidió confirmar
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
        self.assertTrue(self.b.conversacion())  # el gerente tiene su pantalla abierta: Alba le habla a raíz del correo
        expect(self.pg.locator("body[data-reproduce]")).to_have_count(0, timeout=40000)
        expect(self.pg.locator("#relato")).to_contain_text("Alba habló primero")
        tardo = time.monotonic() - parte
        expect(self.pg.locator("[data-quien=gerente] span")).to_have_text("Decide")
        print(f"\nCorreo y aviso de Alba: {tardo:.1f} s")
        self.assertLess(tardo, 20)
        self.pg.get_by_role("button", name="Ver de nuevo").click()
        self.b.decir("¿Hago factoring o pongo caja propia?")
        expect(self.pg.locator("#titulo")).to_have_text("Una pregunta a Alba", timeout=5000)

    def test_preguntas_rapidas_dos_veces_cada_una(self):
        self.levantar()
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            self.abrir(ancho, alto)
            expect(self.pg.locator("[data-rapida]:visible")).to_have_count(4)
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
            if ancho > 980:
                self.assertGreater(self.pg.locator("#relato").bounding_box()["height"], 150)
                self.assertLessEqual(self.pg.evaluate("document.querySelector('#pie').getBoundingClientRect().bottom - innerHeight"), 0)
        self.abrir(1920, 1080)
        obra = self.pg.get_by_role("button", name="¿Cómo está la obra si me pagan a 75 días?")
        caja = self.pg.get_by_role("button", name="¿Factoring o caja propia?")
        relato = self.pg.locator("#relato")
        for vez in range(2):
            obra.focus()
            self.pg.keyboard.press("Enter")
            self.pg.keyboard.press("Enter")  # el segundo golpe no hace nada
            expect(obra).to_have_attribute("aria-disabled", "true")
            expect(caja).to_have_attribute("aria-disabled", "true")
            self.contado("Llegó un correo")
            expect(obra).not_to_have_attribute("aria-disabled", "true", timeout=30000)
            expect(relato).to_contain_text(re.compile("a los cinco a la vez.*segunda fuente.*Alba habló primero", re.S))
            self.assertEqual(len(self.b.correos()), 1)
            expect(self.pg.locator("#cuando")).to_have_text(re.compile("^Así trabajaron a las" if vez else "^Edificio"))
        avisos = len(self.b.avisos())
        for vez in range(2):
            caja.click()
            caja.click(force=True)
            self.contado("Una pregunta a Alba")
            expect(caja).not_to_have_attribute("aria-disabled", "true", timeout=30000)
            self.assertEqual(self.estados(), {q: "hecho" if q == "financiamiento" else "quieto" for q in CINCO})
            self.assertEqual(sum(m["texto"] == "¿Factoring o caja propia?" for m in self.b.conversacion()), vez + 1)
        self.assertEqual(len(self.b.avisos()), avisos)
        self.assertEqual(self.fallas, [])
        self.pg.route("**/v1/mensajes", lambda r: r.abort())
        caja.click()
        expect(self.pg.locator("#aviso")).to_have_text("Alba no respondió. Intenta de nuevo.")
        expect(caja).not_to_have_attribute("aria-disabled", "true")

    def sala(self, nombre):
        expect(self.pg.locator("#oficina")).to_have_attribute("data-sala", nombre, timeout=10000)
        expect(self.pg.locator(f"#sala-{'obra' if nombre == 'economia' else 'economia'}")).to_be_hidden()  # terminó de pasar
        self.assertEqual(self.pg.url.endswith("#economia"), nombre == "economia")

    def test_la_puerta_pasa_de_una_sala_a_la_otra(self):
        self.levantar()
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                self.sala("obra")
                for puerta in self.pg.locator(".puerta").all():  # el botón no tapa la puerta dibujada
                    self.assertEqual(puerta.evaluate("e => getComputedStyle(e).backgroundColor"), "rgba(0, 0, 0, 0)")
                ida, vuelta = self.pg.locator("#sala-obra .puerta"), self.pg.locator("#sala-economia .puerta")
                parte = time.monotonic()
                ida.click()
                self.sala("economia")
                self.assertLess(time.monotonic() - parte, 1.5)  # la cámara demora menos de 1 s; el resto es de la prueba
                if ancho > 980:
                    self.assertEqual(self.tapadas(), [])
                vuelta.click()
                self.sala("obra")
                ida.focus()
                self.pg.keyboard.press("Enter")
                self.sala("economia")
                expect(vuelta).to_be_focused()
                self.pg.keyboard.press("Enter")
                self.sala("obra")
                self.pg.go_back()
                self.sala("economia")
                self.pg.go_back()
                self.sala("obra")
                self.pg.go_forward()
                self.sala("economia")
                self.pg.reload()
                expect(self.pg.locator("body[data-lista=si]")).to_have_count(1, timeout=15000)
                self.sala("economia")
                expect(self.pg.locator("#seguir")).to_be_hidden()  # sin trabajo en curso no hay nada que seguir
                for quien in ("mundo", "chile", "comuna", "normas"):
                    self.pg.locator(f"[data-quien={quien}]").click()
                    ficha = self.pg.locator("#ficha")
                    expect(ficha).to_be_visible()
                    for fila in ficha.locator("dl > div").all():  # cada cifra, con su fecha y su fuente
                        self.assertRegex(fila.inner_text(), r"20\d\d")
                        self.assertTrue(fila.locator("a").get_attribute("href").startswith("https://"))
                    self.pg.keyboard.press("Escape")
                    expect(ficha).to_be_hidden()
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                self.assertEqual(self.fallas, [])

    def test_sin_movimiento_la_puerta_cambia_directo(self):
        self.levantar()
        self.abrir(reduced_motion="reduce")
        self.pg.locator("#sala-obra .puerta").click()
        self.sala("economia")
        self.assertEqual(self.pg.evaluate("getComputedStyle(document.querySelector('#sala-obra')).transitionDuration"), "0s")
        self.pg.get_by_role("button", name="¿Cómo me afecta el alza de la TPM?").click()
        expect(self.pg.locator("#relato")).to_contain_text("Chile mostró la TPM", timeout=20000)

    def test_la_tpm_cruza_la_puerta_y_solo_financiamiento_recalcula(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                chile = self.pg.locator("[data-quien=chile]")
                boton, relato = self.pg.get_by_role("button", name="¿Cómo me afecta el alza de la TPM?"), self.pg.locator("#relato")
                for vez in range(2 if ancho == 1920 else 1):
                    boton.click()
                    boton.click(force=True)
                    expect(self.pg.locator("body[data-reproduce]")).to_have_count(1, timeout=20000)
                    parte = time.monotonic()
                    self.sala("economia")  # la cámara acompaña a Alba
                    expect(chile).to_have_attribute("data-estado", "trabaja", timeout=8000)
                    expect(chile.locator("span")).to_have_text(re.compile(r"^TPM: \d,\d\d\s% → \d,\d\d\s%$"), timeout=5000)
                    expect(relato).to_contain_text("Alba pasó a la sala de Economía")
                    if ancho > 980:  # en el teléfono el rótulo de Alba no se muestra: lo cuenta el relato
                        expect(self.pg.locator("[data-quien=visita]")).to_be_visible()
                        self.assertEqual(self.tapadas(), [])
                    self.sala("obra")
                    expect(boton).not_to_have_attribute("aria-disabled", "true", timeout=40000)
                    print(f"\nTPM en {ancho}: {time.monotonic() - parte:.1f} s")
                    self.assertLess(time.monotonic() - parte, 15)
                    self.assertEqual(self.estados(), {q: "hecho" if q == "financiamiento" else "quieto" for q in CINCO})
                    expect(relato).to_contain_text(re.compile(r"Chile mostró la TPM: de \d,\d\d\s% a \d,\d\d\s%, desde el \d\d-\d\d-20\d\d.*recalculó, suponiendo que el banco traspasa.*Alba le respondió", re.S))
                    self.assertNotIn("en vivo", relato.inner_text().lower())
                    expect(relato).to_contain_text("Alba respondió: «Si tu banco traspasara")
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                if ancho > 980:
                    self.assertEqual(self.tapadas(), [])
                    self.assertGreater(relato.bounding_box()["height"], 120)
                self.assertEqual(self.fallas, [])

    def test_en_el_telefono_el_letrero_de_la_puerta_no_tapa_a_nadie(self):
        self.levantar()
        self.abrir(390, 844)
        for sala, otra in (("obra", "economia"), ("economia", "obra")):
            with self.subTest(sala=sala):
                self.sala(sala)
                self.assertEqual(self.tapadas(), [])
                puerta = self.pg.locator(f"#sala-{sala} .puerta")
                self.assertLess(puerta.bounding_box()["width"], self.pg.locator("#oficina").bounding_box()["width"] / 3)
                if sala == "economia":
                    for quien in ("chile", "mundo", "comuna", "normas"):
                        self.pg.locator(f"[data-quien={quien}]").click(timeout=5000)
                        expect(self.pg.locator("#ficha")).to_be_visible()
                        self.pg.keyboard.press("Escape")
                        expect(self.pg.locator("#ficha")).to_be_hidden()
                puerta.click()
                self.sala(otra)
        self.assertEqual(self.fallas, [])

    def test_si_navego_a_mano_la_camara_no_me_arrastra(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        self.abrir(1920, 1080)
        boton, relato, seguir = self.pg.get_by_role("button", name="¿Cómo me afecta el alza de la TPM?"), self.pg.locator("#relato"), self.pg.locator("#seguir")
        boton.click()
        self.sala("economia")
        self.pg.locator("#sala-economia .puerta").click()
        self.sala("obra")
        expect(seguir).to_be_visible()
        expect(relato).to_contain_text("Chile mostró la TPM", timeout=8000)  # la historia sigue aunque se mire la otra sala
        self.pg.locator("#sala-obra .puerta").click()
        expect(relato).to_contain_text("recalculó", timeout=10000)
        self.sala("economia")  # Alba ya volvió, la cámara no
        seguir.click()
        self.sala("obra")
        expect(seguir).to_be_hidden()
        expect(boton).not_to_have_attribute("aria-disabled", "true", timeout=40000)
        self.assertEqual(self.estados(), {q: "hecho" if q == "financiamiento" else "quieto" for q in CINCO})
        self.assertEqual(self.fallas, [])

    def test_ver_de_nuevo_cruza_la_puerta_sin_consultar_a_nadie(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        self.b.decir("¿Cómo me afecta el alza de la TPM?")
        self.abrir()
        self.pg.locator("#sala-obra .puerta").click()
        self.sala("economia")
        pedidos = []
        self.pg.on("request", lambda r: pedidos.append(r.url.rsplit("/v1/", 1)[-1]))
        otra = self.pg.get_by_role("button", name="Ver de nuevo")  # también está en la sala de Economía
        otra.click()
        self.sala("obra")
        self.sala("economia")
        expect(self.pg.locator("#relato")).to_contain_text("Chile mostró la TPM", timeout=8000)
        self.sala("obra")
        expect(otra).to_be_enabled(timeout=20000)
        self.assertEqual(set(pedidos), {"eventos"})
        self.assertEqual(self.fallas, [])

    def test_de_alba_a_la_oficina_a_la_simulacion_y_de_vuelta(self):
        self.levantar()
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                sim, obra = self.pg.locator("#simulacion"), self.pg.locator("#ver-obra")
                expect(obra).to_have_attribute("href", "obra3d.html?proyecto=t3")
                if ancho == 1920:
                    expect(sim).to_be_hidden()
                    self.b.decir("simula un edificio de 10 pisos")
                expect(sim).to_be_visible(timeout=10000)
                destino = sim.get_attribute("href")
                self.assertTrue(destino.startswith("obra3d.html?describe=simula%20un%20edificio"), destino)
                self.assertLess(sim.evaluate("e => parseFloat(getComputedStyle(e).animationIterationCount)"), 4)  # un pulso breve
                lugar = obra.bounding_box()
                expect(obra).to_have_attribute("href", "obra3d.html?proyecto=t3")  # pedir una simulación no la cambia
                if ancho == 390:  # al bajar, el encabezado sigue a la vista
                    self.pg.evaluate("scrollTo(0, 900)")
                    expect(self.pg.locator(".ejemplo")).to_be_in_viewport()
                self.pg.locator(".entrada").click()
                expect(self.pg.locator("#hilo .alba").first).to_be_visible(timeout=15000)
                expect(sim).to_be_visible()
                self.assertEqual(sim.get_attribute("href"), destino)
                for k in "xy":  # en el mismo lugar del encabezado: cada vista tiene su propio margen
                    self.assertAlmostEqual(lugar[k], obra.bounding_box()[k], delta=20)
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                self.pg.get_by_role("link", name="Ver a los agentes en vivo").click()
                expect(self.pg.locator("#titulo")).to_have_text("Una pregunta a Alba", timeout=15000)  # se ve lo último sin pedirlo
                self.assertNotIn("ver=", self.pg.url)
                self.pg.locator("#sala-obra .puerta").click()
                self.sala("economia")
                sim.click()
                self.pg.wait_for_url("**/obra3d.html?describe=*")
                volver = self.pg.get_by_role("link", name="Bunker: volver a los agentes")
                volver.click(timeout=20000)
                expect(self.pg.locator("body[data-lista=si]")).to_have_count(1, timeout=15000)
                self.sala("economia")  # vuelve a la sala donde estaba
                self.assertEqual(self.fallas, [])

    def test_aprobar_y_simular_se_ve_tambien_en_la_oficina(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        self.b.conversacion()  # el gerente decide en la vista de Alba, y al abrirla ella habla primero
        for frase in ("¿Hago factoring o pongo caja propia?", "apruébalo", "sí", "simula 24 casas"):
            self.b.decir(frase)
        self.abrir(reduced_motion="reduce")
        for sala in ("obra", "economia"):
            expect(self.pg.locator("#simulacion")).to_have_attribute("href", "obra3d.html?describe=simula%2024%20casas", timeout=10000)
            expect(self.pg.locator("#simulacion")).to_have_css("animation-name", "none")
            expect(self.pg.locator("#ver-obra")).to_have_attribute("href", "obra3d.html?momento=rescate&decidido=1")
            if sala == "obra":
                self.pg.locator("#sala-obra .puerta").click()
                self.sala("economia")

    def test_el_historico_anota_avisa_y_deja_la_decision_a_una_persona(self):
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.levantar()
                self.abrir(ancho, alto)
                relato, linea, historico = self.pg.locator("#relato"), self.pg.locator("#linea"), self.pg.locator("[data-quien=historico]")
                boton = self.pg.locator("[data-rapida=historia]")
                historico.click()
                expect(linea.locator(".rotulo")).to_have_text("Obra de ejemplo, datos inventados")
                expect(linea.locator("li")).to_have_count(3)
                expect(linea).to_contain_text("nadie las decidió de verdad")
                self.pg.keyboard.press("Escape")
                expect(linea).to_be_hidden()
                expect(historico).to_be_focused()

                expect(boton).to_have_text("Llegó una medición de obra")
                boton.dblclick()
                expect(self.pg.locator("body[data-reproduce]")).to_have_count(1, timeout=20000)
                parte = time.monotonic()
                expect(self.pg.locator("#cuando")).to_contain_text("Obra de ejemplo, datos inventados")
                expect(linea).to_be_visible(timeout=30000)  # al terminar se abre sola
                print(f"\nHistoria en {ancho}: {time.monotonic() - parte:.1f} s")
                self.assertLess(time.monotonic() - parte, 20)
                expect(relato).to_contain_text(re.compile("supervisor guardó la versión 4.*calzan.*pidió leerlo.*calculó la versión 4.*histórico anotó.*de la versión 3 a la 4.*Nada se envía.*Espera a una persona.*sigue vigente la versión 3", re.S))
                expect(linea.locator("li")).to_have_count(4)
                expect(linea.locator("li[data-estado=a_revisar]")).to_have_text(re.compile("18-12-2026.*días de atraso.*Espera a una persona.*Versión 3 → 4.*Falta decidir", re.S))
                expect(linea.locator("li[data-estado=vigente]")).to_contain_text(re.compile("Versión 2 → 3.*Aprobó: administrador de obra, de ejemplo"))
                self.assertNotRegex(relato.inner_text() + linea.inner_text(), r"_uf|xlsx|mpp|gantt")
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                self.assertGreaterEqual(linea.evaluate("e => Math.min(...[...e.querySelectorAll('p, time, span, strong, h2')].map(x => parseFloat(getComputedStyle(x).fontSize)))"), 14)
                if ancho > 980:
                    self.assertEqual(self.tapadas(), [])

                expect(boton).to_have_text("Llegó otro programa, que no calza")
                expect(boton).not_to_have_attribute("aria-disabled", "true", timeout=10000)
                if ancho < 980:  # en el teléfono el historial se abre sobre los botones
                    self.assertEqual(self.tapadas(), [])
                    linea.get_by_role("button").click()
                boton.click()
                expect(linea).to_be_hidden(timeout=10000)
                expect(linea.locator(".no-calza")).to_contain_text("programa del contratista", timeout=30000)
                expect(linea).to_be_visible()
                expect(linea.locator(".no-calza")).to_contain_text("avisa y no corrige")
                expect(linea.locator("li")).to_have_count(4)  # no inventa una versión
                expect(relato).to_contain_text(re.compile("no calza.*no corrige nada.*no calculó.*Espera a una persona", re.S))
                if ancho > 980:
                    self.assertEqual(self.tapadas(), [])

                pidio = []
                self.pg.on("request", lambda r: pidio.append(r.url) if "/v1/" in r.url and not r.url.endswith("/v1/eventos") else None)
                linea.get_by_role("button").click()
                self.pg.get_by_role("button", name="Ver de nuevo").click()
                self.pg.get_by_role("button", name="Ir al final").click()
                expect(linea).to_be_visible(timeout=20000)
                self.assertEqual(pidio, [])
                self.assertEqual(self.b.avisos(), [])  # nada del gerente cambió

                self.abrir(ancho, alto)  # al recargar, lo último sigue ahí y no se anima solo
                expect(self.pg.locator("#linea")).to_be_hidden()
                self.pg.get_by_role("button", name="Ver de nuevo").click()
                self.contado("Llegó un documento")
                self.assertEqual(self.fallas, [])

    def test_si_la_obra_de_ejemplo_no_responde_se_dice(self):
        self.levantar()
        self.abrir()
        self.b.apagar("orquestador")
        self.pg.locator("[data-rapida=historia]").click()
        expect(self.pg.locator("#aviso")).to_have_text("La obra de ejemplo no respondió. Intenta de nuevo.", timeout=30000)
        expect(self.pg.locator("#linea")).to_be_hidden()
        self.assertEqual(self.pg.locator("[data-quien=historico]").get_attribute("data-estado"), "quieto")

    def test_si_falla_una_fuente_o_los_avisos_se_dice_y_se_puede_reintentar(self):
        self.levantar()
        self.abrir()
        self.b.apagar("economia")
        self.b.apagar("notificaciones")
        boton, relato = self.pg.locator("[data-rapida=historia]"), self.pg.locator("#relato")
        boton.click()
        self.contado("Llegó un documento")
        expect(relato).to_contain_text(re.compile("No se pudieron entregar todos los avisos.*No se pudo calcular porque falló una fuente", re.S))
        self.assertNotRegex(relato.inner_text(), "cuál documento vale|en la bandeja")
        expect(boton).to_have_text("Llegó una medición de obra")  # el paso no quedó hecho

    def test_sin_datos_de_ejemplo_no_se_ofrece_el_correo(self):
        self.levantar(demo=False)
        self.abrir()
        self.pg.wait_for_timeout(1500)
        expect(self.pg.locator("[data-rapida]:visible")).to_have_text(["¿Factoring o caja propia?", "¿Cómo me afecta el alza de la TPM?"])
        expect(self.pg.locator("[data-quien=historico]")).to_have_count(0)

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

    def test_el_guino_cambia_los_dibujos_y_vuelve(self):
        self.levantar()
        self.abrir(reduced_motion="reduce")   # sin movimiento, el dibujo se puede comparar
        pedidos = []
        self.pg.on("request", lambda r: "/extra_" in r.url and pedidos.append(r.url))
        foto = "document.querySelector('#sala-obra canvas').toDataURL()"
        normal = self.pg.evaluate(foto)
        self.pg.evaluate("document.body.insertAdjacentHTML('beforeend', '<input id=prueba>')")
        self.pg.locator("#prueba").press_sequentially("habbo")
        self.pg.evaluate("document.querySelector('#prueba').remove()")
        self.assertIsNone(self.pg.get_attribute("body", "data-disfraz"))   # escribir en un campo no lo prende
        self.assertEqual(pedidos, [])                                        # apagado no pide nada nuevo
        self.pg.keyboard.type("habbo")
        expect(self.pg.locator("body")).to_have_attribute("data-disfraz", "si")
        expect(self.pg.locator("#hotel")).to_have_text("Modo hotel")
        self.assertEqual(len(pedidos), 11)
        self.assertNotEqual(self.pg.evaluate(foto), normal)
        expect(self.pg.locator("#hotel")).to_have_count(0)
        self.pg.keyboard.type("habbo")
        expect(self.pg.locator("body")).to_have_attribute("data-disfraz", "no")
        self.assertEqual(self.pg.evaluate(foto), normal)
        self.assertEqual(self.fallas, [])

    def tocar(self, quien):
        """Un clic sobre el personaje, no sobre su nombre: está justo debajo de su etiqueta."""
        c = self.pg.locator(f"#sala-obra [data-quien={quien}]").bounding_box()
        self.pg.mouse.click(c["x"] + c["width"] / 2, c["y"] + c["height"] + 22)

    def test_tocar_a_un_personaje_muestra_su_rol_y_lo_que_hizo(self):
        self.levantar()
        self.b.correo("Pagaremos a 75 días.")
        self.b.decir("¿Factoring o caja propia?")
        self.abrir()
        ficha, oficina = self.pg.locator("#ficha"), self.pg.locator("#oficina")
        anotado = {}
        for e in self.pg.evaluate("fetch('/v1/eventos', {headers: {'X-Bunker-Pantalla': '1'}}).then(r => r.json())")["eventos"]:
            if e["resumen"]:
                anotado[e["quien"]] = e["resumen"]
        for disfraz in (False, True):
            if disfraz:
                self.pg.keyboard.type("habbo")
                expect(self.pg.locator("body")).to_have_attribute("data-disfraz", "si")
            for quien in ("caja", "financiamiento", "contratos", "materiales", "planificacion", "buzon", "orquestador", "supervisor", "notificaciones", "historico", "alba", "gerente"):
                with self.subTest(quien=quien, disfraz=disfraz):
                    self.tocar(quien)
                    expect(ficha).to_be_visible()
                    expect(ficha.locator("h2")).to_have_text(self.pg.locator(f"#sala-obra [data-quien={quien}] b").inner_text())
                    if quien in anotado and quien != "alba":
                        expect(ficha).to_contain_text(re.sub(r"\s+", " ", anotado[quien])[:40])
                    if quien in ("caja", "financiamiento", "contratos", "materiales", "planificacion"):
                        expect(ficha).to_contain_text("sin IA")
                    f, o, suya = ficha.bounding_box(), oficina.bounding_box(), self.pg.locator(f"#sala-obra [data-quien={quien}]").bounding_box()
                    self.assertLessEqual(f["x"] + f["width"], o["x"] + o["width"])  # no tapa el relato
                    self.assertTrue(suya["x"] + suya["width"] <= f["x"] or f["x"] + f["width"] <= suya["x"] or suya["y"] + suya["height"] <= f["y"], "la ficha tapa a quien se tocó")
                    self.pg.keyboard.press("Escape")
                    expect(ficha).to_be_hidden()
        self.tocar("caja")
        self.pg.locator("#cerrar").click()
        expect(ficha).to_be_hidden()
        self.tocar("caja")
        self.pg.locator("#titulo").click()  # tocar afuera
        expect(ficha).to_be_hidden()
        self.tocar("caja")
        self.pg.locator("#sala-obra .puerta").click()
        self.sala("economia")
        expect(ficha).to_be_hidden()
        self.pg.locator("[data-quien=chile]").click()
        expect(ficha.locator("h2")).to_have_text("Chile")
        self.assertEqual(self.fallas, [])

    def test_la_ficha_dice_si_no_ha_hecho_nada_y_muestra_el_texto_como_texto(self):
        self.levantar()
        malo = {"quien": "caja", "que": "reviso", "estado": "ok", "resumen": "<img src=x onerror=alert(1)>", "momento": "2026-12-20T03:00:00+00:00", "ms": 5, "datos": {"cuantos": 1}, "vuelta": None, "obra": None}
        self.pg = self.navegador.new_page(viewport={"width": 390, "height": 844})
        self.addCleanup(self.pg.close)
        self.pg.route("**/v1/eventos", lambda r: r.fulfill(json={"eventos": [malo], "sin_respuesta": []}))
        self.pg.goto(f"{self.b.urls['puerta']}/agentes.html")
        expect(self.pg.locator("body[data-lista=si]")).to_have_count(1, timeout=15000)
        expect(self.pg.locator("#ahora")).to_have_text("En vivo: esperando", timeout=20000)
        ficha = self.pg.locator("#ficha")
        self.pg.evaluate("""() => { window.toca = id => { const c = document.querySelector('#sala-obra canvas'), r = c.getBoundingClientRect(); for (let y = r.top + 4; y < r.bottom; y += 6) for (let x = r.left + 4; x < r.right; x += 6) { c.dispatchEvent(new MouseEvent('click', {clientX: x, clientY: y, bubbles: true})); if (!document.querySelector('#ficha').hidden && document.querySelector('#ficha h2').textContent === id) return true; } return false; }; }""")
        self.assertTrue(self.pg.evaluate("toca('Caja')"))
        expect(ficha).to_contain_text("<img src=x")
        expect(ficha.locator("img")).to_have_count(0)
        for parte in ("#ficha h2", "#cerrar"):  # nada tapa el título ni el botón
            self.assertTrue(self.pg.evaluate("s => { const e = document.querySelector(s), r = e.getBoundingClientRect(); return e.contains(document.elementFromPoint(r.left + 8, r.top + r.height / 2)); }", parte), parte)
        self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.assertTrue(self.pg.evaluate("toca('Materiales')"))
        expect(ficha).to_contain_text("Todavía no ha hecho nada")

    def test_si_falta_un_dibujo_extra_la_oficina_sigue(self):
        self.levantar()
        self.abrir()
        self.pg.route("**/extra_3.png", lambda r: r.abort())
        self.pg.keyboard.type("habbo")
        expect(self.pg.locator("body")).to_have_attribute("data-disfraz", "si")
        self.b.correo("Pagaremos a 75 días.")
        self.contado("Llegó un correo")
        self.assertEqual([x for x in self.fallas if "ERR_FAILED" not in x], [])


if __name__ == "__main__":
    unittest.main()
