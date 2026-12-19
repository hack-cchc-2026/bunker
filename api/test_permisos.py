"""Necesita Postgres. Usa obras INVENTADAS que borra al final; sus filas del registro de acciones quedan, por diseño."""
import contextlib
import io
import json
import os
import re
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

import datos
import main
import permisos

A, B = "prueba-permisos-a", "prueba-permisos-b"
CIERRE = {"mes": 1, "reales": {"obra": 100, "ventas": 50}}


def obra(id, rol="constructora"):
    f = lambda *v: [{"mes": m, "proyectado": x, "real": None} for m, x in enumerate(v, 1)]
    return {"id": id, "nombre": "Obra inventada", "rol": rol, "mes_inicio": "2026-12-01", "mes_actual": 0, "caja_inicial": 500,
            "nota": "Inventada", "supuestos": [], "partidas": [
                {"id": "obra", "nombre": "Obra", "sentido": "egreso", "tipo": "construccion", "flujo": f(100, 100)},
                {"id": "ventas", "nombre": "Ventas", "sentido": "ingreso", "tipo": "ventas", "flujo": f(50, 0, 100, 100)}]}


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class Base(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.archivo = Path(carpeta.name) / "llaves.json"
        for p in (patch.dict(os.environ, {"BUNKER_LLAVES": str(self.archivo)}), patch.object(main, "AGENTES", "")):
            p.start()
            self.addCleanup(p.stop)
        self.api = TestClient(main.app)
        with datos.conectar() as con:
            datos.cargar(con, [obra(A), obra(B, "inmobiliaria")])
            self.desde = con.execute("select coalesce(max(id), 0) as n from bunker.acciones").fetchone()["n"]
        self.addCleanup(self.limpiar)

    def limpiar(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = any(%s)", ([A, B],))

    def pedir(self, ruta, cuerpo=None, llave=None):
        h = {permisos.ENCABEZADO: llave} if llave else {}
        return self.api.get(ruta, headers=h) if cuerpo is None else self.api.post(ruta, json=cuerpo, headers=h)

    def filas(self):
        with datos.conectar() as con:
            return con.execute("select * from bunker.acciones where id > %s order by id", (self.desde,)).fetchall()

    def resumen(self):
        return [(f["accion"], f["persona"], f["proyecto"], f["resultado"]) for f in self.filas()]


class TestLlaves(Base):
    def setUp(self):
        super().setUp()
        self.ve, self.propone, self.aprueba, self.todo = (
            permisos.crear(*x) for x in (("Vera", "ve", [A]), ("Pía", "propone", [A]), ("Ana", "aprueba", [A]), ("Tito", "ve", ["*"])))

    def test_sin_llave_o_con_una_falsa_no_entra_a_ninguna_ruta(self):
        publicas = {"/estado", "/sesion", "/sesion/salir"}  # las de sesión responden 404 sin BUNKER_LOGIN
        rutas = [(r.path, m) for r in main.app.routes if hasattr(r, "dependant") for m in r.methods]
        self.assertGreater(len(rutas), 15)
        for ruta, metodo in rutas:
            if ruta in publicas:
                continue
            for h in ({}, {permisos.ENCABEZADO: "inventada"}):
                with self.subTest(ruta, h=h):
                    r = self.api.request(metodo, ruta.replace("{id}", A).replace("{aviso}", "1"), headers=h)
                    self.assertEqual(r.status_code, 401, r.text)
        f = self.filas()
        self.assertEqual(len(f), 2 * sum(r not in publicas for r, _ in rutas))
        self.assertEqual({(x["resultado"], x["persona"], x["verificada"]) for x in f}, {("negado", None, False)})
        self.assertNotIn("inventada", str(f))

    def test_quien_ve(self):
        self.assertEqual(self.pedir(f"/proyectos/{A}/caja", llave=self.ve).status_code, 200)
        self.assertEqual(self.pedir(f"/proyectos/{A}/cierre/simular", CIERRE, self.ve).status_code, 200)
        self.assertEqual(self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.ve).status_code, 403)
        self.assertEqual(self.resumen(), [("proponer_cierre", "Vera", A, "negado")])

    def test_quien_propone_no_aprueba(self):
        a = self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.propone)
        self.assertEqual((a.status_code, a.json()["propuesta"]["propuesto_por"]), (201, "Pía"))
        r = self.pedir(f"/cierres/{a.json()['id']}/decidir", {"estado": "aprobado", "persona": "Ana"}, self.propone)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.pedir(f"/proyectos/{A}", llave=self.ve).json()["mes_actual"], 0)
        self.assertEqual(self.resumen(), [("proponer_cierre", "Pía", A, "hecho"), ("decidir_cierre", "Pía", A, "negado")])

    def test_quien_aprueba_firma_con_su_llave(self):
        a = self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.propone).json()
        for cuerpo, codigo in (({"estado": "aprobado", "persona": "Otra"}, 200), ({"estado": "aprobado"}, 409)):
            with self.assertLogs(level="WARNING") if codigo == 200 else contextlib.nullcontext():  # sin Vigía en esta prueba
                r = self.pedir(f"/cierres/{a['id']}/decidir", cuerpo, self.aprueba)
            self.assertEqual(r.status_code, codigo, r.text)
            if codigo == 200:
                self.assertEqual(r.json()["decidido_por"], "Ana")
        f = self.filas()[1:]
        self.assertEqual([(x["persona"], x["verificada"], x["resultado"]) for x in f], [("Ana", True, "hecho"), ("Ana", True, "fallido")])
        self.assertIn("aprobado", f[0]["detalle"])

    def test_nadie_aprueba_su_propia_propuesta_si_la_empresa_lo_pide(self):
        beto = permisos.crear("Beto", "aprueba", [A])
        proponer = lambda: self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.aprueba).json()["id"]
        decidir = lambda id, llave, **c: self.pedir(f"/cierres/{id}/decidir", {"estado": "aprobado", **c}, llave)
        with patch.dict(os.environ, {"BUNKER_DOS_PERSONAS": "1"}):
            self.assertIn("Nadie aprueba", self.api.get("/estado").json()["mensaje"])
            id = proponer()
            for c in ({"persona": "Beto"}, {"estado": "editado", "decisiones": {"obra": "quitar"}}):
                r = decidir(id, self.aprueba, **c)
                self.assertEqual((r.status_code, "otra persona" in r.json()["detail"]), (403, True), r.text)
            self.assertEqual(self.filas()[-1]["resultado"], "negado")
            self.assertEqual(self.pedir(f"/proyectos/{A}", llave=self.ve).json()["mes_actual"], 0)
            self.assertEqual(decidir(id, self.aprueba, estado="rechazado", motivo="Me equivoqué").status_code, 200)
            with self.assertLogs(level="WARNING"):  # sin Vigía en esta prueba
                self.assertEqual(decidir(proponer(), beto).json()["decidido_por"], "Beto")

    def test_si_no_lo_pide_puede_aprobar_lo_suyo_y_queda_escrito(self):
        for valor in ("", "0"):
            with patch.dict(os.environ, {"BUNKER_DOS_PERSONAS": valor}):
                self.assertFalse(permisos.dos_personas())
        a = self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.aprueba).json()
        with self.assertLogs(level="WARNING"):
            r = self.pedir(f"/cierres/{a['id']}/decidir", {"estado": "aprobado"}, self.aprueba).json()
        self.assertEqual((r["propuesta"]["propuesto_por"], r["decidido_por"]), ("Ana", "Ana"))

    def test_solo_sus_proyectos(self):
        for ruta in ("", "/caja", "/alertas", "/cierres", "/escenarios", "/ventas/precios"):
            self.assertEqual(self.pedir(f"/proyectos/{B}{ruta}", llave=self.aprueba).status_code, 403, ruta)
        ajeno = main.aprobacion.proponer(B, CIERRE["reales"])["id"]
        r = self.pedir(f"/cierres/{ajeno}/decidir", {"estado": "rechazado", "motivo": "x"}, self.aprueba)
        self.assertEqual(r.status_code, 403)
        self.assertNotIn(B, r.text)
        self.assertEqual([p["id"] for p in self.pedir("/proyectos", llave=self.aprueba).json()], [A])
        self.assertLessEqual({A, B}, {p["id"] for p in self.pedir("/proyectos", llave=self.todo).json()})

    def test_ninguna_ruta_de_una_obra_atiende_a_otra_empresa(self):
        """Recorre las rutas declaradas: una nueva que pida llave pero olvide revisar la obra falla aquí."""
        rutas = [(r.path, m) for r in main.app.routes if getattr(r, "path", "").startswith("/proyectos/{id}") for m in r.methods]
        self.assertGreater(len(rutas), 12)
        cuerpo, filtros = {**CIERRE, "variables": {}}, "?baja_precio_pct=5&umbral_tir=10"
        for ruta, metodo in rutas:
            with self.subTest(ruta, metodo=metodo):
                c = {**cuerpo, "variables": None} if ruta.endswith("/mercado") else cuerpo
                r = self.api.request(metodo, ruta.replace("{id}", B) + filtros, json=c, headers={permisos.ENCABEZADO: self.aprueba})
                self.assertEqual(r.status_code, 403, r.text)

    def test_leer_el_registro(self):
        self.pedir(f"/proyectos/{B}/caja", llave=self.ve)  # negado: queda en la obra B
        self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.propone)
        self.assertEqual({x["proyecto"] for x in self.pedir("/acciones", llave=self.ve).json()}, {A})
        self.assertEqual(self.pedir(f"/acciones?proyecto={B}", llave=self.ve).status_code, 403)
        ultima = self.pedir(f"/acciones?proyecto={B}&limite=1", llave=self.todo).json()[0]
        self.assertEqual((ultima["persona"], ultima["accion"], ultima["resultado"]), ("Vera", "acciones", "negado"))

    def test_los_pedidos_sin_llave_no_tapan_las_acciones_de_la_obra(self):
        self.pedir(f"/proyectos/{A}/cierre", CIERRE, self.propone)
        for _ in range(3):
            self.pedir(f"/proyectos/{A}/caja")
        ultima, = self.pedir(f"/acciones?proyecto={A}&limite=1", llave=self.ve).json()
        self.assertEqual((ultima["persona"], ultima["resultado"]), ("Pía", "hecho"))
        intento, = self.pedir("/acciones?resultado=negado&limite=1", llave=self.todo).json()
        self.assertEqual(intento["proyecto"], None)
        self.assertIn(f"/proyectos/{A}/caja", intento["detalle"])
        hecho, = self.pedir("/acciones?resultado=hecho&limite=1", llave=self.todo).json()
        self.assertEqual(hecho["id"], ultima["id"])
        self.assertEqual(self.pedir("/acciones?resultado=otro", llave=self.todo).status_code, 422)

    def test_un_caracter_nulo_es_un_dato_invalido(self):
        for ruta, cuerpo in (("/acciones?proyecto=%00", None), ("/proyectos/%00", None), ("/proyectos/%00/cierre", CIERRE)):
            llave = self.todo if cuerpo is None else permisos.crear("Eva", "aprueba", ["*"])
            self.assertEqual(self.pedir(ruta, cuerpo, llave).status_code, 422, ruta)

    def test_quitar_la_llave_rige_al_instante(self):
        self.archivo.write_text("[]", encoding="utf-8")
        self.assertEqual(self.pedir("/proyectos", llave=self.aprueba).status_code, 401)

    def test_una_llave_nueva_reemplaza_y_solo_se_guarda_el_hash(self):
        nueva = permisos.crear("Ana", "ve", [A])
        self.assertEqual(self.pedir("/proyectos", llave=self.aprueba).status_code, 401)
        self.assertEqual(self.pedir("/proyectos", llave=nueva).status_code, 200)
        self.assertNotIn(nueva, self.archivo.read_text(encoding="utf-8"))
        self.assertEqual(self.archivo.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(nueva, repr(permisos.Quien("x", llave=nueva)))

    def test_el_navegador_puede_mandar_el_encabezado(self):
        r = self.api.options("/proyectos", headers={"Origin": "http://localhost:19006", "Access-Control-Request-Method": "GET",
                                                    "Access-Control-Request-Headers": permisos.ENCABEZADO})
        self.assertEqual(r.status_code, 200, r.text)

    def test_solo_llaman_paginas_de_la_misma_maquina(self):
        with TestClient(main.app, base_url="http://10.0.0.5:19005") as api:
            permite = lambda origen: "access-control-allow-origin" in api.get("/estado", headers={"Origin": origen, "Host": "10.0.0.9"}).headers
            for origen, si in (("http://10.0.0.5:19006", True), ("http://127.0.0.1:19006", True), ("http://10.0.0.9:19006", False),
                               ("http://10x0.0.5:19006", False), ("https://otra.example", False)):
                self.assertEqual(permite(origen), si, origen)


class TestConfiguracion(Base):
    def test_archivo_ausente_o_malo_no_deja_entrar(self):
        llave = permisos.crear("Ana", "aprueba", ["*"])
        x, = json.loads(self.archivo.read_text(encoding="utf-8"))
        malos = [None, "", "{", "{}", "[1]", *(json.dumps([{**x, **c}]) for c in (
            {"rol": "jefe"}, {"hash": "zz"}, {"hash": "ab"}, {"proyectos": "*"}, {"persona": " "}, {"persona": "Sistema"}))]
        for malo in malos:
            with self.subTest(malo), self.assertLogs("uvicorn.error", "ERROR"):
                self.archivo.unlink(missing_ok=True) if malo is None else self.archivo.write_text(malo, encoding="utf-8")
                for r in (self.pedir("/proyectos", llave=llave), self.pedir(f"/proyectos/{A}/cierre", CIERRE)):
                    self.assertEqual(r.status_code, 503)
                self.assertEqual(self.pedir("/estado").json()["permisos"], "error")
                permisos.al_partir()
        with patch.dict(os.environ, {"BUNKER_LLAVES": ""}), self.assertLogs("uvicorn.error", "ERROR"):
            self.assertEqual(self.pedir("/proyectos").status_code, 503)

    def test_modo_demostracion(self):
        del os.environ["BUNKER_LLAVES"]
        self.assertEqual(self.pedir("/estado").json()["permisos"], "demostracion")
        with self.assertLogs("uvicorn.error", "WARNING") as log, TestClient(main.app):
            self.assertIn("Modo demostración", log.output[0])
        a = self.pedir(f"/proyectos/{A}/cierre", CIERRE).json()
        ruta = f"/cierres/{a['id']}/decidir"
        self.assertEqual(self.pedir(ruta, {"estado": "rechazado", "motivo": "x"}).status_code, 422)  # falta quién
        self.assertEqual(self.pedir(ruta, {"estado": "rechazado", "motivo": "x", "persona": "Ana"}).json()["decidido_por"], "Ana")
        self.assertEqual(self.resumen(), [("proponer_cierre", None, A, "hecho"), ("decidir_cierre", None, A, "fallido"),
                                          ("decidir_cierre", "Ana", A, "hecho")])
        self.assertFalse(any(f["verificada"] for f in self.filas()))

    def test_comando(self):
        def correr(*args):
            salida = io.StringIO()
            with patch.object(sys, "argv", ["permisos.py", *args]), contextlib.redirect_stdout(salida):
                runpy.run_path(permisos.__file__, run_name="__main__")
            return salida.getvalue()
        llave = correr("crear", "Ana", "ve", A).splitlines()[-1]
        self.assertRegex(llave, re.compile(r"^[\w-]{43}$"))
        self.assertEqual(self.pedir(f"/proyectos/{A}", llave=llave).status_code, 200)
        for malo in ((), ("crear", "Ana", "ve"), ("crear", "Ana", "jefe", A), ("crear", "sistema", "ve", A)):
            with self.subTest(malo), self.assertRaises(SystemExit):
                correr(*malo)
        self.archivo.write_text("{", encoding="utf-8")
        with self.assertRaises(SystemExit):  # no pisa un archivo que no entiende
            correr("crear", "Ana", "ve", A)
        self.assertEqual(self.archivo.read_text(encoding="utf-8"), "{")
        with patch.dict(os.environ, {"BUNKER_LLAVES": str(datos.AQUI / "llaves.json")}), self.assertRaises(SystemExit):
            correr("crear", "Ana", "ve", A)


class TestRegistro(Base):
    def test_la_base_no_deja_cambiar_ni_borrar(self):
        q = permisos.Quien("prueba", "Ana\x00")
        permisos.registrar(q, A, "hecho")
        for sql in ("update bunker.acciones set persona = 'x'", "delete from bunker.acciones", "truncate bunker.acciones"):
            with self.subTest(sql), self.assertRaisesRegex(psycopg.errors.RaiseException, "solo admite agregar"):
                with datos.conectar() as con:
                    con.execute(sql)
        self.assertEqual(self.resumen(), [("prueba", "Ana", A, "hecho")])

    def test_recargar_la_obra_no_borra_el_registro(self):
        permisos.registrar(permisos.Quien("prueba"), A, "hecho")
        with datos.conectar() as con:
            datos.cargar(con, [obra(A)])
        self.assertEqual(len(self.filas()), 1)

    def test_una_recarga_en_espera_no_frena_el_registro(self):
        with datos.conectar() as recarga, datos.conectar() as otra:
            datos.crear_tablas(recarga)  # sin confirmar
            otra.execute("set lock_timeout = '1s'")
            otra.execute("insert into bunker.acciones (verificada, accion, resultado) values (false, 'prueba', 'hecho')")
            otra.rollback()

    def test_si_el_registro_falla_la_respuesta_no_miente(self):
        with patch.object(datos, "conectar", side_effect=OSError), self.assertLogs("uvicorn.error", "ERROR"):
            permisos.registrar(permisos.Quien("prueba"), A, "hecho")


class TestVentas(Base):
    def setUp(self):
        super().setUp()
        del os.environ["BUNKER_LLAVES"]

    def test_rutas(self):
        v = f"/proyectos/{B}/ventas"
        r = self.pedir(f"{v}/simular", {"precio_pct": -10}).json()
        # Faltan 250 por vender, todo futuro: 25 menos
        self.assertEqual((r["antes"]["ingresos"], r["despues"]["ingresos"]), (250, 225))
        self.assertNotIn("proyecto", r)
        self.assertTrue(any("contador" in s for s in r["supuestos"]))
        self.assertEqual(len(self.pedir(f"{v}/precios").json()["filas"]), 7)
        self.assertIn("compensa", self.pedir(f"{v}/necesaria?baja_precio_pct=5").json())
        self.assertEqual(self.pedir(f"{v}/semaforo?umbral_tir=10").json()["umbral_tir"], 10)
        self.assertEqual(self.pedir(f"/proyectos/{B}").json()["partidas"][0]["flujo"]["1"]["proyectado"], 50)  # no guarda

    def test_errores(self):
        for ruta, cuerpo in (("simular", {}), ("precios", None), ("necesaria?baja_precio_pct=5", None), ("semaforo?umbral_tir=10", None)):
            r = self.pedir(f"/proyectos/{A}/ventas/{ruta}", cuerpo)  # constructora
            self.assertEqual(r.status_code, 422, ruta)
            self.assertIn("solo para proyectos de inmobiliaria", r.text)
            self.assertEqual(self.pedir(f"/proyectos/no-existe/ventas/{ruta}", cuerpo).status_code, 404)
        for ruta, cuerpo in (("simular", {"precio_pct": -100}), ("necesaria?baja_precio_pct=nan", None), ("necesaria", None), ("semaforo?umbral_tir=-1", None)):
            self.assertEqual(self.pedir(f"/proyectos/{B}/ventas/{ruta}", cuerpo).status_code, 422, ruta)


if __name__ == "__main__":
    unittest.main()
