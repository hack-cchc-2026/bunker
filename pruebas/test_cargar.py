"""Cargar una obra propia desde su planilla, en el navegador y con los servicios de verdad."""
import io
import subprocess
import sys
import unittest

from openpyxl import load_workbook
from servicios import OBRA, RAIZ
from test_pantalla import CAPTURAS, expect
from un_origen import ANA, LOGIN, UnOrigen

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


if __name__ == "__main__":
    unittest.main()
