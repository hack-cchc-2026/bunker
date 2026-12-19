"""La voz de Alba en el navegador, con un micrófono simulado y sin gastar minutos de ElevenLabs (T106).

Un agente simulado habla el protocolo de WebSocket de ElevenLabs: pide herramientas, espera lo que devuelve el navegador y
contesta con audio. Lo que se prueba es la pieza del navegador (`pantalla/alba-conversa.js`): que las cifras salgan de las
API, que nada se pueda aprobar hablando, que la llave no viaje y que, si la voz falla, quede una salida.
No prueba la voz real, lo que entiende ni las instrucciones del agente.
"""
import base64
import json
import math
import re
import struct
import unittest

from servicios import OBRA, RAIZ
from test_pantalla import CAPTURAS, expect
from un_origen import ANA, LOGIN, PEDRO, UnOrigen

PIEZA = RAIZ / "pantalla" / "alba-llamada.js"
# Anota cada micrófono que se abre, para saber si se apaga.
OIDO = """window.pistas = []; { const m = navigator.mediaDevices, pedir = m.getUserMedia.bind(m);
m.getUserMedia = async c => { const s = await pedir(c); pistas.push(...s.getTracks()); return s; }; }"""
SIN_MICROFONO = "navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('no', 'NotAllowedError'); }"
TONO = base64.b64encode(b"".join(struct.pack("<h", int(6000 * math.sin(i * .17))) for i in range(8000))).decode()  # medio segundo a 16 kHz

class AgenteSimulado:
    """Lado ElevenLabs de la conversación. `guion`: herramientas que pide apenas oye al usuario."""

    def __init__(self, pagina, guion=()):
        self.guion, self.recibido, self.resultados, self.lista, self.abiertas, self.ws, self.audios = list(guion), [], {}, [], 0, None, 0
        pagina.route_web_socket(re.compile(r"^wss://[^/]*elevenlabs\.io/"), self.abrir)

    def mandar(self, tipo, **campos):
        self.ws.send(json.dumps({"type": tipo, **campos}))

    def abrir(self, ws):
        self.ws, self.abiertas, self.partio, self.audios = ws, self.abiertas + 1, False, 0
        ws.on_message(self.oir)
        self.mandar("conversation_initiation_metadata", conversation_initiation_metadata_event={
            "conversation_id": "conv_prueba", "agent_output_audio_format": "pcm_16000", "user_input_audio_format": "pcm_16000"})
        self.mandar("ping", ping_event={"event_id": 77})

    def oir(self, mensaje):
        m = json.loads(mensaje)
        if "user_audio_chunk" in m:
            self.audios += any(base64.b64decode(m["user_audio_chunk"]))  # el micrófono simulado emite pitidos, no silencio
            if self.audios and not self.partio:
                self.partio = True
                self.mandar("user_transcript", user_transcription_event={"user_transcript": "¿Cómo está mi obra?", "event_id": 1})
                self.seguir()
            return
        self.recibido.append(m)
        if m.get("type") == "client_tool_result":
            self.resultados[m["tool_call_id"]] = m
            self.lista.append(m)
            self.seguir()

    def seguir(self):
        if self.guion:
            nombre, datos = self.guion.pop(0)
            self.mandar("client_tool_call", client_tool_call={"tool_name": nombre, "tool_call_id": f"t{len(self.lista)}-{nombre}",
                                                             "parameters": datos, "event_id": 2, "expects_response": True})
        else:
            self.decir("Listo, eso es lo que veo.")

    def decir(self, texto):
        self.mandar("agent_response", agent_response_event={"agent_response": texto, "event_id": 3, "response_id": "r1"})
        self.mandar("audio", audio_event={"audio_base_64": TONO, "event_id": 3})

    def de(self, nombre):
        return next(r for k, r in self.resultados.items() if k.endswith("-" + nombre))


@unittest.skipUnless(PIEZA.exists(), "Falta pantalla/alba-llamada.js")
class Voz(UnOrigen):
    def setUp(self):
        super().setUp()
        self.pedidos, self.errores, self.sesion = [], [], (200, None)

    def abrir(self, guion=(), microfono=True, correo=ANA, obra=""):
        contexto = self.contexto()
        contexto.add_init_script(OIDO if microfono else SIN_MICROFONO)
        pg = contexto.new_page()
        pg.on("pageerror", lambda e: self.errores.append(str(e)))
        pg.on("request", lambda r: self.pedidos.append((r.method, r.url, r.post_data or "", r.headers)))
        self.agente = AgenteSimulado(pg, guion)
        pg.route("**/api/voz/sesion", self.firmar)
        self.entrar(pg, correo)
        if obra:
            pg.goto(f"{self.WEB}/mando.html?obra={obra}")
        self.boton(pg).click()
        return pg

    def boton(self, pg):
        b = pg.locator("#alba-llamada button:visible").first
        expect(b).to_be_enabled()
        return b

    def firmar(self, ruta):
        estado, cuerpo = self.sesion
        ruta.fulfill(status=estado, json=cuerpo or {"conexion": "wss://api.elevenlabs.io/v1/convai/conversation?agent_id=prueba&token=firma-corta"})

    def hasta(self, pg, listo, que, segundos=15):
        for _ in range(segundos * 10):
            if listo():
                return
            pg.wait_for_timeout(100)
        self.fail(f"No pasó en {segundos} s: {que}. Alba muestra: {pg.locator('#alba-llamada').inner_text()!r}. Recibido: {self.agente.recibido}. Errores: {self.errores}")

    def test_las_cifras_que_recibe_alba_son_las_del_motor(self):
        pg = self.abrir([("ver_obras", {}), ("ver_caja", {}), ("simular_atraso", {"dias": 75}), ("ver_opciones", {})])
        self.hasta(pg, lambda: len(self.agente.resultados) == 4, "las cuatro herramientas responden")
        for r in self.agente.resultados.values():
            self.assertFalse(r["is_error"], r)
            self.assertIsInstance(r["result"], str)  # el protocolo pide texto
        self.assertIn("419", self.agente.de("ver_caja")["result"])
        atraso, opciones = self.agente.de("simular_atraso")["result"], self.agente.de("ver_opciones")["result"]
        self.assertRegex(atraso, r"31[45]")
        for cifra in ("190", "45"):
            self.assertIn(cifra, atraso + opciones)
        self.assertEqual(self.errores, [])
        expect(pg.locator("h1")).to_contain_text("te faltan $315 millones")  # la pantalla muestra lo mismo que dice Alba
        expect(pg.locator(".bajada")).to_contain_text("Si la inmobiliaria paga a 75 días")  # preguntó: nadie ha avisado nada
        if CAPTURAS:
            pg.screenshot(path=f"{CAPTURAS}/voz-conversando.png")
        self.saldo(self.api(pg, f"/api/caja/proyectos/{OBRA}/caja"), 419)  # preguntar no cambia la caja oficial
        self.assertIn({"type": "pong", "event_id": 77}, self.agente.recibido)  # sin esto, ElevenLabs corta la llamada

    @unittest.skipUnless(LOGIN, "El servidor no tiene login")
    def test_el_guion_de_la_visita(self):
        """Obra, 60 días, aviso de 75, qué hago, y Ana aprueba con el botón sin cortar la conversación."""
        pg = self.abrir([("ver_caja", {}), ("simular_atraso", {"dias": 60}), ("simular_atraso", {"dias": 75}), ("ver_opciones", {})])
        self.hasta(pg, lambda: len(self.agente.lista) == 4, "las cuatro respuestas del guion", 30)
        caja, sesenta, setenta_y_cinco, opciones = [m["result"] for m in self.agente.lista]
        self.assertIn("419", caja)
        for respuesta, falta, mes in ((sesenta, 67, "febrero"), (setenta_y_cinco, 315, "marzo")):
            r = json.loads(respuesta)
            self.assertEqual((r["en_el_peor_mes"], r["peor_mes"]), (f"faltan {falta} millones de pesos", f"{mes} de 2027"))
        self.assertNotRegex(setenta_y_cinco, r"\b67\b")  # nada de la pregunta anterior
        self.assertRegex(opciones, r"45 días.*190 millones")
        expect(pg.locator("h1")).to_contain_text("En marzo de 2027 te faltan $315 millones")

        pg.click("button[value=aprobar]")
        expect(pg.locator("h1")).to_contain_text("Falta la respuesta de la inmobiliaria")
        aviso = self.consejos(pg)[0]
        self.assertEqual((aviso["estado"], aviso["decidido_por"], aviso["propuesta"]["opcion"]), ("aprobado", "Ana Rojas", "calendario"))
        self.saldo(self.api(pg, f"/api/caja/proyectos/{OBRA}/caja"), 419)  # aprobar no mueve la caja
        self.assertEqual(self.agente.abiertas, 1)
        self.agente.guion = [("ver_caja", {}), ("simular_atraso", {"dias": 90})]
        self.agente.seguir()
        self.hasta(pg, lambda: len(self.agente.lista) == 6, "Alba sigue conversando después de aprobar")
        self.assertIn("ya aprobó", self.agente.lista[4]["result"])
        self.assertEqual(self.consejos(pg)[0]["id"], aviso["id"])  # otra pregunta no pisa lo aprobado
        pg.wait_for_timeout(1500)
        if CAPTURAS:
            pg.screenshot(path=f"{CAPTURAS}/voz-guion-aprobado.png")
        self.assertEqual(self.errores, [])

    def test_hablando_no_se_aprueba_ni_se_envia_nada(self):
        prohibidas = ["aprobar", "decidir", "rechazar", "enviar_mensaje", "pagar"]
        pg = self.abrir([("simular_atraso", {"dias": 75}), *[(h, {}) for h in prohibidas]])
        self.hasta(pg, lambda: len(self.agente.resultados) == 1 + len(prohibidas), "una herramienta que no existe contesta con error, no se queda callada")
        for h in prohibidas:
            self.assertTrue(self.agente.de(h)["is_error"], h)
        self.assertEqual([u for m, u, *_ in self.pedidos if m != "GET" and re.search(r"/(decidir|respuesta|mes|cerrar|aplicar)\b", u)], [])
        self.assertEqual(self.consejos(pg)[0]["estado"], "pendiente")

    def test_datos_raros_del_agente_no_llegan_a_la_api(self):
        malos = [{"dias": 0}, {"dias": -5}, {"dias": 9999}, {"dias": "muchos"}, {}]
        pg = self.abrir([("simular_atraso", d) for d in malos] + [("ver_caja", {"obra": "../../empresas"}), ("mostrar", {"vista": "<img src=x onerror=alert(1)>"})])
        self.hasta(pg, lambda: sum(m.get("type") == "client_tool_result" for m in self.agente.recibido) == len(malos) + 2, "todas contestan")
        for m in [m for m in self.agente.recibido if m.get("type") == "client_tool_result"][:len(malos)]:
            self.assertTrue(m["is_error"] or re.search(r"\b(1|365|entre|días|válid)", m["result"]), m)
        self.assertEqual(pg.locator("img[src=x]").count(), 0)
        self.assertEqual(self.errores, [])

    def test_la_llave_no_viaja_al_navegador(self):
        pg = self.abrir([("ver_caja", {})])
        self.hasta(pg, lambda: self.agente.resultados, "Alba consulta la caja")
        for metodo, url, cuerpo, cabeceras in self.pedidos:
            self.assertNotIn("xi-api-key", {k.lower() for k in cabeceras}, url)
        codigo = PIEZA.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"xi-api-key|sk_[0-9a-f]{20}", codigo))
        firmas = [m for m, u, *_ in self.pedidos if u.endswith("/api/voz/sesion")]
        self.assertEqual(firmas, ["POST"])  # una conversación, un permiso

    @unittest.skipUnless(LOGIN, "El servidor no tiene login")
    def test_el_permiso_de_voz_revisa_la_sesion_en_esta_api(self):
        pg = self.contexto().new_page()
        self.api(pg, "/api/voz/sesion", {}, espera=401)
        self.entrar(pg)
        # Aquí no hay llave de ElevenLabs: 503 quiere decir que reconoció a Ana. Si mirara otra API, sería 401.
        self.assertIn("por texto", self.api(pg, "/api/voz/sesion", {}, espera=503)["detail"])
        self.api(pg, "/api/caja/sesion/salir", {})
        self.api(pg, "/api/voz/sesion", {}, espera=401)

    def test_una_sola_conversacion_y_al_terminar_suelta_el_microfono(self):
        pg = self.abrir([("ver_caja", {})])
        self.hasta(pg, lambda: self.agente.resultados, "Alba consulta la caja")
        self.assertEqual(self.agente.abiertas, 1)
        self.assertGreaterEqual(pg.evaluate("pistas.filter(p => p.readyState === 'live').length"), 1)
        boton = pg.locator("#alba-llamada button:visible", has_text=re.compile("terminar|parar|colgar|cortar|silenciar", re.I)).first
        boton.click()
        self.hasta(pg, lambda: pg.evaluate("pistas.every(p => p.readyState === 'ended')"), "el micrófono se apaga")

    def salida(self, pg):
        """Si la voz no sirve, se dice en palabras de una persona y la Alba de texto sigue disponible."""
        dicho = lambda: pg.locator("#alba-llamada").inner_text() + (pg.locator("#error").inner_text() if pg.locator("#error").is_visible() else "")
        self.hasta(pg, lambda: len(dicho()) > 25, "un aviso para la persona")
        pg.wait_for_timeout(1000)
        self.assertNotRegex(dicho(), r"undefined|\[object|TypeError|NotAllowed|Failed to fetch|WebSocket|\b50\d\b")
        self.assertEqual(self.errores, [], "Nada queda como error sin atender")
        expect(pg.locator("#alba-texto")).to_be_editable()
        expect(pg.locator("#alba-texto")).to_be_visible()
        return dicho()

    def test_en_un_notebook_el_campo_para_escribir_queda_a_la_vista(self):
        """Es la salida si falla el micrófono: cede la figura de Alba, no el campo. 650 es lo que deja la barra del navegador."""
        campo = lambda: expect(pg.locator("#alba-form")).to_be_in_viewport(ratio=1)
        for alto in (768, 650):
            with self.subTest(alto=alto, como="conversando"):
                pg = self.abrir()
                pg.set_viewport_size({"width": 1366, "height": alto})
                expect(pg.locator(".llamada-texto li")).to_have_count(2)
                for _ in range(4):
                    self.agente.decir("Si la inmobiliaria paga a 75 días, en marzo de 2027 te faltan $315 millones.")
                expect(pg.locator(".llamada-texto li")).to_have_count(6)
                campo()
            with self.subTest(alto=alto, como="por escrito"):
                pg = self.abrir(microfono=False)
                pg.set_viewport_size({"width": 1366, "height": alto})
                self.salida(pg)
                campo()
            with self.subTest(alto=alto, como="sin ElevenLabs"):
                self.sesion = (503, {"detail": "La voz no está disponible"})
                pg = self.abrir()
                pg.set_viewport_size({"width": 1366, "height": alto})
                self.salida(pg)
                self.sesion = (200, None)
                campo()
                pg.fill("#alba-texto", "¿Y si me pagan a 75 días?")
                pg.press("#alba-texto", "Enter")
                expect(pg.locator("#alba-linea")).to_contain_text("75 días", timeout=20000)
                pg.evaluate("scrollTo(0, 0)")
                campo()

    def test_mientras_conecta_no_recibe_texto_y_despues_si(self):
        """Dos preguntas seguidas no pueden quedar una en la pantalla y otra en la llamada. Pase lo que pase, el campo vuelve."""
        for final in ("conecta", "falla", "sin micrófono", "la cortan"):
            with self.subTest(final=final):
                self.sesion, self.errores, frenados = (503, {"detail": "La voz no está disponible"}), [], []
                pg = self.abrir()
                campo, enviar = pg.locator("#alba-texto"), pg.get_by_role("button", name="Preguntar")
                self.salida(pg)
                campo.fill("¿Y si me pagan a 75 días?")
                self.sesion = (503 if final == "falla" else 200, None)
                if final == "sin micrófono":
                    pg.evaluate("() => { " + SIN_MICROFONO + " }")  # entre llaves: si no, Playwright llama a la función
                pg.route("**/api/voz/sesion", frenados.append)
                self.boton(pg).click()
                self.hasta(pg, lambda: frenados, "pide la sesión de voz")
                expect(campo).to_be_disabled()
                expect(enviar).to_be_disabled()
                if final == "la cortan":
                    pg.locator("#alba-llamada .llamada-cortar").click()
                else:
                    self.firmar(frenados[0])
                expect(campo).to_be_editable()
                expect(enviar).to_be_enabled()
                expect(campo).to_have_value("¿Y si me pagan a 75 días?")
                enviar.click()
                if final in ("conecta", "sin micrófono"):
                    self.hasta(pg, lambda: any("75 días" in str(m) for m in self.agente.recibido), "la pregunta llega a la llamada")
                    expect(pg.locator("#alba-oido")).to_have_text("")
                else:
                    expect(pg.locator("#alba-linea")).to_contain_text("75 días", timeout=20000)
                self.assertEqual(self.errores, [])

    def test_si_la_cortan_al_conectar_por_primera_vez_se_puede_escribir(self):
        pg = self.contexto().new_page()
        pg.route("**/api/voz/sesion", lambda r: None)  # la red no responde
        self.entrar(pg)
        self.boton(pg).click()
        expect(pg.locator("#alba-texto")).to_be_disabled()
        pg.locator("#alba-llamada .llamada-cortar").click()
        expect(pg.locator("#alba-texto")).to_be_editable()
        expect(pg.locator("#alba-texto")).to_be_visible()

    def test_sin_permiso_de_microfono_lo_dice(self):
        pg = self.abrir(microfono=False)
        self.assertRegex(self.salida(pg).lower(), "micr[oó]fono")

    def test_si_elevenlabs_no_da_permiso_queda_una_salida(self):
        for estado in (503, 502, 429):
            with self.subTest(estado=estado):
                self.sesion, self.errores = (estado, {"detail": "La voz no está disponible"}), []
                pg = self.abrir()
                self.salida(pg)
                self.assertEqual(self.agente.abiertas, 0)

    def test_si_se_corta_a_mitad_se_puede_volver_a_hablar(self):
        pg = self.abrir([("ver_caja", {})])
        self.hasta(pg, lambda: self.agente.resultados, "Alba consulta la caja")
        self.agente.ws.close(code=1011, reason="corte de prueba")
        self.hasta(pg, lambda: pg.evaluate("pistas.every(p => p.readyState === 'ended')"), "el micrófono no queda abierto tras un corte")
        self.salida(pg)
        self.boton(pg).click()
        self.hasta(pg, lambda: self.agente.abiertas == 2, "vuelve a conectar")

    def test_interrumpir_calla_a_alba_sin_romper(self):
        pg = self.abrir()
        self.hasta(pg, lambda: self.agente.audios, "se oye el micrófono")
        for _ in range(8):
            self.agente.decir("Una respuesta larga que la persona va a cortar.")
        self.agente.mandar("interruption", interruption_event={"event_id": 3})
        self.agente.mandar("evento_que_no_existe", dato=1)
        pg.wait_for_timeout(800)
        self.assertEqual(self.errores, [])
        self.assertEqual(self.agente.abiertas, 1)

    def test_a_sesenta_dias_la_cifra_es_otra(self):
        pg = self.abrir([("simular_atraso", {"dias": 60})])
        self.hasta(pg, lambda: self.agente.resultados, "Alba simula 60 días")
        self.assertRegex(self.agente.de("simular_atraso")["result"], r"\b6[67]\b")

    @unittest.skipUnless(LOGIN, "El servidor no tiene login")
    def test_al_salir_se_corta_y_pedro_no_encuentra_nada_de_ana(self):
        pg = self.abrir([("ver_caja", {}), ("simular_atraso", {"dias": 75})])
        self.hasta(pg, lambda: len(self.agente.resultados) == 2, "Ana conversa")
        cortes = []
        self.agente.ws.on_close(lambda *a: cortes.append(a))
        pg.click("#salir")
        pg.wait_for_url("**/entrar.html*")
        self.hasta(pg, lambda: cortes, "salir corta la conversación")
        self.assertEqual(pg.evaluate("[localStorage.length, sessionStorage.length, document.cookie]"), [0, 0, ""])

        # El mismo navegador: entra Pedro y le pregunta a Alba por la obra de Ana.
        self.agente.guion = [("ver_obras", {}), ("ver_caja", {}), ("simular_atraso", {"dias": 60}), ("ver_caja", {"obra": "Edificio T3"}), ("ver_caja", {"obra": OBRA}), ("ver_caja", {"obra": "Obra que no existe"})]
        self.agente.resultados, self.agente.lista, self.agente.recibido = {}, [], []
        self.entrar(pg, PEDRO)
        self.assertNotRegex(pg.locator("body").inner_text(), r"Edificio T3|\bAna\b|Rocanorte|\b31[45]\b")
        self.boton(pg).click()
        self.hasta(pg, lambda: len(self.agente.lista) == 6, "Pedro conversa")
        self.assertNotRegex(json.dumps(self.agente.lista[:3], ensure_ascii=False), r"Edificio T3|\b419\b|\b31[45]\b|\bAna\b")
        self.assertIn("Edificio Arrayán", self.agente.lista[0]["result"])
        self.assertIn("176", self.agente.lista[1]["result"])
        self.assertRegex(self.agente.lista[2]["result"], r"\b21\b")  # a Ana, con la misma pregunta, le faltan 67
        ajena, por_codigo, inventada = [m["result"] for m in self.agente.lista[3:]]
        for r in (ajena, por_codigo):
            self.assertNotRegex(r, r"\b419\b|\b31[45]\b|\bAna\b|Rocanorte")
        limpio = lambda t: t.replace("Edificio T3", "X").replace(OBRA, "X").replace("Obra que no existe", "X")
        self.assertEqual(limpio(ajena), limpio(inventada), "lo ajeno responde distinto de lo que no existe")
        self.assertNotRegex(json.dumps([m for m in self.agente.recibido if m.get("type") == "conversation_initiation_client_data"]), r"Ana|Edificio T3")


if __name__ == "__main__":
    unittest.main()
