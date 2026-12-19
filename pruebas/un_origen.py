"""Bunker como lo usa la persona: un solo origen, con login si el servidor lo tiene y dos empresas inventadas.

Levanta lo mismo que `servicios.py` más el servidor de Alba, que entrega la pantalla y reenvía a las API. No toca las llaves ni
la voz del equipo.
"""
import json
import secrets
import subprocess
import sys
import unittest

from servicios import ELECTRICO, OBRA, RAIZ, ConServicios, puerto_libre
from test_pantalla import CHROME, expect, sync_playwright

LOGIN = (RAIZ / "api" / "sesiones.py").exists()
ANA, LUIS, PEDRO = "ana@empresa-a.test", "luis@empresa-a.test", "pedro@empresa-b.test"
# La obra de Pedro: la de los datos de las dos empresas o, si aún no están, la otra obra inventada.
OBRA_B = "edificio-arrayan-constructora" if any("edificio-arrayan" in f.read_text(encoding="utf-8") for f in (RAIZ / "api").rglob("*.*") if f.suffix in (".py", ".json")) else "edificio-constructora"
SEMBRAR = """
import json, sys, datos, sesiones
d = json.loads(sys.stdin.read())
with datos.conectar() as con:
    datos.crear_tablas(con)
    for id, nombre in d['empresas']: sesiones.crear_empresa(con, id, nombre)
    for u in d['usuarios']: sesiones.crear_usuario(con, *u)
    for proyecto, empresa in d['obras']: sesiones.asignar(con, proyecto, empresa)
"""


@unittest.skipUnless(sync_playwright and CHROME, "Falta playwright o Chrome para probar la pantalla")
class UnOrigen(ConServicios):
    @classmethod
    def setUpClass(cls):
        cls.clave = {c: secrets.token_urlsafe(12) for c in (ANA, LUIS, PEDRO)}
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
        super().reiniciar()
        if LOGIN:
            datos = {"empresas": [["prueba-a", "Constructora A"], ["prueba-b", "Constructora B"]],
                     "usuarios": [[ANA, cls.clave[ANA], "Ana", "aprueba", "prueba-a"], [LUIS, cls.clave[LUIS], "Luis", "propone", "prueba-a"],
                                  [PEDRO, cls.clave[PEDRO], "Pedro", "aprueba", "prueba-b"]],
                     "obras": [[OBRA, "prueba-a"], [ELECTRICO, "prueba-a"], [OBRA_B, "prueba-b"]]}
            subprocess.run([sys.executable, "-c", SEMBRAR], cwd=RAIZ / "api", env=cls.entorno, input=json.dumps(datos), text=True, check=True, capture_output=True)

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
