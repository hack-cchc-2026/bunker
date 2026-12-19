"""Cierre, aprobación y Vigía de verdad, por HTTP. Obra INVENTADA que se borra al final.

Levanta el servicio de agentes en un puerto libre de 127.0.0.1, sin modelo de IA, y lo apaga al terminar.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

from fastapi.testclient import TestClient

import datos
import main
import permisos

with socket.socket() as _s:  # uno libre: con un puerto fijo, dos pruebas a la vez se hablaban entre ellas
    _s.bind(("127.0.0.1", 0))
    ID, PUERTO = "prueba-punta-a-punta", _s.getsockname()[1]
URL = f"http://127.0.0.1:{PUERTO}"


def flujo(*montos):
    return [{"mes": m, "proyectado": v, "real": None} for m, v in enumerate(montos, 1)]


def obra():
    # Saldos proyectados: 50, -50, -100, 100
    return {"id": ID, "nombre": "Obra inventada", "rol": "constructora", "mes_inicio": "2026-12-01", "mes_actual": 0,
            "caja_inicial": 100, "nota": "Inventada", "supuestos": [], "partidas": [
                {"id": "mo", "nombre": "Mano de obra", "sentido": "egreso", "tipo": "mano_obra", "flujo": flujo(100, 100, 100, 100)},
                {"id": "ep", "nombre": "Estado de pago", "sentido": "ingreso", "tipo": "estado_pago", "flujo": flujo(50, 0, 50, 300)}]}


@unittest.skipUnless(datos.DSN.strip(), "Define BUNKER_DB con una base de pruebas separada")
class Base(unittest.TestCase):
    def setUp(self):
        sin_llaves = patch.dict(os.environ)  # estas pruebas van en modo demostración
        sin_llaves.start()
        self.addCleanup(sin_llaves.stop)
        os.environ.pop("BUNKER_LLAVES", None)
        self.api = TestClient(main.app)
        self.addCleanup(self.limpiar)
        with datos.conectar() as con:
            datos.cargar(con, [obra()])

    def limpiar(self):
        with datos.conectar() as con:
            con.execute("delete from bunker.proyectos where id = %s", (ID,))
            if con.execute("select to_regclass('bunker_grafo.checkpoints') as t").fetchone()["t"]:
                for t in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                    con.execute(f"delete from bunker_grafo.{t} where thread_id like %s", (f"vigia:{ID}:%",))

    def cerrar(self, reales, **decision):
        a = self.api.post(f"/proyectos/{ID}/cierre", json={"mes": self.mes_actual() + 1, "reales": reales})
        self.assertEqual(a.status_code, 201, a.text)
        r = self.api.post(f"/cierres/{a.json()['id']}/decidir", json={"estado": "aprobado", "persona": "Ana", **decision})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def mes_actual(self):
        return self.api.get(f"/proyectos/{ID}").json()["mes_actual"]


class TestSinAgentes(Base):
    def test_dos_personas_cierran_el_mismo_mes(self):
        """La segunda, sin recargar, no puede cerrar el mes siguiente con los datos de este."""
        viejo = {"mes": 1, "reales": {"mo": 100, "ep": 50}}
        with patch.object(main, "AGENTES", ""), self.assertLogs(level="WARNING"):
            self.cerrar(viejo["reales"])
        r = self.api.post(f"/proyectos/{ID}/cierre", json=viejo)
        self.assertEqual((r.status_code, self.mes_actual()), (409, 1), r.text)
        self.assertEqual(len(self.api.get(f"/proyectos/{ID}/cierres").json()), 1)
        self.assertEqual(self.api.post(f"/proyectos/{ID}/cierre", json={**viejo, "mes": 3}).status_code, 409)
        self.assertEqual(self.api.post(f"/proyectos/{ID}/cierre", json={"reales": {"mo": 100}}).status_code, 422)

    def test_sin_el_vigia_el_cierre_igual_queda(self):
        for url in ("", "http://127.0.0.1:9"):  # sin configurar, y caído
            with self.subTest(url), patch.object(main, "AGENTES", url), self.assertLogs(level="WARNING"):
                antes = self.mes_actual()
                r = self.cerrar({"mo": 100, "ep": 50} if antes == 0 else {"mo": 100})
                self.assertEqual((r["estado"], r["vigia"]["revision"]), ("aprobado", "pendiente"))
                self.assertIn(f"/proyectos/{ID}/vigia", r["vigia"]["mensaje"])
                self.assertEqual(self.mes_actual(), antes + 1)

    def test_busca_a_los_agentes_en_su_misma_direccion(self):
        with patch.object(main, "AGENTES", None), patch.object(main, "urlopen", side_effect=OSError) as llamada, self.assertLogs(level="WARNING"):
            self.cerrar({"mo": 100, "ep": 50})
        self.assertEqual(llamada.call_args.args[0].full_url, f"http://testserver:19007/proyectos/{ID}/vigia")

    def test_rechazar_no_llama_al_vigia(self):
        with patch.object(main, "revisar_vigia") as llamada:
            r = self.cerrar({"mo": 100, "ep": 50}, estado="rechazado", motivo="Faltan facturas")
        llamada.assert_not_called()
        self.assertIsNone(r["vigia"])

    def test_diagnostico(self):
        pedir = lambda v: self.api.post(f"/proyectos/{ID}/diagnostico", json={"variables": v})
        r = pedir({"alza_costos": {"supuesto": 100, "actual": 110}, "pago_atrasado": {"supuesto": 30, "actual": 60}}).json()
        # A mano, con el cobro un mes después: 0, -50, -150, -200, 100. La mano de obra no tiene alza de costos.
        self.assertEqual((r["proyectado"]["falta_maxima"], r["hoy"]["mes_sin_caja"], r["hoy"]["falta_maxima"]), (100, 2, 200))
        self.assertEqual(r["causa_principal"], "pago_atrasado")
        for malo in ({"no_existe": {"supuesto": 1, "actual": 1}}, {"alza_costos": {"supuesto": 0, "actual": 1}},
                     {"alza_costos": {"supuesto": 100}}, {"pago_atrasado": {"supuesto": 1, "actual": 1e12}},
                     {"atraso_obra": {"supuesto": 30, "actual": 20}}):  # la obra todavía no parte
            self.assertEqual(pedir(malo).status_code, 422, malo)
        self.assertEqual(self.api.post("/proyectos/no-existe/diagnostico", json={"variables": {}}).status_code, 404)
        with datos.conectar() as con:  # la obra parte recién el mes 3
            con.execute("delete from bunker.flujo where proyecto = %s and partida = 'mo' and mes < 3", (ID,))
        self.assertEqual(pedir({"atraso_obra": {"supuesto": 30, "actual": 20}}).status_code, 422)

    def test_nan_es_un_422(self):
        for ruta, cuerpo in (("diagnostico", '{"variables":{"pago_atrasado":{"supuesto":NaN,"actual":56}}}'),
                             ("cierre/simular", '{"reales":{"mo":NaN,"ep":Infinity}}')):
            r = self.api.post(f"/proyectos/{ID}/{ruta}", content=cuerpo, headers={"content-type": "application/json"})
            self.assertEqual(r.status_code, 422, r.text)
            self.assertEqual(r.json()["detail"][0]["input"], "NaN")

    def test_escenarios(self):
        r = self.api.get(f"/proyectos/{ID}/escenarios").json()
        self.assertEqual([e["escenario"] for e in r], ["normal", "malo", "muy_malo"])
        self.assertEqual(r[0]["falta_maxima"], 100)
        self.assertGreater(r[2]["falta_maxima"], r[1]["falta_maxima"])
        self.assertEqual(self.api.get("/proyectos/no-existe/escenarios").status_code, 404)
        with datos.conectar() as con:
            con.execute("update bunker.proyectos set mes_actual = 4 where id = %s", (ID,))
        self.assertEqual(self.api.get(f"/proyectos/{ID}/escenarios").status_code, 422)


class TestConVigia(Base):
    entorno = {}

    @classmethod
    def setUpClass(cls):
        cls.proceso = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "servidor:app", "--host", "127.0.0.1", "--port", str(PUERTO), "--log-level", "error"],
            cwd=Path(__file__).resolve().parents[1] / "agentes",
            env={**{k: v for k, v in os.environ.items() if k != "BUNKER_LLAVES"}, **cls.entorno, "BUNKER_LLM_URL": "http://127.0.0.1:9/v1"})  # sin modelo: va la plantilla
        cls.addClassCleanup(cls.apagar)
        for _ in range(100):
            if cls.proceso.poll() is not None:
                raise RuntimeError(f"No partió el servicio de agentes. ¿Está ocupado el puerto {PUERTO}?")
            try:
                return urlopen(f"{URL}/estado", timeout=1).close()
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("El servicio de agentes no respondió")

    @classmethod
    def apagar(cls):
        cls.proceso.terminate()
        cls.proceso.wait(10)

    def setUp(self):
        super().setUp()
        p = patch.object(main, "AGENTES", URL)
        p.start()
        self.addCleanup(p.stop)

    def avisos(self):
        with datos.conectar() as con:
            return con.execute("select * from bunker.avisos where proyecto = %s and propuesta->>'agente' = 'vigia' "
                               "order by id", (ID,)).fetchall()

    def test_cerrar_aprobar_y_ver_el_aviso_al_dia(self):
        id = main.revisar_vigia(ID)["aviso"]
        self.assertIn("En enero de 2027 faltan $50,0 millones", self.avisos()[0]["mensaje"])

        # Se gastaron 130 en vez de 100: la caja del mes 2 pasa de -50 a -80.
        r = self.cerrar({"mo": 130, "ep": 50})
        self.assertEqual((r["vigia"]["revision"], r["vigia"]["resultado"], r["vigia"]["aviso"]), ("hecha", "actualizado", id))
        a, = self.avisos()  # el mismo aviso, corregido
        self.assertEqual(a["estado"], "pendiente")
        self.assertIn("En enero de 2027 faltan $80,0 millones", a["mensaje"])
        self.assertIn("$130,0", a["mensaje"])

        # Entra un cobro que no estaba previsto y se suma al total: ya no falta caja.
        r = self.cerrar({"mo": 100, "ep": 400}, estado="editado", decisiones={"ep": "sumar"})
        self.assertEqual((r["vigia"]["resultado"], r["vigia"]["cerrados"]), ("sin_novedad", [id]))
        a, = self.avisos()
        self.assertEqual((a["estado"], a["decidido_por"]), ("rechazado", "sistema"))


class TestConVigiaYLlaves(TestConVigia):
    """El mismo recorrido con llaves: la API le pasa al Vigía la de quien aprobó."""

    @classmethod
    def setUpClass(cls):
        carpeta = tempfile.TemporaryDirectory()
        cls.addClassCleanup(carpeta.cleanup)
        cls.entorno = {"BUNKER_LLAVES": str(Path(carpeta.name) / "llaves.json")}
        with patch.dict(os.environ, cls.entorno):
            cls.llave = permisos.crear("Ana", "aprueba", [ID])
        super().setUpClass()

    def setUp(self):
        super().setUp()
        os.environ.update(self.entorno)
        self.api.headers[permisos.ENCABEZADO] = self.llave

    def test_cerrar_aprobar_y_ver_el_aviso_al_dia(self):
        with self.assertLogs(level="WARNING"):  # sin llave, el Vigía no atiende
            self.assertEqual(main.revisar_vigia(ID)["revision"], "pendiente")
        r = self.cerrar({"mo": 130, "ep": 50}, persona="Otro nombre")
        self.assertEqual((r["decidido_por"], r["propuesta"]["propuesto_por"]), ("Ana", "Ana"))
        self.assertEqual((r["vigia"]["revision"], r["vigia"]["resultado"]), ("hecha", "pendiente"))
        ultimas = [(a["accion"], a["persona"], a["resultado"]) for a in self.api.get("/acciones?limite=3").json()]
        self.assertEqual(ultimas, [("revisar_vigia", "Ana", "hecho"), ("decidir_cierre", "Ana", "hecho"),
                                   ("proponer_cierre", "Ana", "hecho")])
        with datos.conectar() as con:  # el pedido sin llave queda anotado, pero no en la obra
            f = con.execute("select proyecto, detalle from bunker.acciones where accion = 'revisar_vigia' "
                            "and resultado = 'negado' order by id desc limit 1").fetchone()
        self.assertIsNone(f["proyecto"])
        self.assertIn(ID, f["detalle"])


if __name__ == "__main__":
    unittest.main()
