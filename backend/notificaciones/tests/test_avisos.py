import os
import unittest
from unittest.mock import patch

from app import main
from app.bandeja import Bandeja
from fastapi.testclient import TestClient

S, A, B = "s" * 32, "a" * 32, "b" * 32
AVISO = {"clave": "caja/falta", "tenant_id": "uno", "obra_id": "o", "severidad": "critica", "para": "Gerente de finanzas",
         "titulo": "Falta caja", "texto": "x", "requiere_decision": True}
DECISION = {"obra_id": "o", "clave": "caja/falta", "decision": "aprobado", "cargo": "Gerente de finanzas"}


class Avisos(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": f"orquestador:{S}", "BUNKER_LLAVES_EMPRESA": f"uno:{A},dos:{B}"}))
        self.enterContext(patch.object(main, "bandeja", Bandeja()))
        self.web = TestClient(main.app)

    def guardar(self, **mas):
        return self.web.post("/v1/avisos", json={**AVISO, **mas}, headers={"X-Bunker-Llave": S}).json()["estado"]

    def ver(self, llave=A):
        return self.web.get("/v1/avisos", headers={"X-Bunker-Llave": llave}).json()

    def decidir(self, llave=A, **mas):
        return self.web.post("/v1/avisos/decision", json={**DECISION, **mas}, headers={"X-Bunker-Llave": llave}).status_code

    def test_repetir_no_duplica(self):
        self.assertEqual([self.guardar(), self.guardar(), self.guardar(texto="y")], ["creado", "sin_cambios", "actualizado"])
        self.assertEqual(len(self.ver()), 1)

    def test_una_empresa_no_ve_ni_decide_lo_de_otra(self):
        self.guardar()
        self.assertEqual(self.ver(B), [])
        self.assertEqual(self.decidir(B), 404)

    def test_se_decide_una_vez_y_nada_se_envia(self):
        self.guardar()
        self.assertEqual([self.decidir(), self.decidir()], [200, 409])
        a, = self.ver()
        self.assertEqual((a["estado"], a["enviado"]), ("aprobado", False))
        self.assertEqual(self.guardar(), "sin_cambios")
        self.guardar(texto="cambió")
        self.assertEqual(self.ver()[0]["estado"], "por_decidir")

    def test_lo_resuelto_se_cierra_solo_si_su_agente_reviso(self):
        self.guardar()
        self.guardar(clave="otro/1")
        cerrar = lambda **c: self.web.post("/v1/avisos/cerrar", headers={"X-Bunker-Llave": S},
                                           json={"tenant_id": "uno", "obra_id": "o", "vigentes": [], "revisados": ["caja"], **c}).json()["cerrados"]
        self.assertEqual(cerrar(vigentes=["caja/falta"]), [])
        self.assertEqual(cerrar(tenant_id="dos"), [])
        self.assertEqual(cerrar(), ["caja/falta"])
        self.assertEqual(self.guardar(), "actualizado")  # si vuelve, queda otra vez por decidir
        self.assertEqual({a["estado"] for a in self.ver()}, {"por_decidir"})

    def test_lo_critico_va_primero(self):
        self.guardar(clave="b", severidad="baja", requiere_decision=False)
        self.guardar()
        self.assertEqual([a["severidad"] for a in self.ver()], ["critica", "baja"])
        self.assertEqual(self.decidir(clave="b"), 409)
