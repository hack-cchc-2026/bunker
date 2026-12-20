import os
import unittest
from datetime import date
from unittest.mock import patch

from app import main
from bunker_shared.cliente import FallaVecino
from fastapi.testclient import TestClient

LLAVES = {n: n[:4] * 8 for n in ("caja", "financiamiento", "contratos", "supervisor")}


class Servicio(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": ",".join(f"{n}:{x}" for n, x in LLAVES.items()), "BUNKER_DATOS_URL": "http://datos", "BUNKER_DATOS_LLAVE": "d" * 32}))
        self.permisos = {}  # lo que contestaría `datos`
        self.enterContext(patch.object(main, "llamar", self._datos))
        main.app.dependency_overrides[main.hoy] = lambda: date(2026, 12, 19)
        self.addCleanup(main.app.dependency_overrides.clear)
        self.web = TestClient(main.app)

    def _datos(self, metodo, url, servicio, permiso, llave):
        self.assertEqual((metodo, url, llave), ("GET", "http://datos/v1/corrida", "d" * 32))
        if permiso not in self.permisos:
            raise FallaVecino(servicio, "respondió 401", 401)
        if self.permisos[permiso] is None:
            raise FallaVecino(servicio, "no se pudo conectar")
        return self.permisos[permiso]

    def pedir(self, quien, ruta, cuerpo=None, permiso=None, obra="edificio", empresa="constructora-piloto"):
        self.permisos.setdefault(f"p-{quien}-{obra}", {"tenant_id": empresa, "obra_id": obra, "run_id": "r", "agente": quien})
        cabeceras = {"Authorization": f"Bearer {permiso or f'p-{quien}-{obra}'}", "X-Bunker-Llave": LLAVES[quien]}
        return self.web.post(ruta, json=cuerpo, headers=cabeceras) if cuerpo is not None else self.web.get(ruta, headers=cabeceras)

    def test_lista_y_abre_lo_suyo(self):
        r = self.pedir("caja", "/v1/secciones").json()
        self.assertEqual({s["documento"] for s in r["secciones"]}, {"correo-ingreso", "correo-pago", "senuelo"})
        self.assertNotIn("cita", r["secciones"][0])
        aviso, = (s for s in r["secciones"] if s["documento"] == "correo-pago")
        self.assertEqual(aviso["respalda"], ["caja/pago/dias_avisados"])  # también respalda un dato de financiamiento: ese no se lo nombra
        self.assertIn("75 días", self.pedir("caja", "/v1/abrir", {"documento": "correo-pago", "seccion": "aviso"}).json()["cita"])

    def test_permiso_prestado_vencido_o_falso(self):
        self.pedir("contratos", "/v1/secciones")
        self.assertEqual(self.pedir("caja", "/v1/secciones", permiso="p-contratos-edificio").status_code, 403)
        self.assertEqual(self.pedir("caja", "/v1/secciones", permiso="vencido").status_code, 401)
        self.permisos["sin-datos"] = None
        self.assertEqual(self.pedir("caja", "/v1/secciones", permiso="sin-datos").status_code, 503)  # si no puede revisar, no atiende
        self.assertEqual(self.web.get("/v1/secciones", headers={"X-Bunker-Llave": LLAVES["caja"]}).status_code, 401)
        self.assertEqual(self.web.get("/v1/secciones", headers={"Authorization": "Bearer p-contratos-edificio"}).status_code, 401)

    def test_cada_pedido_vuelve_a_revisar_el_permiso(self):
        self.permisos["uno"] = {"tenant_id": "constructora-piloto", "obra_id": "edificio", "run_id": "r", "agente": "caja"}
        self.assertEqual(self.pedir("caja", "/v1/secciones", permiso="uno").status_code, 200)
        del self.permisos["uno"]
        self.assertEqual(self.pedir("caja", "/v1/secciones", permiso="uno").status_code, 401)

    def test_el_pedido_no_elige_empresa_ni_obra(self):
        for extra in ({"tenant_id": "constructora-dos"}, {"obra_id": "bodegas-sur"}, {"agente": "contratos"}):
            self.assertEqual(self.pedir("caja", "/v1/abrir", {"documento": "correo-pago", "seccion": "aviso", **extra}).status_code, 422)
        ajena, nada = (self.pedir("caja", "/v1/abrir", {"documento": d, "seccion": "cesion"}) for d in ("contrato", "no-existe"))
        self.assertEqual((ajena.status_code, ajena.json()), (nada.status_code, nada.json()))
        self.assertEqual(ajena.status_code, 404)

    def test_el_supervisor_abre_solo_la_cita_exacta(self):
        s = self.pedir("contratos", "/v1/abrir", {"documento": "contrato", "seccion": "retencion"}).json()
        cita = {"documento": "contrato", "seccion": "retencion", "huella": s["huella"]}
        self.assertEqual(self.pedir("supervisor", "/v1/cita", cita).json()["cita"], s["cita"])
        self.assertEqual(self.pedir("supervisor", "/v1/cita", {**cita, "huella": "0" * 16}).status_code, 404)
        self.assertEqual(self.pedir("supervisor", "/v1/cita", cita, obra="edificio-norte").status_code, 200)  # el mismo texto, en su propia obra
        self.assertEqual(self.pedir("supervisor", "/v1/secciones").status_code, 403)
        self.assertEqual(self.pedir("caja", "/v1/cita", cita).status_code, 403)
