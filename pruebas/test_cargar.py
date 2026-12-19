"""Cargar una obra propia desde su planilla, en el navegador y con los servicios de verdad."""
import io
import subprocess
import sys
import unittest
from datetime import date, timedelta

from openpyxl import load_workbook
from servicios import OBRA, RAIZ
from test_pantalla import CAPTURAS, expect
from un_origen import ANA, LOGIN, PEDRO, UnOrigen

EVA, CLAVE = "eva@nueva.example", "clave-inventada-1"
EMPRESA_NUEVA = f"""import datos, sesiones
with datos.conectar() as con:
    sesiones.crear_empresa(con, "nueva", "Constructora Nueva")
    sesiones.crear_usuario(con, "{EVA}", "{CLAVE}", "Eva Mora", "aprueba", "nueva")"""


@unittest.skipUnless(LOGIN, "Falta el login en la API")
class Cargar(UnOrigen):
    def pestana(self, correo=ANA):
        """Una persona, en su propio navegador, en «Cargar una obra»."""
        pg = self.contexto().new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(errores, [], "Errores de JavaScript"))
        self.entrar(pg, correo, "cargar.html")
        return pg

    def planilla(self, nombre):
        """La planilla del Edificio T3, con otro nombre."""
        ana = self.contexto().new_page()
        self.entrar(ana)
        libro = load_workbook(io.BytesIO(ana.request.get(f"{self.WEB}/api/caja/proyectos/{OBRA}/planilla").body()))
        next(c for fila in libro["Obra"] for c in fila if c.value == "Edificio T3").value = nombre
        archivo = io.BytesIO()
        libro.save(archivo)
        return {"name": "obra.xlsx", "buffer": archivo.getvalue(), "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}

    def crear(self, pg, nombre):
        pg.set_input_files("#archivo", self.planilla(nombre))
        pg.get_by_role("button", name="Crear la obra").click()
        expect(pg.locator("#resultado h2")).to_have_text("Obra creada")

    def foto(self, pg, nombre):
        if CAPTURAS:
            pg.wait_for_timeout(1200)
            pg.screenshot(path=f"{CAPTURAS}/cargar-{nombre}.png", full_page=True)

    def test_una_empresa_sin_obras_carga_la_primera(self):
        subprocess.run([sys.executable, "-c", EMPRESA_NUEVA], cwd=RAIZ / "api", env=self.entorno, check=True, capture_output=True)
        self.clave[EVA] = CLAVE
        pg = self.pestana(EVA)
        expect(pg.locator("#plantilla")).to_be_visible()
        expect(pg.locator("#ejemplo")).to_be_hidden()
        self.foto(pg, "1-sin-obras")
        self.crear(pg, "Obra Primera")
        pg.click("text=Abrir la obra")
        expect(pg.locator(".portada .obra")).to_have_text("Obra Primera")
        expect(pg.locator("h1")).to_contain_text("La caja alcanza")
        expect(pg.locator("#obra option")).to_have_text(["Obra Primera"])
        self.foto(pg, "2-obra-primera")

    # --- Estado de pago en una obra propia ---
    def llenar(self, pg, dias=1, nombre="Estado de pago 10", monto="439"):
        pg.fill("#estado-pago", nombre)
        pg.fill("#monto", monto)
        pg.fill("#presentado", (date.today() - timedelta(dias)).isoformat() if dias is not None else "")

    def test_anotar_un_estado_de_pago_y_ver_el_atraso(self):
        pg = self.pestana()
        self.crear(pg, "Obra Propia")
        expect(pg.locator("#cobro h2")).to_have_text("Anota un estado de pago de Obra Propia")
        self.llenar(pg)
        pg.click("#cobro button")
        expect(pg.locator("#anotado")).to_contain_text("Estado de pago 10 quedó anotado. Si la inmobiliaria escribe")
        self.llenar(pg, nombre="estado de pago 10", monto="1")
        pg.click("#cobro button")
        expect(pg.locator("#anotado")).to_have_text("estado de pago 10 ya está anotado en esta obra.")
        self.llenar(pg, 70, "Estado de pago 9")
        pg.click("#cobro button")
        expect(pg.locator("#anotado")).to_contain_text("va atrasado y ya hay un caso abierto", timeout=30000)
        self.foto(pg, "3-anotado")
        pg.click("#anotado a")
        expect(pg.locator("h1")).to_contain_text("te faltan")
        self.foto(pg, "4-caso")
        id = pg.input_value("#obra")
        cobros = self.api(pg, f"/api/agentes/proyectos/{id}/cobros")
        self.assertEqual({c["id"]: c["monto"] for c in cobros}, {"Estado de pago 10": 439, "Estado de pago 9": 439})

    def test_los_datos_malos_y_el_doble_envio_no_anotan_de_mas(self):
        pg = self.pestana()
        self.crear(pg, "Obra Revisada")
        enviados = []
        pg.on("request", lambda r: r.method == "POST" and r.url.endswith("/cobros") and enviados.append(r.url))
        manana = -1
        for malo in ({"monto": ""}, {"monto": "0"}, {"monto": "-5"}, {"nombre": ""}, {"nombre": "   "}, {"dias": None}, {"dias": manana}):
            with self.subTest(malo):
                self.llenar(pg, **malo)
                pg.click("#cobro button")
                self.assertFalse(pg.evaluate("document.querySelector('#cobro form').checkValidity()"))
        self.assertEqual(enviados, [])
        self.llenar(pg)
        pg.evaluate("() => { const f = document.querySelector('#cobro form'); f.requestSubmit(); f.requestSubmit(); }")
        expect(pg.locator("#anotado")).to_contain_text("quedó anotado")
        self.assertEqual(len(enviados), 1)
        # Aunque alguien se salte la pantalla, el servidor también los rechaza.
        ruta, bueno = enviados[0].removeprefix(self.WEB), {"id": "Otro", "monto": 1, "presentado": "2026-12-01"}
        for malo in ({"monto": None}, {"monto": -5}, {"presentado": "2026-02-31"}, {"id": " "}):
            self.api(pg, ruta, {**bueno, **malo}, 422)
        self.assertEqual(len(self.api(pg, ruta)), 1)

    def test_sin_permiso_o_de_otra_empresa_no_se_anota(self):
        bueno, ruta = {"id": "Ajeno", "monto": 1, "presentado": "2026-12-01"}, f"/api/agentes/proyectos/{OBRA}/cobros"
        ana = self.pestana()
        antes = self.api(ana, ruta)
        marta, pedro = self.pestana("marta@rocanorte.example"), self.pestana(PEDRO)   # Marta solo puede ver
        expect(marta.locator("#cobro")).to_be_hidden()
        self.api(marta, ruta, bueno, 403)
        pedro.goto(f"{self.WEB}/cargar.html?obra={OBRA}")
        expect(pedro.locator("#cobro h2")).to_have_text("Anota un estado de pago de Edificio Arrayán")
        self.api(pedro, ruta, bueno, 403)
        self.assertEqual(self.api(ana, ruta), antes)


if __name__ == "__main__":
    unittest.main()
