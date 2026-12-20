"""La vista del gerente general: el semáforo y la conversación con Alba, con todos los servicios de verdad andando y datos inventados."""
import json
import re
import sys
import unittest
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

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

    def ir(self, mas="", hasta="load"):
        self.pg.goto(f"{self.b.urls['puerta']}/gerente.html{mas}", wait_until=hasta)

    def decir(self, texto):
        self.pg.fill("#texto", texto)
        self.pg.keyboard.press("Enter")

    def ultimo(self, *textos):
        for t in textos:
            expect(self.pg.locator("#hilo .alba:not(.pensando)").last).to_contain_text(t)

    def tarjeta(self, dentro):
        """Lo último que dijo Alba trae esto a la vista. Sus frases cambian; lo que muestra, no."""
        expect(self.pg.locator("#hilo .alba:not(.pensando)").last.locator(dentro).first).to_be_visible()

    def test_alba_habla_primero_compara_y_registra_solo_con_un_si(self):
        self.abrir()
        self.ir()
        expect(self.pg.locator(".obras h1")).to_have_text("Una obra está en rojo")
        self.assertEqual([x.get_attribute("data-luz") for x in self.pg.locator(".obras li").all()], ["rojo", "sin_revisar", "verde"])
        self.ultimo("Edificio T3", "Día 56", "Pago, día 75")
        expect(self.pg.locator(".urgente .monto-aviso").first).to_contain_text("$314,9")
        tabla = self.pg.locator("#hilo .salidas table")
        expect(tabla).to_be_hidden()  # primero, cuánto falta; las salidas aparecen al abrirlas o al preguntar
        self.pg.get_by_text("Ver las salidas").click()
        expect(tabla).to_be_visible()
        self.decir("¿Hago factoring o pongo caja propia?")
        self.tarjeta(".t-financiamiento>table .elegida")
        self.ultimo("Combinar la línea del banco y factoring", "$39,4 millones", "$56,9 millones", "No alcanza")
        expect(self.pg.locator(".t-financiamiento .elegida").last).to_contain_text("Recomendada")
        self.decir("¿Y si me pagan a 60 días?")
        self.ultimo("60 días")
        self.decir("apruébalo")
        self.tarjeta("[data-decir=Sí]")
        expect(self.pg.locator(".decision h3")).to_have_text(re.compile(r"^Combinar la línea del banco y factoring por \$39,4\smillones$"))  # lo del aviso, no lo que se probó a 60 días
        pendiente = lambda: next(a for a in self.b.avisos() if a["clave"].startswith("financiamiento/") and a["obra_id"] == OBRA)
        self.assertEqual(pendiente()["estado"], "por_decidir")
        self.pg.get_by_role("button", name="Sí, registrar").click()
        self.tarjeta(".t-borradores")
        self.assertEqual((pendiente()["estado"], pendiente()["enviado"]), ("aprobado", False))
        expect(self.pg.get_by_role("button", name="Sí, registrar")).to_have_count(0)  # no se puede confirmar dos veces
        self.pg.reload()
        expect(self.pg.locator("#hilo article")).to_have_count(9)  # la conversación sigue donde quedó
        self.assertEqual(self.fallas, [])

    def test_dos_pestanas_no_se_confirman_una_a_la_otra(self):
        a = self.abrir()
        self.ir()
        self.decir("¿Hago factoring o pongo caja propia?")
        self.tarjeta(".t-financiamiento>table")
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
        self.ultimo("Edificio T3")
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

    def test_llega_el_correo_y_se_ve_que_cambio_sin_perder_lo_escrito(self):
        """Con la puerta simulada: el contrato de GET /v1/correos, GET y POST /v1/ejemplo/correo."""
        antes = GRABADO["llegada"]
        despues = {**GRABADO["todos"], **GRABADO["correo"], "mensajes": GRABADO["todos"]["mensajes"][:GRABADO["correo"]["hasta"]]}
        d = {"va": antes, "ofrece": True}

        def puerta(r):
            ruta, pide = r.request.url.split("/v1/")[1], r.request.method
            if ruta == "ejemplo/correo":
                if not d["ofrece"]:
                    return r.fulfill(status=404, json={"detail": "No existe"})
                if pide == "POST":
                    d["va"] = despues
                return r.fulfill(json={"ofrece": True})
            return r.fulfill(json={"semaforo": d["va"]["obras"], "conversacion": {"mensajes": d["va"]["mensajes"]}, "correos": d["va"]["correos"]}[ruta])

        for ancho, alto in ((1920, 1080), (390, 844)):
            with self.subTest(ancho=ancho):
                d["va"] = antes
                self.abrir(ancho, alto)
                self.pg.route("**/v1/**", puerta)
                self.ir()
                boton = self.pg.get_by_role("button", name="Hacer llegar el correo de ejemplo")
                expect(boton).to_be_visible()
                self.pg.fill("#texto", "estaba escribiendo")
                boton.click()
                expect(self.pg.locator(".leyo")).to_contain_text(re.compile(r"Bunker leyó:\s*pagarán a 75 días"))
                expect(self.pg.locator("#correo")).to_contain_text("inventado")
                expect(self.pg.locator(".obras li.cambio")).to_contain_text(re.compile(r"Edificio T3.*Cambió a las", re.S))
                expect(self.pg.locator(".cambio")).to_have_count(1)
                expect(self.pg.locator("#anuncio")).to_contain_text("Edificio T3 cambió")
                self.tarjeta(".aguante")
                expect(boton).to_have_count(0)
                if ancho == 390:  # el correo se pliega solo y la caja de escribir queda fija abajo
                    expect(self.pg.locator("#carta")).to_be_hidden()
                    self.assertEqual(self.pg.evaluate("Math.round(innerHeight - document.querySelector('#escribir').getBoundingClientRect().bottom)"), 0)
                    self.pg.evaluate("scrollTo(0, 1e6)")
                    rotulo = self.pg.locator("header .ejemplo")
                    expect(rotulo).to_be_in_viewport(ratio=1)  # «Datos inventados» se ve siempre y nada lo tapa
                    self.assertTrue(rotulo.evaluate("e => { const r = e.getBoundingClientRect(); return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === e; }"))
                    fin, caja = (self.pg.evaluate(f"document.querySelector('{q}').getBoundingClientRect().{d}") for q, d in (("#hilo", "bottom"), ("#escribir", "top")))
                    self.assertLessEqual(fin, caja + 1)  # la caja no tapa el final del hilo
                else:
                    expect(self.pg.locator("#hilo .alba .dice").last).to_be_in_viewport()
                    self.assertGreaterEqual(self.pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.urgente .monto-aviso')).fontSize)"), 60)
                self.assertEqual(self.pg.input_value("#texto"), "estaba escribiendo")
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                if ancho == 390:
                    self.pg.get_by_role("button", name="Ver el correo").click()
                    expect(self.pg.locator("#carta")).to_be_visible()
                plegar = self.pg.get_by_role("button", name="Ocultar el correo")
                plegar.press("Enter")
                expect(self.pg.locator("#carta")).to_be_hidden()
                expect(self.pg.get_by_role("button", name="Ver el correo")).to_be_focused()
                self.assertEqual(self.fallas, [])
        d.update(va=antes, ofrece=False)
        self.ir()
        expect(self.pg.locator(".obras li")).to_have_count(3)
        expect(self.pg.locator("#correo")).to_be_hidden()

    def test_al_decidir_la_obra_se_enciende_con_su_razon_nueva(self):
        fin = GRABADO["borradores"]
        previos = [*GRABADO["todos"]["mensajes"], *fin["mas"]]
        listo = next(m for m in previos if (m["tarjeta"] or {}).get("tipo") == "borradores")
        d = {"obras": GRABADO["todos"]["obras"], "mensajes": previos[:previos.index(listo) - 1]}
        nueva = [{**o, "razon": "Razón nueva del servidor"} if o["obra_id"] == OBRA else o for o in d["obras"]]

        def puerta(r):
            ruta = r.request.url.split("/v1/")[1]
            if ruta == "mensajes":
                d.update(obras=nueva, mensajes=previos)
                return r.fulfill(json=listo)
            return r.fulfill(status=404) if "ejemplo" in ruta else r.fulfill(json={"semaforo": d["obras"], "conversacion": {"mensajes": d["mensajes"]}, "correos": fin["correos"]}[ruta])

        self.abrir()
        self.pg.route("**/v1/**", puerta)
        self.ir()
        self.pg.get_by_role("button", name="Sí, registrar").click()
        obra = self.pg.locator(".obras li.cambio")
        expect(obra).to_have_count(1)
        expect(obra).to_contain_text("Razón nueva del servidor")
        expect(obra.locator(".antes")).to_have_text(re.compile(r"^Lo decidiste a las \d\d:\d\d\.$"))
        self.pg.reload()
        expect(self.pg.locator(".obras li").first).to_contain_text("Razón nueva del servidor")
        expect(self.pg.locator(".cambio")).to_have_count(0)
        self.assertEqual(self.fallas, [])

    def puerta_fija(self, mensajes, obras=None, correos=()):
        """La puerta, con una conversación que no cambia."""
        d = {"semaforo": obras or GRABADO["todos"]["obras"], "conversacion": {"mensajes": mensajes}, "correos": list(correos)}
        self.pg.route("**/v1/**", lambda r: r.fulfill(status=404) if "ejemplo" in r.request.url else r.fulfill(json=d[r.request.url.split("/v1/")[1]]))

    def test_la_conversacion_lleva_al_3d_solo_para_la_obra_simulada(self):
        mensajes, fin = GRABADO["todos"]["mensajes"], GRABADO["borradores"]["mas"]
        aviso = mensajes[:GRABADO["correo"]["hasta"]]
        otra, otro_plazo = json.loads(json.dumps(aviso)), json.loads(json.dumps(aviso))
        otra[-1]["tarjeta"]["datos"]["obra_id"] = "mall-poniente"
        otro_plazo[-1]["tarjeta"]["datos"]["dias_avisados"] = 80
        self.abrir()
        for nombre, hilo, texto, destino in (("aviso", aviso, "Ver qué pasa si no decido", "obra3d.html?momento=sin-actuar"),
                                             ("borradores", [*mensajes, *fin], "Ver cómo sigue la obra", "obra3d.html?momento=rescate&decidido=1"),
                                             ("confirmar", [*mensajes, *fin[:2]], None, None), ("otra obra", otra, None, None), ("sin simulación", otro_plazo, None, None)):
            with self.subTest(nombre):
                self.pg.unroute_all()
                self.puerta_fija(hilo)
                self.ir()
                expect(self.pg.locator("#hilo .alba")).to_have_count(sum(m["de"] == "asistente" for m in hilo))
                enlace = self.pg.locator("#hilo .ver3d")
                expect(enlace).to_have_count(1 if texto else 0)
                if texto:
                    expect(enlace).to_have_text(texto)
                    self.assertEqual(enlace.get_attribute("href"), destino)
        self.assertEqual(self.fallas, [])

    def test_si_compara_otro_plazo_el_3d_se_abre_con_ese_plazo(self):
        js = (RAIZ / "pantalla/simulacion.js").read_text(encoding="utf-8")
        for d in json.loads(re.search(r"plazos: (\[[\d, ]+\])", js)[1]):  # cada plazo ofrecido tiene su simulación; que la puerta la entregue se prueba en backend/puerta
            archivo = "obra3d-datos.json" if d == 75 else f"obra3d-datos-{d}.json"
            self.assertEqual(json.loads((RAIZ / "pantalla" / archivo).read_text(encoding="utf-8"))["pago"]["avisado_dias"], d)
        base = GRABADO["todos"]["mensajes"]
        for ancho, alto in ((1920, 1080), (390, 844)):
            self.abrir(ancho, alto)
            for dias, tasa, destino in ((60, None, "?dias=60&momento=sin-actuar"), (90, None, "?dias=90&momento=sin-actuar"), (75, None, "?momento=sin-actuar"),
                                        (80, None, None), (60, "2,5 % mensual", None), (75, "2,5 % mensual", None)):
                with self.subTest(ancho=ancho, dias=dias, tasa=tasa):
                    prueba = json.loads(json.dumps(base))
                    f = prueba[-1]["tarjeta"]["datos"]
                    f["dias_avisados"] = dias
                    if tasa:
                        f["supuestos"] = [re.sub(r"[\d,]+ % mensual", tasa, s) if s.startswith("Línea") else s for s in f["supuestos"]]
                        self.assertNotEqual(f["supuestos"], base[-1]["tarjeta"]["datos"]["supuestos"])
                    self.pg.unroute_all()
                    self.puerta_fija(prueba)
                    self.ir()
                    self.tarjeta(".t-financiamiento>table")
                    enlace = self.pg.locator("#hilo .ver3d")
                    expect(enlace).to_have_count(1 if destino else 0)
                    if destino:
                        expect(enlace).to_have_text("Ver qué pasa si no decido")
                        self.assertEqual(enlace.get_attribute("href"), f"obra3d.html{destino}")
                        if ancho == 1920:  # el enlace no empuja la tabla
                            expect(enlace).to_be_in_viewport(ratio=1)
                            expect(self.pg.locator(".t-financiamiento tbody tr").last).to_be_in_viewport(ratio=1)
                    self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
        self.abrir()  # con los servicios de verdad: la tarjeta trae el plazo y las tasas de la pregunta
        self.ir()
        self.tarjeta(".aguante")
        for pregunta, destino in (("¿y si me pagan a 60 días?", "obra3d.html?dias=60&momento=sin-actuar"), ("¿y si el banco me cobra 2,5 % mensual?", None)):
            with self.subTest(pregunta):
                antes = self.pg.locator("#hilo .alba:not(.pensando)").count()
                self.decir(pregunta)
                expect(self.pg.locator("#hilo .alba:not(.pensando)")).to_have_count(antes + 1, timeout=60000)
                self.tarjeta(".t-financiamiento>table")
                enlace = self.pg.locator("#hilo .ver3d")
                expect(enlace).to_have_count(1 if destino else 0)
                if destino:
                    self.assertEqual(enlace.get_attribute("href"), destino)

    def test_la_cabecera_abre_el_3d_rescatado_solo_si_ya_se_aprobo(self):
        todos, mas = GRABADO["todos"]["mensajes"], GRABADO["borradores"]["mas"]
        rescate = "obra3d.html?momento=rescate&decidido=1"
        rechazo = [*mas[:3], {**mas[3], "texto": "Quedó rechazado y registrado. No envié ni pagué nada.", "tarjeta": None}]
        otra = json.loads(json.dumps(mas))
        otra[1]["tarjeta"]["datos"]["obra_id"] = "mall-poniente"
        de_nuevo = {**todos[GRABADO["correo"]["hasta"] - 1], "id": 999}
        self.assertEqual(de_nuevo["tarjeta"]["tipo"], "financiamiento")
        aspecto = None
        self.abrir()
        for nombre, hilo, destino in (("sin decidir", todos, "obra3d.html?proyecto=t3"), ("por confirmar", [*todos, *mas[:2]], "obra3d.html?proyecto=t3"), ("aprobado", [*todos, *mas], rescate),
                                      ("rechazado", [*todos, *rechazo], "obra3d.html?proyecto=t3"), ("otra obra", [*todos, *otra], "obra3d.html?proyecto=t3"), ("llega otro aviso", [*todos, *mas, de_nuevo], "obra3d.html?proyecto=t3")):
            with self.subTest(nombre):
                self.pg.unroute_all()
                self.puerta_fija(hilo)
                self.ir()
                expect(self.pg.locator("#hilo .alba")).to_have_count(sum(m["de"] == "asistente" for m in hilo))
                enlace = self.pg.locator("#ver-obra")
                expect(enlace).to_have_attribute("href", destino)
                mide = enlace.evaluate("e => [getComputedStyle(e).color, Math.round(e.getBoundingClientRect().left), Math.round(e.getBoundingClientRect().top)]")
                self.assertEqual(mide, aspecto := aspecto or mide)  # cambia adónde lleva, no cómo se ve
                self.pg.reload()
                expect(self.pg.locator("#hilo .alba").first).to_be_visible()
                expect(enlace).to_have_attribute("href", destino)
        self.assertEqual(self.fallas, [])

    def test_lo_preguntado_en_otra_pagina_se_aprueba_aqui(self):
        self.abrir()
        self.ir()
        self.tarjeta(".aguante")
        otra = self.navegador.new_page()  # otra página de Bunker, como la oficina de los agentes, con esta abierta
        otra.goto(f"{self.b.urls['puerta']}/gerente.html")
        respuesta = otra.evaluate("""async () => (await fetch('/v1/mensajes', {method: 'POST', headers: {'X-Bunker-Pantalla': '1', 'Content-Type': 'application/json'},
            body: JSON.stringify({texto: '¿Factoring o caja propia?'})})).json()""")
        self.assertEqual(respuesta["tarjeta"]["tipo"], "financiamiento")
        otra.close()
        self.decir("apruébalo")  # sin esperar a que esta página se ponga al día
        self.tarjeta("[data-decir=Sí]")
        self.pg.get_by_role("button", name="Sí, registrar").click()
        expect(self.pg.locator(".t-borradores [data-copiar]")).to_have_count(3, timeout=60000)
        self.assertEqual(self.fallas, [])

    def test_pide_una_simulacion_y_se_abre_con_su_frase(self):
        self.abrir()
        self.ir()
        self.tarjeta(".aguante")
        frase = "simula un edificio de 10 pisos si me pagan a 90 días"
        self.decir(frase)
        self.tarjeta(".t-simulacion .ver3d")
        enlace = self.pg.locator("#hilo .ver3d")
        expect(enlace).to_have_count(1)
        expect(enlace).to_have_text("Ver la simulación en 3D")
        self.assertEqual(enlace.get_attribute("href"), f"obra3d.html?describe={quote(frase)}")
        self.ultimo("datos inventados", "No es una de tus obras")
        self.decir("¿y a 60 días?")  # sigue la simulación, y solo la última ofrece el botón
        expect(enlace).to_have_attribute("href", f"obra3d.html?describe={quote(frase.replace('90', '60'))}")
        self.decir("simula un hotel")
        self.ultimo("lo más parecido que tengo")
        self.decir("simula un hospital")  # tiene simulación propia
        self.ultimo("Te abro una simulación con datos inventados")
        expect(enlace).to_have_attribute("href", f"obra3d.html?describe={quote('simula un hospital')}")
        self.decir("¿cómo va el Edificio Norte?")
        self.ultimo("Edificio Norte")
        expect(enlace).to_have_count(0)
        # Una frase con código no se vuelve parte de la página: viaja entera en la dirección.
        mala = 'simula 24 casas "><img src=x onerror=alert(1)> & <b>'
        self.pg.unroute_all()
        self.puerta_fija([{"id": 1, "de": "gerente", "texto": mala, "cuando": "2026-12-19T12:00:00+00:00", "tarjeta": None},
                          {"id": 2, "de": "asistente", "texto": "Te abro una simulación.", "cuando": "2026-12-19T12:00:01+00:00", "tarjeta": {"tipo": "simulacion", "datos": {"frase": mala}}}])
        self.ir()
        expect(enlace).to_have_count(1)
        self.assertEqual(self.pg.locator("#hilo img, #hilo article b:not(header b)").count(), 0)
        self.assertEqual(enlace.evaluate("e => new URL(e.href).searchParams.get('describe')"), mala)
        self.assertEqual(self.fallas, [])

    def test_las_frases_rapidas_abren_la_simulacion_con_un_clic(self):
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                self.puerta_fija(GRABADO["todos"]["mensajes"])
                self.ir()
                self.tarjeta(".t-financiamiento>table")
                grupo = self.pg.get_by_role("group", name="Simular una obra")
                expect(grupo.get_by_role("button")).to_have_text(["Simula un edificio de 20 pisos a 90 días", "Simula 40 casas", "Simula un puente", "Simula un hospital", "Simula un colegio", "Simula un galpón"])
                mide = "['#hilo', '#escribir'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.width, r.height].map(Math.round); })"
                con = self.pg.evaluate(mide)
                self.pg.evaluate("document.querySelector('#simular').style.display = 'none'")
                self.assertEqual(self.pg.evaluate(mide), con)  # no le quitan lugar a la conversación ni a la caja de escribir
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                self.puerta_fija([*GRABADO["todos"]["mensajes"], *GRABADO["borradores"]["mas"][:2]])
                self.ir()
                self.tarjeta("[data-decir=Sí]")
                expect(self.pg.locator("#simular")).to_be_hidden()  # primero se decide
                self.pg.unroute_all()
        self.abrir()
        self.ir()
        self.tarjeta(".aguante")
        for frase in ("Simula un edificio de 20 pisos a 90 días", "Simula 40 casas"):
            self.pg.locator("#simular").get_by_role("button", name=frase).click()
            expect(self.pg.locator("#hilo .yo").last).to_have_text(frase)
            expect(self.pg.locator("#hilo .ver3d")).to_have_attribute("href", f"obra3d.html?describe={quote(frase)}")
        for frase, ejemplo in (("Simula un puente", "un puente inventado, de acceso a un loteo privado"), ("Simula un hospital", "un hospital inventado, de una clínica privada"),
                               ("Simula un colegio", "un colegio inventado, particular"), ("Simula un galpón", "un galpón inventado, de una empresa industrial privada")):
            self.pg.locator("#simular").get_by_role("button", name=frase).click()
            expect(self.pg.locator("#hilo .yo").last).to_have_text(frase)
            self.ultimo(f"El ejemplo es {ejemplo}")
            expect(self.pg.locator("#hilo .ver3d")).to_have_attribute("href", f"obra3d.html?describe={quote(frase)}")
        self.assertEqual(self.fallas, [])

    def test_una_simulacion_suelta_lo_que_se_decidia(self):
        mensajes, mas = GRABADO["todos"]["mensajes"], GRABADO["borradores"]["mas"]
        simula = [{"id": 901, "de": "gerente", "texto": "simula 24 casas", "cuando": mas[1]["cuando"], "tarjeta": None},
                  {"id": 902, "de": "asistente", "texto": "No registré nada de lo anterior. Te abro una simulación.", "cuando": mas[1]["cuando"], "tarjeta": {"tipo": "simulacion", "datos": {"frase": "simula 24 casas"}}}]
        self.abrir()
        self.puerta_fija([*mensajes, *mas[:2], *simula])
        self.ir()
        expect(self.pg.locator("#hilo .ver3d")).to_have_text("Ver la simulación en 3D")
        expect(self.pg.get_by_role("button", name="Sí, registrar")).to_have_count(0)
        expect(self.pg.locator("#simular")).to_be_visible()
        expect(self.pg.locator("#ver-obra")).to_have_attribute("href", "obra3d.html?proyecto=t3")
        expect(self.pg.locator("#simulacion")).to_have_attribute("href", "obra3d.html?describe=simula%2024%20casas")

    def test_aprobar_y_despues_simular_no_cambia_la_obra_en_3d(self):
        simula = [{"id": 901, "de": "gerente", "texto": "simula 24 casas", "cuando": "2026-12-19T23:00:00+00:00", "tarjeta": None},
                  {"id": 902, "de": "asistente", "texto": "Te abro una simulación.", "cuando": "2026-12-19T23:00:01+00:00", "tarjeta": {"tipo": "simulacion", "datos": {"frase": "simula 24 casas"}}}]
        aprobado = [*GRABADO["todos"]["mensajes"], *GRABADO["borradores"]["mas"]]
        obra, lista = "#ver-obra", "#simulacion"
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                self.puerta_fija(aprobado, GRABADO["borradores"]["obras"])
                self.ir()
                expect(self.pg.locator(obra)).to_have_attribute("href", "obra3d.html?momento=rescate&decidido=1")
                expect(self.pg.locator(lista)).to_be_hidden()  # sin una simulación pedida, no aparece
                antes = self.pg.locator(obra).bounding_box()
                self.pg.unroute_all()
                self.puerta_fija([*aprobado, *simula], GRABADO["borradores"]["obras"])
                self.ir()
                expect(self.pg.locator(lista)).to_be_visible()
                expect(self.pg.locator(lista)).to_have_attribute("href", "obra3d.html?describe=simula%2024%20casas")
                expect(self.pg.locator(obra)).to_have_attribute("href", "obra3d.html?momento=rescate&decidido=1")
                self.assertEqual(self.pg.locator(obra).bounding_box(), antes)  # ni se mueve ni cambia adónde lleva
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                self.assertEqual(self.fallas, [])

    def test_al_volver_del_3d_la_conversacion_sigue_donde_estaba(self):
        for ancho, alto in ((1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                self.puerta_fija([*GRABADO["todos"]["mensajes"], *GRABADO["borradores"]["mas"]], GRABADO["borradores"]["obras"], GRABADO["borradores"]["correos"])
                self.ir()
                expect(self.pg.locator(".ver3d")).to_be_visible()
                self.pg.wait_for_timeout(500)
                self.pg.locator("#hilo summary").first.evaluate("e => e.click()")  # un detalle de más arriba queda abierto
                self.pg.fill("#texto", "estaba escribiendo")
                self.pg.locator(".ver3d").scroll_into_view_if_needed()
                self.pg.mouse.wheel(0, 60)
                self.pg.wait_for_timeout(400)
                donde = "[scrollY, document.querySelector('#hilo').scrollTop].map(Math.round)"
                antes = self.pg.evaluate(donde)
                self.assertGreater(max(antes), 100)
                self.pg.locator(".ver3d").evaluate("e => e.click()")
                self.pg.wait_for_url("**/obra3d.html?momento=rescate&decidido=1")
                self.pg.goto(f"{self.b.urls['puerta']}/gerente.html")  # como «Volver a Bunker»: una página nueva, no «atrás»
                expect(self.pg.locator(".ver3d")).to_be_focused()
                self.pg.wait_for_timeout(500)
                for a, b in zip(antes, self.pg.evaluate(donde)):
                    self.assertAlmostEqual(a, b, delta=3)
                self.assertEqual(self.pg.input_value("#texto"), "estaba escribiendo")
                expect(self.pg.locator("#hilo details").first).to_have_attribute("open", "")
                self.assertEqual(self.fallas, [])

    def test_lo_nuevo_no_mueve_a_quien_lee_ni_borra_lo_abierto(self):
        base = GRABADO["todos"]
        d = {"obras": base["obras"], "correos": [], "mensajes": [{**m, "id": i, "tarjeta": base["mensajes"][-1]["tarjeta"] if i == 0 else None} for i, m in enumerate(base["mensajes"] * 4)]}
        self.abrir()
        self.pg.route("**/v1/**", lambda r: r.fulfill(status=404) if "ejemplo" in r.request.url else r.fulfill(json=d["obras"] if "semaforo" in r.request.url else d["correos"] if "correos" in r.request.url else {"mensajes": d["mensajes"]}))
        self.ir()
        self.pg.locator("#hilo details summary").first.click()
        self.pg.evaluate("document.querySelector('#hilo').scrollTop = 0")
        d["mensajes"] = [*d["mensajes"], {**base["mensajes"][0], "id": 99, "texto": "Hay algo nuevo.", "tarjeta": None}]
        expect(self.pg.locator("#nuevo")).to_be_visible(timeout=9000)
        self.assertEqual(self.pg.evaluate("document.querySelector('#hilo').scrollTop"), 0)
        expect(self.pg.locator("#hilo details").first).to_have_attribute("open", "")
        d["obras"] = [{**d["obras"][0], "razon": "Cambió la razón y no el color"}, *d["obras"][1:]]
        expect(self.pg.locator(".obras li.cambio .antes")).to_have_text(re.compile(r"^Cambió a las"), timeout=9000)
        self.pg.click("#nuevo")
        expect(self.pg.locator("#hilo .alba").last).to_be_in_viewport()
        expect(self.pg.locator("#nuevo")).to_be_hidden()

    def test_si_alba_esta_pensando_el_mensaje_espera_escrito(self):
        self.abrir(390, 844)
        self.ir()
        self.tarjeta(".aguante")
        guardados = []
        self.pg.route("**/v1/mensajes", lambda r: guardados.append(r))  # Alba no contesta hasta que la prueba lo diga
        self.decir("¿Cómo van mis obras?")
        expect(self.pg.locator(".pensando")).to_be_visible()
        aviso = self.pg.locator("#aviso")
        self.decir("otra pregunta")
        expect(aviso).to_have_text("Espera a que Alba termine: tu mensaje sigue aquí.")
        self.pg.evaluate("document.querySelector('#aviso').textContent = ''")
        self.pg.get_by_role("button", name="Enviar").click(force=True)
        expect(aviso).to_have_text("Espera a que Alba termine: tu mensaje sigue aquí.")
        self.assertEqual((self.pg.input_value("#texto"), len(guardados)), ("otra pregunta", 1))
        guardados[0].continue_()
        expect(self.pg.locator(".pensando")).to_have_count(0)
        expect(aviso).to_be_empty()
        self.assertEqual((self.pg.input_value("#texto"), len(guardados)), ("otra pregunta", 1))  # no se manda solo
        self.assertEqual(self.fallas, [])

    def test_un_correo_por_confirmar_no_dice_que_no_se_entendio(self):
        d = json.loads(json.dumps(GRABADO))
        d["no-leido"]["correos"][0].update(por_confirmar=True, motivo="Motivo del servidor")
        self.abrir()
        self.pg.route("**/gerente-ejemplo.json", lambda r: r.fulfill(json=d))
        self.ir("?ejemplo=no-leido")
        expect(self.pg.locator(".leyo")).to_contain_text(re.compile("falta que alguien lo confirme.*Motivo del servidor", re.S))
        expect(self.pg.locator(".leyo")).not_to_contain_text("no lo entendió")

    def test_un_correo_que_no_se_entendio_dice_por_que(self):
        self.abrir()
        self.ir("?ejemplo=no-leido")
        for dice in ("no lo entendió", GRABADO["no-leido"]["correos"][0]["motivo"], "No cambió nada en tu obra"):
            expect(self.pg.locator(".leyo")).to_contain_text(dice)

    def test_los_borradores_se_leen_enteros_y_se_copian(self):
        malo = "<img src=x onerror=alert(1)>"
        d = json.loads(json.dumps(GRABADO))
        b = d["borradores"]["mas"][-1]["tarjeta"]["datos"]
        b[1].update(para=malo, asunto=malo, texto=malo)
        for c in ("de", "asunto", "texto"):
            d["borradores"]["correos"][0][c] = malo
        for seguro in (True, False):  # por http el navegador no da el portapapeles
            with self.subTest(portapapeles=seguro):
                self.abrir(390, 844)
                if not seguro:
                    self.pg.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: undefined})")
                self.pg.add_init_script("document.addEventListener('copy', () => { window.copiado = document.activeElement.value; })")
                self.pg.context.grant_permissions(["clipboard-read", "clipboard-write"])
                self.pg.route("**/gerente-ejemplo.json", lambda r: r.fulfill(json=d))
                self.ir("?ejemplo=borradores")
                expect(self.pg.locator(".t-borradores li")).to_have_count(len(b))
                expect(self.pg.locator(".t-borradores .sin-enviar")).to_have_text(["Borrador: no se ha enviado"] * len(b))
                self.assertEqual([x.text_content() for x in self.pg.locator(".escrito").all()], [x["texto"] for x in b])
                expect(self.pg.locator("img")).to_have_count(0)
                expect(self.pg.locator(".leyo")).to_contain_text("3 borradores listos para revisar")
                self.assertEqual(self.pg.locator(".escrito").first.locator("mark").all_text_contents(), re.findall(r"\[.+?\]", b[0]["texto"]))
                expect(self.pg.locator(".escrito").first).to_be_hidden()  # plegado: se ven los tres títulos con su botón
                self.pg.get_by_text("Leer el correo").first.click()
                expect(self.pg.locator(".escrito").first).to_be_visible()
                self.pg.locator("[data-copiar]").first.click()
                expect(self.pg.locator(".t-borradores li").first).to_contain_text("Copiado")
                expect(self.pg.locator("[data-copiar]").first).to_be_focused()
                self.assertEqual(self.pg.evaluate("navigator.clipboard.readText()" if seguro else "window.copiado"), b[0]["texto"])

    def test_los_tres_borradores_se_ven_de_una_vez_en_el_proyector(self):
        g = GRABADO["borradores"]
        for primero in ("conversacion", "correos"):  # da lo mismo qué respuesta llegue antes: el correo ya conversado parte plegado
            with self.subTest(primero=primero):
                self.abrir(1920, 1080)
                self.puerta_fija([*GRABADO["todos"]["mensajes"], *g["mas"]], g["obras"], g["correos"])
                espera, letras = [], []
                self.pg.route("**/*.woff2", letras.append)  # las letras llegan tarde, entre una respuesta y la otra
                self.pg.route(f"**/v1/{'correos' if primero == 'conversacion' else 'conversacion'}*", espera.append)
                self.ir(hasta="domcontentloaded")  # «load» esperaría las letras retenidas
                for _ in range(100):
                    if espera and letras:
                        break
                    self.pg.wait_for_timeout(50)
                self.pg.wait_for_timeout(300)
                self.assertTrue(letras)
                self.pg.unroute("**/*.woff2")
                for r in letras:
                    r.continue_()
                self.pg.wait_for_timeout(300)
                self.pg.unroute(f"**/v1/{'correos' if primero == 'conversacion' else 'conversacion'}*")
                for r in espera:
                    r.fallback()
                botones = self.pg.locator("[data-copiar]")
                expect(botones).to_have_count(3)
                expect(self.pg.locator("#correo.hay.plegado")).to_be_visible()
                self.pg.wait_for_timeout(500)  # el correo aparece después y achica la conversación
                caja = self.pg.evaluate("document.querySelector('#escribir').getBoundingClientRect().top")
                expect(self.pg.locator(".ver3d")).to_have_text("Ver cómo sigue la obra")
                for x in (*botones.all(), *self.pg.locator(".t-borradores dl").all(), self.pg.locator(".ver3d")):
                    donde = x.bounding_box()
                    self.assertGreaterEqual(donde["y"], 0)
                    self.assertLessEqual(donde["y"] + donde["height"], caja)
                self.assertEqual(self.fallas, [])

    def test_cabe_en_cada_pantalla(self):
        for ancho, alto in ((1920, 1080), (1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                self.abrir(ancho, alto)
                self.ir()
                expect(self.pg.locator("#hilo .alba").first).to_contain_text("Edificio T3")  # la conversación es una sola y sigue entre pantallas
                self.pg.get_by_role("button", name="¿Hago factoring o pongo caja propia?").click()
                self.tarjeta(".t-financiamiento>table")
                self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                expect(self.pg.locator("#hilo .alba .dice").last).to_be_in_viewport()
                expect(self.pg.locator(".t-financiamiento").last).to_contain_text(re.compile(r"Se necesitan \$[\d.,]+\smillones y el cupo es de \$[\d.,]+\smillones"))
                if ancho == 1920:  # en el proyector se ven todas las salidas sin bajar
                    expect(self.pg.locator(".t-financiamiento tbody tr").last).to_be_in_viewport(ratio=1)
                self.decir("apruébalo")  # «Sí» y «No» van lado a lado: el «No» nunca queda escondido
                self.tarjeta("[data-decir=Sí]")
                self.pg.wait_for_timeout(900)  # termina de deslizarse
                self.assertEqual(self.pg.evaluate("new Set([...document.querySelectorAll('.decision button')].map(b => b.getBoundingClientRect().top)).size"), 1)
                expect(self.pg.get_by_role("button", name="Sí, registrar")).to_be_in_viewport(ratio=1)
                self.assertLessEqual(self.pg.evaluate("document.querySelector('.decision .botones').getBoundingClientRect().bottom - document.querySelector('#escribir').getBoundingClientRect().top"), 0)
                self.decir("no")
                self.ultimo("no decidí nada")


def grabar():
    """Vuelve a grabar pantalla/gerente-ejemplo.json con el recorrido de la demo, desde los servicios: python pruebas/test_gerente.py --grabar"""
    with Backend(demo=True) as b:
        for obra in (OBRA, "edificio-norte", "mall-poniente"):
            b.revisar(obra=obra)
        b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))
        antes, obras_antes = b.conversacion(), b.semaforo()
        c = json.loads((RAIZ / "backend" / "puerta" / "correo-ejemplo.json").read_text(encoding="utf-8"))
        b.correo(c["texto"], asunto=c["asunto"], de=c["de"])
        llega, obras, correos = b.conversacion(), b.semaforo(), b.correos()
        b.decir("¿Hago factoring o pongo caja propia?")
        compara = b.conversacion()
        b.decir("apruébalo")
        b.decir("sí")
        fin, obras_fin = b.conversacion(), b.semaforo()
        dudoso = "Estimados:\n\nVamos a cambiar el calendario de pagos. Les contaremos los detalles más adelante.\n\nSaludos."
        b.correo(dudoso, asunto=c["asunto"], de=c["de"])
        no_leido = b.correos()[0]
    if no_leido["leido"] or (fin[-1]["tarjeta"] or {}).get("tipo") != "borradores":
        sys.exit("El recorrido no terminó como se esperaba. No se grabó nada")
    d = {**GRABADO, "todos": {"obras": obras, "mensajes": compara},
         "llegada": {"obras": obras_antes, "mensajes": antes, "correos": [], "luego": "correo"},
         "correo": {"base": "todos", "hasta": len(llega), "correos": correos},
         "no-leido": {"base": "llegada", "hasta": len(antes), "correos": [no_leido]},
         "borradores": {"base": "todos", "obras": obras_fin, "correos": correos, "mas": fin[len(compara):]}}
    (RAIZ / "pantalla" / "gerente-ejemplo.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Grabado:", ", ".join(d))


if __name__ == "__main__":
    grabar() if "--grabar" in sys.argv else unittest.main()
