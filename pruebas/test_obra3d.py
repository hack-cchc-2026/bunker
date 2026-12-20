"""La obra en 3D: lo que se ve sale del JSON de la simulación, y el edificio, la Gantt, la caja y las multas cuentan el mismo día.

Solo necesita la carpeta pantalla/: se sirve con las mismas reglas de seguridad que la puerta. Con BUNKER_CAPTURAS=<carpeta> guarda las fotos.
"""
import itertools
import json
import os
import re
import threading
import unittest
from urllib.parse import quote
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from servicios import RAIZ
from test_pantalla import CHROME, expect, sync_playwright

DATOS = json.loads((RAIZ / "pantalla" / "obra3d-datos.json").read_text(encoding="utf-8"))
REGLAS = re.search(r'^REGLAS = "(.+)"$', (RAIZ / "backend/puerta/app/main.py").read_text(encoding="utf-8"), re.M)[1]
CON_3D = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
SIN_DECIDIR, DECIDIO = "Sin decidir, la obra se frena", "Decidió a tiempo: la obra se terminó"
HOY = DATOS["textos"]["atraso"]  # la entrada se detiene hoy y dice qué pasa si nadie decide


MENSAJE = f'{DATOS["rescate"]["titulo"].split(":")[0]}: cuesta ${DATOS["rescate"]["costo_clp"] / 1e6:.1f} millones'.replace(".", ",")
VUELTA = "Volvamos al 19 de diciembre: esto pasa si decides ese día"
MULTA_SIN = max(d["sin_actuar"]["multa_uf"] for d in DATOS["dias"])


def millones(n_uf):
    return round(n_uf * DATOS["uf_clp"] / 1e6)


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
        for nombre in ("obra3d.html", "obra3d.css", "obra3d.js", "obra3d-pedido.js", "obra3d-escena.js", "obra3d-obras.js"):
            texto = (RAIZ / "pantalla" / nombre).read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
            self.assertNotRegex(texto, r"https?://|innerHTML|\beval\b", nombre)
        self.assertIn("MIT", (RAIZ / "pantalla/obra3d/LICENSE").read_text(encoding="utf-8"))

OTRAS = {  # nombre, quién paga y sus partidas
    "puente": ("Puente de acceso a un loteo", "Inmobiliaria", ["Fundaciones", "Pilas", "Vigas", "Tablero", "Terminaciones"]),
    "hospital": ("Hospital privado", "Clínica privada", ["Fundaciones", "Estructura", "Redes clínicas", "Terminaciones", "Equipamiento"]),
    "colegio": ("Colegio particular", "Colegio particular", ["Fundaciones", "Estructura", "Techumbre", "Terminaciones", "Patio"]),
    "galpon": ("Galpón industrial", "Empresa industrial", ["Fundaciones", "Marcos", "Techo", "Cierres", "Terminaciones"]),
}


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
        expect(self.pg.locator("#senal")).to_have_text("Atrasada")
        piezas = self.pg.evaluate("window.obra3d.escena().piezas()")
        self.assertEqual(piezas["silueta"], DATOS["pisos"])
        self.assertLess(self.pg.evaluate("window.obra3d.escena().info.render.calls"), 40)
        self.foto("sin-actuar-1920")
        self.pg.click("#rescatar")
        expect(self.pg.locator("#frase")).to_have_text(VUELTA)
        expect(self.pg.locator("#mensaje")).to_have_text(MENSAJE)
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO, timeout=90000)
        expect(self.pg.locator("#ver-carta")).to_be_visible(timeout=30000)
        expect(self.pg.locator("#rescatar")).to_be_hidden()
        self.foto("rescate-1920")
        self.assertEqual(self.fallas, [])

    def test_las_cifras_son_las_del_json_en_cada_futuro(self):
        self.abrir("?momento=sin-actuar")
        for x in (DATOS["dias"][3], *(d for d in DATOS["dias"] if d["fecha"] in (DATOS["fechas"]["aviso"], DATOS["fechas"]["entrega_plan"], DATOS["fechas"]["entrega_sin_actuar"]))):
            with self.subTest(fecha=x["fecha"]):
                self.fecha(x["fecha"])
                s = x["sin_actuar"]
                self.assertEqual(self.texto("#atraso b"), uf(s["atraso_dias"]))
                v = self.pg.evaluate("window.obra3d.vista()")
                self.assertEqual(v["real"], s["avance"])
                self.assertEqual(v["plan"], x["plan"])
                self.assertAlmostEqual(v["caja"], s["caja_clp"], delta=1)
                self.assertEqual(self.texto("#caja b"), f'${uf(s["caja_clp"] / 1e6)}')
                self.assertEqual(self.texto("#pago"), f'Pagará a {DATOS["pago"]["avisado_dias"]} días' if s["pago"] == "atrasado" else f'Paga a {DATOS["pago"]["pactado_dias"]} días')
                if s["atraso_dias"]:
                    expect(self.pg.locator("#senal")).not_to_have_text("Al día")

    def test_la_apertura_dice_los_dias_de_pago_y_corta_la_plata(self):
        self.abrir("?segundo=3")
        expect(self.pg.locator("#frase")).to_have_text("La obra avanza")
        self.abrir("?segundo=6")
        p = DATOS["pago"]
        expect(self.pg.locator("#frase")).to_have_text(f'Pagará a {p["avisado_dias"]} días, no a {p["pactado_dias"]}')
        self.assertEqual(self.pg.evaluate("window.obra3d.vista().flujo"), 0)

    def test_con_momento_inicio_la_obra_se_frena_sola(self):
        self.abrir("?momento=inicio")
        expect(self.pg.locator("#senal")).to_contain_text("Atrasada", timeout=90_000)

    def test_dice_con_que_archivos_se_ve_la_obra(self):
        self.abrir("?proyecto=t3&dias=90&carta=Aviso%20v2.pdf&gantt=Gantt%20v2.xlsx&termina=2027-08-27")
        self.assertEqual(self.texto("#respuesta"), "Con tu archivo «Aviso v2.pdf»: pagan a 90 días. Tu «Gantt v2.xlsx» termina el 27-08-2027: el plan mejorado está en el chat y no mueve este 3D.")

    def test_la_entrada_se_detiene_hoy_y_desde_ahi_decide_la_persona(self):
        for ancho, alto in ((1366, 768), (390, 844)):
            self.abrir("", ancho, alto)
            self.pg.keyboard.press("f")
            hoy = DATOS["fechas"]["hoy"]
            expect(self.pg.locator("#fecha output")).to_have_text("19 dic 2026")
            expect(self.pg.locator("#frase")).to_have_text(HOY)
            expect(self.pg.locator("#hoy")).to_have_text("Hoy, 19 dic")
            expect(self.pg.locator("#rescatar")).to_be_visible()
            expect(self.pg.locator("#tocar")).to_have_text("Ver si nadie decide")
            self.assertEqual(self.pg.evaluate("window.obra3d.vista().real"), next(x for x in DATOS["dias"] if x["fecha"] == hoy)["sin_actuar"]["avance"])
            self.assertEqual(self.revisar(ancho), ([], []))
            self.pg.locator("#cancha").scroll_into_view_if_needed()
            c = self.pg.locator("#cancha").bounding_box()  # a mano: se arrastra la línea blanca
            self.pg.mouse.move(c["x"] + c["width"] * .3, c["y"] + 12)
            self.pg.mouse.down()
            self.pg.mouse.move(c["x"] + c["width"] * .8, c["y"] + 12, steps=5)
            self.pg.mouse.up()
            expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)
            self.assertGreater(self.pg.evaluate("window.obra3d.vista().atraso"), 30)
            self.pg.keyboard.press("r")
            self.pg.keyboard.press("f")
            self.pg.click("#rescatar")
            expect(self.pg.locator("#frase")).to_have_text("Decides hoy, 19 de diciembre")

    def test_no_ofrece_rescatar_antes_del_aviso(self):
        self.abrir("?segundo=1")
        self.assertFalse(self.pg.locator("#rescatar").is_visible())
        self.abrir("?momento=sin-actuar")
        self.assertTrue(self.pg.locator("#rescatar").is_visible())

    def test_el_rescate_vuelve_al_dia_del_aviso_y_de_ahi_avanza(self):
        """Nunca baja el atraso con la fecha quieta: primero retrocede la fecha, y recién ahí entra el banco."""
        antes = None
        for s in [x / 4 for x in range(0, 41)]:
            self.abrir(f"?momento=rescate&segundo={s}")
            e, v = self.estado(), self.pg.evaluate("window.obra3d.vista()")
            if antes and abs(e["t"] - antes[0]) < 1:
                self.assertAlmostEqual(v["atraso"], antes[1], delta=1, msg=s)
                self.assertAlmostEqual(v["tr"], antes[2], delta=.01, msg=s)
            if 0 < e["r"] < 1:
                expect(self.pg.locator("#fecha output")).to_have_text("19 dic 2026")
            antes = e["t"], v["atraso"], v["tr"]
            self.pg.close()
        self.abrir("?momento=rescate&segundo=2")
        self.assertEqual((self.texto("#frase"), self.texto("#mensaje")), (VUELTA, MENSAJE))
        self.assertFalse(self.pg.locator("#rescatar").is_visible())

    def test_la_imagen_final_deja_solo_los_totales(self):
        self.abrir("?momento=rescate", 1920, 1080)
        for s in ("#rescatar", "#tocar", "#inicio", "#mensaje", "#atraso"):
            self.assertFalse(self.pg.locator(s).is_visible(), s)
        self.pg.keyboard.press("d")  # el rescate de nuevo, sin botón a la vista
        self.assertEqual((self.estado()["seq"], self.estado()["r"]), (True, 0))

    def test_lo_que_falta_es_una_sola_cifra_y_es_la_de_alba(self):
        falta = f'En el peor mes faltan ${max(d["sin_actuar"]["caja_falta_clp"] for d in DATOS["dias"]) / 1e6:.1f} millones'.replace(".", ",")
        self.assertIn("314,9", falta)  # la misma que dice Alba
        for mas in ("?segundo=6", "?segundo=10", "?momento=sin-actuar", "?momento=rescate&segundo=1"):
            self.abrir(mas)
            self.assertEqual(self.texto("#linea"), falta)
        self.abrir("?segundo=2")  # antes del aviso no falta nada
        self.assertFalse(self.pg.locator("#linea").is_visible())
        self.abrir("?momento=rescate&segundo=5")
        self.assertNotIn("faltan", self.texto("main"))

    def test_si_ya_aprobo_parte_con_lo_que_evito(self):
        self.abrir("?momento=rescate&decidido=1&segundo=1")
        self.assertEqual((self.texto("#frase"), self.estado()["t"]), ("Esto es lo que puedes evitar", self.estado()["parada"]))
        self.assertFalse(self.pg.locator("#rescatar").is_visible())
        self.assertNotIn(SIN_DECIDIR, self.texto("main"))
        self.abrir("?momento=rescate&decidido=1&segundo=4.5")
        self.assertEqual(self.texto("#frase"), "Volvamos al 19 de diciembre: así sigue la obra con tu decisión")
        self.assertEqual(self.revisar(1366), ([], []))
        self.abrir("?momento=rescate&decidido=1")  # sigue solo
        self.assertTrue(self.estado()["seq"])
        self.pg.keyboard.press("f")
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO)

    def test_cada_plazo_muestra_su_propia_simulacion(self):
        for dias in (60, 75, 90):
            d = json.loads((RAIZ / f"pantalla/obra3d-datos{'' if dias == 75 else f'-{dias}'}.json").read_text(encoding="utf-8"))
            r, quien = d["rescate"], d["rescate"]["titulo"].split(":")[0]
            cuesta, multa, sin = round(r["costo_clp"] / 1e6), millones(r["multa_sin_uf"]), millones(max(x["sin_actuar"]["multa_uf"] for x in d["dias"]))
            for ancho, alto in ((1920, 1080), (390, 844)):
                with self.subTest(dias=dias, ancho=ancho):
                    self.abrir(f"?dias={dias}&segundo=6", ancho, alto)
                    self.assertEqual(self.texto("#frase"), f"Pagará a {dias} días, no a 30")
                    self.assertEqual(self.texto("#pregunta"), f"Simulación: ¿y si pagan a {dias} días?")
                    expect(self.pg.locator("#rotulo")).to_be_in_viewport()
                    self.abrir(f"?dias={dias}&segundo=10", ancho, alto)
                    self.assertEqual(self.texto("#frase"), d["textos"]["atraso"])
                    self.abrir(f"?dias={dias}&momento=sin-actuar", ancho, alto)
                    self.asentar()
                    self.assertEqual(self.estado()["t"], self.estado()["parada"])
                    self.assertEqual(self.revisar(ancho), ([], []))
                    self.foto(f"{dias}-sin-actuar-{ancho}")
                    self.abrir(f"?dias={dias}&momento=rescate&segundo=2.5", ancho, alto)
                    self.assertTrue(self.texto("#mensaje").startswith(f"{quien}: cuesta $"))
                    self.assertEqual(self.texto("#banco"), quien)
                    self.assertEqual(self.revisar(ancho), ([], []))
                    self.abrir(f"?dias={dias}&momento=rescate", ancho, alto)
                    self.assertEqual([self.texto(f".{x} b") for x in ("sin", "con")], [f"${sin}", f"${cuesta + multa}"])
                    self.assertEqual(self.texto(".con em"), f"{cuesta} de financiamiento y {multa} de multas")
                    self.assertEqual("llega al tope" in self.texto(".sin span"), dias == 90)
                    self.assertEqual(self.revisar(ancho), ([], []))
                    queda = next(x["rescate"]["linea_disponible_clp"] for x in d["dias"] if x["fecha"] == d["fechas"]["entrega_rescate"])
                    self.assertEqual(self.texto("#linea"), f"Quedan ${round(queda / 1e6)} millones de línea sin usar")
                    letra = self.pg.locator("#letra").bounding_box()
                    self.assertLessEqual(letra["y"] + letra["height"], alto)  # la línea de las UF se ve entera sin bajar
                    self.foto(f"{dias}-rescate-{ancho}")
                    self.assertEqual(self.fallas, [])

    def test_si_falta_plata_hasta_con_la_obra_detenida_lo_dice(self):
        self.abrir("?dias=90&momento=sin-actuar")
        v = self.pg.evaluate("window.obra3d.vista()")
        self.assertLess(v["caja"], 0)
        self.assertEqual(self.texto("#caja b"), "$0")
        self.assertEqual(self.texto("#linea"), "En el peor mes faltan $571,8 millones")
        self.pg.click("#ver-supuestos")
        expect(self.pg.locator("#supuestos")).to_contain_text("ni con la obra detenida alcanza")

    def test_un_plazo_sin_simulacion_vuelve_al_de_siempre_y_lo_dice(self):
        for dias in ("105", "abc", "", "../x"):
            self.abrir(f"?dias={dias}&momento=sin-actuar")
            self.assertEqual(self.texto("#pregunta"), f'No hay simulación para ese plazo. Esta es a {DATOS["pago"]["avisado_dias"]} días')
            self.assertEqual(self.texto("#pago"), f'Pagará a {DATOS["pago"]["avisado_dias"]} días')
        self.abrir("?momento=sin-actuar")
        self.assertFalse(self.pg.locator("#pregunta").is_visible())

    def test_cada_proyecto_y_plazo_se_elige_y_muestra_lo_suyo(self):
        for clave, nombre in (("t3", "Edificio T3"), ("seis-pisos", "Edificio de 6 pisos"), ("casas", "Conjunto de 24 casas")):
            for dias in (60, 75, 90):
                medio = ("" if dias == 75 else f"-{dias}") if clave == "t3" else f"-{clave}-{dias}"
                d = json.loads((RAIZ / f"pantalla/obra3d-datos{medio}.json").read_text(encoding="utf-8"))
                r, enlace = d["rescate"], f"?proyecto={clave}&dias={dias}"
                for ancho, alto in ((1920, 1080), (390, 844)):
                    with self.subTest(proyecto=clave, dias=dias, ancho=ancho):
                        self.abrir(f"{enlace}&momento=sin-actuar", ancho, alto)
                        self.assertEqual(self.pg.evaluate("[document.querySelector('#proyecto').selectedOptions[0].text, document.querySelector('#plazo').selectedOptions[0].text]"), [nombre, f"{dias} días"])
                        self.assertEqual(self.texto("#rotulo"), "Simulación")
                        expect(self.pg.locator("#rotulo")).to_be_in_viewport()
                        self.assertEqual(self.revisar(ancho), ([], []))
                        self.foto(f"{clave}-{dias}-sin-{ancho}")
                        if d.get("alcanza"):
                            self.assertEqual(self.texto("#frase"), "La caja alcanza: la obra no se frena")
                            self.assertFalse(self.pg.locator("#rescatar").is_visible())
                            self.assertFalse(self.pg.locator("#linea").is_visible())
                            self.pg.keyboard.press("d")  # no hay nada que rescatar
                            self.assertFalse(self.estado()["seq"])
                            self.abrir(f"{enlace}&momento=rescate", ancho, alto)
                            self.assertEqual((self.estado()["r"], self.estado()["cuentas"]), (0, 0))
                        else:
                            self.assertEqual(self.texto("#frase"), SIN_DECIDIR)
                            self.abrir(f"{enlace}&momento=rescate", ancho, alto)
                            sin, con = (round(n * d["uf_clp"] / 1e6) for n in (max(x["sin_actuar"]["multa_uf"] for x in d["dias"]), r["multa_sin_uf"]))
                            self.assertEqual([self.texto(f".{x} b") for x in ("sin", "con")], [f"${sin}", f'${round(r["costo_clp"] / 1e6) + con}'])
                            self.assertEqual(self.revisar(ancho), ([], []))
                            self.foto(f"{clave}-{dias}-con-{ancho}")
                        self.assertEqual(self.fallas, [])

    def test_elegir_abre_el_enlace_y_sin_proyecto_no_hay_selector(self):
        self.abrir("?momento=sin-actuar")
        self.assertFalse(self.pg.locator("#elegir").is_visible())
        self.abrir("?proyecto=t3&dias=75")
        self.pg.select_option("#proyecto", "casas")
        self.pg.wait_for_url("**/obra3d.html?proyecto=casas&dias=75")
        self.pg.wait_for_selector("body[data-listo]", timeout=60000)
        self.pg.select_option("#plazo", "90")
        self.pg.wait_for_url("**/obra3d.html?proyecto=casas&dias=90")
        for malo in ("?proyecto=torre", "?proyecto=constructor", "?proyecto=casas&dias=105"):
            self.abrir(malo)
            self.assertEqual(self.texto("#respuesta"), "Eso no está. Elige un proyecto o describe tu obra.")

    def test_la_obra_no_queda_bajo_las_cifras(self):
        """El borde de la obra, proyectado con todos los giros de la cámara, contra la columna de la derecha."""
        for proyecto, giros in (("casas", (.22, .24, .3, .38)), ("seis-pisos", (.22, .24, .42, .5, .62))):
            for ancho, alto in ((1920, 1080), (1920, 1200), (1366, 768), (390, 844)):
                for momento in ("segundo=1", "segundo=6", "momento=sin-actuar", "momento=rescate&segundo=2.2", "momento=rescate&segundo=5", "momento=rescate"):
                    with self.subTest(proyecto=proyecto, ancho=ancho, momento=momento):
                        self.abrir(f"?proyecto={proyecto}&dias=75&{momento}", ancho, alto, "3d")
                        self.asentar()
                        lado, frase = (self.pg.locator(s).bounding_box() for s in ("#lado", "#frase"))
                        for g in (*giros, None):  # None: el giro de ese momento
                            b = self.pg.evaluate("g => window.obra3d.escena().bordes(g ?? undefined)", g)
                            self.assertGreater(b["izquierda"], 0)
                            self.assertLessEqual(b["derecha"], (lado["x"] if ancho > 900 else ancho) - 8)
                            self.assertLess(b["abajo"], frase["y"])
                        self.pg.close()

    def test_con_el_selector_la_obra_t3_se_ve_igual(self):
        """El enlace del gerente: solo se agregan el selector y el campo."""
        ver = """() => [...['#hueco', '#lado', '#frase', '#plata', '#gantt', '#ver-supuestos'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round); }),
                       ...['#frase', '#senal', '#avance', '#atraso', '#linea', '#rotulo'].map(s => document.querySelector(s).textContent), ...Object.values(window.obra3d.escena().bordes()).map(Math.round)]"""
        for ancho, alto in ((1920, 1080), (1366, 768)):
            vistas = []
            for inicio in ("?", "?proyecto=t3&"):
                self.abrir(f"{inicio}momento=sin-actuar", ancho, alto, "3d", reduced_motion="reduce")  # quieto: si no, el edificio gira unos segundos y los bordes cambian
                self.asentar()
                vistas.append(self.pg.evaluate(ver))
                if inicio != "?":
                    cajas = [self.pg.locator(s).bounding_box() for s in (".marca", "#proyecto", "#plazo", "#frase-obra", "#describir button[type=submit]", "#ver-supuestos")]
                    for a, b in zip(cajas, cajas[1:]):
                        self.assertLessEqual(a["x"] + a["width"], b["x"])
                self.pg.close()
            self.assertEqual(*vistas)

    def test_los_otros_ejemplos_dicen_que_no_estan_en_alba(self):
        for consulta, se_ve in (("?", False), ("?proyecto=t3&", False), ("?proyecto=casas&", True), ("?proyecto=seis-pisos&dias=90&", True), ("?describe=edificio+de+9+pisos&", True), ("?describe=un+hospital&", True), ("?describe=hola&", True)):
            for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
                with self.subTest(consulta=consulta, ancho=ancho):
                    self.abrir(f"{consulta}momento=sin-actuar", ancho, alto)
                    letrero = self.pg.locator("#sin-alba")
                    self.assertEqual(letrero.is_visible(), se_ve)
                    if se_ve:
                        self.assertEqual(letrero.text_content(), "Este ejemplo no está conectado a Alba")
                        a = letrero.bounding_box()
                        for s in ("#proyecto", "#plazo", "#frase-obra", "#describir button[type=submit]", "#ejemplos summary", "#respuesta", "#ver-supuestos", "#quien", "#hueco" if ancho < 900 else "#senal"):
                            b = self.pg.locator(s).bounding_box()
                            if b:
                                self.assertFalse(a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"], s)
                    self.pg.close()

    def test_el_aviso_mas_largo_no_tapa_las_cifras(self):
        for frase in ("edificio de 1000 pisos a 10 días", "hospital de 9 pisos a 10 días", "hola"):
            for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
                with self.subTest(frase=frase, ancho=ancho):
                    self.abrir(f"?describe={quote(frase)}&momento=sin-actuar", ancho, alto)
                    a = self.pg.locator("#respuesta").bounding_box()
                    self.assertTrue(a["x"] >= 0 and a["x"] + a["width"] <= ancho)
                    for s in ("#proyecto", "#plazo", "#frase-obra", "#ejemplos summary", "#ver-supuestos", "#quien", "#senal", "#avance", "#atraso", "#rescatar", "#frase", *(["#hueco"] if ancho < 900 else [])):
                        b = self.pg.locator(s).bounding_box()
                        self.assertFalse(a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"], s)
                    self.pg.close()

    def test_los_ejemplos_se_abren_con_un_clic_o_con_el_teclado(self):
        esperado = (("Edificio de 20 pisos a 90 días", "edificio-20", "90", ""), ("Condominio de 40 casas", "casas-36", "75", "Te muestro 36 casas, lo más parecido que tengo calculado."),
                    ("Simula un hospital a 60 días", "hospital", "60", ""), ("Simula un puente, me pagan a 90 días", "puente", "90", ""),
                    ("Un colegio a 90 días", "colegio", "90", ""), ("Simula un galpón a 90 días", "galpon", "90", ""))
        for i, (frase, obra, dias, dice) in enumerate(esperado):
            for ancho, alto in ((1366, 768), (390, 844)):
                with self.subTest(frase=frase, ancho=ancho):
                    self.abrir("?proyecto=t3&momento=sin-actuar", ancho, alto)
                    boton = self.pg.locator("#ejemplos button", has_text=frase)
                    self.assertFalse(boton.is_visible())
                    if i % 2:
                        self.pg.focus("#ejemplos summary")
                        self.pg.keyboard.press("Enter")
                        boton.focus()
                        self.assertTrue(boton.is_visible())
                        with self.pg.expect_navigation():
                            self.pg.keyboard.press("Enter")
                    else:
                        self.pg.click("#ejemplos summary")
                        with self.pg.expect_navigation():
                            boton.click()
                    self.pg.wait_for_selector("body[data-listo]", timeout=60000)
                    self.assertEqual(self.pg.evaluate("['#frase-obra', '#proyecto', '#plazo'].map(s => document.querySelector(s).value)"), [frase, obra, dias])
                    self.assertIn(dice, self.texto("#respuesta"))
                    self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ejemplos [aria-current]')].map(b => b.textContent)"), [frase])
                    self.pg.close()
        self.abrir("?momento=sin-actuar")
        self.assertFalse(self.pg.locator("#ejemplos").is_visible())

    def test_sin_dias_que_pedir_no_hay_carta(self):
        for consulta, condicion, carta in (("?proyecto=edificio-20&dias=75", "No hace falta pedir más plazo", False), ("?proyecto=casas-18&dias=60", "No hace falta pedir más plazo", False),
                                           ("?proyecto=edificio-10&dias=60", "Si aceptan 1 día más, la multa baja a", True)):
            with self.subTest(consulta=consulta):
                self.abrir(f"{consulta}&momento=rescate")
                self.assertIn(condicion, self.texto("#condicion"))
                self.assertEqual(self.pg.locator("#ver-carta").is_visible(), carta)
                self.assertNotRegex(self.pg.evaluate("document.body.innerText"), r"\b0 días|\b1 días")
                self.pg.close()

    def test_un_financiamiento_bajo_un_millon_no_dice_cero(self):
        for obra in ("hospital", "colegio"):
            self.abrir(f"?proyecto={obra}&dias=60&momento=rescate", 390, 844)
            self.assertRegex(self.texto(".con em"), r"^menos de 1 de financiamiento y \d+ de multas$")
            self.assertEqual(self.revisar(390), ([], []))
            self.pg.close()

    def test_describir_la_obra(self):
        for frase, obra, dias, dice in (("edificio de 9 pisos, me pagan a tres meses", "Edificio de 10 pisos", "90", "Te muestro 10 pisos, lo más parecido que tengo calculado."),
                                        ("treinta y seis casas", "Conjunto de 36 casas", "75", "Sin plazo de pago, uso 75 días."), ("edificio de 4 pisos a 60 días", "Edificio de 4 pisos", "60", "")):
            with self.subTest(frase=frase):
                self.abrir("?proyecto=t3&momento=sin-actuar")
                self.pg.fill("#frase-obra", frase)
                with self.pg.expect_navigation():
                    self.pg.keyboard.press("Enter")
                self.pg.wait_for_selector("body[data-listo]", timeout=60000)
                self.assertEqual(self.pg.evaluate("[document.querySelector('#proyecto').selectedOptions[0].textContent, document.querySelector('#plazo').value]"), [obra, dias])
                self.assertIn(dice, self.texto("#respuesta"))
                self.assertEqual(self.texto("#rotulo"), "Simulación")
                self.assertEqual(self.pg.input_value("#frase-obra"), frase)
                self.pg.close()
        self.abrir("?proyecto=casas&dias=75&momento=sin-actuar")
        self.pg.locator("#frase-obra").press_sequentially("rdf hospital")  # las letras no disparan los atajos de la obra
        self.assertEqual((self.pg.input_value("#frase-obra"), self.texto("#frase")), ("rdf hospital", SIN_DECIDIR))
        with self.pg.expect_navigation():
            self.pg.click("#describir button[type=submit]")
        self.pg.wait_for_selector("body[data-listo]", timeout=60000)
        self.assertEqual((self.pg.evaluate("document.querySelector('#proyecto').value"), self.texto("#respuesta")), ("hospital", "Es un ejemplo: un hospital privado. Sin plazo de pago, uso 75 días."))
        self.pg.close()
        self.abrir("?describe=hola&momento=sin-actuar")
        self.assertEqual(self.pg.evaluate("document.querySelector('#proyecto').value"), "edificio-10")
        self.assertIn("No tengo un modelo de eso. Te muestro un edificio de 10 pisos.", self.texto("#respuesta"))
        self.pg.close()
        for frase in ("edificio de 10 pisos, me pagan a 90 días <img src=x onerror=alert(1)>", "12 casas a 60 días " + "x" * 300):
            self.abrir("?describe=" + quote(frase) + "&momento=sin-actuar")  # el enlace que arma Alba
            self.assertEqual(self.pg.input_value("#frase-obra"), frase[:160])
            self.assertEqual(self.pg.locator("main img").count(), 0)
            self.assertIn(self.pg.evaluate("document.querySelector('#proyecto').value"), ("edificio-10", "casas-12"))
            self.pg.close()

    def test_la_grilla_no_queda_bajo_las_cifras(self):
        for clave in ("casas-6", "casas-12", "casas-18", "casas-36", "casas-48", "casas-60", "edificio-4", "edificio-8", "edificio-10", "edificio-12", "edificio-18", "edificio-20", "edificio-24"):
            for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
                with self.subTest(clave=clave, ancho=ancho):
                    self.abrir(f"?proyecto={clave}&dias=90&momento=sin-actuar", ancho, alto, "3d")
                    self.asentar()
                    lado, frase = (self.pg.locator(s).bounding_box() for s in ("#lado", "#frase"))
                    for g in (.22, .38) if clave.startswith("casas") else (.22, .5, .62):
                        b = self.pg.evaluate("g => window.obra3d.escena().bordes(g)", g)
                        self.assertGreater(b["izquierda"], 0)
                        self.assertLessEqual(b["derecha"], (lado["x"] if ancho > 900 else ancho) - 8)
                        self.assertLess(b["abajo"], frase["y"])
                    self.assertEqual(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"), False)
                    self.pg.close()

    def test_las_casas_son_casas_y_avanzan_por_etapas(self):
        self.abrir("?proyecto=casas&dias=75&momento=sin-actuar", 1920, 1080, "3d")
        self.asentar()
        piezas = self.pg.evaluate("window.obra3d.escena().piezas()")
        self.assertEqual((piezas["silueta"], piezas["techo"], piezas["sombraTecho"]), (24, 24, 24))
        self.assertEqual(self.pg.evaluate("window.obra3d.escena().colores()"), self.pg.evaluate("window.obra3d.vista().nivel"))
        self.assertLess(self.pg.evaluate("window.obra3d.escena().info.render.calls"), 40)
        self.assertEqual(self.fallas, [])
        self.abrir("?proyecto=t3&momento=sin-actuar", listo="3d")
        self.assertNotIn("techo", {k for k, n in self.pg.evaluate("window.obra3d.escena().piezas()").items() if n})

    def test_cada_obra_propia_se_ve_entera_con_sus_partidas_y_supuestos(self):
        """Forma, partidas, quién paga, supuestos y nada encima de nada, en los tres tamaños y en tres momentos."""
        for clave, (nombre, paga, partidas) in OTRAS.items():
            datos = json.loads((RAIZ / f"pantalla/obra3d-datos-grilla-{clave}.json").read_text(encoding="utf-8"))["75"]
            for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
                for momento in ("segundo=2", "momento=sin-actuar", "momento=rescate&segundo=5", "momento=rescate"):
                    with self.subTest(clave=clave, ancho=ancho, momento=momento):
                        self.abrir(f"?proyecto={clave}&dias=75&{momento}", ancho, alto, "3d", reduced_motion="reduce" if momento == "momento=sin-actuar" else "no-preference")
                        self.asentar()
                        self.assertEqual(self.pg.evaluate("document.querySelector('#proyecto').selectedOptions[0].text"), nombre)
                        self.assertTrue(self.texto("#quien").startswith(paga))
                        self.assertEqual(self.pg.locator("#nombres span").all_inner_texts(), [*partidas, "Ruta crítica"])
                        self.assertEqual(self.revisar(ancho), ([], []))
                        cajas = {s: b for s in ("#proyecto", "#plazo", "#frase-obra", "#ejemplos summary", "#ver-supuestos", "#sin-alba", "#quien", "#senal", "#avance", "#atraso", "#cuentas", "#letra", "#condicion", "#rescatar", "#mensaje", "#ver-carta",
                                                        "#resumen", "#linea", "#caja", "#mandos", "#claves", "#gantt")  # la frase la mira revisar, por sus letras
                                  if self.pg.locator(s).is_visible() and (b := self.pg.locator(s).bounding_box())}
                        for (s, a), (z, b) in itertools.combinations(cajas.items(), 2):
                            self.assertFalse(a["x"] + 1 < b["x"] + b["width"] and b["x"] + 1 < a["x"] + a["width"] and a["y"] + 1 < b["y"] + b["height"] and b["y"] + 1 < a["y"] + a["height"], (s, z))
                        b, lado = self.pg.evaluate("window.obra3d.escena().bordes()"), cajas["#senal"]["x"] if ancho > 900 else ancho
                        self.assertGreater(b["izquierda"], 0)
                        self.assertLessEqual(b["derecha"], lado)
                        self.assertLess(b["abajo"], self.pg.locator("#frase").bounding_box()["y"])
                        self.assertEqual(self.pg.evaluate("window.obra3d.escena().colores()"), self.pg.evaluate("window.obra3d.vista().nivel"))
                        self.assertLess(self.pg.evaluate("window.obra3d.escena().info.render.calls"), 60)
                        self.assertEqual(self.fallas, [])
                        self.foto(f"{clave}-{momento.replace('momento=', '').replace('&segundo=', '-').replace('=', '-')}-{ancho}")
                        if momento == "momento=rescate":
                            self.pg.click("#ver-supuestos")
                            leidos = self.pg.evaluate("[...document.querySelectorAll('#ficha div')].map(d => [...d.children].map(x => x.textContent))")
                            self.assertEqual(leidos, datos["ficha"]["datos"])
                            self.assertEqual(self.pg.locator("#reparto dt").all_inner_texts(), [n for n, _ in datos["ficha"]["reparto"]])
                            self.assertIn("Son supuestos", self.texto(".aviso-supuestos"))
                            d = self.pg.locator("#supuestos").bounding_box()
                            self.assertTrue(d["x"] >= 0 and d["x"] + d["width"] <= ancho and d["y"] >= 0 and d["y"] + d["height"] <= alto)
                            self.assertFalse(self.pg.evaluate("(d => d.scrollWidth > d.clientWidth)(document.querySelector('#supuestos'))"))
                            self.foto(f"{clave}-supuestos-{ancho}")
                        self.pg.close()

    def test_la_apertura_para_donde_mas_se_separan_el_plan_y_lo_real(self):
        self.abrir("?momento=sin-actuar")
        pisos = {t["id"]: t["pisos"][1] - t["pisos"][0] + 1 for t in DATOS["tareas"]}
        brecha = lambda d: sum((d["plan"][k] - d["sin_actuar"]["avance"][k]) * n for k, n in pisos.items()) / sum(pisos.values())
        v = self.pg.evaluate("window.obra3d.vista()")
        self.assertGreaterEqual(v["tp"] - v["tr"] + 1e-6, max(map(brecha, DATOS["dias"])))

    def test_al_cerrar_se_comparan_los_totales(self):
        self.abrir("?momento=rescate")
        r, junto = DATOS["rescate"], lambda s: " ".join(self.texto(s).split())
        cuesta, multa = round(r["costo_clp"] / 1e6), millones(r["multa_sin_uf"])
        self.assertEqual(junto(".sin"), f"Sin decidir: arriesga ${millones(MULTA_SIN)} millones en multas")
        self.assertEqual(junto(".con"), f"Decidiendo a tiempo: cerca de ${cuesta + multa} millones entre multas y financiamiento {cuesta} de financiamiento y {multa} de multas")
        self.assertEqual(self.texto("#condicion"), f'Si aceptan {round((r["multa_sin_uf"] - r["multa_con_uf"]) / DATOS["multa"]["uf_dia"])} días más, la multa baja a ${millones(r["multa_con_uf"])} millones')
        expect(self.pg.locator("#letra")).to_contain_text("Proyectado, por confirmar")
        expect(self.pg.locator("#rotulo")).to_be_in_viewport()

    def test_en_el_ultimo_cuadro_todo_dice_lo_mismo(self):
        for momento, color in (("sin-actuar", 1), ("rescate", 0)):
            with self.subTest(momento=momento):
                self.abrir(f"?momento={momento}", 1920, 1080, "3d")
                self.asentar()
                v, agua = self.pg.evaluate("window.obra3d.vista()"), self.pg.evaluate("window.obra3d.agua()")
                colores = self.pg.evaluate("window.obra3d.escena().colores()")
                expect(self.pg.locator("#senal")).to_have_text(["Terminada", "Atrasada"][color])
                self.assertEqual(colores, v["nivel"])
                self.assertEqual(max(colores.values()), color)
                cifra = int(self.texto("#caja b").replace("$", "").replace(".", ""))
                self.assertEqual(cifra, round(v["caja"] / 1e6))
                self.assertEqual(agua["nivel"] > 0, cifra > 0)
                self.assertEqual(self.pg.locator("#caja").evaluate("e => e.classList.contains('falta')"), cifra == 0)

    def test_el_plan_original_no_cambia_con_el_rescate(self):
        planes = []
        for momento in ("sin-actuar", "rescate"):
            self.abrir(f"?momento={momento}")
            planes.append([e.get_attribute("style") for e in self.pg.locator(".b-plan").all()])
        self.assertEqual(*planes)
        expect(self.pg.locator("#claves")).to_contain_text("Plan nuevo")

    def test_el_edificio_se_pone_rojo_junto_con_el_cartel(self):
        self.abrir("?momento=sin-actuar", listo="3d")
        self.fecha("2027-09-20")  # ya pasó la entrega y faltan pisos
        self.asentar()
        expect(self.pg.locator("#senal")).to_have_text("Con multas")
        self.assertEqual(max(self.pg.evaluate("window.obra3d.escena().colores()").values()), 2)

    def test_los_botones_se_esconden_mientras_corre(self):
        self.abrir("")
        self.asentar()
        expect(self.pg.locator("#tocar")).to_be_hidden()
        self.pg.keyboard.press("f")
        expect(self.pg.locator("#tocar")).to_be_visible()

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
        expect(self.pg.locator("#nombres span")).to_have_text(["Obra gruesa", "Instalaciones", "Terminaciones", "Ruta crítica"])
        self.pg.locator(".b-toque").nth(2).focus()
        self.pg.keyboard.press("Enter")
        expect(self.pg.locator("#frase")).to_have_text("Terminaciones")
        for t in DATOS["tareas"]:
            with self.subTest(tarea=t["id"]):
                self.pg.click("#programa")
                expect(self.pg.locator("#nombres span")).to_have_count(len(DATOS["tareas"]))
                self.asentar()
                b = self.pg.locator(f'.b-toque[data-id="{t["id"]}"]')
                c = b.bounding_box()
                self.pg.mouse.click(c["x"] + c["width"] * .4, c["y"] + c["height"] * .25)
                expect(self.pg.locator("#programa")).to_have_attribute("aria-expanded", "false")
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
        expect(self.pg.locator("#frase")).to_have_text(HOY)
        self.pg.click("#rescatar")
        self.pg.keyboard.press("f")
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO)

    def test_mover_la_fecha_en_medio_del_rescate_no_deja_un_futuro_a_medias(self):
        self.abrir("?momento=rescate&segundo=3.4")
        self.pg.focus("#fecha")
        self.pg.keyboard.press("ArrowLeft")
        self.assertEqual((self.estado()["r"], self.estado()["cuentas"]), (1, 2))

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
        expect(self.pg.locator("#frase")).to_have_text(HOY)
        self.pg.click("#rescatar")
        expect(self.pg.locator("#frase")).to_have_text(DECIDIO)

    def test_sin_3d_queda_el_edificio_de_frente(self):
        self.abrir("?momento=sin-actuar&3d=no", 1920, 1080)
        expect(self.pg.locator("#plano")).to_be_visible()
        self.assertGreater(self.pg.locator("#plano rect").count(), DATOS["pisos"] * 3)
        self.foto("sin-3d-1920")

    def test_si_no_se_usa_la_linea_no_se_nombra(self):
        d = json.loads(json.dumps(DATOS))
        for x in d["dias"]:
            x["rescate"]["linea_disponible_clp"] = min(x["rescate"]["linea_disponible_clp"], 1) * 200_000_000
        pg = self.navegador.new_page()
        self.addCleanup(pg.close)
        pg.route("**/obra3d-datos.json", lambda r: r.fulfill(json=d))
        pg.goto(self.url + "?momento=rescate&3d=no")
        expect(pg.locator("#frase")).to_have_text(DECIDIO)
        expect(pg.locator("#linea")).to_be_hidden()

    def test_todo_texto_ajeno_se_muestra_como_texto(self):
        malo = "<img src=x onerror=alert(1)>"
        d = json.loads(json.dumps(DATOS))
        d["obra"] = d["rotulo"] = d["rescate"]["titulo"] = d["carta"]["texto"] = d["supuestos"][0] = d["tareas"][0]["nombre"] = d["textos"]["atraso"] = malo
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
                    fuera, topan = self.revisar(ancho)
                    self.assertEqual(fuera, [])
                    self.assertEqual(topan, [])
                    if ancho == 1920:
                        chico = self.pg.evaluate("""[...document.querySelectorAll('main *')].filter(e => e.offsetWidth > 1 && [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && !e.closest('.oculto') && parseFloat(getComputedStyle(e).fontSize) < 23.9).map(e => e.id || e.textContent)""")
                        self.assertEqual(chico, [])
                    self.assertEqual(self.fallas, [])

    def revisar(self, ancho):
        """(textos que se salen de la pantalla, partes que se topan)."""
        self.asentar()
        fuera = self.pg.evaluate("""w => [...document.querySelectorAll('main :is(b,small,p,span,button,output)')].filter(e => { const c = e.getBoundingClientRect(); return c.width && (c.left < -1 || c.right > w + 1); }).map(e => e.id || e.textContent)""", ancho)
        topan = self.pg.evaluate("""() => {
          const r = document.createRange(), caja = s => { const e = document.querySelector(s); if (!e || !e.offsetWidth) return null; if (s !== '#frase') return e.getBoundingClientRect(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
          const partes = ['#frase', '#mandos', '#claves', '#lado', '#linea', '#caja', '#gantt', '#quien', '.marca', '#pregunta', '#ver-supuestos'].map(s => [s, caja(s)]).filter(x => x[1]), aire = 8;
          return partes.flatMap(([a, p], i) => partes.slice(i + 1).filter(([, q]) => p.left < q.right + (innerWidth > 900 ? aire : 0) && q.left < p.right + (innerWidth > 900 ? aire : 0) && p.top < q.bottom - 1 && q.top < p.bottom - 1).map(([b]) => a + ' con ' + b));
        }""")
        return fuera, topan

    def foto(self, nombre):
        if os.environ.get("BUNKER_CAPTURAS"):
            self.pg.screenshot(path=f'{os.environ["BUNKER_CAPTURAS"]}/obra3d-{nombre}.png')


if __name__ == "__main__":
    unittest.main()
