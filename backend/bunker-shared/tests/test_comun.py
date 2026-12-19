import os
import unittest
from unittest.mock import patch

from bunker_shared import agente, cliente
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import EfectoCaja, Evidencia, Hallazgo, Salida
from bunker_shared.seguridad import leer_llaves
from fastapi.testclient import TestClient
from pydantic import ValidationError

SECRETO = "s" * 32
ENTRADA = {"tenant_id": "a", "obra_id": "o", "run_id": "r"}
CABECERAS = {"X-Bunker-Llave": SECRETO, "Authorization": "Bearer p"}


def hallazgo(**cambios):
    return Hallazgo(**{"id": "ejemplo/1", "causa": "ejemplo", "partida": "p", "fecha": "2026-12-19", "titulo": "t", "severidad": "baja",
                       "evidencia": [Evidencia(tipo="fila", ref="ejemplo/1", valor=1, fecha="2026-12-18")], "accion_recomendada": "a", "decide": "Jefe de obra", "confianza": 1, **cambios})


class Contrato(unittest.TestCase):
    def test_sin_evidencia_no_hay_hallazgo(self):
        with self.assertRaises(ValidationError):
            hallazgo(evidencia=[])

    def test_cada_agente_opina_de_su_tema(self):
        with self.assertRaises(ValidationError):
            Salida(agente="otro", run_id="r", estado="ok", hallazgos=[hallazgo()])

    def test_no_saber_no_es_cero(self):
        self.assertIsNone(hallazgo().efecto_caja.costo_clp)

    def test_solo_cargos_conocidos(self):
        with self.assertRaises(ValidationError):
            hallazgo(decide="Cualquiera")

    def test_el_id_lleva_el_agente(self):
        with self.assertRaises(ValidationError):
            Salida(agente="ejemplo", run_id="r", estado="ok", hallazgos=[hallazgo(id="otro/1")])

    def test_no_se_repite_un_id(self):
        with self.assertRaises(ValidationError):
            Salida(agente="ejemplo", run_id="r", estado="ok", hallazgos=[hallazgo(), hallazgo()])

    def test_error_y_sin_datos_se_explican_y_no_traen_hallazgos(self):
        for estado in ("error", "sin_datos"):
            with self.assertRaises(ValidationError):
                Salida(agente="ejemplo", run_id="r", estado=estado)
            with self.assertRaises(ValidationError):
                Salida(agente="ejemplo", run_id="r", estado=estado, mensaje="m", hallazgos=[hallazgo()])

    def test_rango_de_dias_y_numeros_raros(self):
        with self.assertRaises(ValidationError):
            EfectoCaja(dias_atraso_min=5, dias_atraso_max=2)
        with self.assertRaises(ValidationError):
            EfectoCaja(dias_atraso_max=2)
        with self.assertRaises(ValidationError):
            hallazgo(confianza=float("nan"))

    def test_una_llave_corta_no_sirve(self):
        with self.assertRaises(ValueError):
            leer_llaves("orquestador:corta")


class Reintentos(unittest.TestCase):
    def intentos(self, codigo, reintentos):
        veces = []

        def falla(*_, **__):
            veces.append(1)
            raise FallaVecino("x", "falló", codigo)
        with patch.object(cliente, "_llamar", falla), patch.object(cliente.time, "sleep"), self.assertRaises(FallaVecino):
            cliente.llamar("POST", "u", "x", reintentos=reintentos)
        return len(veces)

    def test_solo_si_se_pide_y_el_corte_es_pasajero(self):
        self.assertEqual([self.intentos(None, 2), self.intentos(503, 2), self.intentos(403, 2), self.intentos(None, 0)], [3, 3, 1, 1])


class Borde(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": f"orquestador:{SECRETO},otro:{'z' * 32}"}))
        self.tema = {**ENTRADA, "actualizado": "2026-12-19T09:00:00+00:00", "datos": {"a": 1}}
        self.revisar = lambda datos: [hallazgo()]
        self.enterContext(patch.object(agente, "pedir_tema", lambda p: self.tema))
        self.web = TestClient(agente.crear_agente("ejemplo", lambda d: self.revisar(d)))

    def run_(self, **mas):
        return self.web.post("/run", json={**ENTRADA, **mas}, headers=CABECERAS)

    def test_ok_dice_con_que_datos_se_calculo(self):
        r = self.run_().json()
        self.assertEqual((r["estado"], len(r["hallazgos"]), r["datos_al"][:10]), ("ok", 1, "2026-12-19"))

    def test_sin_cambios_y_sin_datos_no_son_ok(self):
        self.assertEqual(self.run_(desde="2026-12-19T09:00:00+00:00").json()["estado"], "sin_cambios")
        self.tema["datos"] = None
        self.assertEqual(self.run_().json()["estado"], "sin_datos")

    def test_una_fecha_sin_zona_horaria_es_error_y_no_bota_a_los_demas(self):
        self.tema["actualizado"] = "2026-12-19T09:00:00"
        self.assertEqual(self.run_().json()["estado"], "error")

    def test_falla_sin_mostrar_el_dato(self):
        def rota(_):
            raise ValueError("dato secreto")
        self.revisar = rota
        r = self.run_()
        self.assertEqual(r.json()["estado"], "error")
        self.assertNotIn("secreto", r.text)

    def test_sin_el_servicio_de_datos_es_error(self):
        def caido(_):
            raise FallaVecino("datos", "no se pudo conectar")
        with patch.object(agente, "pedir_tema", caido):
            self.assertEqual(self.run_().json()["estado"], "error")

    def test_la_empresa_la_manda_el_permiso(self):
        for campo in ENTRADA:
            self.assertEqual(self.run_(**{campo: "ajena"}).status_code, 403)

    def test_llaves(self):
        for cabeceras, codigo in (({}, 401), ({**CABECERAS, "X-Bunker-Llave": "m" * 32}, 403), ({**CABECERAS, "X-Bunker-Llave": "z" * 32}, 403),
                                  ({"X-Bunker-Llave": SECRETO}, 401)):
            self.assertEqual(self.web.post("/run", json=ENTRADA, headers=cabeceras).status_code, codigo)
        with patch.dict(os.environ, {"BUNKER_LLAVES": ""}):
            self.assertEqual(self.run_().status_code, 503)
