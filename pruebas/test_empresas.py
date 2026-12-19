"""Ataque entre empresas: Pedro, de la empresa B, entra con su clave y pide todo lo de la empresa A.

Entra por donde entra el navegador: un solo origen, que reenvía /api/caja y /api/agentes con la cookie de la sesión.
Las rutas se leen de los propios servicios: si alguien agrega una y no la suma a la tabla, esta prueba falla.
Necesita lo mismo que `test_demo.py` y no toca la base ni los servicios del equipo.
"""
import http.cookies
import json
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg

import cuentas
from servicios import ELECTRICO, OBRA, RAIZ, ConServicios, puerto_libre

DE_A, DE_B = (OBRA, ELECTRICO), ("edificio-constructora", "edificio-inmobiliaria")
ANA, PEDRO, VERA = "ana@constructora-a.test", "pedro@constructora-b.test", "vera@constructora-b.test"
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
        with psycopg.connect(cls.entorno["BUNKER_DB"]) as con:
            cls.clave = cuentas.sembrar(con, {"Constructora A": ([(ANA, "Ana", "aprueba")], DE_A),
                                              "Constructora B": ([(PEDRO, "Pedro", "aprueba"), (VERA, "Vera", "ve")], DE_B)})
        puerto = puerto_libre()
        cls.WEB = f"http://127.0.0.1:{puerto}"
        cls.servicio("alba", "servidor:app", puerto)

    @classmethod
    def preparar(cls):
        """Antes de partir los servicios: login encendido, la voz sin llave y las obras de las dos empresas."""
        cls.entorno.update({"BUNKER_LOGIN": "1", "BUNKER_VOZ_ENV": "/no-existe", "BUNKER_VOZ_SOCKET": "/no-existe",
                            "BUNKER_API_URL": cls.API})

    @classmethod
    def reiniciar(cls):
        cls.preparar()
        super().reiniciar()
        subprocess.run([sys.executable, "datos.py"], cwd=RAIZ / "api", env=cls.entorno, check=True, capture_output=True)
        with psycopg.connect(cls.entorno["BUNKER_DB"]) as con:
            cuentas.repartir(con, {"Constructora A": DE_A, "Constructora B": DE_B})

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
                return x.code, x.read().decode("utf-8", "replace"), x.headers

    def entrar(self, correo, clave=None):
        estado, texto, h = self.ir("POST", "/api/caja/sesion", {"correo": correo, "clave": clave or self.clave[correo]})
        self.assertEqual(estado, 200, texto[:300])
        c = http.cookies.SimpleCookie(h["set-cookie"])[COOKIE]
        return c.value, h["set-cookie"], texto

    def lo_de_a(self):
        """Todo lo guardado de la empresa A. Un ataque no puede cambiar ni una fila."""
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            filas = {"proyectos": con.execute("select * from bunker.proyectos where id = any(%s) order by 1", (list(DE_A),)).fetchall()}
            for t in ("partidas", "flujo", "supuestos", "avisos", "cobros"):
                filas[t] = con.execute(f"select t::text from bunker.{t} t where proyecto = any(%s) order by 1", (list(DE_A),)).fetchall()
            return filas

    def aviso_de_a(self):
        ana = self.entrar(ANA)[0]
        r = self.ir("POST", f"/api/agentes/proyectos/{OBRA}/consejero", {"dias_pago": 75, "contratista": ELECTRICO}, ana)
        self.assertEqual(r[0], 200, r[1][:300])
        return json.loads(r[1])["aviso"]

    def todas(self, obra, aviso):
        for base, tabla in (("caja", CAJA), ("agentes", AGENTES)):
            for (metodo, ruta), cuerpo in tabla.items():
                yield metodo, f"/api/{base}" + ruta.replace("/avisos/{id}", f"/avisos/{aviso}").replace("{aviso}", str(aviso)).replace("{id}", obra), cuerpo

    # --- Pruebas ---
    def test_ninguna_ruta_queda_sin_probar(self):
        for base, carpeta, modulo, tabla in (("caja", "api", "main", CAJA), ("agentes", "agentes", "servidor", AGENTES)):
            probadas = {(m, r.split("?")[0]) for m, r in tabla} | LISTAS[base] | LIBRES
            self.assertEqual(rutas_de(carpeta, modulo) - probadas, set(), f"rutas nuevas en {carpeta}/ sin prueba de ataque")

    def test_pedro_no_alcanza_nada_de_la_empresa_a(self):
        aviso = self.aviso_de_a()
        pedro, antes = self.entrar(PEDRO)[0], self.lo_de_a()
        inventadas = list(self.todas(NO_EXISTE, 999999))
        for (metodo, ruta, cuerpo), (_, otra, _) in zip(self.todas(OBRA, aviso), inventadas):
            with self.subTest(ruta=f"{metodo} {ruta}"):
                estado, texto, _ = self.ir(metodo, ruta, cuerpo, pedro)
                estado_2, texto_2, _ = self.ir(metodo, otra, cuerpo, pedro)
                self.assertIn(estado, (403, 404), texto[:300])
                # Si lo ajeno respondiera distinto de lo inexistente, Pedro sabría qué obras y avisos tiene la otra empresa.
                limpio = lambda t: t.replace(OBRA, "X").replace(NO_EXISTE, "X").replace(str(aviso), "N").replace("999999", "N")
                self.assertEqual((estado, limpio(texto)), (estado_2, limpio(texto_2)), "lo ajeno responde distinto de lo que no existe")
                self.assertNotIn("Edificio T3", texto)
                self.assertNotIn("Ana", texto)
        self.assertEqual(self.lo_de_a(), antes, "el ataque cambió datos de la empresa A")

    def test_ana_si_puede_con_lo_suyo(self):
        """Control: si todo respondiera 403, la prueba de ataque pasaría sin probar nada."""
        aviso, ana = self.aviso_de_a(), self.entrar(ANA)[0]
        for metodo, ruta, cuerpo in self.todas(OBRA, aviso):
            with self.subTest(ruta=f"{metodo} {ruta}"):
                estado, texto, _ = self.ir(metodo, ruta, cuerpo, ana)
                self.assertNotIn(estado, (401, 403), texto[:300])
                self.assertLess(estado, 500, texto[:300])

    def test_las_listas_muestran_solo_lo_propio(self):
        aviso = self.aviso_de_a()
        pedro = self.entrar(PEDRO)[0]
        obras = json.loads(self.ir("GET", "/api/caja/proyectos", cookie=pedro)[1])
        self.assertEqual({o["id"] for o in obras}, set(DE_B))
        yo = json.loads(self.ir("GET", "/api/caja/sesion", cookie=pedro)[1])
        self.assertEqual((yo["persona"], yo["empresa"]["nombre"]), ("Pedro", "Constructora B"))
        self.assertNotIn(OBRA, json.dumps(yo))
        for ruta in ("/api/agentes/avisos", "/api/caja/acciones?limite=1000"):
            estado, texto, _ = self.ir("GET", ruta, cookie=pedro)
            self.assertEqual(estado, 200, texto[:300])
            for ajeno in (*DE_A, "Edificio T3", '"Ana"', "Constructora A"):
                self.assertNotIn(ajeno, texto, ruta)
            self.assertEqual(self.ir("GET", f"{ruta}{'&' if '?' in ruta else '?'}proyecto={OBRA}", cookie=pedro)[0], 403, ruta)
        self.assertIn(aviso, [a["id"] for a in json.loads(self.ir("GET", "/api/agentes/avisos", cookie=self.entrar(ANA)[0])[1])])

    def test_no_se_cuela_una_obra_ajena_dentro_de_la_propia(self):
        """El contratista es otra obra: pedir un consejo propio con el contratista de A mostraría su caja."""
        pedro, propia = self.entrar(PEDRO)[0], DE_B[0]
        antes = self.lo_de_a()
        for ruta, cuerpo in ((f"/api/agentes/proyectos/{propia}/consejero", {"dias_pago": 75, "contratista": ELECTRICO}),
                             (f"/api/agentes/proyectos/{propia}/cobros", {**COBRO, "contratista": ELECTRICO})):
            with self.subTest(ruta=ruta):
                estado, texto, _ = self.ir("POST", ruta, cuerpo, pedro)
                self.assertEqual(estado, 403, texto[:300])
                otro = {**cuerpo, "contratista": NO_EXISTE}
                self.assertEqual(self.ir("POST", ruta, otro, pedro)[0], estado, "revela que el contratista existe")
        self.assertEqual(self.lo_de_a(), antes)

    def test_cargar_un_excel_no_pisa_la_obra_de_otra_empresa(self):
        ana, pedro = self.entrar(ANA)[0], self.entrar(PEDRO)[0]
        req = Request(f"{self.WEB}/api/caja/proyectos/{OBRA}/planilla", headers={"cookie": f"{COOKIE}={ana}"})
        with urlopen(req, timeout=60) as r:
            excel = r.read()
        antes = self.lo_de_a()
        for ruta in ("/api/caja/planillas/revisar", "/api/caja/planillas"):
            estado, texto, _ = self.ir("POST", ruta, excel, pedro, content_type="application/octet-stream")
            self.assertLess(estado, 500, texto[:300])
            self.assertNotIn('"Ana"', texto)
        self.assertEqual(self.lo_de_a(), antes, "la planilla de Pedro pisó la obra de Ana")
        self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{OBRA}/caja", cookie=pedro)[0], 403, "cargar el Excel le dio acceso")
        self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{OBRA}/caja", cookie=ana)[0], 200, "Ana perdió su obra")

    def test_sin_sesion_valida_no_entra_nadie(self):
        cerrada, vencida, vigente = self.entrar(ANA)[0], self.entrar(ANA)[0], self.entrar(ANA)[0]
        self.assertLess(self.ir("POST", "/api/caja/sesion/salir", {}, cerrada)[0], 300)
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            cuentas.vencer(con, vencida)
        listas = [(m, f"/api/{b}{r}", None if m == "GET" else {}) for b, rs in LISTAS.items() for m, r in sorted(rs) if r != "/sesion/salir"]
        voz = [("POST", "/api/voz", {"texto": "hola"}), ("POST", "/api/entender", {"texto": "hola"}), ("POST", "/api/voz/sesion", {})]
        for nombre, cookie in (("sin cookie", None), ("inventada", "x" * 43), ("cerrada", cerrada), ("vencida", vencida)):
            for metodo, ruta, cuerpo in [*self.todas(OBRA, 1), *listas, *voz]:
                with self.subTest(sesion=nombre, ruta=f"{metodo} {ruta}"):
                    estado, texto, _ = self.ir(metodo, ruta, cuerpo, cookie)
                    self.assertEqual(estado, 401, texto[:200])
        self.assertEqual(self.ir("GET", "/api/caja/sesion", cookie=vigente)[0], 200, "cerrar una sesión no cierra las demás")

    def test_el_navegador_no_elige_quien_es(self):
        """Ni un encabezado, ni el nombre en el pedido, ni el rol cambian quién firma."""
        pedro = self.entrar(PEDRO)[0]
        for e in ({"X_Bunker_Llave": "x"}, {"X_Bunker_Empresa": "Constructora A"}, {"X_Forwarded_User": ANA}, {"Authorization": "Bearer x"}):
            self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{OBRA}/caja", cookie=pedro, **e)[0], 403, e)
            self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{OBRA}/caja", **e)[0], 401, e)
        ana, aviso = self.entrar(ANA)[0], self.aviso_de_a()
        r = self.ir("POST", f"/api/agentes/avisos/{aviso}/decidir", {"estado": "aprobado", "persona": "Otra Persona"}, ana)
        self.assertEqual(r[0], 200, r[1][:300])
        a = next(a for a in json.loads(self.ir("GET", f"/api/agentes/avisos?proyecto={OBRA}", cookie=ana)[1]) if a["id"] == aviso)
        self.assertEqual(a["decidido_por"], "Ana")
        hecho = json.loads(self.ir("GET", f"/api/caja/acciones?proyecto={OBRA}&resultado=hecho", cookie=ana)[1])[0]
        self.assertEqual((hecho["persona"], hecho["verificada"]), ("Ana", True))

    def test_quien_solo_mira_no_decide(self):
        vera = self.entrar(VERA)[0]
        self.assertEqual(self.ir("GET", f"/api/caja/proyectos/{DE_B[0]}/caja", cookie=vera)[0], 200)
        self.assertEqual(self.ir("POST", f"/api/agentes/proyectos/{DE_B[0]}/consejero", {"dias_pago": 75}, vera)[0], 403)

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
        a, b = mala(VERA), mala("nadie@ninguna.test")
        self.assertEqual((a[0], a[1]), (401, b[1]), "el mensaje revela qué correos existen")
        estados = [mala(VERA)[0] for _ in range(30)]
        self.assertIn(429, estados, "treinta claves malas seguidas y nadie lo frena")
        self.assertEqual(estados[-1], 429)
        self.assertEqual(self.ir("POST", "/api/caja/sesion", {"correo": VERA, "clave": self.clave[VERA]})[0], 429, "frenado, ni la clave buena entra")
        self.entrar(ANA)  # frenar a una persona no deja afuera a las demás

    def test_otra_pagina_no_puede_usar_la_sesion(self):
        ana = self.entrar(ANA)[0]
        estado, _, h = self.ir("POST", f"/api/agentes/proyectos/{OBRA}/vigia", {}, ana, Origin="https://otra-pagina.test")
        self.assertIsNone(h.get("access-control-allow-origin"))
        self.assertEqual(estado, 403, "un pedido que viene de otra página no se acepta")


if __name__ == "__main__":
    unittest.main()
