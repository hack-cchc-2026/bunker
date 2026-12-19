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
SIN_DECIDIR, DECIDIO = "Sin decidir, la obra se frena", "Decidió a tiempo: la obra se terminó"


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
                        self.assertEqual(self.texto("#rotulo"), "Proyecto inventado, simulación aproximada")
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
            self.assertEqual(self.texto("#elegir span"), "Eso no está. Elige un proyecto")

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
        expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)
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
        expect(self.pg.locator("#frase")).to_have_text(SIN_DECIDIR)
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
