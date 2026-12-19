"""Bunker como lo usa la persona: un solo origen, con login si el servidor lo tiene y dos empresas inventadas.

Levanta lo mismo que `servicios.py` más el servidor de Alba, que entrega la pantalla y reenvía a las API. No toca las llaves ni
la voz del equipo.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from servicios import OBRA, RAIZ, ConServicios, puerto_libre
from test_pantalla import CHROME, expect, sync_playwright

LOGIN = (RAIZ / "api" / "sesiones.py").exists()
ANA, LUIS, PEDRO = "ana@rocanorte.example", "luis@rocanorte.example", "pedro@montelar.example"
SEMBRAR = "import datos, empresas_demo as e\nwith datos.conectar() as con:\n    datos.crear_tablas(con)\n    e.cargar(con)"


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class UnOrigen(ConServicios):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        puerto = puerto_libre()
        cls.WEB = f"http://127.0.0.1:{puerto}"
        cls.servicio("alba", "servidor:app", puerto)
        p = sync_playwright().start()
        cls.addClassCleanup(p.stop)
        cls.navegador = p.chromium.launch(executable_path=CHROME, args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"])
        cls.addClassCleanup(cls.navegador.close)

    @classmethod
    def reiniciar(cls):
        cls.entorno.update({"BUNKER_CAJA_URL": cls.API, "BUNKER_VOZ_ENV": "/no-existe", "BUNKER_VOZ_AGENTE": "/no-existe",
                            "BUNKER_VOZ_SOCKET": "/no-existe", **({"BUNKER_LOGIN": "1"} if LOGIN else {})})
        if not LOGIN:
            return super().reiniciar()
        usuarios = Path(cls.carpeta) / "usuarios.json"  # claves al azar, solo para esta prueba: no toca las del equipo
        cls.entorno["BUNKER_USUARIOS"] = str(usuarios)
        subprocess.run([sys.executable, "-c", SEMBRAR], cwd=RAIZ / "api", env=cls.entorno, check=True, capture_output=True)
        cls.clave = {correo: u["clave"] for correo, u in json.loads(usuarios.read_text(encoding="utf-8")).items()}

    def contexto(self, **mas):
        """Un navegador aparte, con su propia cookie."""
        c = self.navegador.new_context(viewport={"width": 1440, "height": 900}, **mas)
        self.addCleanup(c.close)
        return c

    def entrar(self, pg, correo=ANA, pagina="mando.html"):
        """Por el formulario, como la persona. Sin login en el servidor, abre la pantalla directo."""
        pg.goto(f"{self.WEB}/{pagina}")
        if LOGIN:
            pg.wait_for_url("**/entrar.html*")
            pg.fill("#correo", correo)
            pg.fill("#clave", self.clave[correo])
            pg.click("#entrar button.pri")
            pg.wait_for_url(f"**/{pagina}*")
        expect(pg.locator("h1")).to_be_visible()

    def api(self, pg, ruta, cuerpo=None, espera=200):
        """Un pedido con la sesión de ese navegador."""
        r = pg.request.get(self.WEB + ruta) if cuerpo is None else pg.request.post(self.WEB + ruta, data=cuerpo)
        self.assertEqual(r.status, espera, r.text()[:300])
        return r.json()

    def consejos(self, pg, obra=OBRA):
        """Del más nuevo al más antiguo."""
        return [a for a in self.api(pg, f"/api/agentes/avisos?proyecto={obra}") if a["propuesta"].get("agente") == "consejero"]
