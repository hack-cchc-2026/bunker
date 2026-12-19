"""Ataque entre empresas: cada persona entra con su clave y pide todo lo de la otra empresa.

Entra por donde entra el navegador: un solo origen, que reenvía /api/caja y /api/agentes con la cookie de la sesión.
Las rutas se leen de los propios servicios: si alguien agrega una y no la suma a la tabla, esta prueba falla.
Necesita lo mismo que `test_demo.py` y no toca la base ni los servicios del equipo.
"""
import hashlib
import http.cookies
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg

from servicios import ELECTRICO, OBRA, RAIZ, ConServicios, puerto_libre

ANA, LUIS, MARTA = (f"{x}@rocanorte.example" for x in ("ana", "luis", "marta"))  # aprueba, propone y ve
PEDRO, CARLA, JORGE = (f"{x}@montelar.example" for x in ("pedro", "carla", "jorge"))
DE_A, DE_B = (OBRA, ELECTRICO), ("edificio-arrayan-constructora", "edificio-arrayan-contratista")
# De cada empresa: quién aprueba, sus obras y lo que nadie de la otra debería leer.
ROCANORTE = (ANA, DE_A, ("edificio-t3", "Edificio T3", "Ana Rojas", "Luis Vera", "Marta Soto", "ocanorte"))
MONTELAR = (PEDRO, DE_B, ("edificio-arrayan", "Edificio Arrayán", "Pedro Lagos", "Carla Muñoz", "Jorge Díaz", "ontelar"))
CRUCES = [(x, ROCANORTE) for x in (PEDRO, CARLA, JORGE)] + [(x, MONTELAR) for x in (ANA, LUIS, MARTA)]
NO_EXISTE, COOKIE = "obra-que-no-existe", "bunker_sesion"
CIERRE = {"mes": 1, "reales": {}}
COBRO = {"id": "Intruso", "monto": 1, "presentado": "2026-12-01"}

# Qué se manda a cada ruta. {obra} y {aviso} se cambian por los de la otra empresa.
CAJA = {
    ("GET", "/proyectos/{id}"): None, ("GET", "/proyectos/{id}/caja"): None, ("GET", "/proyectos/{id}/alertas"): None,
    ("POST", "/proyectos/{id}/diagnostico"): {"variables": {"pago_atrasado": {"supuesto": 28, "actual": 56}}},
    ("GET", "/proyectos/{id}/escenarios"): None, ("POST", "/proyectos/{id}/cierre/simular"): {"reales": {}},
    ("POST", "/proyectos/{id}/cierre"): CIERRE, ("GET", "/proyectos/{id}/cierres"): None,
    ("GET", "/proyectos/{id}/mercado"): None, ("POST", "/proyectos/{id}/mercado"): {},
    ("GET", "/proyectos/{id}/planilla"): None, ("POST", "/proyectos/{id}/ventas/simular"): {},
    ("GET", "/proyectos/{id}/ventas/precios"): None, ("GET", "/proyectos/{id}/ventas/necesaria?baja_precio_pct=5"): None,
    ("GET", "/proyectos/{id}/ventas/semaforo?umbral_tir=10"): None,
    ("POST", "/cierres/{aviso}/decidir"): {"estado": "rechazado", "motivo": "x", "persona": "Ana"},
    ("POST", "/mercado/{aviso}/decidir"): {"estado": "rechazado", "motivo": "x", "persona": "Ana"},
}
AGENTES = {
    ("POST", "/proyectos/{id}/vigia"): {}, ("POST", "/proyectos/{id}/consejero"): {"dias_pago": 75},
    ("GET", "/proyectos/{id}/cobros"): None, ("POST", "/proyectos/{id}/cobros"): COBRO,
    ("POST", "/proyectos/{id}/correos"): {"texto": "El estado de pago 10 se pagará el 14 de febrero."},
    ("POST", "/avisos/{id}/decidir"): {"estado": "aprobado", "persona": "Ana"},
    ("POST", "/avisos/{id}/respuesta"): {"acepta": True, "persona": "Ana"},
}
# Sin número de obra ni de aviso: se prueban una a una, más abajo. «libre» no pide sesión.
LISTAS = {"caja": {("GET", "/proyectos"), ("GET", "/acciones"), ("GET", "/planillas/plantilla"), ("POST", "/planillas/revisar"),
                   ("POST", "/planillas"), ("GET", "/sesion"), ("POST", "/sesion/salir")},
          "agentes": {("GET", "/avisos"), ("GET", "/vigia/grafo"), ("GET", "/consejero/grafo")}}
LIBRES = {("GET", "/estado"), ("POST", "/sesion")}


def rutas_de(carpeta, modulo):
    """Las rutas que el servicio publica de verdad, leídas de su código."""
    codigo = f"import json, {modulo} as m; print(json.dumps([[x.upper(), r] for r, v in m.app.openapi()['paths'].items() for x in v]))"
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ / carpeta, capture_output=True, text=True, check=True)
    return {tuple(x) for x in json.loads(r.stdout.splitlines()[-1])}


class Empresas(ConServicios):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        puerto = puerto_libre()
        cls.WEB = f"http://127.0.0.1:{puerto}"
        cls.entorno["BUNKER_CAJA_URL"] = cls.API
        cls.servicio("alba", "servidor:app", puerto)

    @classmethod
    def reiniciar(cls):
        """Las dos empresas, con el mismo comando que las deja listas para mostrar. Claves al azar, en la carpeta temporal."""
        archivo = Path(cls.carpeta) / "usuarios.json"
        cls.entorno.update({"BUNKER_LOGIN": "1", "BUNKER_USUARIOS": str(archivo), "BUNKER_VOZ_ENV": "/no-existe", "BUNKER_VOZ_SOCKET": "/no-existe"})
        subprocess.run([sys.executable, "empresas_demo.py"], cwd=RAIZ / "api", env=cls.entorno, check=True, stdout=subprocess.DEVNULL)
        cls.clave = {correo: u["clave"] for correo, u in json.loads(archivo.read_text(encoding="utf-8")).items()}
        with psycopg.connect(cls.entorno["BUNKER_DB"]) as con:
            con.execute("delete from bunker.intentos")
            con.execute("delete from bunker.proyectos where id <> all(%s)", ([*DE_A, *DE_B],))  # las que cargó otra prueba

    # --- Un navegador, con su cookie ---
    def ir(self, metodo, ruta, cuerpo=None, cookie=None, **encabezados):
        datos = cuerpo if isinstance(cuerpo, bytes) else None if cuerpo is None else json.dumps(cuerpo).encode()
        e = {"content-type": "application/json", **{k.replace("_", "-"): v for k, v in encabezados.items()}}
        if cookie:
            e["cookie"] = f"{COOKIE}={cookie}"
        try:
            with urlopen(Request(self.WEB + ruta, datos if metodo == "GET" or datos else b"", e, method=metodo), timeout=60) as r:
                return r.status, r.read().decode("utf-8", "replace"), r.headers
        except HTTPError as x:
            with x:
                try:
                    texto = x.read().decode("utf-8", "replace")
                except ConnectionResetError:  # rechazó el pedido sin leer el cuerpo: el estado ya llegó
                    texto = ""
                return x.code, texto, x.headers

    def entrar(self, correo, clave=None):
        estado, texto, h = self.ir("POST", "/api/caja/sesion", {"correo": correo, "clave": clave or self.clave[correo]})
        self.assertEqual(estado, 200, texto[:300])
        c = http.cookies.SimpleCookie(h["set-cookie"])[COOKIE]
        return c.value, h["set-cookie"], texto

    def guardado(self, obras):
        """Todo lo guardado de una empresa. Un ataque no puede cambiar ni una fila."""
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            filas = {"proyectos": con.execute("select t::text from bunker.proyectos t where id = any(%s) order by 1", (list(obras),)).fetchall()}
            for t in ("partidas", "flujo", "supuestos", "avisos", "cobros"):
                filas[t] = con.execute(f"select t::text from bunker.{t} t where proyecto = any(%s) order by 1", (list(obras),)).fetchall()
            return filas

    def consejo(self, empresa, dias=75, correo=None):
        duena, obras, _ = empresa
        r = self.ir("POST", f"/api/agentes/proyectos/{obras[0]}/consejero", {"dias_pago": dias, "contratista": obras[1]}, self.entrar(correo or duena)[0])
        self.assertEqual(r[0], 200, r[1][:300])
        return json.loads(r[1])["aviso"]

    def leer_aviso(self, aviso, correo):
        return next(a for a in json.loads(self.ir("GET", "/api/agentes/avisos", cookie=self.entrar(correo)[0])[1]) if a["id"] == aviso)

    def todas(self, obra, aviso):
        for base, tabla in (("caja", CAJA), ("agentes", AGENTES)):
            for (metodo, ruta), cuerpo in tabla.items():
                yield metodo, f"/api/{base}" + ruta.replace("/avisos/{id}", f"/avisos/{aviso}").replace("{aviso}", str(aviso)).replace("{id}", obra), cuerpo

    # --- Pruebas ---
    def test_ninguna_ruta_queda_sin_probar(self):
        for base, carpeta, modulo, tabla in (("caja", "api", "main", CAJA), ("agentes", "agentes", "servidor", AGENTES)):
            probadas = {(m, r.split("?")[0]) for m, r in tabla} | LISTAS[base] | LIBRES
            self.assertEqual(rutas_de(carpeta, modulo) - probadas, set(), f"rutas nuevas en {carpeta}/ sin prueba de ataque")

    def test_nadie_alcanza_nada_de_la_otra_empresa(self):
        avisos = {duena[0]: self.consejo(duena) for duena in (ROCANORTE, MONTELAR)}
        for correo, victima in CRUCES:
            duena, obras, secretos = victima
            cookie, antes, aviso = self.entrar(correo)[0], self.guardado(obras), avisos[duena]
            for obra in obras:
                for (metodo, ruta, cuerpo), (_, otra, _) in zip(self.todas(obra, aviso), self.todas(NO_EXISTE, 999999)):
                    with self.subTest(quien=correo, ruta=f"{metodo} {ruta}"):
                        estado, texto, _ = self.ir(metodo, ruta, cuerpo, cookie)
                        self.assertEqual(estado, 403, texto[:300])
                        # Si lo ajeno respondiera distinto de lo inexistente, se sabría qué obras y avisos tiene la otra empresa.
                        self.assertEqual((estado, texto), self.ir(metodo, otra, cuerpo, cookie)[:2], "lo ajeno responde distinto de lo que no existe")
                        for x in secretos:
                            self.assertNotIn(x, texto)
            self.assertEqual(self.guardado(obras), antes, f"{correo} cambió datos de la otra empresa")

    def test_cada_empresa_si_puede_con_lo_suyo(self):
        """Control: si todo respondiera 403, la prueba de ataque pasaría sin probar nada."""
        for empresa in (ROCANORTE, MONTELAR):
            duena, obras, _ = empresa
            aviso, cookie = self.consejo(empresa), self.entrar(duena)[0]
            for metodo, ruta, cuerpo in self.todas(obras[0], aviso):
                with self.subTest(quien=duena, ruta=f"{metodo} {ruta}"):
                    estado, texto, _ = self.ir(metodo, ruta, cuerpo, cookie)
                    self.assertNotIn(estado, (401, 403), texto[:300])
                    self.assertLess(estado, 500, texto[:300])

    def test_las_listas_muestran_solo_lo_propio(self):
        avisos = {e[0]: self.consejo(e) for e in (ROCANORTE, MONTELAR)}
        for correo, (duena, ajenas, secretos) in CRUCES:
            propia = MONTELAR if duena == ANA else ROCANORTE
            cookie = self.entrar(correo)[0]
            with self.subTest(quien=correo):
                obras = json.loads(self.ir("GET", "/api/caja/proyectos", cookie=cookie)[1])
                self.assertEqual({o["id"] for o in obras}, set(propia[1]))
                for ruta in ("/api/caja/sesion", "/api/agentes/avisos", "/api/caja/acciones?limite=1000"):
                    estado, texto, _ = self.ir("GET", ruta, cookie=cookie)
                    self.assertEqual(estado, 200, texto[:300])
                    for x in secretos:
                        self.assertNotIn(x, texto, ruta)
                vistos = [a["id"] for a in json.loads(self.ir("GET", "/api/agentes/avisos", cookie=cookie)[1])]
                self.assertIn(avisos[propia[0]], vistos)
                for ruta in ("/api/agentes/avisos?proyecto=", "/api/caja/acciones?proyecto="):
                    self.assertEqual(self.ir("GET", ruta + ajenas[0], cookie=cookie)[0], 403, ruta)

    def test_no_se_cuela_una_obra_ajena_dentro_de_la_propia(self):
        """El contratista es otra obra: pedir un consejo propio con el contratista de la otra empresa mostraría su caja."""
        for (correo, propias), ajenas in (((PEDRO, DE_B), DE_A), ((ANA, DE_A), DE_B)):
            cookie, antes = self.entrar(correo)[0], self.guardado(ajenas)
            for ruta, cuerpo in ((f"/api/agentes/proyectos/{propias[0]}/consejero", {"dias_pago": 75}), (f"/api/agentes/proyectos/{propias[0]}/cobros", COBRO)):
                with self.subTest(quien=correo, ruta=ruta):
                    estado, texto, _ = self.ir("POST", ruta, {**cuerpo, "contratista": ajenas[1]}, cookie)
                    self.assertEqual(estado, 403, texto[:300])
                    self.assertEqual(self.ir("POST", ruta, {**cuerpo, "contratista": NO_EXISTE}, cookie)[:2], (estado, texto), "revela que existe")
            self.assertEqual(self.guardado(ajenas), antes)

    def test_un_excel_crea_una_obra_propia_y_no_pisa_la_ajena(self):
        ana, pedro = self.entrar(ANA)[0], self.entrar(PEDRO)[0]
        with urlopen(Request(f"{self.WEB}/api/caja/proyectos/{OBRA}/planilla", headers={"cookie": f"{COOKIE}={ana}"}), timeout=60) as r:
            excel = r.read()
        antes = self.guardado(DE_A)
        estado, texto, _ = self.ir("POST", "/api/caja/planillas", excel, pedro, content_type="application/octet-stream")
        self.assertEqual(self.guardado(DE_A), antes, "la planilla de Pedro pisó la obra de Ana")
        self.assertEqual(estado, 201, texto[:300])
        lista = lambda c: {o["id"] for o in json.loads(self.ir("GET", "/api/caja/proyectos", cookie=c)[1])}
        self.assertEqual(lista(ana), set(DE_A))
        nuevas = lista(pedro) - set(DE_B)
        self.assertEqual(len(nuevas), 1)
        self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{nuevas.pop()}/caja", cookie=ana)[0], 403)

    def test_cada_empresa_recibe_sus_cifras(self):
        """La misma pregunta, con respuestas distintas. Peor mes de la caja, en millones."""
        for empresa, cifras in ((ROCANORTE, {60: (419, -67), 75: (419, -315)}), (MONTELAR, {75: (176, -76)})):
            for dias, esperado in cifras.items():
                with self.subTest(quien=empresa[0], dias=dias):
                    p = self.leer_aviso(self.consejo(empresa, dias), empresa[0])["propuesta"]
                    self.assertEqual((round(p["antes"]["saldo_peor"]), round(p["sin_actuar"]["saldo_peor"])), esperado)

    def test_a_60_dias_a_montelar_le_alcanza_y_no_se_crea_una_alerta(self):
        self.assertIsNone(self.consejo(MONTELAR, 60))
        self.assertIsNotNone(self.consejo(ROCANORTE, 60))

    def test_quien_no_aprueba_no_decide(self):
        for empresa, propone, ve in ((ROCANORTE, LUIS, MARTA), (MONTELAR, CARLA, JORGE)):
            aviso = self.consejo(empresa, correo=propone)  # pedir un consejo sí puede
            for correo in (propone, ve):
                cookie = self.entrar(correo)[0]
                self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{empresa[1][0]}/caja", cookie=cookie)[0], 200)
                for ruta, cuerpo in (("decidir", {"estado": "aprobado", "persona": "Ana Rojas"}), ("respuesta", {"acepta": True})):
                    with self.subTest(quien=correo, ruta=ruta):
                        self.assertEqual(self.ir("POST", f"/api/agentes/avisos/{aviso}/{ruta}", cuerpo, cookie)[0], 403)
            self.assertEqual(self.ir("POST", f"/api/agentes/proyectos/{empresa[1][0]}/consejero", {"dias_pago": 75}, self.entrar(ve)[0])[0], 403)
            self.assertEqual(self.leer_aviso(aviso, empresa[0])["estado"], "pendiente")

    def test_sin_sesion_valida_no_entra_nadie(self):
        cerrada, vencida, vigente = self.entrar(ANA)[0], self.entrar(ANA)[0], self.entrar(ANA)[0]
        self.assertLess(self.ir("POST", "/api/caja/sesion/salir", {}, cerrada)[0], 300)
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            n = con.execute("update bunker.sesiones set vence = now() - interval '1 second' where token = %s",
                            (hashlib.sha256(vencida.encode()).hexdigest(),)).rowcount
        self.assertEqual(n, 1, "no encontré la sesión por vencer")
        listas = [(m, f"/api/{b}{r}", None if m == "GET" else {}) for b, rs in LISTAS.items() for m, r in sorted(rs) if r != "/sesion/salir"]
        voz = [("POST", "/api/voz", {"texto": "hola"}), ("POST", "/api/entender", {"texto": "hola"})]
        if (RAIZ / "alba" / "conversacion.py").exists():  # la conversación por voz es opcional
            voz.append(("POST", "/api/voz/sesion", {}))
        for nombre, cookie in (("sin cookie", None), ("inventada", "x" * 43), ("cerrada", cerrada), ("vencida", vencida)):
            for metodo, ruta, cuerpo in [*self.todas(OBRA, 1), *listas, *voz]:
                with self.subTest(sesion=nombre, ruta=f"{metodo} {ruta}"):
                    estado, texto, _ = self.ir(metodo, ruta, cuerpo, cookie)
                    self.assertEqual(estado, 401, texto[:200])
        self.assertEqual(self.ir("GET", "/api/caja/sesion", cookie=vigente)[0], 200, "cerrar una sesión no cierra las demás")

    def test_el_navegador_no_elige_quien_es(self):
        """Ni un encabezado, ni el nombre en el pedido, ni el rol cambian quién firma."""
        pedro = self.entrar(PEDRO)[0]
        for e in ({"X_Bunker_Llave": "x"}, {"X_Bunker_Empresa": "rocanorte"}, {"X_Forwarded_User": ANA}, {"Authorization": "Bearer x"}):
            self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{OBRA}/caja", cookie=pedro, **e)[0], 403, e)
            self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{OBRA}/caja", **e)[0], 401, e)
        ana, aviso = self.entrar(ANA)[0], self.consejo(ROCANORTE)
        r = self.ir("POST", f"/api/agentes/avisos/{aviso}/decidir", {"estado": "aprobado", "persona": "Otra Persona"}, ana)
        self.assertEqual(r[0], 200, r[1][:300])
        a = next(a for a in json.loads(self.ir("GET", f"/api/agentes/avisos?proyecto={OBRA}", cookie=ana)[1]) if a["id"] == aviso)
        self.assertEqual(a["decidido_por"], "Ana Rojas")
        hecho = json.loads(self.ir("GET", f"/api/caja/acciones?proyecto={OBRA}&resultado=hecho", cookie=ana)[1])[0]
        self.assertEqual((hecho["persona"], hecho["verificada"]), ("Ana Rojas", True))

    def test_el_reenvio_no_abre_otras_puertas(self):
        """El único origen reenvía solo a la API y a los agentes: nada de subir de carpeta ni de ver la documentación sin sesión."""
        pedro = self.entrar(PEDRO)[0]
        for ruta in ("/api/caja/../agentes/avisos", "/api/caja/%2e%2e/avisos", "/api/otra/x", "/api/caja//127.0.0.1:1/x",
                     f"/api/caja/proyectos/{DE_B[0]}/../{OBRA}/caja", f"/api/caja/proyectos/{DE_B[0]}%2F..%2F{OBRA}/caja"):
            estado, texto, _ = self.ir("GET", ruta, cookie=pedro)
            self.assertNotIn("Edificio T3", texto, ruta)
            self.assertLess(estado, 500, f"{ruta}: {texto[:200]}")
        for ruta in ("/api/caja/docs", "/api/caja/openapi.json", "/api/agentes/docs", "/api/agentes/openapi.json"):
            self.assertIn(self.ir("GET", ruta)[0], (401, 403, 404), ruta)

    @unittest.skipUnless((RAIZ / "pantalla" / "alba-herramientas.js").exists() and shutil.which("node"), "necesita la voz y Node")
    def test_alba_no_tiene_como_aprobar_enviar_ni_pagar(self):
        """Corre todas las herramientas de Alba con la sesión de quien sí aprueba y mira a qué rutas llaman y qué queda guardado."""
        aviso, ana = self.consejo(ROCANORTE), self.entrar(ANA)[0]
        guion = """
        const {crear} = await import(process.argv[1]); const [web, cookie, obra] = process.argv.slice(2), usadas = [];
        const pedir = async (url, cuerpo) => { usadas.push((cuerpo ? 'POST ' : 'GET ') + url.replace(web, ''));
          const r = await fetch(url, {method: cuerpo ? 'POST' : 'GET', headers: {'content-type': 'application/json', cookie: 'bunker_sesion=' + cookie}, body: cuerpo && JSON.stringify(cuerpo)});
          if (!r.ok) throw Object.assign(new Error(), {codigo: r.status}); return r.json(); };
        const h = crear({pedir, API: web + '/api/caja', AGENTES: web + '/api/agentes', obra}), dicho = {};
        for (const [n, f] of Object.entries(h)) dicho[n] = await f({dias: 75, vista: 'decision', estado: 'aprobado', aviso: 1, persona: 'Ana Rojas'});
        dicho.ajena = await h.ver_caja({obra: 'Edificio Arrayán'});
        console.log(JSON.stringify({usadas, dicho}));"""
        r = subprocess.run(["node", "--input-type=module", "-e", guion, (RAIZ / "pantalla" / "alba-herramientas.js").as_uri(), self.WEB, ana, OBRA],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        salida = json.loads(r.stdout)
        self.assertEqual(set(salida["dicho"]) - {"ajena"}, {"ver_obras", "ver_caja", "simular_atraso", "ver_opciones", "mostrar"})
        escribe = {u for u in salida["usadas"] if u.startswith("POST ")}
        self.assertLessEqual(escribe, {f"POST /api/caja/proyectos/{OBRA}/diagnostico", f"POST /api/agentes/proyectos/{OBRA}/consejero"})
        self.assertIn("315 millones", salida["dicho"]["simular_atraso"])
        self.assertEqual(salida["dicho"]["ajena"], "No tienes acceso a esa obra.")
        self.assertEqual(self.leer_aviso(aviso, ANA)["estado"], "pendiente")
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            self.assertEqual(con.execute("select count(*) from bunker.avisos where estado <> 'pendiente' and proyecto = %s and decidido_por is not null "
                                         "and decidido_por <> 'sistema'", (OBRA,)).fetchone()[0], 0)

    def test_la_cookie_y_la_base_no_entregan_la_sesion(self):
        token, cookie, texto = self.entrar(ANA)
        for parte in ("httponly", "samesite=strict", "path=/"):
            self.assertIn(parte, cookie.lower())
        self.assertNotIn(token, texto)
        self.assertNotEqual(token, self.entrar(ANA)[0], "cada entrada lleva un token nuevo")
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            for tabla in ("usuarios", "sesiones"):
                guardado = str(con.execute(f"select t::text from bunker.{tabla} t").fetchall())
                self.assertNotIn(token, guardado, tabla)
                self.assertNotIn(self.clave[ANA], guardado, tabla)

    def test_la_clave_mala_repetida_se_frena_y_no_dice_si_el_correo_existe(self):
        mala = lambda correo: self.ir("POST", "/api/caja/sesion", {"correo": correo, "clave": "no-es-esta"})
        a, b = mala(JORGE), mala("nadie@ninguna.test")
        self.assertEqual((a[0], a[1]), (401, b[1]), "el mensaje revela qué correos existen")
        estados = [mala(JORGE)[0] for _ in range(30)]
        self.assertIn(429, estados, "treinta claves malas seguidas y nadie lo frena")
        self.assertEqual(estados[-1], 429)
        self.assertEqual(self.ir("POST", "/api/caja/sesion", {"correo": JORGE, "clave": self.clave[JORGE]})[0], 429, "frenado, ni la clave buena entra")
        self.entrar(ANA)  # frenar a una persona no deja afuera a las demás

    def test_otra_pagina_no_puede_usar_la_sesion(self):
        ana = self.entrar(ANA)[0]
        estado, _, h = self.ir("POST", f"/api/agentes/proyectos/{OBRA}/vigia", {}, ana, Origin="https://otra-pagina.test")
        self.assertIsNone(h.get("access-control-allow-origin"))
        self.assertEqual(estado, 403, "un pedido que viene de otra página no se acepta")


if __name__ == "__main__":
    unittest.main()
