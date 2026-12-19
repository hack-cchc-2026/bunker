import os
import unittest
from unittest.mock import patch

from app import main
from app.corridas import VIGENCIA, Corridas, PermisoInvalido
from fastapi.testclient import TestClient

S = "s" * 32


class Datos(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": f"orquestador:{S}"}))
        self.web = TestClient(main.app)

    def abrir(self, agente, tenant="constructora-demo", obra="edificio"):
        return self.web.post("/v1/corridas", json={"tenant_id": tenant, "obra_id": obra, "agente": agente}, headers={"X-Bunker-Llave": S})

    def con(self, c):
        return {"Authorization": f"Bearer {c['permiso']}"}

    def test_cada_empresa_ve_lo_suyo(self):
        for tenant, dias in (("constructora-demo", 75), ("constructora-dos", 30)):
            c = self.abrir("caja", tenant).json()
            r = self.web.get("/v1/tema", headers=self.con(c)).json()
            self.assertEqual((r["tenant_id"], r["run_id"], r["datos"]["pago"]["dias_avisados"]), (tenant, c["run_id"], dias))

    def test_obra_ajena_o_ruta_rara_no_existe(self):
        for tenant, obra in (("nadie", "edificio"), ("..", "ejemplos"), ("constructora-demo", "../constructora-dos/edificio")):
            self.assertEqual(self.abrir("caja", tenant, obra).status_code, 404)

    def test_un_agente_no_ve_otro_tema_ni_respaldos(self):
        c = self.abrir("sin_archivo").json()
        self.assertIsNone(self.web.get("/v1/tema", headers=self.con(c)).json()["datos"])
        self.assertEqual(self.web.get("/v1/respaldo", params={"ref": "caja/pago/dias_avisados"}, headers=self.con(c)).status_code, 403)

    def test_el_supervisor_ve_respaldos_y_no_temas(self):
        c = self.abrir("supervisor").json()
        self.assertEqual(self.web.get("/v1/tema", headers=self.con(c)).status_code, 403)
        pedir = lambda ref: self.web.get("/v1/respaldo", params={"ref": ref}, headers=self.con(c)).json()["respaldo"]
        self.assertEqual(pedir("caja/pago/dias_avisados")["valor"], 75)
        self.assertIsNone(pedir("caja/no/existe"))
        self.assertIsNone(pedir("../caja/pago"))

    def test_permiso_cerrado_vencido_o_falso(self):
        c = self.abrir("caja").json()
        self.web.delete(f"/v1/corridas/{c['run_id']}", headers={"X-Bunker-Llave": S})
        self.assertEqual(self.web.get("/v1/tema", headers=self.con(c)).status_code, 401)
        ahora = [0.0]
        corridas = Corridas(lambda: ahora[0])
        _, permiso = corridas.abrir("t", "o", "caja")
        self.assertNotIn(permiso, str(corridas._abiertas))  # solo queda la huella
        ahora[0] = VIGENCIA
        with self.assertRaises(PermisoInvalido):
            corridas.de(permiso)

    def test_solo_el_orquestador_abre_corridas(self):
        r = self.web.post("/v1/corridas", json={"tenant_id": "constructora-demo", "obra_id": "edificio", "agente": "caja"})
        self.assertEqual(r.status_code, 401)
